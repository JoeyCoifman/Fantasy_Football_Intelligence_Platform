"""FastAPI routes for NFL games."""

from __future__ import annotations

from collections import defaultdict
from math import ceil
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, desc, func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from models.game import Game
from models.play import Play
from models.player import Player
from schemas.game import GameResponse, PaginatedGamesResponse
from schemas.play import (
    GameKeyPlaysResponse,
    GameLeadersResponse,
    GamePlayerLeaderResponse,
    GamePlaysResponse,
    GameScoringSummaryResponse,
    KeyPlayResponse,
    ScoringPlayResponse,
)


router = APIRouter(
    prefix="/games",
    tags=["Games"],
)

DatabaseSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=PaginatedGamesResponse)
def list_games(
    database: DatabaseSession,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=500, ge=1, le=500),
    season: int | None = Query(default=2025, ge=1920, le=2100),
    week: int | None = Query(default=None, ge=0, le=25),
    team: str | None = Query(default=None),
    game_type: str | None = Query(default=None),
    completed_only: bool = Query(default=False),
) -> PaginatedGamesResponse:
    """Return a paginated and filterable collection of NFL games."""
    filters = []

    if season is not None:
        filters.append(Game.season == season)

    if week is not None:
        filters.append(Game.week == week)

    if team:
        team_abbreviation = team.strip().upper()

        filters.append(
            or_(
                Game.away_team == team_abbreviation,
                Game.home_team == team_abbreviation,
            )
        )

    if game_type:
        normalized_game_type = game_type.strip().upper()

        game_type_aliases = {
            "PRESEASON": "PRE",
            "REGULAR": "REG",
            "REGULAR SEASON": "REG",
            "REGULAR_SEASON": "REG",
            "POSTSEASON": "POST",
            "PLAYOFF": "POST",
            "PLAYOFFS": "POST",
        }

        normalized_game_type = game_type_aliases.get(
            normalized_game_type,
            normalized_game_type,
        )

        if normalized_game_type == "POST":
            filters.append(
                Game.game_type.in_(
                    [
                        "WC",
                        "DIV",
                        "CON",
                        "SB",
                    ]
                )
            )
        else:
            filters.append(
                Game.game_type == normalized_game_type
            )

    if completed_only:
        filters.extend(
            [
                Game.home_score.is_not(None),
                Game.away_score.is_not(None),
            ]
        )

    count_statement = select(func.count()).select_from(Game)

    if filters:
        count_statement = count_statement.where(*filters)

    total_games = database.scalar(count_statement) or 0

    total_pages = (
        ceil(total_games / page_size)
        if total_games
        else 0
    )

    offset = (page - 1) * page_size

    games_statement = (
        select(Game)
        .where(*filters)
        .order_by(
            Game.season.desc(),
            Game.week,
            Game.gameday,
            Game.gametime,
        )
        .offset(offset)
        .limit(page_size)
    )

    games = list(
        database.scalars(games_statement).all()
    )

    return PaginatedGamesResponse(
        page=page,
        page_size=page_size,
        total_games=total_games,
        total_pages=total_pages,
        games=games,
    )


@router.get(
    "/{game_id}/plays",
    response_model=GamePlaysResponse,
)
def get_game_plays(
    game_id: str,
    database: DatabaseSession,
) -> GamePlaysResponse:
    """Return every play for one game in chronological order."""
    game = database.get(Game, game_id)

    if game is None:
        raise HTTPException(
            status_code=404,
            detail="Game not found.",
        )

    statement = (
        select(Play)
        .where(Play.game_id == game_id)
        .order_by(Play.play_id)
    )

    plays = list(database.scalars(statement).all())

    return GamePlaysResponse(
        game_id=game_id,
        total_plays=len(plays),
        plays=plays,
    )


