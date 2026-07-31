Fantasy Football Intelligence Platform Database Schema
Overview

The Fantasy Football Intelligence Platform uses PostgreSQL (Supabase) with SQLAlchemy ORM and Alembic migrations.

The database stores NFL data imported through NFLverse (nflreadpy).

All ETL loaders use PostgreSQL bulk upserts.

Table: teams
Purpose

Stores every NFL franchise (current and historical) used throughout the platform.

Primary Key
team_abbr
Columns
Column	Type
team_abbr	TEXT (PK)
team_id	TEXT
team_name	TEXT
team_nick	TEXT
team_conf	TEXT
team_division	TEXT
team_color	TEXT
team_color2	TEXT
team_logo_espn	TEXT
team_wordmark	TEXT
team_logo_squared	TEXT
Table: players
Purpose

Stores every NFL player available through NFLverse.

Primary Key
gsis_id
Columns
Column	Type
gsis_id	TEXT (PK)
display_name	TEXT
common_first_name	TEXT
first_name	TEXT
last_name	TEXT
short_name	TEXT
football_name	TEXT
suffix	TEXT
esb_id	TEXT
nfl_id	TEXT
pfr_id	TEXT
pff_id	TEXT
espn_id	TEXT
birth_date	DATE
position_group	TEXT
position	TEXT
height	TEXT
weight	INTEGER
headshot	TEXT
college_name	TEXT
college_conference	TEXT
jersey_number	INTEGER
rookie_season	INTEGER
last_season	INTEGER
latest_team	TEXT (FK → teams.team_abbr)
status	TEXT
years_of_experience	INTEGER
draft_year	INTEGER
draft_round	INTEGER
draft_pick	INTEGER
draft_team	TEXT
Table: games
Purpose

Stores every NFL game schedule and game metadata.

Primary Key
game_id
Columns
Column	Type
game_id	TEXT (PK)
season	INTEGER
game_type	TEXT
week	INTEGER
gameday	DATE
weekday	TEXT
gametime	TIME
away_team	TEXT (FK → teams.team_abbr)
away_score	INTEGER
home_team	TEXT (FK → teams.team_abbr)
home_score	INTEGER
location	TEXT
result	INTEGER
total	INTEGER
overtime	BOOLEAN
away_rest	INTEGER
home_rest	INTEGER
away_moneyline	FLOAT
home_moneyline	FLOAT
spread_line	FLOAT
away_spread_odds	FLOAT
home_spread_odds	FLOAT
total_line	FLOAT
under_odds	FLOAT
over_odds	FLOAT
div_game	BOOLEAN
roof	TEXT
surface	TEXT
temp	FLOAT
wind	FLOAT
away_qb_id	TEXT
home_qb_id	TEXT
away_qb_name	TEXT
home_qb_name	TEXT
away_coach	TEXT
home_coach	TEXT
referee	TEXT
stadium_id	TEXT
stadium	TEXT
Table: weekly_fantasy_stats
Purpose

Stores curated weekly fantasy-relevant player statistics imported from NFLverse.

This table is intentionally smaller than the complete NFLverse weekly dataset and contains only the metrics required for fantasy football analysis and projections.

Primary Key
weekly_stat_id (Auto Increment)
Unique Constraint

(player_id, game_id)

Foreign Keys
player_id → players.gsis_id
game_id → games.game_id
team → teams.team_abbr
opponent_team → teams.team_abbr
Columns
Identification
Column	Type
weekly_stat_id	INTEGER
player_id	TEXT
game_id	TEXT
season	INTEGER
week	INTEGER
season_type	TEXT
team	TEXT
opponent_team	TEXT
position	TEXT
Passing
Column	Type
attempts	INTEGER
completions	INTEGER
passing_yards	FLOAT
passing_tds	INTEGER
passing_interceptions	INTEGER
passing_air_yards	FLOAT
passing_first_downs	INTEGER
passing_epa	FLOAT
passing_cpoe	FLOAT
Rushing
Column	Type
carries	INTEGER
rushing_yards	FLOAT
rushing_tds	INTEGER
rushing_first_downs	INTEGER
rushing_epa	FLOAT
Receiving
Column	Type
targets	INTEGER
receptions	INTEGER
receiving_yards	FLOAT
receiving_tds	INTEGER
receiving_air_yards	FLOAT
receiving_yards_after_catch	FLOAT
receiving_first_downs	INTEGER
receiving_epa	FLOAT
Advanced Usage
Column	Type
target_share	FLOAT
air_yards_share	FLOAT
wopr	FLOAT
Fantasy Production
Column	Type
fantasy_points	FLOAT
fantasy_points_ppr	FLOAT
Relationships
Teams (1)
    │
    ├───────────────┐
    │               │
Players (N)      Games (N)
    │               │
    └──────┐   ┌────┘
           │   │
   Weekly Fantasy Stats (N)
One team can have many players.
One team can appear in many games.
One player can have many weekly fantasy statistics.
One game can contain statistics for many players.
Weekly fantasy statistics reference one player, one game, and the player's team and opponent.

Weekly Fantasy Stats ETL Commands

Run commands from the `backend` directory.

Dry-run the default 2025 import without inserting records:

```powershell
python -m data_pipeline.loaders.weekly_stats --dry-run
```

Run the default 2025 import:

```powershell
python -m data_pipeline.loaders.weekly_stats
```

The loader uses NFLverse weekly player stats from `nflreadpy`, derives
`game_id` by matching `season`, `week`, `team`, and `opponent_team` to existing
games, and upserts on the `(player_id, game_id)` unique constraint.
