"""Native league season orchestration built around existing league scoring."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from math import ceil
import re
from uuid import UUID

from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models.fantasy_league import FantasyLeague
from models.fantasy_roster_player import FantasyRosterPlayer
from models.fantasy_team import FantasyTeam
from models.game import Game
from models.league_membership import LeagueMembership
from models.league_season import (
    FantasyLineupEntry,
    FantasyTeamSeason,
    LeagueMatchup,
    LeagueNotification,
    LeagueSeason,
    LeagueTrade,
    LeagueTradeAsset,
    LeagueTransaction,
    PlayerWaiverStatus,
    WaiverClaim,
)
from models.player import Player
from models.user import User
from schemas.league_season import (
    ActivityResponse,
    LeagueCalendarResponse,
    LeagueOverviewResponse,
    LineupAssignment,
    LineupPlayerResponse,
    LineupResponse,
    MatchupLineupPlayer,
    MatchupResponse,
    MatchupTeamResponse,
    PlayerAvailabilityResponse,
    PlayoffResponse,
    RosterTransactionResponse,
    ScheduleResponse,
    StandingResponse,
    TradeAssetResponse,
    TradeResponse,
    WaiverProcessResponse,
    WeekFinalizeResponse,
)
from services.fantasy_scoring import score_players_for_week
from services.team_defenses import (
    ensure_active_team_defense_players,
    get_or_create_team_defense_player,
)


STARTER_BASES = {"QB", "RB", "WR", "TE", "FLEX", "SUPERFLEX", "DST", "K"}
BENCH_BASES = {"BENCH", "IR"}
FLEX_POSITIONS = {"RB", "WR", "TE"}
SUPERFLEX_POSITIONS = {"QB", "RB", "WR", "TE"}
IR_STATUSES = {"IR", "PUP", "NFI", "RES", "RESERVE"}
WEEKDAY_INDEX = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}


class LeagueOperationError(ValueError):
    """Expected league rule or authorization failure."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def require_native_league(database: Session, league_id: int) -> FantasyLeague:
    league = database.get(FantasyLeague, league_id)
    if league is None:
        raise LeagueOperationError("League not found.", 404)
    if league.provider != "fantasy_iq":
        raise LeagueOperationError(
            "Season management is available only for native Fantasy IQ leagues.",
            400,
        )
    return league


def require_membership(
    database: Session,
    league_id: int,
    user_id: UUID,
) -> LeagueMembership:
    membership = database.scalar(
        select(LeagueMembership).where(
            LeagueMembership.league_id == league_id,
            LeagueMembership.user_id == user_id,
            LeagueMembership.status == "active",
        )
    )
    if membership is None:
        raise LeagueOperationError("You do not have access to this league.", 403)
    return membership


def require_commissioner(
    database: Session,
    league_id: int,
    user_id: UUID,
) -> LeagueMembership:
    membership = require_membership(database, league_id, user_id)
    if membership.role != "commissioner":
        raise LeagueOperationError("Commissioner access is required.", 403)
    return membership


def require_user_team(
    database: Session,
    league_id: int,
    user_id: UUID,
) -> FantasyTeam:
    require_membership(database, league_id, user_id)
    team = database.scalar(
        select(FantasyTeam).where(
            FantasyTeam.league_id == league_id,
            FantasyTeam.user_id == user_id,
        )
    )
    if team is None:
        raise LeagueOperationError("No team is assigned to your user.", 404)
    return team


def get_or_create_season(
    database: Session,
    league: FantasyLeague,
) -> LeagueSeason:
    season = database.scalar(
        select(LeagueSeason).where(
            LeagueSeason.league_id == league.id,
            LeagueSeason.season == league.season,
        )
    )
    if season is None:
        season = LeagueSeason(league_id=league.id, season=league.season)
        database.add(season)
        database.flush()
    ensure_team_seasons(database, league)
    return season


def ensure_team_seasons(database: Session, league: FantasyLeague) -> list[FantasyTeamSeason]:
    teams = list(
        database.scalars(
            select(FantasyTeam)
            .where(FantasyTeam.league_id == league.id)
            .order_by(FantasyTeam.draft_position.asc(), FantasyTeam.id.asc())
        ).all()
    )
    existing = {
        row.team_id: row
        for row in database.scalars(
            select(FantasyTeamSeason).where(
                FantasyTeamSeason.league_id == league.id,
                FantasyTeamSeason.season == league.season,
            )
        ).all()
    }
    budget = int(league.faab_budget or 0) if league.use_faab else 0
    for priority, team in enumerate(teams, start=1):
        if team.id not in existing:
            row = FantasyTeamSeason(
                league_id=league.id,
                season=league.season,
                team_id=team.id,
                faab_remaining=budget,
                waiver_priority=priority,
            )
            database.add(row)
            existing[team.id] = row
    database.flush()
    return [existing[team.id] for team in teams]


def canonical_slot(slot: str) -> str:
    normalized = slot.strip().upper().replace("SUPER FLEX", "SUPERFLEX")
    return re.sub(r"[^A-Z0-9]", "", normalized)


def slot_base(slot: str) -> str:
    return re.sub(r"\d+$", "", canonical_slot(slot))


def configured_slots(league: FantasyLeague) -> list[str]:
    slots: list[str] = []
    for base, count in (
        ("QB", league.qb_slots),
        ("RB", league.rb_slots),
        ("WR", league.wr_slots),
        ("TE", league.te_slots),
        ("FLEX", league.flex_slots),
        ("SUPERFLEX", league.superflex_slots),
        ("DST", league.dst_slots),
        ("K", 1),
        ("BENCH", league.bench_slots),
        ("IR", league.ir_slots),
    ):
        slots.extend(f"{base}{index}" for index in range(1, int(count) + 1))
    return slots


def starter_slots(league: FantasyLeague) -> list[str]:
    return [slot for slot in configured_slots(league) if slot_base(slot) in STARTER_BASES]


def roster_capacity(league: FantasyLeague) -> int:
    return len(configured_slots(league))


def is_slot_eligible(player: Player, slot: str) -> bool:
    base = slot_base(slot)
    position = (player.position or player.position_group or "").upper()
    if base == "FLEX":
        return position in FLEX_POSITIONS
    if base == "SUPERFLEX":
        return position in SUPERFLEX_POSITIONS
    if base == "BENCH":
        return True
    if base == "IR":
        status = (player.status or "").upper()
        return any(marker in status for marker in IR_STATUSES)
    if base == "DST":
        return position in {"DST", "DEF"} or player.gsis_id.startswith("TEAM-DEF-")
    return position == base


def league_roster_rows(database: Session, league_id: int) -> list[FantasyRosterPlayer]:
    return list(
        database.scalars(
            select(FantasyRosterPlayer)
            .join(FantasyTeam, FantasyTeam.id == FantasyRosterPlayer.fantasy_team_id)
            .where(FantasyTeam.league_id == league_id)
        ).all()
    )


def team_roster_rows(database: Session, team_id: int) -> list[FantasyRosterPlayer]:
    return list(
        database.scalars(
            select(FantasyRosterPlayer).where(
                FantasyRosterPlayer.fantasy_team_id == team_id
            )
        ).all()
    )


def roster_owner(
    database: Session,
    league_id: int,
    player_id: str,
) -> tuple[FantasyRosterPlayer, FantasyTeam] | None:
    row = database.execute(
        select(FantasyRosterPlayer, FantasyTeam)
        .join(FantasyTeam, FantasyTeam.id == FantasyRosterPlayer.fantasy_team_id)
        .where(
            FantasyTeam.league_id == league_id,
            FantasyRosterPlayer.player_id == player_id,
        )
    ).first()
    return (row[0], row[1]) if row else None


def find_open_roster_slot(
    database: Session,
    league: FantasyLeague,
    team_id: int,
    player: Player,
) -> str | None:
    used = {
        canonical_slot(row.roster_slot)
        for row in team_roster_rows(database, team_id)
    }
    slots = configured_slots(league)
    for preferred_base in ("BENCH", player.position or "", "FLEX", "SUPERFLEX", "IR"):
        for slot in slots:
            if slot not in used and slot_base(slot) == preferred_base.upper() and is_slot_eligible(player, slot):
                return slot
    for slot in slots:
        if slot not in used and is_slot_eligible(player, slot):
            return slot
    return None