@router.get(
    "/{game_id}/scoring-summary",
    response_model=GameScoringSummaryResponse,
)
def get_game_scoring_summary(
    game_id: str,
    database: DatabaseSession,
) -> GameScoringSummaryResponse:
    """Return every play that changed the score."""
    game = database.get(Game, game_id)

    if game is None:
        raise HTTPException(
            status_code=404,
            detail="Game not found.",
        )

    previous_home_score = func.lag(
        Play.home_score,
    ).over(
        partition_by=Play.game_id,
        order_by=Play.play_id,
    )

    previous_away_score = func.lag(
        Play.away_score,
    ).over(
        partition_by=Play.game_id,
        order_by=Play.play_id,
    )

    scored_plays_subquery = (
        select(
            Play.play_id.label("play_id"),
            Play.quarter.label("quarter"),
            Play.game_clock.label("game_clock"),
            Play.possession_team.label("possession_team"),
            Play.description.label("description"),
            Play.play_type.label("play_type"),
            Play.touchdown.label("touchdown"),
            Play.touchdown_player_name.label(
                "touchdown_player_name"
            ),
            Play.field_goal_result.label(
                "field_goal_result"
            ),
            Play.extra_point_result.label(
                "extra_point_result"
            ),
            Play.two_point_conversion_result.label(
                "two_point_conversion_result"
            ),
            Play.home_score.label("home_score"),
            Play.away_score.label("away_score"),
            previous_home_score.label(
                "previous_home_score"
            ),
            previous_away_score.label(
                "previous_away_score"
            ),
        )
        .where(Play.game_id == game_id)
        .subquery()
    )

    statement = (
        select(scored_plays_subquery)
        .where(
            or_(
                func.coalesce(
                    scored_plays_subquery.c.home_score,
                    0,
                )
                != func.coalesce(
                    scored_plays_subquery.c.previous_home_score,
                    0,
                ),
                func.coalesce(
                    scored_plays_subquery.c.away_score,
                    0,
                )
                != func.coalesce(
                    scored_plays_subquery.c.previous_away_score,
                    0,
                ),
            )
        )
        .order_by(scored_plays_subquery.c.play_id)
    )

    rows = database.execute(
        statement
    ).mappings().all()

    scoring_plays: list[ScoringPlayResponse] = []

    for row in rows:
        previous_home = (
            row["previous_home_score"]
            if row["previous_home_score"] is not None
            else 0
        )

        previous_away = (
            row["previous_away_score"]
            if row["previous_away_score"] is not None
            else 0
        )

        current_home = (
            row["home_score"]
            if row["home_score"] is not None
            else 0
        )

        current_away = (
            row["away_score"]
            if row["away_score"] is not None
            else 0
        )

        if current_home > previous_home:
            scoring_team = game.home_team
        elif current_away > previous_away:
            scoring_team = game.away_team
        else:
            scoring_team = row["possession_team"]

        scoring_plays.append(
            ScoringPlayResponse(
                play_id=row["play_id"],
                quarter=row["quarter"],
                game_clock=row["game_clock"],
                scoring_team=scoring_team,
                description=row["description"],
                play_type=row["play_type"],
                touchdown=row["touchdown"],
                touchdown_player_name=(
                    row["touchdown_player_name"]
                ),
                field_goal_result=(
                    row["field_goal_result"]
                ),
                extra_point_result=(
                    row["extra_point_result"]
                ),
                two_point_conversion_result=(
                    row["two_point_conversion_result"]
                ),
                away_score=row["away_score"],
                home_score=row["home_score"],
            )
        )

    return GameScoringSummaryResponse(
        game_id=game_id,
        total_scoring_plays=len(scoring_plays),
        scoring_plays=scoring_plays,
    )


