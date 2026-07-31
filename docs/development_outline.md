Fantasy Football Intelligence Platform Development Outline

Weekly Fantasy Stats ETL

The weekly fantasy statistics loader imports curated player-week stats from
NFLverse through `nflreadpy` into the existing `weekly_fantasy_stats` table.

Run commands from the `backend` directory.

Dry-run import for the default season, 2025:

```powershell
python -m data_pipeline.loaders.weekly_stats --dry-run
```

Real import for the default season, 2025:

```powershell
python -m data_pipeline.loaders.weekly_stats
```

Import a specific season:

```powershell
python -m data_pipeline.loaders.weekly_stats --season 2025
```

Import multiple seasons:

```powershell
python -m data_pipeline.loaders.weekly_stats --season 2024 --season 2025
```

Use a custom batch size:

```powershell
python -m data_pipeline.loaders.weekly_stats --batch-size 250
```

The dry-run command downloads NFLverse weekly player stats, validates required
columns, checks existing players, games, teams, and opponent teams, and prints a
summary without inserting records.