def validate_lineup_assignments(
    *,
    database: Session,
    league: FantasyLeague,
    team: FantasyTeam,
    assignments: list[LineupAssignment],
    season: int,
    week: int,
) -> list[tuple[Player, LineupAssignment]]:
    if not 1 <= week <= 18:
        raise LeagueOperationError("Week must be between 1 and 18.")
    player_ids = [item.player_id.strip() for item in assignments]
    slots = [item.slot.strip().upper() for item in assignments]
    if len(player_ids) != len(set(player_ids)):
        raise LeagueOperationError("A player can appear only once in a lineup.")
    if len(slots) != len(set(slots)):
        raise LeagueOperationError("A lineup slot can be used only once.")

    valid_slots = set(configured_slots(league))
    invalid_slots = sorted(set(slots) - valid_slots)
    if invalid_slots:
        raise LeagueOperationError(f"Invalid lineup slot: {invalid_slots[0]}.")

    roster_ids = {row.player_id for row in team_roster_rows(database, team.id)}
    if set(player_ids) != roster_ids:
        missing = roster_ids - set(player_ids)
        extra = set(player_ids) - roster_ids
        if extra:
            raise LeagueOperationError("Not your team: lineup contains an unowned player.", 403)
        if missing:
            raise LeagueOperationError("Every rostered player must be assigned once.")

    players = {
        player.gsis_id: player
        for player in database.scalars(
            select(Player).where(Player.gsis_id.in_(player_ids))
        ).all()
    }
    if len(players) != len(player_ids):
        raise LeagueOperationError("Lineup contains an unknown player.")

    for assignment in assignments:
        normalized_slot = assignment.slot.strip().upper()
        player = players[assignment.player_id.strip()]
        if not is_slot_eligible(player, normalized_slot):
            raise LeagueOperationError(
                f"{player.display_name} is not eligible for {normalized_slot}."
            )

    if len(roster_ids) >= len(starter_slots(league)):
        missing_starters = set(starter_slots(league)) - set(slots)
        if missing_starters:
            raise LeagueOperationError(
                f"Starting slot {sorted(missing_starters)[0]} must be filled."
            )

    existing = {
        row.player_id: row.slot
        for row in database.scalars(
            select(FantasyLineupEntry).where(
                FantasyLineupEntry.team_id == team.id,
                FantasyLineupEntry.season == season,
                FantasyLineupEntry.week == week,
            )
        ).all()
    }
    next_slots = {item.player_id.strip(): item.slot.strip().upper() for item in assignments}
    for player_id, old_slot in existing.items():
        if next_slots.get(player_id) != old_slot and is_player_locked(
            database=database,
            player=players[player_id],
            season=season,
            week=week,
        ):
            raise LeagueOperationError(
                f"Player locked: {players[player_id].display_name}'s NFL game has started.",
                409,
            )
    return [(players[item.player_id.strip()], item) for item in assignments]


def nfl_game_start(game: Game) -> datetime | None:
    if game.gameday is None:
        return None
    game_time = game.gametime or time(0, 0)
    # nflverse schedule values in this project do not retain a source timezone.
    # UTC is the deterministic conservative V1 interpretation.
    return datetime.combine(game.gameday, game_time, tzinfo=timezone.utc)


def is_player_locked(
    *,
    database: Session,
    player: Player,
    season: int,
    week: int,
    now: datetime | None = None,
) -> bool:
    if not player.latest_team:
        return False
    game = database.scalar(
        select(Game).where(
            Game.season == season,
            Game.week == week,
            or_(
                Game.home_team == player.latest_team,
                Game.away_team == player.latest_team,
            ),
        )
    )
    start = nfl_game_start(game) if game else None
    return bool(start and (now or utc_now()) >= start)


def initialize_weekly_lineup(
    *,
    database: Session,
    league: FantasyLeague,
    team: FantasyTeam,
    week: int,
) -> tuple[list[FantasyLineupEntry], bool]:
    roster = team_roster_rows(database, team.id)
    existing = list(
        database.scalars(
            select(FantasyLineupEntry).where(
                FantasyLineupEntry.team_id == team.id,
                FantasyLineupEntry.season == league.season,
                FantasyLineupEntry.week == week,
            )
        ).all()
    )
    if existing:
        matchup = find_team_matchup(
            database,
            league.id,
            league.season,
            week,
            team.id,
        )
        if len(existing) >= len(roster) or (
            matchup is not None and matchup.status == "final"
        ):
            return existing, False
        database.execute(
            delete(FantasyLineupEntry).where(
                FantasyLineupEntry.team_id == team.id,
                FantasyLineupEntry.season == league.season,
                FantasyLineupEntry.week == week,
            )
        )
        database.flush()

    players = {
        player.gsis_id: player
        for player in database.scalars(
            select(Player).where(Player.gsis_id.in_([row.player_id for row in roster]))
        ).all()
    } if roster else {}
    available_slots = configured_slots(league)
    used: set[str] = set()
    entries: list[FantasyLineupEntry] = []

    for row in roster:
        player = players.get(row.player_id)
        if player is None:
            continue
        preferred = canonical_slot(row.roster_slot)
        candidates = [preferred] + available_slots
        slot = next(
            (
                item for item in candidates
                if item in available_slots and item not in used and is_slot_eligible(player, item)
            ),
            None,
        )
        if slot is None:
            raise LeagueOperationError(
                f"Invalid roster: no configured slot is available for {player.display_name}."
            )
        used.add(slot)
        entry = FantasyLineupEntry(
            league_id=league.id,
            team_id=team.id,
            season=league.season,
            week=week,
            player_id=row.player_id,
            slot=slot,
        )
        database.add(entry)
        entries.append(entry)
    database.flush()
    return entries, True


def set_weekly_lineup(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
    week: int,
    assignments: list[LineupAssignment],
) -> LineupResponse:
    league = require_native_league(database, league_id)
    team = require_user_team(database, league_id, user_id)
    season_state = get_or_create_season(database, league)
    if season_state.status == "complete":
        raise LeagueOperationError("The league season is complete.", 409)
    matchup = find_team_matchup(database, league.id, league.season, week, team.id)
    if matchup and matchup.status == "final":
        raise LeagueOperationError("Week finalized: this lineup can no longer be changed.", 409)

    validated = validate_lineup_assignments(
        database=database,
        league=league,
        team=team,
        assignments=assignments,
        season=league.season,
        week=week,
    )
    database.execute(
        delete(FantasyLineupEntry).where(
            FantasyLineupEntry.team_id == team.id,
            FantasyLineupEntry.season == league.season,
            FantasyLineupEntry.week == week,
        )
    )
    for player, item in validated:
        database.add(
            FantasyLineupEntry(
                league_id=league.id,
                team_id=team.id,
                season=league.season,
                week=week,
                player_id=player.gsis_id,
                slot=item.slot.strip().upper(),
            )
        )
    database.commit()
    return get_lineup_response(database, league, team, week)


def get_lineup_response(
    database: Session,
    league: FantasyLeague,
    team: FantasyTeam,
    week: int,
) -> LineupResponse:
    entries, created = initialize_weekly_lineup(
        database=database,
        league=league,
        team=team,
        week=week,
    )
    if created:
        database.commit()
    entries = list(
        database.scalars(
            select(FantasyLineupEntry).where(
                FantasyLineupEntry.team_id == team.id,
                FantasyLineupEntry.season == league.season,
                FantasyLineupEntry.week == week,
            )
        ).all()
    )
    players = {
        player.gsis_id: player
        for player in database.scalars(
            select(Player).where(Player.gsis_id.in_([entry.player_id for entry in entries]))
        ).all()
    } if entries else {}
    scores = score_players_for_week(
        database=database,
        league=league,
        player_ids=players,
        season=league.season,
        week=week,
        season_type="REG",
    )
    matchup = find_team_matchup(database, league.id, league.season, week, team.id)
    response_players = []
    for entry in sorted(entries, key=lambda item: configured_slots(league).index(item.slot)):
        player = players[entry.player_id]
        score = scores.get(entry.player_id)
        response_players.append(
            LineupPlayerResponse(
                player_id=player.gsis_id,
                display_name=player.display_name,
                position=player.position,
                nfl_team=player.latest_team,
                headshot=player.headshot,
                slot=entry.slot,
                is_starter=slot_base(entry.slot) in STARTER_BASES,
                is_locked=is_player_locked(
                    database=database, player=player, season=league.season, week=week
                ),
                fantasy_points=(score.total_points if score else 0.0),
            )
        )
    starter_points = round(
        sum(item.fantasy_points for item in response_players if item.is_starter), 2
    )
    return LineupResponse(
        league_id=league.id,
        team_id=team.id,
        team_name=team.name,
        season=league.season,
        week=week,
        players=response_players,
        starter_points=starter_points,
        is_final=bool(matchup and matchup.status == "final"),
    )