@router.get(
    "/{game_id}/key-plays",
    response_model=GameKeyPlaysResponse,
)
def get_game_key_plays(
    game_id: str,
    database: DatabaseSession,
    limit: int = Query(default=10, ge=1, le=25),
) -> GameKeyPlaysResponse:
    """Return the highest-impact plays from one game."""
    game = database.get(Game, game_id)

    if game is None:
        raise HTTPException(
            status_code=404,
            detail="Game not found.",
        )

    impact_value = case(
        (
            Play.wpa.is_not(None),
            func.abs(Play.wpa),
        ),
        else_=func.abs(
            func.coalesce(Play.epa, 0)
        ),
    )

    statement = (
        select(Play)
        .where(
            Play.game_id == game_id,
            Play.description.is_not(None),
            Play.description != "GAME",
            or_(
                Play.touchdown.is_(True),
                Play.interception.is_(True),
                Play.fumble_lost.is_(True),
                Play.sack.is_(True),
                Play.wpa.is_not(None),
                Play.epa.is_not(None),
            ),
        )
        .order_by(desc(impact_value))
        .limit(limit)
    )

    plays = list(database.scalars(statement).all())

    key_plays = [
        KeyPlayResponse(
            play_id=play.play_id,
            quarter=play.quarter,
            game_clock=play.game_clock,
            possession_team=play.possession_team,
            description=play.description,
            play_type=play.play_type,
            epa=play.epa,
            wpa=play.wpa,
            touchdown=play.touchdown,
            interception=play.interception,
            fumble_lost=play.fumble_lost,
            sack=play.sack,
            away_score=play.away_score,
            home_score=play.home_score,
        )
        for play in plays
    ]

    return GameKeyPlaysResponse(
        game_id=game_id,
        total_key_plays=len(key_plays),
        key_plays=key_plays,
    )


