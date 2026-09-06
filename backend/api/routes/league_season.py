"""Authenticated native league in-season API."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from models.league_season import LeagueNotification, WaiverClaim
from models.player import Player
from models.user import User
from schemas.league_season import (
    ActivityResponse,
    LeagueCalendarResponse,
    LeagueOverviewResponse,
    LineupResponse,
    LineupUpdate,
    MatchupResponse,
    NotificationResponse,
    PlayerAvailabilityResponse,
    PlayoffResponse,
    RosterTransactionCreate,
    RosterTransactionResponse,
    ScheduleResponse,
    TradeCreate,
    TradeResponse,
    WaiverClaimCreate,
    WaiverClaimResponse,
    WaiverProcessResponse,
    WeekFinalizeResponse,
    StandingResponse,
)
from services.league_season import (
    LeagueOperationError,
    apply_roster_transaction,
    finalize_week,
    generate_schedule,
    get_lineup_response,
    get_or_create_season,
    get_playoffs,
    get_user_matchup,
    league_calendar,
    league_overview,
    list_activity,
    list_player_availability,
    list_week_matchups,
    list_trades,
    process_waivers,
    propose_trade,
    require_membership,
    require_native_league,
    require_user_team,
    respond_to_trade,
    review_trade,
    set_weekly_lineup,
    standings,
    submit_waiver_claim,
)


router = APIRouter(prefix="/leagues", tags=["native league season"])


def operation_error(exc: LeagueOperationError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=str(exc))


@router.get("/{league_id}/overview", response_model=LeagueOverviewResponse)
def get_overview(
    league_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeagueOverviewResponse:
    try:
        return league_overview(database, league_id, current_user.id)
    except LeagueOperationError as exc:
        raise operation_error(exc) from exc


@router.get("/{league_id}/lineup", response_model=LineupResponse)
def get_my_lineup(
    league_id: int,
    week: int | None = Query(default=None, ge=1, le=18),
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LineupResponse:
    try:
        league = require_native_league(database, league_id)
        team = require_user_team(database, league_id, current_user.id)
        season = get_or_create_season(database, league)
        return get_lineup_response(database, league, team, week or season.current_week)
    except LeagueOperationError as exc:
        database.rollback()
        raise operation_error(exc) from exc


@router.put("/{league_id}/lineup", response_model=LineupResponse)
def update_my_lineup(
    league_id: int,
    payload: LineupUpdate,
    week: int = Query(ge=1, le=18),
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LineupResponse:
    try:
        return set_weekly_lineup(
            database=database,
            league_id=league_id,
            user_id=current_user.id,
            week=week,
            assignments=payload.assignments,
        )
    except LeagueOperationError as exc:
        database.rollback()
        raise operation_error(exc) from exc


@router.post(
    "/{league_id}/roster-transactions",
    response_model=RosterTransactionResponse,
    status_code=status.HTTP_201_CREATED,
)
def transact_roster(
    league_id: int,
    payload: RosterTransactionCreate,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RosterTransactionResponse:
    try:
        return apply_roster_transaction(
            database=database,
            league_id=league_id,
            user_id=current_user.id,
            add_player_id=payload.add_player_id,
            drop_player_id=payload.drop_player_id,
        )
    except LeagueOperationError as exc:
        database.rollback()
        raise operation_error(exc) from exc


@router.get("/{league_id}/waiver-claims", response_model=list[WaiverClaimResponse])
def get_waiver_claims(
    league_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[WaiverClaimResponse]:
    try:
        team = require_user_team(database, league_id, current_user.id)
        claims = list(
            database.scalars(
                select(WaiverClaim)
                .where(
                    WaiverClaim.league_id == league_id,
                    WaiverClaim.team_id == team.id,
                )
                .order_by(WaiverClaim.created_at.desc())
            ).all()
        )
        player_ids = {
            player_id
            for claim in claims
            for player_id in (claim.player_id, claim.drop_player_id)
            if player_id
        }
        players = {
            player.gsis_id: player
            for player in database.scalars(
                select(Player).where(Player.gsis_id.in_(player_ids))
            ).all()
        } if player_ids else {}
        return [
            WaiverClaimResponse.model_validate(claim).model_copy(
                update={
                    "player_display_name": (
                        players[claim.player_id].display_name
                        if claim.player_id in players else claim.player_id
                    ),
                    "player_position": (
                        players[claim.player_id].position
                        if claim.player_id in players else None
                    ),
                    "player_headshot": (
                        players[claim.player_id].headshot
                        if claim.player_id in players else None
                    ),
                    "drop_player_display_name": (
                        players[claim.drop_player_id].display_name
                        if claim.drop_player_id in players else None
                    ),
                }
            )
            for claim in claims
        ]
    except LeagueOperationError as exc:
        raise operation_error(exc) from exc


@router.post(
    "/{league_id}/waiver-claims",
    response_model=WaiverClaimResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_waiver_claim(
    league_id: int,
    payload: WaiverClaimCreate,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WaiverClaim:
    try:
        return submit_waiver_claim(
            database=database,
            league_id=league_id,
            user_id=current_user.id,
            player_id=payload.player_id,
            drop_player_id=payload.drop_player_id,
            bid_amount=payload.bid_amount,
        )
    except LeagueOperationError as exc:
        database.rollback()
        raise operation_error(exc) from exc


@router.delete("/{league_id}/waiver-claims/{claim_id}", status_code=204)
def cancel_waiver_claim(
    league_id: int,
    claim_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    try:
        team = require_user_team(database, league_id, current_user.id)
        claim = database.get(WaiverClaim, claim_id)
        if claim is None or claim.league_id != league_id or claim.team_id != team.id:
            raise LeagueOperationError("Waiver claim not found.", 404)
        if claim.status != "pending":
            raise LeagueOperationError("Only a pending waiver claim can be cancelled.", 409)
        claim.status = "cancelled"
        database.commit()
    except LeagueOperationError as exc:
        database.rollback()
        raise operation_error(exc) from exc


@router.post("/{league_id}/waivers/process", response_model=WaiverProcessResponse)
def run_waivers(
    league_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WaiverProcessResponse:
    try:
        from services.league_season import require_commissioner

        require_commissioner(database, league_id, current_user.id)
        return process_waivers(database=database, league_id=league_id)
    except LeagueOperationError as exc:
        database.rollback()
        raise operation_error(exc) from exc


@router.get("/{league_id}/trades", response_model=list[TradeResponse])
def get_trades(
    league_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[TradeResponse]:
    try:
        return list_trades(database, league_id, current_user.id)
    except LeagueOperationError as exc:
        raise operation_error(exc) from exc


@router.post(
    "/{league_id}/trades",
    response_model=TradeResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_trade(
    league_id: int,
    payload: TradeCreate,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TradeResponse:
    try:
        return propose_trade(
            database=database,
            league_id=league_id,
            user_id=current_user.id,
            recipient_team_id=payload.recipient_team_id,
            offered_player_ids=payload.offered_player_ids,
            requested_player_ids=payload.requested_player_ids,
            message=payload.message,
        )
    except LeagueOperationError as exc:
        database.rollback()
        raise operation_error(exc) from exc


@router.post("/{league_id}/trades/{trade_id}/{action}", response_model=TradeResponse)
def act_on_trade(
    league_id: int,
    trade_id: int,
    action: str,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TradeResponse:
    try:
        return respond_to_trade(
            database=database,
            league_id=league_id,
            trade_id=trade_id,
            user_id=current_user.id,
            action=action,
        )
    except LeagueOperationError as exc:
        database.rollback()
        raise operation_error(exc) from exc


@router.post("/{league_id}/trades/{trade_id}/review/{action}", response_model=TradeResponse)
def commissioner_review_trade(
    league_id: int,
    trade_id: int,
    action: str,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TradeResponse:
    try:
        return review_trade(
            database=database,
            league_id=league_id,
            trade_id=trade_id,
            user_id=current_user.id,
            action=action,
        )
    except LeagueOperationError as exc:
        database.rollback()
        raise operation_error(exc) from exc


@router.post("/{league_id}/schedule", response_model=ScheduleResponse)
def create_schedule(
    league_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ScheduleResponse:
    try:
        return generate_schedule(
            database=database, league_id=league_id, user_id=current_user.id
        )
    except LeagueOperationError as exc:
        database.rollback()
        raise operation_error(exc) from exc


@router.get("/{league_id}/schedule", response_model=list[MatchupResponse])
def get_week_schedule(
    league_id: int,
    week: int = Query(default=1, ge=1, le=18),
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[MatchupResponse]:
    try:
        return list_week_matchups(database, league_id, current_user.id, week)
    except LeagueOperationError as exc:
        database.rollback()
        raise operation_error(exc) from exc


@router.get("/{league_id}/matchup", response_model=MatchupResponse | None)
def get_matchup(
    league_id: int,
    week: int | None = Query(default=None, ge=1, le=18),
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MatchupResponse | None:
    try:
        return get_user_matchup(database, league_id, current_user.id, week)
    except LeagueOperationError as exc:
        database.rollback()
        raise operation_error(exc) from exc


@router.post("/{league_id}/weeks/{week}/finalize", response_model=WeekFinalizeResponse)
def finalize_league_week(
    league_id: int,
    week: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WeekFinalizeResponse:
    try:
        return finalize_week(
            database=database,
            league_id=league_id,
            week=week,
            user_id=current_user.id,
        )
    except LeagueOperationError as exc:
        database.rollback()
        raise operation_error(exc) from exc


@router.get("/{league_id}/standings", response_model=list[StandingResponse])
def get_standings(
    league_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[StandingResponse]:
    try:
        return standings(database, league_id, current_user.id)
    except LeagueOperationError as exc:
        database.rollback()
        raise operation_error(exc) from exc


@router.get("/{league_id}/playoffs", response_model=PlayoffResponse)
def get_playoff_bracket(
    league_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PlayoffResponse:
    try:
        return get_playoffs(database, league_id, current_user.id)
    except LeagueOperationError as exc:
        database.rollback()
        raise operation_error(exc) from exc


@router.get("/{league_id}/activity", response_model=list[ActivityResponse])
def get_activity(
    league_id: int,
    limit: int = Query(default=30, ge=1, le=100),
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ActivityResponse]:
    try:
        return list_activity(database, league_id, current_user.id, limit)
    except LeagueOperationError as exc:
        raise operation_error(exc) from exc


@router.get("/{league_id}/league-players", response_model=list[PlayerAvailabilityResponse])
def get_league_players(
    league_id: int,
    search: str | None = Query(default=None, max_length=100),
    position: str | None = Query(default=None, max_length=10),
    limit: int = Query(default=50, ge=1, le=100),
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PlayerAvailabilityResponse]:
    try:
        return list_player_availability(
            database=database,
            league_id=league_id,
            user_id=current_user.id,
            search=search,
            position=position,
            limit=limit,
        )
    except LeagueOperationError as exc:
        raise operation_error(exc) from exc


@router.get("/{league_id}/calendar", response_model=LeagueCalendarResponse)
def get_calendar(
    league_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeagueCalendarResponse:
    try:
        return league_calendar(database, league_id, current_user.id)
    except LeagueOperationError as exc:
        raise operation_error(exc) from exc


@router.get("/{league_id}/notifications", response_model=list[NotificationResponse])
def get_notifications(
    league_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[LeagueNotification]:
    try:
        require_membership(database, league_id, current_user.id)
        return list(
            database.scalars(
                select(LeagueNotification)
                .where(
                    LeagueNotification.league_id == league_id,
                    LeagueNotification.user_id == current_user.id,
                )
                .order_by(LeagueNotification.created_at.desc())
                .limit(100)
            ).all()
        )
    except LeagueOperationError as exc:
        raise operation_error(exc) from exc


@router.patch("/{league_id}/notifications/{notification_id}/read", response_model=NotificationResponse)
def mark_notification_read(
    league_id: int,
    notification_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeagueNotification:
    notification = database.get(LeagueNotification, notification_id)
    if (
        notification is None
        or notification.league_id != league_id
        or notification.user_id != current_user.id
    ):
        raise HTTPException(status_code=404, detail="Notification not found.")
    notification.is_read = True
    database.commit()
    database.refresh(notification)
    return notification