def record_activity(
    database: Session,
    *,
    league_id: int,
    transaction_type: str,
    summary: str,
    actor_user_id: UUID | None = None,
    team_id: int | None = None,
    secondary_team_id: int | None = None,
    player_id: str | None = None,
    related_player_id: str | None = None,
    status: str = "complete",
    details: dict | None = None,
) -> LeagueTransaction:
    transaction = LeagueTransaction(
        league_id=league_id,
        actor_user_id=actor_user_id,
        team_id=team_id,
        secondary_team_id=secondary_team_id,
        transaction_type=transaction_type,
        status=status,
        player_id=player_id,
        related_player_id=related_player_id,
        summary=summary,
        details=details or {},
    )
    database.add(transaction)
    database.flush()
    return transaction


def notify(
    database: Session,
    *,
    league_id: int,
    user_id: UUID | None,
    notification_type: str,
    title: str,
    message: str,
    related_id: int | None = None,
) -> None:
    if user_id is None:
        return
    database.add(
        LeagueNotification(
            league_id=league_id,
            user_id=user_id,
            notification_type=notification_type,
            title=title,
            message=message,
            related_id=related_id,
        )
    )


def reset_league_season_data(database: Session, league_id: int) -> None:
    """Clear derived season state while preserving league, teams, and memberships."""
    trade_ids = select(LeagueTrade.id).where(LeagueTrade.league_id == league_id)
    database.execute(
        delete(LeagueTradeAsset).where(LeagueTradeAsset.trade_id.in_(trade_ids))
    )
    for model in (
        LeagueNotification,
        WaiverClaim,
        PlayerWaiverStatus,
        LeagueTrade,
        FantasyLineupEntry,
        LeagueMatchup,
        LeagueTransaction,
        FantasyTeamSeason,
        LeagueSeason,
    ):
        database.execute(delete(model).where(model.league_id == league_id))


def apply_roster_transaction(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
    add_player_id: str | None,
    drop_player_id: str | None,
    waiver_award: bool = False,
) -> RosterTransactionResponse:
    league = require_native_league(database, league_id)
    team = require_user_team(database, league_id, user_id)
    get_or_create_season(database, league)
    add_id = add_player_id.strip() if add_player_id else None
    drop_id = drop_player_id.strip() if drop_player_id else None

    drop_row = None
    if drop_id:
        owner = roster_owner(database, league.id, drop_id)
        if owner is None or owner[1].id != team.id:
            raise LeagueOperationError("Not your team: dropped player is not on your roster.", 403)
        drop_row = owner[0]

    add_player = None
    if add_id:
        add_player = database.get(Player, add_id)
        if add_player is None:
            add_player = get_or_create_team_defense_player(
                database=database, player_id=add_id
            )
        if add_player is None:
            raise LeagueOperationError("Player not found.", 404)
        owner = roster_owner(database, league.id, add_id)
        if owner is not None:
            raise LeagueOperationError(f"Player already rostered by {owner[1].name}.", 409)
        if league.waiver_rule in {"weekly", "continuous"} and not waiver_award:
            raise LeagueOperationError("Player must be claimed through waivers.", 409)
        waiver = database.scalar(
            select(PlayerWaiverStatus).where(
                PlayerWaiverStatus.league_id == league.id,
                PlayerWaiverStatus.player_id == add_id,
            )
        )
        if waiver and aware_datetime(waiver.clears_at) > utc_now() and not waiver_award:
            raise LeagueOperationError("Player on waivers.", 409)
        roster_count = len(team_roster_rows(database, team.id))
        if roster_count >= roster_capacity(league) and drop_row is None:
            raise LeagueOperationError("Roster is full; select a player to drop.", 409)

    try:
        if drop_row is not None:
            database.delete(drop_row)
            database.flush()

        if add_player is not None:
            slot = find_open_roster_slot(database, league, team.id, add_player)
            if slot is None:
                raise LeagueOperationError("Adding this player would create an illegal roster.")
            database.add(
                FantasyRosterPlayer(
                    league_id=league.id,
                    fantasy_team_id=team.id,
                    player_id=add_player.gsis_id,
                    roster_slot=slot,
                    is_starter=slot_base(slot) in STARTER_BASES,
                    acquired_at=utc_now(),
                )
            )
            old_waiver = database.scalar(
                select(PlayerWaiverStatus).where(
                    PlayerWaiverStatus.league_id == league.id,
                    PlayerWaiverStatus.player_id == add_player.gsis_id,
                )
            )
            if old_waiver:
                database.delete(old_waiver)

        if drop_id:
            existing_status = database.scalar(
                select(PlayerWaiverStatus).where(
                    PlayerWaiverStatus.league_id == league.id,
                    PlayerWaiverStatus.player_id == drop_id,
                )
            )
            clears_at = utc_now() + timedelta(days=int(league.dropped_player_waiver_days))
            if league.waiver_rule != "none" and league.dropped_player_waiver_days > 0:
                if existing_status:
                    existing_status.dropped_by_team_id = team.id
                    existing_status.clears_at = clears_at
                else:
                    database.add(
                        PlayerWaiverStatus(
                            league_id=league.id,
                            player_id=drop_id,
                            dropped_by_team_id=team.id,
                            clears_at=clears_at,
                        )
                    )

        action = "add_drop" if add_id and drop_id else "add" if add_id else "drop"
        summary = (
            f"{team.name} added {add_player.display_name if add_player else add_id}"
            if add_id else f"{team.name} dropped {drop_id}"
        )
        if add_id and drop_id:
            summary += f" and dropped {drop_id}"
        transaction = record_activity(
            database,
            league_id=league.id,
            transaction_type="waiver_result" if waiver_award else action,
            actor_user_id=user_id,
            team_id=team.id,
            player_id=add_id,
            related_player_id=drop_id,
            summary=summary,
        )
        database.commit()
    except IntegrityError as exc:
        database.rollback()
        raise LeagueOperationError("Player already rostered.", 409) from exc

    return RosterTransactionResponse(
        league_id=league.id,
        team_id=team.id,
        added_player_id=add_id,
        dropped_player_id=drop_id,
        transaction_id=transaction.id,
        message=summary,
    )