@router.get(
    "/{game_id}/leaders",
    response_model=GameLeadersResponse,
)
def get_game_leaders(
    game_id: str,
    database: DatabaseSession,
) -> GameLeadersResponse:
    """Calculate player game totals from play-by-play records."""
    game = database.get(Game, game_id)

    if game is None:
        raise HTTPException(
            status_code=404,
            detail="Game not found.",
        )

    statement = (
        select(Play)
        .where(Play.game_id == game_id)
        .order_by(Play.play_id)
    )

    plays = list(database.scalars(statement).all())

    player_stats: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "player_id": "",
            "player_name": "",
            "team": None,
            "headshot": None,
            "position": None,
            "passing_attempts": 0,
            "passing_completions": 0,
            "passing_yards": 0.0,
            "passing_touchdowns": 0,
            "interceptions": 0,
            "carries": 0,
            "rushing_yards": 0.0,
            "rushing_touchdowns": 0,
            "targets": 0,
            "receptions": 0,
            "receiving_yards": 0.0,
            "receiving_touchdowns": 0,
            "fantasy_points_ppr": 0.0,
        }
    )

    for play in plays:
        description = (
            play.description or ""
        ).lower()

        is_no_play = (
            play.play_type == "no_play"
            or "no play" in description
        )

        if is_no_play:
            continue

        is_pass_attempt = (
            play.play_type == "pass"
            and not play.sack
        )

        is_complete_pass = (
            is_pass_attempt
            and play.receiver_player_id is not None
            and "incomplete" not in description
            and not play.interception
        )

        if play.passer_player_id:
            passer = player_stats[
                play.passer_player_id
            ]

            passer["player_id"] = (
                play.passer_player_id
            )

            passer["player_name"] = (
                play.passer_player_name
                or "Unknown Player"
            )

            passer["team"] = (
                play.possession_team
            )

            if is_pass_attempt:
                passer["passing_attempts"] += 1

                if is_complete_pass:
                    passer[
                        "passing_completions"
                    ] += 1

                    passer["passing_yards"] += (
                        play.yards_gained or 0
                    )

                if play.interception:
                    passer["interceptions"] += 1

                if (
                    play.touchdown
                    and play.receiver_player_id
                ):
                    passer[
                        "passing_touchdowns"
                    ] += 1

        if (
            play.rusher_player_id
            and play.play_type == "run"
        ):
            rusher = player_stats[
                play.rusher_player_id
            ]

            rusher["player_id"] = (
                play.rusher_player_id
            )

            rusher["player_name"] = (
                play.rusher_player_name
                or "Unknown Player"
            )

            rusher["team"] = (
                play.possession_team
            )

            rusher["carries"] += 1

            rusher["rushing_yards"] += (
                play.yards_gained or 0
            )

            if play.touchdown:
                rusher["rushing_touchdowns"] += 1

        if (
            play.receiver_player_id
            and is_pass_attempt
        ):
            receiver = player_stats[
                play.receiver_player_id
            ]

            receiver["player_id"] = (
                play.receiver_player_id
            )

            receiver["player_name"] = (
                play.receiver_player_name
                or "Unknown Player"
            )

            receiver["team"] = (
                play.possession_team
            )

            receiver["targets"] += 1

            if is_complete_pass:
                receiver["receptions"] += 1

                receiver["receiving_yards"] += (
                    play.yards_gained or 0
                )

                if play.touchdown:
                    receiver[
                        "receiving_touchdowns"
                    ] += 1

    player_performances: list[
        GamePlayerLeaderResponse
    ] = []
    player_ids = [
        player_id
        for player_id in player_stats
        if player_id
    ]
    players_by_id = {
        player.gsis_id: player
        for player in database.scalars(
            select(Player).where(Player.gsis_id.in_(player_ids))
        ).all()
    }

    for stats in player_stats.values():
        player = players_by_id.get(stats["player_id"])

        if player is not None:
            stats["player_name"] = player.display_name
            stats["headshot"] = player.headshot
            stats["position"] = player.position

        fantasy_points = (
            stats["passing_yards"] / 25
            + stats["passing_touchdowns"] * 4
            - stats["interceptions"] * 2
            + stats["rushing_yards"] / 10
            + stats["rushing_touchdowns"] * 6
            + stats["receptions"]
            + stats["receiving_yards"] / 10
            + stats["receiving_touchdowns"] * 6
        )

        stats["fantasy_points_ppr"] = round(
            fantasy_points,
            2,
        )

        player_performances.append(
            GamePlayerLeaderResponse(**stats)
        )

    passing_leaders = sorted(
        [
            player
            for player in player_performances
            if player.passing_attempts > 0
        ],
        key=lambda player: (
            player.passing_yards,
            player.passing_touchdowns,
        ),
        reverse=True,
    )[:5]

    rushing_leaders = sorted(
        [
            player
            for player in player_performances
            if player.carries > 0
        ],
        key=lambda player: (
            player.rushing_yards,
            player.rushing_touchdowns,
        ),
        reverse=True,
    )[:5]

    receiving_leaders = sorted(
        [
            player
            for player in player_performances
            if player.targets > 0
        ],
        key=lambda player: (
            player.receiving_yards,
            player.receiving_touchdowns,
        ),
        reverse=True,
    )[:5]

    fantasy_leaders = sorted(
        player_performances,
        key=lambda player: (
            player.fantasy_points_ppr,
            player.passing_yards,
            player.rushing_yards,
            player.receiving_yards,
        ),
        reverse=True,
    )[:10]

    return GameLeadersResponse(
        game_id=game_id,
        passing_leaders=passing_leaders,
        rushing_leaders=rushing_leaders,
        receiving_leaders=receiving_leaders,
        fantasy_leaders=fantasy_leaders,
    )


# Keep this general route after every specific /{game_id}/... route.
@router.get(
    "/{game_id}",
    response_model=GameResponse,
)
def get_game(
    game_id: str,
    database: DatabaseSession,
) -> Game:
    """Return one NFL game by its game identifier."""
    game = database.get(Game, game_id)

    if game is None:
        raise HTTPException(
            status_code=404,
            detail="Game not found.",
        )

    return game
