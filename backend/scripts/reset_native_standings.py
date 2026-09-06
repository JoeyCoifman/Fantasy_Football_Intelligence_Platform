"""Reset native league records and matchup results without deleting schedules."""

from sqlalchemy import delete, select

from app.database import SessionLocal
from models.fantasy_league import FantasyLeague
from models.league_season import FantasyTeamSeason, LeagueMatchup, LeagueSeason


def main() -> None:
    database = SessionLocal()
    try:
        leagues = list(
            database.scalars(
                select(FantasyLeague).where(FantasyLeague.provider == "fantasy_iq")
            ).all()
        )
        reset_team_rows = 0
        reset_matchups = 0
        deleted_playoffs = 0

        for league in leagues:
            states = list(
                database.scalars(
                    select(FantasyTeamSeason).where(
                        FantasyTeamSeason.league_id == league.id,
                        FantasyTeamSeason.season == league.season,
                    )
                ).all()
            )
            for state in states:
                state.wins = 0
                state.losses = 0
                state.ties = 0
                state.points_for = 0.0
                state.points_against = 0.0
                state.playoff_seed = None
                reset_team_rows += 1

            regular_matchups = list(
                database.scalars(
                    select(LeagueMatchup).where(
                        LeagueMatchup.league_id == league.id,
                        LeagueMatchup.season == league.season,
                        LeagueMatchup.matchup_type == "regular",
                    )
                ).all()
            )
            for matchup in regular_matchups:
                matchup.team_a_score = 0.0
                matchup.team_b_score = 0.0
                matchup.status = "scheduled"
                matchup.winner_team_id = None
                matchup.is_tie = False
                matchup.finalized_at = None
                reset_matchups += 1

            deleted_playoffs += database.execute(
                delete(LeagueMatchup).where(
                    LeagueMatchup.league_id == league.id,
                    LeagueMatchup.season == league.season,
                    LeagueMatchup.matchup_type == "playoff",
                )
            ).rowcount or 0

            season = database.scalar(
                select(LeagueSeason).where(
                    LeagueSeason.league_id == league.id,
                    LeagueSeason.season == league.season,
                )
            )
            if season is not None:
                season.current_week = 1
                season.status = "regular" if regular_matchups else "preseason"
                season.playoff_seeded_at = None
                season.champion_team_id = None
                season.runner_up_team_id = None

        database.commit()
        print(
            f"Reset {reset_team_rows} standings rows and {reset_matchups} regular "
            f"matchups across {len(leagues)} native leagues; removed "
            f"{deleted_playoffs} playoff matchups."
        )
    finally:
        database.close()


if __name__ == "__main__":
    main()