def aware_datetime(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def next_waiver_process_at(league: FantasyLeague, now: datetime | None = None) -> datetime:
    current = now or utc_now()
    target_day = WEEKDAY_INDEX.get(league.waiver_clear_day.lower(), 2)
    try:
        hour, minute = (int(value) for value in league.waiver_clear_time.split(":", 1))
    except (TypeError, ValueError):
        hour, minute = 3, 0
    days = (target_day - current.weekday()) % 7
    candidate = datetime.combine(
        current.date() + timedelta(days=days), time(hour, minute), tzinfo=timezone.utc
    )
    if candidate <= current:
        candidate += timedelta(days=7)
    return candidate


def submit_waiver_claim(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
    player_id: str,
    drop_player_id: str | None,
    bid_amount: int,
) -> WaiverClaim:
    league = require_native_league(database, league_id)
    if league.waiver_rule == "none":
        raise LeagueOperationError("Waivers are disabled for this league.", 409)
    team = require_user_team(database, league_id, user_id)
    get_or_create_season(database, league)
    player = database.get(Player, player_id)
    if player is None:
        player = get_or_create_team_defense_player(
            database=database, player_id=player_id
        )
    if player is None:
        raise LeagueOperationError("Player not found.", 404)
    if roster_owner(database, league.id, player_id):
        raise LeagueOperationError("Player already rostered.", 409)
    if drop_player_id:
        owner = roster_owner(database, league.id, drop_player_id)
        if owner is None or owner[1].id != team.id:
            raise LeagueOperationError("Not your team: drop player is not owned by you.", 403)

    team_state = database.scalar(
        select(FantasyTeamSeason).where(
            FantasyTeamSeason.team_id == team.id,
            FantasyTeamSeason.season == league.season,
        )
    )
    if league.use_faab:
        if bid_amount > team_state.faab_remaining:
            raise LeagueOperationError("Insufficient FAAB.", 409)
        if bid_amount == 0 and not league.allow_zero_faab_bids:
            raise LeagueOperationError("Zero-dollar FAAB bids are disabled.", 409)
    elif bid_amount != 0:
        raise LeagueOperationError("This league uses waiver priority, not FAAB.")

    duplicate = database.scalar(
        select(WaiverClaim).where(
            WaiverClaim.league_id == league.id,
            WaiverClaim.team_id == team.id,
            WaiverClaim.player_id == player_id,
            WaiverClaim.status == "pending",
        )
    )
    if duplicate:
        raise LeagueOperationError("A pending claim for this player already exists.", 409)
    waiver = database.scalar(
        select(PlayerWaiverStatus).where(
            PlayerWaiverStatus.league_id == league.id,
            PlayerWaiverStatus.player_id == player_id,
        )
    )
    process_at = (
        max(aware_datetime(waiver.clears_at), next_waiver_process_at(league))
        if waiver else next_waiver_process_at(league)
    )
    claim = WaiverClaim(
        league_id=league.id,
        team_id=team.id,
        user_id=user_id,
        player_id=player_id,
        drop_player_id=drop_player_id,
        bid_amount=bid_amount,
        priority_at_submit=team_state.waiver_priority,
        process_at=process_at,
    )
    database.add(claim)
    database.flush()
    record_activity(
        database,
        league_id=league.id,
        transaction_type="waiver_claim",
        status="pending",
        actor_user_id=user_id,
        team_id=team.id,
        player_id=player_id,
        related_player_id=drop_player_id,
        summary=f"{team.name} submitted a waiver claim for {player.display_name}.",
        details={"bid_amount": bid_amount},
    )
    database.commit()
    database.refresh(claim)
    return claim


def process_waivers(
    *,
    database: Session,
    league_id: int,
    now: datetime | None = None,
) -> WaiverProcessResponse:
    league = require_native_league(database, league_id)
    current = now or utc_now()
    get_or_create_season(database, league)
    claims = list(
        database.scalars(
            select(WaiverClaim)
            .where(
                WaiverClaim.league_id == league.id,
                WaiverClaim.status == "pending",
                WaiverClaim.process_at <= current,
            )
            .order_by(WaiverClaim.player_id.asc(), WaiverClaim.id.asc())
            .with_for_update()
        ).all()
    )
    grouped: dict[str, list[WaiverClaim]] = defaultdict(list)
    for claim in claims:
        grouped[claim.player_id].append(claim)
    successes = 0
    failures = 0
    for player_id, player_claims in grouped.items():
        ranked = sorted(
            player_claims,
            key=(
                (lambda claim: (-claim.bid_amount, claim.priority_at_submit, claim.created_at, claim.id))
                if league.use_faab
                else (lambda claim: (claim.priority_at_submit, claim.created_at, claim.id))
            ),
        )
        winner: WaiverClaim | None = None
        for claim in ranked:
            state = database.scalar(
                select(FantasyTeamSeason).where(
                    FantasyTeamSeason.team_id == claim.team_id,
                    FantasyTeamSeason.season == league.season,
                )
            )
            if league.use_faab and claim.bid_amount > state.faab_remaining:
                claim.status = "failed"
                claim.failure_reason = "Insufficient FAAB at processing time."
                claim.processed_at = current
                failures += 1
                continue
            if roster_owner(database, league.id, player_id):
                claim.status = "failed"
                claim.failure_reason = "Player already rostered."
                claim.processed_at = current
                failures += 1
                continue
            try:
                apply_roster_transaction(
                    database=database,
                    league_id=league.id,
                    user_id=claim.user_id,
                    add_player_id=player_id,
                    drop_player_id=claim.drop_player_id,
                    waiver_award=True,
                )
            except LeagueOperationError as exc:
                claim = database.get(WaiverClaim, claim.id)
                claim.status = "failed"
                claim.failure_reason = str(exc)
                claim.processed_at = current
                database.commit()
                failures += 1
                continue
            claim = database.get(WaiverClaim, claim.id)
            state = database.scalar(
                select(FantasyTeamSeason).where(
                    FantasyTeamSeason.team_id == claim.team_id,
                    FantasyTeamSeason.season == league.season,
                )
            )
            if league.use_faab:
                state.faab_remaining -= claim.bid_amount
            else:
                move_waiver_priority_to_end(database, league, state)
            claim.status = "successful"
            claim.processed_at = current
            winner = claim
            successes += 1
            notify(
                database,
                league_id=league.id,
                user_id=claim.user_id,
                notification_type="waiver_result",
                title="Waiver claim successful",
                message=f"Your claim for {player_id} was successful.",
                related_id=claim.id,
            )
            database.commit()
            break

        for claim in player_claims:
            claim = database.get(WaiverClaim, claim.id)
            if claim.status != "pending":
                continue
            claim.status = "failed"
            claim.failure_reason = "Another team won this player."
            claim.processed_at = current
            failures += 1
            notify(
                database,
                league_id=league.id,
                user_id=claim.user_id,
                notification_type="waiver_result",
                title="Waiver claim unsuccessful",
                message=f"Your claim for {player_id} was not successful.",
                related_id=claim.id,
            )
        if winner:
            status = database.scalar(
                select(PlayerWaiverStatus).where(
                    PlayerWaiverStatus.league_id == league.id,
                    PlayerWaiverStatus.player_id == player_id,
                )
            )
            if status:
                database.delete(status)
        database.commit()
    return WaiverProcessResponse(
        league_id=league.id,
        processed_claims=len(claims),
        successful_claims=successes,
        failed_claims=failures,
    )


def move_waiver_priority_to_end(
    database: Session,
    league: FantasyLeague,
    winner: FantasyTeamSeason,
) -> None:
    states = list(
        database.scalars(
            select(FantasyTeamSeason)
            .where(
                FantasyTeamSeason.league_id == league.id,
                FantasyTeamSeason.season == league.season,
            )
            .order_by(FantasyTeamSeason.waiver_priority.asc())
        ).all()
    )
    ordered = [state for state in states if state.id != winner.id] + [winner]
    # Avoid transient unique collisions by moving priorities out of range first.
    for index, state in enumerate(ordered, start=1):
        state.waiver_priority = 1000 + index
    database.flush()
    for index, state in enumerate(ordered, start=1):
        state.waiver_priority = index


def propose_trade(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
    recipient_team_id: int,
    offered_player_ids: list[str],
    requested_player_ids: list[str],
    message: str | None,
) -> TradeResponse:
    league = require_native_league(database, league_id)
    proposer = require_user_team(database, league_id, user_id)
    recipient = database.get(FantasyTeam, recipient_team_id)
    if recipient is None or recipient.league_id != league.id:
        raise LeagueOperationError("Receiving team does not belong to this league.", 400)
    if recipient.id == proposer.id:
        raise LeagueOperationError("A trade requires two different teams.")
    get_or_create_season(database, league)
    enforce_trade_deadline(database, league)
    validate_team_owns_players(database, league.id, proposer.id, offered_player_ids)
    validate_team_owns_players(database, league.id, recipient.id, requested_player_ids)

    trade = LeagueTrade(
        league_id=league.id,
        proposer_team_id=proposer.id,
        recipient_team_id=recipient.id,
        proposed_by_user_id=user_id,
        message=message,
    )
    database.add(trade)
    database.flush()
    for player_id in offered_player_ids:
        database.add(
            LeagueTradeAsset(
                trade_id=trade.id,
                from_team_id=proposer.id,
                to_team_id=recipient.id,
                player_id=player_id,
            )
        )
    for player_id in requested_player_ids:
        database.add(
            LeagueTradeAsset(
                trade_id=trade.id,
                from_team_id=recipient.id,
                to_team_id=proposer.id,
                player_id=player_id,
            )
        )
    record_activity(
        database,
        league_id=league.id,
        transaction_type="trade_proposed",
        status="pending",
        actor_user_id=user_id,
        team_id=proposer.id,
        secondary_team_id=recipient.id,
        summary=f"{proposer.name} proposed a trade to {recipient.name}.",
        details={"trade_id": trade.id},
    )
    notify(
        database,
        league_id=league.id,
        user_id=recipient.user_id,
        notification_type="trade_offer",
        title="New trade offer",
        message=f"{proposer.name} sent you a trade offer.",
        related_id=trade.id,
    )
    database.commit()
    return build_trade_response(database, trade.id)


def validate_team_owns_players(
    database: Session,
    league_id: int,
    team_id: int,
    player_ids: list[str],
) -> None:
    owned = {
        row.player_id for row in team_roster_rows(database, team_id)
    }
    if not set(player_ids).issubset(owned):
        raise LeagueOperationError("Trade no longer valid: player ownership changed.", 409)
    if len(player_ids) != len(set(player_ids)):
        raise LeagueOperationError("A player can appear only once in a trade.")


def enforce_trade_deadline(database: Session, league: FantasyLeague) -> None:
    season = get_or_create_season(database, league)
    if league.trade_deadline_week and season.current_week > league.trade_deadline_week:
        raise LeagueOperationError("The league trade deadline has passed.", 409)
    if season.status == "complete":
        raise LeagueOperationError("The league season is complete.", 409)


def respond_to_trade(
    *,
    database: Session,
    league_id: int,
    trade_id: int,
    user_id: UUID,
    action: str,
) -> TradeResponse:
    league = require_native_league(database, league_id)
    team = require_user_team(database, league_id, user_id)
    trade = require_trade(database, league.id, trade_id)
    normalized = action.lower()
    if normalized == "cancel":
        if team.id != trade.proposer_team_id or trade.status != "pending":
            raise LeagueOperationError("Only the proposer can cancel a pending trade.", 403)
        trade.status = "cancelled"
    elif normalized in {"accept", "reject"}:
        if team.id != trade.recipient_team_id:
            raise LeagueOperationError("Only the receiving team can respond to this trade.", 403)
        if trade.status != "pending":
            raise LeagueOperationError("Trade is no longer pending.", 409)
        if normalized == "reject":
            trade.status = "rejected"
        else:
            enforce_trade_deadline(database, league)
            validate_trade_assets(database, league, trade)
            trade.accepted_at = utc_now()
            if int(league.trade_review_hours) > 0:
                trade.status = "review"
                trade.review_expires_at = utc_now() + timedelta(hours=league.trade_review_hours)
                notify(
                    database,
                    league_id=league.id,
                    user_id=league.commissioner_user_id,
                    notification_type="trade_review",
                    title="Trade requires review",
                    message="An accepted trade is waiting for commissioner review.",
                    related_id=trade.id,
                )
            else:
                execute_trade(database, league, trade, user_id)
    else:
        raise LeagueOperationError("Trade action must be accept, reject, or cancel.")

    if trade.status in {"rejected", "cancelled"}:
        trade.resolved_by_user_id = user_id
        trade.resolved_at = utc_now()
        record_activity(
            database,
            league_id=league.id,
            transaction_type=f"trade_{trade.status}",
            status=trade.status,
            actor_user_id=user_id,
            team_id=trade.proposer_team_id,
            secondary_team_id=trade.recipient_team_id,
            summary=f"Trade {trade.id} was {trade.status}.",
            details={"trade_id": trade.id},
        )
    database.commit()
    return build_trade_response(database, trade.id)


def review_trade(
    *,
    database: Session,
    league_id: int,
    trade_id: int,
    user_id: UUID,
    action: str,
) -> TradeResponse:
    league = require_native_league(database, league_id)
    require_commissioner(database, league.id, user_id)
    trade = require_trade(database, league.id, trade_id)
    if trade.status != "review":
        raise LeagueOperationError("Trade is not awaiting commissioner review.", 409)
    if action.lower() == "approve":
        validate_trade_assets(database, league, trade)
        execute_trade(database, league, trade, user_id)
    elif action.lower() == "veto":
        trade.status = "vetoed"
        trade.resolved_by_user_id = user_id
        trade.resolved_at = utc_now()
        record_activity(
            database,
            league_id=league.id,
            transaction_type="trade_vetoed",
            status="vetoed",
            actor_user_id=user_id,
            team_id=trade.proposer_team_id,
            secondary_team_id=trade.recipient_team_id,
            summary=f"Commissioner vetoed trade {trade.id}.",
            details={"trade_id": trade.id, "commissioner_override": True},
        )
    else:
        raise LeagueOperationError("Review action must be approve or veto.")
    database.commit()
    return build_trade_response(database, trade.id)


def require_trade(database: Session, league_id: int, trade_id: int) -> LeagueTrade:
    trade = database.get(LeagueTrade, trade_id)
    if trade is None or trade.league_id != league_id:
        raise LeagueOperationError("Trade not found.", 404)
    return trade


def validate_trade_assets(database: Session, league: FantasyLeague, trade: LeagueTrade) -> None:
    assets = list(
        database.scalars(
            select(LeagueTradeAsset).where(LeagueTradeAsset.trade_id == trade.id)
        ).all()
    )
    by_team: dict[int, list[str]] = defaultdict(list)
    for asset in assets:
        by_team[asset.from_team_id].append(asset.player_id)
    validate_team_owns_players(database, league.id, trade.proposer_team_id, by_team[trade.proposer_team_id])
    validate_team_owns_players(database, league.id, trade.recipient_team_id, by_team[trade.recipient_team_id])
    for team_id in (trade.proposer_team_id, trade.recipient_team_id):
        outgoing = len(by_team[team_id])
        incoming = sum(1 for asset in assets if asset.to_team_id == team_id)
        final_count = len(team_roster_rows(database, team_id)) - outgoing + incoming
        if final_count > roster_capacity(league):
            raise LeagueOperationError("Trade would create an illegal roster.", 409)


def execute_trade(
    database: Session,
    league: FantasyLeague,
    trade: LeagueTrade,
    resolved_by: UUID,
) -> None:
    assets = list(
        database.scalars(
            select(LeagueTradeAsset).where(LeagueTradeAsset.trade_id == trade.id)
        ).all()
    )
    transfers: list[tuple[LeagueTradeAsset, Player]] = []
    for asset in assets:
        owner = roster_owner(database, league.id, asset.player_id)
        if owner is None or owner[1].id != asset.from_team_id:
            raise LeagueOperationError("Trade no longer valid: player ownership changed.", 409)
        player = database.get(Player, asset.player_id)
        transfers.append((asset, player))
        database.delete(owner[0])
    database.flush()
    for asset, player in transfers:
        slot = find_open_roster_slot(database, league, asset.to_team_id, player)
        if slot is None:
            raise LeagueOperationError("Trade would create an illegal roster.", 409)
        database.add(
            FantasyRosterPlayer(
                league_id=league.id,
                fantasy_team_id=asset.to_team_id,
                player_id=asset.player_id,
                roster_slot=slot,
                is_starter=slot_base(slot) in STARTER_BASES,
                acquired_at=utc_now(),
            )
        )
    trade.status = "completed"
    trade.resolved_by_user_id = resolved_by
    trade.resolved_at = utc_now()
    record_activity(
        database,
        league_id=league.id,
        transaction_type="trade_completed",
        actor_user_id=resolved_by,
        team_id=trade.proposer_team_id,
        secondary_team_id=trade.recipient_team_id,
        summary=f"Trade {trade.id} completed.",
        details={"trade_id": trade.id, "player_ids": [asset.player_id for asset in assets]},
    )
    for team_id in (trade.proposer_team_id, trade.recipient_team_id):
        team = database.get(FantasyTeam, team_id)
        notify(
            database,
            league_id=league.id,
            user_id=team.user_id,
            notification_type="trade_response",
            title="Trade completed",
            message=f"Trade {trade.id} has been completed.",
            related_id=trade.id,
        )


def build_trade_response(database: Session, trade_id: int) -> TradeResponse:
    trade = database.get(LeagueTrade, trade_id)
    proposer = database.get(FantasyTeam, trade.proposer_team_id)
    recipient = database.get(FantasyTeam, trade.recipient_team_id)
    rows = database.execute(
        select(LeagueTradeAsset, Player)
        .join(Player, Player.gsis_id == LeagueTradeAsset.player_id)
        .where(LeagueTradeAsset.trade_id == trade.id)
        .order_by(LeagueTradeAsset.id.asc())
    ).all()
    return TradeResponse(
        id=trade.id,
        league_id=trade.league_id,
        proposer_team_id=trade.proposer_team_id,
        proposer_team_name=proposer.name,
        recipient_team_id=trade.recipient_team_id,
        recipient_team_name=recipient.name,
        proposed_by_user_id=trade.proposed_by_user_id,
        status=trade.status,
        message=trade.message,
        accepted_at=trade.accepted_at,
        review_expires_at=trade.review_expires_at,
        resolved_by_user_id=trade.resolved_by_user_id,
        resolved_at=trade.resolved_at,
        created_at=trade.created_at,
        assets=[
            TradeAssetResponse(
                player_id=asset.player_id,
                display_name=player.display_name,
                position=player.position,
                from_team_id=asset.from_team_id,
                to_team_id=asset.to_team_id,
            )
            for asset, player in rows
        ],
    )


def list_trades(database: Session, league_id: int, user_id: UUID) -> list[TradeResponse]:
    require_membership(database, league_id, user_id)
    process_due_trade_reviews(database=database, league_id=league_id)
    team = require_user_team(database, league_id, user_id)
    ids = list(
        database.scalars(
            select(LeagueTrade.id)
            .where(
                LeagueTrade.league_id == league_id,
                or_(
                    LeagueTrade.proposer_team_id == team.id,
                    LeagueTrade.recipient_team_id == team.id,
                ),
            )
            .order_by(LeagueTrade.created_at.desc())
        ).all()
    )
    return [build_trade_response(database, trade_id) for trade_id in ids]


def process_due_trade_reviews(
    *, database: Session, league_id: int, now: datetime | None = None
) -> tuple[int, int]:
    """Finalize accepted trades whose review deadline has passed."""
    league = require_native_league(database, league_id)
    current = now or utc_now()
    trades = list(
        database.scalars(
            select(LeagueTrade)
            .where(
                LeagueTrade.league_id == league.id,
                LeagueTrade.status == "review",
                LeagueTrade.review_expires_at <= current,
            )
            .with_for_update()
        ).all()
    )
    completed = 0
    invalidated = 0
    for trade in trades:
        try:
            validate_trade_assets(database, league, trade)
            execute_trade(
                database,
                league,
                trade,
                league.commissioner_user_id or trade.proposed_by_user_id,
            )
            completed += 1
        except LeagueOperationError:
            trade.status = "invalidated"
            trade.resolved_at = current
            invalidated += 1
        database.commit()
    return completed, invalidated


def generate_schedule(
    *, database: Session, league_id: int, user_id: UUID
) -> ScheduleResponse:
    league = require_native_league(database, league_id)
    require_commissioner(database, league.id, user_id)
    season_state = get_or_create_season(database, league)
    teams = list(
        database.scalars(
            select(FantasyTeam)
            .where(FantasyTeam.league_id == league.id)
            .order_by(FantasyTeam.draft_position.asc(), FantasyTeam.id.asc())
        ).all()
    )
    if league.team_count < 4 or league.team_count > 12:
        raise LeagueOperationError("Schedule generation supports 4 through 12 teams.")
    if len(teams) != league.team_count:
        raise LeagueOperationError(
            f"Schedule requires all {league.team_count} league teams; {len(teams)} are assigned."
        )
    existing_matchups = list(
        database.scalars(
            select(LeagueMatchup).where(
                LeagueMatchup.league_id == league.id,
                LeagueMatchup.season == league.season,
                LeagueMatchup.matchup_type == "regular",
            )
        ).all()
    )
    regular_weeks = regular_season_end_week(league)
    matchups_per_week = len(teams) // 2
    current_team_ids = {team.id for team in teams}
    schedule_is_complete = len(existing_matchups) == regular_weeks * matchups_per_week
    if schedule_is_complete:
        matchups_by_week: dict[int, list[LeagueMatchup]] = defaultdict(list)
        for matchup in existing_matchups:
            matchups_by_week[matchup.week].append(matchup)
        for week in range(1, regular_weeks + 1):
            week_matchups = matchups_by_week.get(week, [])
            scheduled_team_ids = [
                team_id
                for matchup in week_matchups
                for team_id in (matchup.team_a_id, matchup.team_b_id)
            ]
            if (
                len(week_matchups) != matchups_per_week
                or len(scheduled_team_ids) != len(set(scheduled_team_ids))
                or not set(scheduled_team_ids).issubset(current_team_ids)
            ):
                schedule_is_complete = False
                break

    if schedule_is_complete:
        return ScheduleResponse(
            league_id=league.id,
            season=league.season,
            regular_season_weeks=regular_weeks,
            matchups_created=0,
            generated_at=season_state.schedule_generated_at or season_state.created_at,
        )

    if existing_matchups:
        if any(
            matchup.status == "final" or matchup.finalized_at is not None
            for matchup in existing_matchups
        ):
            raise LeagueOperationError(
                "The saved schedule is incomplete but already has finalized results. "
                "Reset the season before generating a replacement schedule."
            )
        database.execute(
            delete(LeagueMatchup).where(
                LeagueMatchup.league_id == league.id,
                LeagueMatchup.season == league.season,
                LeagueMatchup.matchup_type == "regular",
            )
        )
        database.flush()

    rounds = round_robin_pairs([team.id for team in teams])
    created = 0
    for week in range(1, regular_weeks + 1):
        pairs = rounds[(week - 1) % len(rounds)]
        for pair_index, (team_a_id, team_b_id) in enumerate(pairs, start=1):
            if ((week - 1) // len(rounds)) % 2:
                team_a_id, team_b_id = team_b_id, team_a_id
            database.add(
                LeagueMatchup(
                    league_id=league.id,
                    season=league.season,
                    week=week,
                    matchup_type="regular",
                    bracket_position=pair_index,
                    team_a_id=team_a_id,
                    team_b_id=team_b_id,
                )
            )
            created += 1
    season_state.schedule_generated_at = utc_now()
    season_state.status = "regular"
    record_activity(
        database,
        league_id=league.id,
        transaction_type="schedule_generated",
        actor_user_id=user_id,
        summary=f"League schedule generated for {regular_weeks} regular-season weeks.",
        details={"matchups": created, "replaced_incomplete_schedule": bool(existing_matchups)},
    )
    database.commit()
    return ScheduleResponse(
        league_id=league.id,
        season=league.season,
        regular_season_weeks=regular_weeks,
        matchups_created=created,
        generated_at=season_state.schedule_generated_at,
    )


def round_robin_pairs(team_ids: list[int]) -> list[list[tuple[int, int]]]:
    rotation: list[int | None] = list(team_ids)
    if len(rotation) % 2:
        rotation.append(None)
    rounds: list[list[tuple[int, int]]] = []
    for round_index in range(len(rotation) - 1):
        pairs: list[tuple[int, int]] = []
        for index in range(len(rotation) // 2):
            left = rotation[index]
            right = rotation[-(index + 1)]
            if left is None or right is None:
                continue
            pairs.append((left, right) if (round_index + index) % 2 == 0 else (right, left))
        rounds.append(pairs)
        rotation = [rotation[0], rotation[-1], *rotation[1:-1]]
    return rounds


def regular_season_end_week(league: FantasyLeague) -> int:
    return max(1, int(league.playoff_start_week or 15) - 1)


def find_team_matchup(
    database: Session, league_id: int, season: int, week: int, team_id: int
) -> LeagueMatchup | None:
    return database.scalar(
        select(LeagueMatchup).where(
            LeagueMatchup.league_id == league_id,
            LeagueMatchup.season == season,
            LeagueMatchup.week == week,
            or_(LeagueMatchup.team_a_id == team_id, LeagueMatchup.team_b_id == team_id),
        )
    )


def build_matchup_response(
    database: Session,
    league: FantasyLeague,
    matchup: LeagueMatchup,
    *,
    recalculate: bool = True,
) -> MatchupResponse:
    team_a = database.get(FantasyTeam, matchup.team_a_id)
    team_b = database.get(FantasyTeam, matchup.team_b_id)
    lineup_a = get_lineup_response(database, league, team_a, matchup.week)
    lineup_b = get_lineup_response(database, league, team_b, matchup.week)
    if recalculate and matchup.status != "final":
        matchup.team_a_score = lineup_a.starter_points
        matchup.team_b_score = lineup_b.starter_points
        matchup.status = "live" if lineup_a.players or lineup_b.players else "scheduled"
        database.commit()
    users = {
        user.id: user.display_name
        for user in database.scalars(
            select(User).where(User.id.in_([value for value in (team_a.user_id, team_b.user_id) if value]))
        ).all()
    }
    return MatchupResponse(
        id=matchup.id,
        league_id=league.id,
        season=matchup.season,
        week=matchup.week,
        matchup_type=matchup.matchup_type,
        playoff_round=matchup.playoff_round,
        status=matchup.status,
        team_a=matchup_team_response(team_a, users.get(team_a.user_id), lineup_a, matchup.team_a_score),
        team_b=matchup_team_response(team_b, users.get(team_b.user_id), lineup_b, matchup.team_b_score),
        winner_team_id=matchup.winner_team_id,
        is_tie=matchup.is_tie,
        finalized_at=matchup.finalized_at,
    )


def matchup_team_response(
    team: FantasyTeam,
    manager_name: str | None,
    lineup: LineupResponse,
    score: float,
) -> MatchupTeamResponse:
    return MatchupTeamResponse(
        team_id=team.id,
        team_name=team.name,
        manager_name=manager_name or team.owner_name,
        score=round(score, 2),
        lineup=[
            MatchupLineupPlayer(
                player_id=player.player_id,
                display_name=player.display_name,
                position=player.position,
                nfl_team=player.nfl_team,
                slot=player.slot,
                fantasy_points=player.fantasy_points,
            )
            for player in lineup.players if player.is_starter
        ],
    )


def get_user_matchup(
    database: Session, league_id: int, user_id: UUID, week: int | None = None
) -> MatchupResponse | None:
    league = require_native_league(database, league_id)
    team = require_user_team(database, league_id, user_id)
    season = get_or_create_season(database, league)
    target_week = week or season.current_week
    matchup = find_team_matchup(database, league.id, league.season, target_week, team.id)
    if matchup is None:
        return None
    return build_matchup_response(database, league, matchup)


def list_week_matchups(
    database: Session, league_id: int, user_id: UUID, week: int
) -> list[MatchupResponse]:
    """Return every persisted matchup for a league week."""
    league = require_native_league(database, league_id)
    require_membership(database, league.id, user_id)
    matchups = list(
        database.scalars(
            select(LeagueMatchup)
            .where(
                LeagueMatchup.league_id == league.id,
                LeagueMatchup.season == league.season,
                LeagueMatchup.week == week,
            )
            .order_by(
                LeagueMatchup.matchup_type.asc(),
                LeagueMatchup.bracket_position.asc(),
                LeagueMatchup.id.asc(),
            )
        ).all()
    )
    return [build_matchup_response(database, league, matchup) for matchup in matchups]


def finalize_week(
    *, database: Session, league_id: int, week: int, user_id: UUID
) -> WeekFinalizeResponse:
    league = require_native_league(database, league_id)
    require_commissioner(database, league.id, user_id)
    season = get_or_create_season(database, league)
    matchups = list(
        database.scalars(
            select(LeagueMatchup).where(
                LeagueMatchup.league_id == league.id,
                LeagueMatchup.season == league.season,
                LeagueMatchup.week == week,
            )
        ).all()
    )
    if not matchups:
        raise LeagueOperationError("No matchups exist for this week.", 404)
    finalized = 0
    already = 0
    for matchup in matchups:
        if matchup.status == "final":
            already += 1
            continue
        response = build_matchup_response(database, league, matchup)
        matchup.team_a_score = response.team_a.score
        matchup.team_b_score = response.team_b.score
        matchup.is_tie = matchup.team_a_score == matchup.team_b_score
        if matchup.is_tie and matchup.matchup_type == "playoff":
            matchup.winner_team_id = higher_seed_team(database, league, matchup)
            matchup.is_tie = False
        elif matchup.is_tie:
            matchup.winner_team_id = None
        else:
            matchup.winner_team_id = (
                matchup.team_a_id if matchup.team_a_score > matchup.team_b_score else matchup.team_b_id
            )
        matchup.status = "final"
        matchup.finalized_at = utc_now()
        if matchup.matchup_type == "regular":
            apply_regular_result(database, league, matchup)
        record_activity(
            database,
            league_id=league.id,
            transaction_type="matchup_result",
            team_id=matchup.team_a_id,
            secondary_team_id=matchup.team_b_id,
            summary=f"Week {week} matchup finalized: {matchup.team_a_score:.2f}-{matchup.team_b_score:.2f}.",
            details={"matchup_id": matchup.id, "winner_team_id": matchup.winner_team_id},
        )
        team_a = database.get(FantasyTeam, matchup.team_a_id)
        team_b = database.get(FantasyTeam, matchup.team_b_id)
        for team, opponent, own_score, opponent_score in (
            (team_a, team_b, matchup.team_a_score, matchup.team_b_score),
            (team_b, team_a, matchup.team_b_score, matchup.team_a_score),
        ):
            if team is None or opponent is None:
                continue
            notify(
                database,
                league_id=league.id,
                user_id=team.user_id,
                notification_type="matchup_result",
                title=f"Week {week} result",
                message=(
                    f"{team.name} {own_score:.2f} - "
                    f"{opponent.name} {opponent_score:.2f}."
                ),
                related_id=matchup.id,
            )
        finalized += 1
    season.current_week = max(season.current_week, min(18, week + 1))
    if any(matchup.matchup_type == "regular" for matchup in matchups):
        season.status = "regular"
    if league.waiver_priority_rule in {"reverse_standings", "weekly_standings"}:
        reset_priority_from_standings(database, league)
    if week >= regular_season_end_week(league) and season.playoff_seeded_at is None:
        seed_playoffs_internal(database, league, season)
    elif matchups and matchups[0].matchup_type == "playoff":
        advance_playoffs(database, league, season, week)
    database.commit()
    return WeekFinalizeResponse(
        league_id=league.id,
        season=league.season,
        week=week,
        finalized_matchups=finalized,
        already_finalized_matchups=already,
    )


def reset_priority_from_standings(database: Session, league: FantasyLeague) -> None:
    """Assign first waiver priority to the lowest-ranked current team."""
    states = list(
        database.scalars(
            select(FantasyTeamSeason).where(
                FantasyTeamSeason.league_id == league.id,
                FantasyTeamSeason.season == league.season,
            )
        ).all()
    )
    ordered = sorted(
        states,
        key=lambda state: (
            winning_percentage(state),
            state.points_for,
            -state.points_against,
            state.team_id,
        ),
    )
    for index, state in enumerate(ordered, start=1):
        state.waiver_priority = 1000 + index
    database.flush()
    for index, state in enumerate(ordered, start=1):
        state.waiver_priority = index


def apply_regular_result(database: Session, league: FantasyLeague, matchup: LeagueMatchup) -> None:
    states = {
        state.team_id: state
        for state in database.scalars(
            select(FantasyTeamSeason).where(
                FantasyTeamSeason.league_id == league.id,
                FantasyTeamSeason.season == league.season,
                FantasyTeamSeason.team_id.in_([matchup.team_a_id, matchup.team_b_id]),
            )
        ).all()
    }
    a = states[matchup.team_a_id]
    b = states[matchup.team_b_id]
    a.points_for = round(a.points_for + matchup.team_a_score, 2)
    a.points_against = round(a.points_against + matchup.team_b_score, 2)
    b.points_for = round(b.points_for + matchup.team_b_score, 2)
    b.points_against = round(b.points_against + matchup.team_a_score, 2)
    if matchup.is_tie:
        a.ties += 1
        b.ties += 1
    elif matchup.winner_team_id == a.team_id:
        a.wins += 1
        b.losses += 1
    else:
        b.wins += 1
        a.losses += 1


def standings(database: Session, league_id: int, user_id: UUID) -> list[StandingResponse]:
    league = require_native_league(database, league_id)
    require_membership(database, league.id, user_id)
    get_or_create_season(database, league)
    rows = database.execute(
        select(FantasyTeamSeason, FantasyTeam, User)
        .join(FantasyTeam, FantasyTeam.id == FantasyTeamSeason.team_id)
        .outerjoin(User, User.id == FantasyTeam.user_id)
        .where(
            FantasyTeamSeason.league_id == league.id,
            FantasyTeamSeason.season == league.season,
        )
    ).all()
    ordered = sorted(
        rows,
        key=lambda row: (
            -winning_percentage(row[0]),
            -row[0].points_for,
            row[0].points_against,
            row[1].id,
        ),
    )
    return [
        StandingResponse(
            rank=index,
            team_id=team.id,
            team_name=team.name,
            manager_name=(user.display_name if user else team.owner_name),
            wins=state.wins,
            losses=state.losses,
            ties=state.ties,
            points_for=round(state.points_for, 2),
            points_against=round(state.points_against, 2),
            winning_percentage=round(winning_percentage(state), 3),
            waiver_priority=state.waiver_priority,
            faab_remaining=state.faab_remaining,
            playoff_seed=state.playoff_seed,
        )
        for index, (state, team, user) in enumerate(ordered, start=1)
    ]


def winning_percentage(state: FantasyTeamSeason) -> float:
    games = state.wins + state.losses + state.ties
    return (state.wins + 0.5 * state.ties) / games if games else 0.0


def higher_seed_team(database: Session, league: FantasyLeague, matchup: LeagueMatchup) -> int:
    states = {
        state.team_id: state.playoff_seed or 999
        for state in database.scalars(
            select(FantasyTeamSeason).where(
                FantasyTeamSeason.league_id == league.id,
                FantasyTeamSeason.season == league.season,
                FantasyTeamSeason.team_id.in_([matchup.team_a_id, matchup.team_b_id]),
            )
        ).all()
    }
    return min(states, key=states.get)


def seed_playoffs_internal(
    database: Session, league: FantasyLeague, season: LeagueSeason
) -> None:
    count = int(league.playoff_team_count or min(6, league.team_count))
    if count not in {4, 6}:
        raise LeagueOperationError("V1 playoffs support 4 or 6 teams.")
    rows = list(
        database.scalars(
            select(FantasyTeamSeason).where(
                FantasyTeamSeason.league_id == league.id,
                FantasyTeamSeason.season == league.season,
            )
        ).all()
    )
    ordered = sorted(
        rows,
        key=lambda state: (
            -winning_percentage(state), -state.points_for, state.points_against, state.team_id
        ),
    )[:count]
    for index, state in enumerate(ordered, start=1):
        state.playoff_seed = index
    week = int(league.playoff_start_week or 15)
    pairs = [(1, 4), (2, 3)] if count == 4 else [(3, 6), (4, 5)]
    for position, (seed_a, seed_b) in enumerate(pairs, start=1):
        database.add(
            LeagueMatchup(
                league_id=league.id,
                season=league.season,
                week=week,
                matchup_type="playoff",
                playoff_round="semifinal" if count == 4 else "quarterfinal",
                bracket_position=position,
                team_a_id=ordered[seed_a - 1].team_id,
                team_b_id=ordered[seed_b - 1].team_id,
            )
        )
    season.playoff_seeded_at = utc_now()
    season.status = "playoffs"


def advance_playoffs(
    database: Session, league: FantasyLeague, season: LeagueSeason, week: int
) -> None:
    matchups = list(
        database.scalars(
            select(LeagueMatchup)
            .where(
                LeagueMatchup.league_id == league.id,
                LeagueMatchup.season == league.season,
                LeagueMatchup.week == week,
                LeagueMatchup.matchup_type == "playoff",
            )
            .order_by(LeagueMatchup.bracket_position.asc())
        ).all()
    )
    if not matchups or any(matchup.status != "final" for matchup in matchups):
        return
    round_name = matchups[0].playoff_round
    winners = [matchup.winner_team_id for matchup in matchups]
    if round_name == "championship":
        season.champion_team_id = winners[0]
        championship = matchups[0]
        season.runner_up_team_id = (
            championship.team_b_id if championship.team_a_id == winners[0] else championship.team_a_id
        )
        season.status = "complete"
        return
    next_week = week + 1
    if round_name == "quarterfinal":
        seeds = {
            state.playoff_seed: state.team_id
            for state in database.scalars(
                select(FantasyTeamSeason).where(
                    FantasyTeamSeason.league_id == league.id,
                    FantasyTeamSeason.season == league.season,
                    FantasyTeamSeason.playoff_seed.is_not(None),
                )
            ).all()
        }
        winner_seeds = sorted(
            ((next(seed for seed, team_id in seeds.items() if team_id == winner), winner) for winner in winners),
            key=lambda item: item[0],
        )
        pairs = [(seeds[1], winner_seeds[-1][1]), (seeds[2], winner_seeds[0][1])]
        next_round = "semifinal"
    else:
        pairs = [(winners[0], winners[1])]
        next_round = "championship"
    for position, (team_a_id, team_b_id) in enumerate(pairs, start=1):
        database.add(
            LeagueMatchup(
                league_id=league.id,
                season=league.season,
                week=next_week,
                matchup_type="playoff",
                playoff_round=next_round,
                bracket_position=position,
                team_a_id=team_a_id,
                team_b_id=team_b_id,
            )
        )


def get_playoffs(database: Session, league_id: int, user_id: UUID) -> PlayoffResponse:
    league = require_native_league(database, league_id)
    require_membership(database, league.id, user_id)
    season = get_or_create_season(database, league)
    matchups = list(
        database.scalars(
            select(LeagueMatchup)
            .where(
                LeagueMatchup.league_id == league.id,
                LeagueMatchup.season == league.season,
                LeagueMatchup.matchup_type == "playoff",
            )
            .order_by(LeagueMatchup.week.asc(), LeagueMatchup.bracket_position.asc())
        ).all()
    )
    return PlayoffResponse(
        league_id=league.id,
        season=league.season,
        status=season.status,
        playoff_team_count=int(league.playoff_team_count or min(6, league.team_count)),
        seeded_at=season.playoff_seeded_at,
        champion_team_id=season.champion_team_id,
        runner_up_team_id=season.runner_up_team_id,
        matchups=[build_matchup_response(database, league, matchup) for matchup in matchups],
    )


def list_activity(
    database: Session, league_id: int, user_id: UUID, limit: int = 30
) -> list[ActivityResponse]:
    require_membership(database, league_id, user_id)
    rows = list(
        database.scalars(
            select(LeagueTransaction)
            .where(LeagueTransaction.league_id == league_id)
            .order_by(LeagueTransaction.created_at.desc(), LeagueTransaction.id.desc())
            .limit(min(max(limit, 1), 100))
        ).all()
    )
    return [
        ActivityResponse(
            id=row.id,
            transaction_type=row.transaction_type,
            status=row.status,
            team_id=row.team_id,
            secondary_team_id=row.secondary_team_id,
            player_id=row.player_id,
            related_player_id=row.related_player_id,
            summary=row.summary,
            details=row.details or {},
            created_at=row.created_at,
        )
        for row in rows
    ]


def list_player_availability(
    *,
    database: Session,
    league_id: int,
    user_id: UUID,
    search: str | None,
    position: str | None,
    limit: int,
) -> list[PlayerAvailabilityResponse]:
    league = require_native_league(database, league_id)
    require_membership(database, league.id, user_id)
    normalized_position = position.strip().upper() if position else None
    if normalized_position in {None, "DST", "DEF"}:
        ensure_active_team_defense_players(database)
    statement = select(Player)
    if search:
        statement = statement.where(Player.display_name.ilike(f"%{search.strip()}%"))
    if normalized_position:
        statement = statement.where(
            Player.position == ("DST" if normalized_position == "DEF" else normalized_position)
        )
    players = list(
        database.scalars(statement.order_by(Player.display_name.asc()).limit(min(limit, 100))).all()
    )
    ownership_rows = database.execute(
        select(FantasyRosterPlayer.player_id, FantasyTeam)
        .join(FantasyTeam, FantasyTeam.id == FantasyRosterPlayer.fantasy_team_id)
        .where(
            FantasyTeam.league_id == league.id,
            FantasyRosterPlayer.player_id.in_([player.gsis_id for player in players]),
        )
    ).all() if players else []
    owners = {player_id: team for player_id, team in ownership_rows}
    waiver_rows = database.scalars(
        select(PlayerWaiverStatus).where(
            PlayerWaiverStatus.league_id == league.id,
            PlayerWaiverStatus.player_id.in_([player.gsis_id for player in players]),
        )
    ).all() if players else []
    waivers = {row.player_id: row for row in waiver_rows}
    now = utc_now()
    results = []
    for player in players:
        owner = owners.get(player.gsis_id)
        waiver = waivers.get(player.gsis_id)
        on_waivers = bool(waiver and aware_datetime(waiver.clears_at) > now)
        availability = "rostered" if owner else "waivers" if on_waivers else "free_agent"
        results.append(
            PlayerAvailabilityResponse(
                player_id=player.gsis_id,
                display_name=player.display_name,
                position=player.position,
                nfl_team=player.latest_team,
                headshot=player.headshot,
                availability=availability,
                fantasy_team_id=owner.id if owner else None,
                fantasy_team_name=owner.name if owner else None,
                waivers_until=waiver.clears_at if on_waivers else None,
                can_add=(
                    not owner
                    and not on_waivers
                    and league.waiver_rule not in {"weekly", "continuous"}
                ),
                can_claim=not owner and league.waiver_rule != "none",
            )
        )
    return results


def league_calendar(database: Session, league_id: int, user_id: UUID) -> LeagueCalendarResponse:
    league = require_native_league(database, league_id)
    require_membership(database, league.id, user_id)
    season = get_or_create_season(database, league)
    playoff_start = int(league.playoff_start_week or 15)
    playoff_teams = int(league.playoff_team_count or min(6, league.team_count))
    playoff_weeks = 3 if playoff_teams == 6 else 2
    return LeagueCalendarResponse(
        league_id=league.id,
        season=league.season,
        current_week=season.current_week,
        season_status=season.status,
        draft_date=league.draft_scheduled_at,
        regular_season_end_week=playoff_start - 1,
        waiver_clear_day=league.waiver_clear_day,
        waiver_clear_time=league.waiver_clear_time,
        trade_deadline_week=league.trade_deadline_week,
        playoff_start_week=playoff_start,
        championship_week=playoff_start + playoff_weeks - 1,
    )


def league_overview(database: Session, league_id: int, user_id: UUID) -> LeagueOverviewResponse:
    league = require_native_league(database, league_id)
    team = require_user_team(database, league.id, user_id)
    season = get_or_create_season(database, league)
    current = get_user_matchup(database, league.id, user_id, season.current_week)
    standing_rows = standings(database, league.id, user_id)[:5]
    activities = list_activity(database, league.id, user_id, 10)
    pending_waivers = database.scalar(
        select(func.count()).select_from(WaiverClaim).where(
            WaiverClaim.league_id == league.id,
            WaiverClaim.team_id == team.id,
            WaiverClaim.status == "pending",
        )
    )
    pending_trades = database.scalar(
        select(func.count()).select_from(LeagueTrade).where(
            LeagueTrade.league_id == league.id,
            LeagueTrade.status.in_(["pending", "review"]),
            or_(LeagueTrade.proposer_team_id == team.id, LeagueTrade.recipient_team_id == team.id),
        )
    )
    unread = database.scalar(
        select(func.count()).select_from(LeagueNotification).where(
            LeagueNotification.league_id == league.id,
            LeagueNotification.user_id == user_id,
            LeagueNotification.is_read.is_(False),
        )
    )
    return LeagueOverviewResponse(
        league_id=league.id,
        current_week=season.current_week,
        season_status=season.status,
        current_matchup=current,
        standings=standing_rows,
        recent_activity=activities,
        pending_waiver_claims=pending_waivers or 0,
        pending_trades=pending_trades or 0,
        unread_notifications=unread or 0,
        champion_team_id=season.champion_team_id,
    )
