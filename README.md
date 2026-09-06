# Fantasy IQ

A full-stack fantasy football decision-support platform built to collect, process, analyze, and transform NFL data into useful fantasy football draft, roster, player, and trade recommendations.

The platform uses automated NFLverse ETL pipelines, a PostgreSQL database hosted through Supabase, a FastAPI REST API, and an analytics layer for player comparisons, season summaries, weekly statistics, and leaderboards. A Next.js frontend will provide the interactive user interface for the platform.

---

## System Architecture

```text
NFLverse Data
      ↓
Automated ETL Pipelines
      ↓
Supabase PostgreSQL Database
      ↓
FastAPI REST API
      ↓
Analytics and Fantasy Intelligence
      ↓
Next.js Frontend
      ↓
Fantasy Insights and Recommendations
```

Fantasy IQ V1 separates decisions into three layers: the Analytics Engine creates quantitative recommendations, the Context Engine adds schedule and matchup evidence, and the AI Advisor reviews the compact evidence for contextual reasoning.

The deterministic recommendation remains the default. When AI explicitly disagrees, has confidence of at least `0.65`, and selects a valid draft candidate or trade action, the AI recommendation becomes the final Fantasy IQ recommendation. If AI is uncertain or unavailable, the deterministic recommendation wins.

---

## Current Features

### Data Engineering

- NFLverse data ingestion using `nflreadpy`
- Automated ETL pipelines
- Bulk PostgreSQL upserts
- Validation and foreign-key checking
- Historical NFL team data
- Historical NFL player data
- NFL schedules and games
- Weekly fantasy statistics
- Dry-run support for weekly data imports

### Database

- PostgreSQL hosted through Supabase
- SQLAlchemy ORM models
- Alembic database migrations
- Relational links between teams, players, games, and weekly statistics

### REST API

- FastAPI backend
- API versioning through `/api/v1`
- Filtering
- Searching
- Sorting
- Pagination
- Aggregation
- Swagger/OpenAPI documentation

### Team Endpoints

- List NFL teams
- View an individual team
- View a team fantasy summary

### Player Endpoints

- Search players
- Filter players by season, team, position, and status
- View individual player details
- View player weekly statistics
- View player season summaries
- Compare two players

### Game Endpoints

- List NFL games
- Filter by season, week, team, and game type
- View individual game details

### Weekly Statistics Endpoints

- View weekly fantasy statistics
- Filter by season, week, player, team, and position
- Sort by fantasy and statistical categories
- Paginated responses

### Analytics Endpoints

- Fantasy leaders
- Passing leaders
- Rushing leaders
- Receiving leaders
- Weekly fantasy leaders
- Player season summaries
- Player comparisons
- Team fantasy summaries

---

## Technology Stack

### Frontend

- Next.js
- React
- TypeScript
- Tailwind CSS

### Backend

- FastAPI
- Python
- SQLAlchemy
- Alembic
- Pydantic
- Uvicorn

### Database

- PostgreSQL
- Supabase

### Data Engineering

- NFLverse
<<<<<<< HEAD
# Fantasy_Football_Intelligence_Platform
=======
- nflreadpy
- Polars
- Automated ETL pipelines

### Deployment

- Railway for the backend
- Vercel for the frontend
- GitHub for version control and deployment workflows

---

## Project Structure

```text
Fantasy_Football_Intelligence_Platform/
├── backend/
│   ├── alembic/
│   ├── api/
│   │   ├── routes/
│   │   └── router.py
│   ├── app/
│   ├── data_pipeline/
│   │   └── loaders/
│   ├── models/
│   ├── schemas/
│   ├── services/
│   ├── tests/
│   ├── requirements.txt
│   └── test_database.py
├── docs/
│   ├── database_schema.md
│   └── development_outline.md
├── frontend/
├── .gitignore
└── README.md
```

---

## API Documentation

When the backend is running locally, interactive Swagger documentation is available at:

```text
http://127.0.0.1:8000/docs
```

The OpenAPI schema is available at:

```text
http://127.0.0.1:8000/openapi.json
```

---

## Running the Backend Locally

### 1. Move into the backend directory

```powershell
cd backend
```

### 2. Create a virtual environment

```powershell
python -m venv .venv
```

### 3. Activate the environment

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```powershell
pip install -r requirements.txt
```

### 5. Create the environment file

Create:

```text
backend/.env
```

Add your PostgreSQL connection string:

```env
DATABASE_URL=your_supabase_postgresql_connection_string
```

Do not commit `.env`.

### 6. Apply database migrations

```powershell
alembic upgrade head
```

### 7. Start the API

```powershell
python -m uvicorn app.main:app --reload
```

---

## Loading NFL Data

Run the loaders from the `backend` directory.

### Teams

```powershell
python -m data_pipeline.loaders.teams
```

### Players

```powershell
python -m data_pipeline.loaders.players
```

### Games

```powershell
python -m data_pipeline.loaders.games
```

### Weekly Statistics Dry Run

```powershell
python -m data_pipeline.loaders.weekly_stats --season 2025 --dry-run
```

### Weekly Statistics Import

```powershell
python -m data_pipeline.loaders.weekly_stats --season 2025
```

---

## Example API Requests

### Teams

```text
GET /api/v1/teams
GET /api/v1/teams/BUF
GET /api/v1/teams/BUF/fantasy-summary
```

### Players

```text
GET /api/v1/players
GET /api/v1/players?season=2025&position=QB
GET /api/v1/players?search=Allen
GET /api/v1/players/00-0034857
GET /api/v1/players/00-0034857/weekly-stats
GET /api/v1/players/00-0034857/season-summary
```

### Games

```text
GET /api/v1/games?season=2025
GET /api/v1/games?season=2025&week=1
```

### Weekly Statistics

```text
GET /api/v1/weekly-stats?season=2025
GET /api/v1/weekly-stats?season=2025&week=1
GET /api/v1/weekly-stats?position=QB
```

### Analytics

```text
GET /api/v1/leaders/fantasy
GET /api/v1/leaders/passing
GET /api/v1/leaders/rushing
GET /api/v1/leaders/receiving
GET /api/v1/leaders/weekly?week=1
```

---

## Current Project Status

### Completed

- Backend application structure
- Supabase PostgreSQL connection
- SQLAlchemy models
- Alembic migrations
- Teams ETL
- Players ETL
- Games ETL
- Weekly statistics ETL
- Teams API
- Players API
- Games API
- Weekly statistics API
- Fantasy analytics endpoints
- Player comparisons
- Player season summaries
- Team fantasy summaries

### In Progress

- Next.js frontend
- Dashboard interface
- Player pages
- Leaderboard pages
- Team pages
- Player comparison interface

### Planned

- Weekly fantasy projections
- Rest-of-season rankings
- Start/sit recommendations
- Waiver wire recommendations
- Sleeper and breakout detection
- Trade analyzer
- Injury data integration
- Current roster and depth-chart data
- AI-powered fantasy assistant
- Multi-user functionality

---

## Project Goal

The long-term goal is to build a centralized fantasy football intelligence system that goes beyond displaying statistics.

The platform is intended to combine player performance, opportunity, usage, schedules, matchups, injuries, rankings, and projections into actionable fantasy football recommendations.

---

## Author

Developed by Joey Coifman.
>>>>>>> b218129e64945c184889b3b571739ce239117c50
