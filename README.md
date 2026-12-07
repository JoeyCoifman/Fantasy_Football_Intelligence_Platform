
# Fantasy Football Intelligence Platform

A full-stack fantasy football decision-support platform designed to collect, process, analyze, and transform NFL data into actionable draft, roster, player, and trade recommendations.

The platform combines automated data engineering pipelines, relational database management, REST API development, quantitative analytics, and AI-assisted contextual reasoning within a centralized fantasy football intelligence system.

**Developed by Joseph Coifman**

- Portfolio: [joeycoifman.com](https://joeycoifman.com)
- GitHub: [JoeyC18](https://github.com/JoeyC18)

## Deployment Status

The platform was previously hosted using Supabase, Railway, and Vercel. The original hosted deployment is currently inactive.

The source code remains available for technical review, further development, and local deployment with a configured PostgreSQL database.

A detailed project overview is available on my personal portfolio.

---

## Project Objectives

- Automate the collection and processing of NFL data.
- Develop a scalable relational database and REST API.
- Transform historical statistics into actionable fantasy football insights.
- Generate personalized, roster-aware recommendations.
- Combine quantitative analytics with AI-assisted contextual reasoning.
- Provide transparent and reliable decision-support mechanisms.

## System Architecture

```mermaid
flowchart TD
    A[NFLverse Data] --> B[Automated ETL Pipelines]
    B --> C[Supabase PostgreSQL Database]
    C --> D[FastAPI REST API]
    D --> E[Analytics and Fantasy Intelligence]
    E --> F[Next.js Frontend]
    F --> G[Fantasy Insights and Recommendations]
```

The platform separates data ingestion, database management, backend services, analytics, and frontend presentation into modular components.

---

## Fantasy IQ V1 — Recommendation Architecture

Fantasy IQ V1 separates the recommendation process into three primary layers.

| Component | Responsibility |
|---|---|
| Analytics Engine | Generates quantitative, deterministic recommendations. |
| Context Engine | Incorporates schedule, matchup, and supporting contextual evidence. |
| AI Advisor | Reviews structured evidence and provides contextual reasoning. |

### Recommendation Decision Logic

The deterministic recommendation remains the default decision.

An AI-generated recommendation overrides the deterministic recommendation only when:

1. The AI Advisor explicitly disagrees with the deterministic recommendation.
2. The AI Advisor reports a confidence score of at least 0.65.
3. The recommended draft candidate or trade action is valid.

If these conditions are not satisfied, or the AI Advisor is unavailable, the deterministic recommendation remains the final decision.

```mermaid
flowchart TD
    A[Player and Roster Data] --> B[Analytics Engine]
    B --> C[Deterministic Recommendation]
    C --> D[Context Engine]
    D --> E[AI Advisor]
    E --> F{Explicit Disagreement?}
    F -->|No| G[Deterministic Recommendation]
    F -->|Yes| H{Confidence >= 0.65?}
    H -->|No| G
    H -->|Yes| I{Valid Recommendation?}
    I -->|No| G
    I -->|Yes| J[AI Recommendation]
    G --> K[Final Fantasy IQ Recommendation]
    J --> K
```

This hybrid architecture is designed to balance quantitative consistency with AI-assisted reasoning while maintaining a deterministic fallback.

---

## Core Features

### Data Engineering

- NFLverse data ingestion using `nflreadpy`.
- Automated extract, transform, and load (ETL) pipelines.
- Bulk PostgreSQL upserts.
- Data validation and foreign-key verification.
- Historical NFL team and player data.
- NFL schedules and game data.
- Weekly fantasy football statistics.
- Dry-run support for weekly data imports.

### Database Management

- PostgreSQL database hosted through Supabase.
- SQLAlchemy ORM models.
- Alembic database migrations.
- Relational database architecture.
- Relationships between teams, players, games, and weekly statistics.

### REST API

- FastAPI backend.
- API versioning through `/api/v1`.
- Filtering, searching, and sorting.
- Pagination and aggregation.
- Interactive Swagger documentation.
- OpenAPI schema generation.

### Player Analytics

- Player searching and filtering.
- Individual player profiles.
- Weekly player statistics.
- Season performance summaries.
- Player-to-player comparisons.
- Filtering by season, team, position, and status.

### Team and Game Analytics

- NFL team information.
- Team fantasy performance summaries.
- Historical game information.
- Filtering by season, week, team, and game type.

### Fantasy Intelligence

- Fantasy football leaderboards.
- Passing, rushing, and receiving leaders.
- Weekly fantasy performance analysis.
- Player and team performance comparisons.
- Quantitative recommendation architecture.
- AI-assisted contextual recommendation review.
- Deterministic fallback mechanisms.

---

## Technology Stack

| Category | Technologies |
|---|---|
| Frontend | Next.js, React, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI, SQLAlchemy, Pydantic, Uvicorn |
| Database | PostgreSQL, Supabase |
| Database Migrations | Alembic |
| Data Engineering | NFLverse, nflreadpy, Polars, ETL pipelines |
| Analytics | Quantitative analysis, recommendation algorithms |
| Artificial Intelligence | AI-assisted contextual reasoning |
| Deployment | Railway, Vercel, Supabase |
| Version Control | Git, GitHub |
| API Documentation | Swagger, OpenAPI |

---

## Project Structure

```text
Fantasy_Football_Intelligence_Platform/
│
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
│
├── docs/
│   ├── database_schema.md
│   └── development_outline.md
│
├── frontend/
├── .gitignore
└── README.md
```

---

## Local Development

### Prerequisites

- Python
- PostgreSQL or a Supabase database
- Git
- Node.js and npm for frontend development

### 1. Navigate to the backend directory

```bash
cd backend
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

### 3. Activate the virtual environment

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux/macOS:

```bash
source .venv/bin/activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure environment variables

Create a `.env` file inside the backend directory.

```env
DATABASE_URL=your_postgresql_connection_string
```

A valid PostgreSQL database connection is required.

Never commit database credentials, API keys, or `.env` files to version control.

### 6. Apply database migrations

```bash
alembic upgrade head
```

### 7. Start the backend

```bash
python -m uvicorn app.main:app --reload
```

The backend will be available at:

```text
http://127.0.0.1:8000
```

---

## API Documentation

Interactive Swagger documentation:

```text
http://127.0.0.1:8000/docs
```

OpenAPI schema:

```text
http://127.0.0.1:8000/openapi.json
```

---

## Loading NFL Data

Run the following commands from the backend directory.

### Teams

```bash
python -m data_pipeline.loaders.teams
```

### Players

```bash
python -m data_pipeline.loaders.players
```

### Games

```bash
python -m data_pipeline.loaders.games
```

### Weekly Statistics — Dry Run

```bash
python -m data_pipeline.loaders.weekly_stats --season 2025 --dry-run
```

### Weekly Statistics — Import

```bash
python -m data_pipeline.loaders.weekly_stats --season 2025
```

The dry-run functionality supports validation before committing weekly statistics to the database.

---

## Example API Endpoints

### Teams

```http
GET /api/v1/teams
GET /api/v1/teams/BUF
GET /api/v1/teams/BUF/fantasy-summary
```

### Players

```http
GET /api/v1/players
GET /api/v1/players?season=2025&position=QB
GET /api/v1/players?search=Allen
GET /api/v1/players/00-0034857
GET /api/v1/players/00-0034857/weekly-stats
GET /api/v1/players/00-0034857/season-summary
```

### Games

```http
GET /api/v1/games?season=2025
GET /api/v1/games?season=2025&week=1
```

### Weekly Statistics

```http
GET /api/v1/weekly-stats?season=2025
GET /api/v1/weekly-stats?season=2025&week=1
GET /api/v1/weekly-stats?position=QB
```

### Analytics

```http
GET /api/v1/leaders/fantasy
GET /api/v1/leaders/passing
GET /api/v1/leaders/rushing
GET /api/v1/leaders/receiving
GET /api/v1/leaders/weekly?week=1
```

---

## Engineering and Design Considerations

The project emphasizes several software engineering principles:

- **Modularity:** Separation of data pipelines, database models, API routes, and application services.
- **Data Integrity:** Validation, relational constraints, and controlled database migrations.
- **Maintainability:** Structured backend organization and reusable application components.
- **Reliability:** Deterministic recommendation fallback when AI-assisted reasoning is unavailable or uncertain.
- **Security:** Environment-based configuration and separation of credentials from source code.
- **Extensibility:** Architecture designed to accommodate additional analytics, data sources, and recommendation features.
- **Transparency:** Explicit recommendation-selection criteria and structured contextual evidence.

---

## Development Status

### Completed

- [x] Backend application architecture
- [x] Supabase PostgreSQL integration
- [x] SQLAlchemy database models
- [x] Alembic database migrations
- [x] Teams ETL pipeline
- [x] Players ETL pipeline
- [x] Games ETL pipeline
- [x] Weekly statistics ETL pipeline
- [x] Teams API
- [x] Players API
- [x] Games API
- [x] Weekly statistics API
- [x] Fantasy analytics endpoints
- [x] Player comparisons
- [x] Player season summaries
- [x] Team fantasy summaries

### Frontend Development

- [ ] Next.js frontend completion
- [ ] Interactive dashboard
- [ ] Player pages
- [ ] Leaderboard pages
- [ ] Team pages
- [ ] Player comparison interface

### Future Development

- [ ] Weekly fantasy projections
- [ ] Rest-of-season rankings
- [ ] Start/sit recommendations
- [ ] Waiver wire recommendations
- [ ] Sleeper and breakout detection
- [ ] Expanded trade analysis
- [ ] Injury data integration
- [ ] Roster and depth-chart integration
- [ ] Expanded AI-powered fantasy assistant
- [ ] Multi-user functionality

---

## Technical Learning Outcomes

Through the development of this project, I gained practical experience in:

- Full-stack software engineering.
- REST API design and implementation.
- Relational database architecture.
- Automated data engineering workflows.
- Data validation and transformation.
- Quantitative recommendation algorithms.
- AI-assisted decision-support architecture.
- Cloud deployment and infrastructure configuration.
- Technical troubleshooting and iterative development.

## Data Source

NFL data is sourced through the NFLverse ecosystem.

- [NFLverse](https://nflverse.nflverse.com/)
- [nflreadpy](https://github.com/nflverse/nflreadpy)

## Author

**Joseph Coifman**

Computer Engineering Co-op Student | McMaster University

- [Personal Portfolio](https://joeycoifman.com)
- [GitHub](https://github.com/JoeyC18)
- [LinkedIn](https://www.linkedin.com/in/joseph-coifman-577a4b304/)

---

Independently developed as a software engineering, data analytics, and artificial intelligence project.
