# Railway Scheduled Jobs

## Services and commands

Create separate cron services from this repository with Root Directory `/backend`.
Use Python 3.12 and install `requirements.txt`. Do not use the Windows `.venv`,
PowerShell, or a local Task Scheduler task. Set the start commands below, no HTTP
domain or health-check path, and restart policy **Never**. Each process exits when
finished; a nonzero exit means failure. The updater already retries failed steps.

| Service | Start command | Suggested UTC cron |
| --- | --- | --- |
| Scores | `python -u -m Data_Pipeline.updater --mode scores` | `*/5 * * * *` |
| Weekly stats | `python -u -m Data_Pipeline.updater --mode weekly-stats` | `10 6,12,18 * * *` |
| Play-by-play | `python -u -m Data_Pipeline.updater --mode play-by-play` | `40 6,12,18 * * *` |
| Rosters | `python -u -m Data_Pipeline.updater --mode rosters` | `20 8 * * *` |
| Full | `python -u -m Data_Pipeline.updater --mode full` | `30 9 * * 4` |
| League maintenance | `python -u -m scripts.run_league_jobs` | `2-57/5 * * * *` |

These are recommended starting cadences, not timing guarantees. Scores every five
minutes is appropriate during the season; reduce to hourly off-season. Stats run
three times daily to catch nightly publication and later updates. Rosters run daily
after the normal morning publication. The Thursday full refresh catches stat
corrections. These season-wide stats/PBP imports can take substantial time; measure
duration and memory before increasing frequency. A full refresh is also required
once manually to seed dependencies before enabling the smaller jobs on an empty DB.

`--mode stats` remains the combined weekly-stats and play-by-play command for
existing callers. Schedule either that combined mode or the separate modes above,
not both. If a long weekly-stats run overlaps play-by-play, the second job skips
and waits for its next scheduled invocation; adjust offsets based on measured duration.

All four `.ps1` wrappers run exactly `python -m Data_Pipeline.updater --mode MODE`,
with MODE respectively `full`, `rosters`, `scores`, `stats`. They locate the Windows
interpreter at `.venv\Scripts\python.exe`, change to the backend directory, and tee
output to `backend/logs/update-MODE.log`. Railway bypasses those wrappers; `-u`
adds unbuffered server-side stdout/stderr. No persistent filesystem or volume is
needed for job state. Python's TLS certificate helper is already a no-op on Linux;
it only augments the Windows certificate store when running on Windows.

## What each job does

- Scores: the full available regular/postseason schedule and score history from
  nflverse, plus ESPN preseason games for the selected season. This existing loader
  does not filter the nflverse schedule to just today's games; monitor database load.
- Stats: weekly player stats and play-by-play for the selected season.
- Rosters: NFL team/player reference metadata. Despite the name, this does not
  import weekly depth charts, injury reports, or fantasy team rosters.
- Full: all of the above in dependency order. Stats/PBP and preseason are scoped to
  one season; team/player metadata and regular/postseason schedules are not season-filtered.
- League maintenance: due waivers, expired trade reviews, and non-final matchup
  totals. It is not a schedule generator or an automatic week-finalization job.

Omit `--season` to retain the existing current-season selection (Jan/Feb use the
previous year); use `--season 2026` for an intentional backfill. Missing current-season
stats/PBP are marked SKIPPED without overwriting existing data. Historical missing
datasets and other failures remain failures. `--league-id N` scopes league maintenance.

Keep the API (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`) and frontend as
normal continuously running services. No continuous Python worker is necessary for
these existing jobs. Five-minute league maintenance means due actions can be delayed
by a few minutes; Railway cron is not an exact-time scheduler. NFL score updates do
not supply immediate fantasy player statistics: those wait for upstream stats/PBP.

## Environment for all scheduled jobs

| Variable | Requirement |
| --- | --- |
| `DATABASE_URL` | Required. Same Supabase database as API, with write privileges; use SSL and a direct or session-mode connection (normally port 5432). |
| `SUPABASE_URL` | Required by the shared Settings object, even though these jobs write via SQL rather than Supabase Auth. |
| `NFLREADPY_CACHE` | Optional; recommend `memory` for fresh ephemeral cron processes. Relevant to the four data jobs. |
| `NFLREADPY_TIMEOUT` | Optional HTTP timeout in seconds; 30 is a reasonable starting point for the four data jobs. |
| `PYTHONUNBUFFERED` | Optional `1`; the recommended `python -u` commands already provide this. |

Supply these in Railway Variables, not a committed `.env`. No OpenRouter key,
Supabase browser key, Supabase service-role key, or localhost API URL is needed by
these jobs. League maintenance uses SQL and existing scoring logic, not AI or email.
Do not copy Windows-specific `SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE`, or cache paths
into Railway. Do not disable TLS. If choosing filesystem caching, use a writable
Linux path and a cache lifetime shorter than the desired update interval.

## Production database and concurrency

Run migrations once before scheduling jobs. Loader upserts update existing NFL
rows by their unique keys and are repeatable; the league job intentionally writes
rosters, budgets, trade status, notifications, and matchup totals. It is not read-only.
API reads can continue during jobs, but the complete refresh is not one atomic
snapshot: loaders commit independently. Existing league row locks and constraints
remain unchanged; this change does not redesign API fantasy transactions.

All job modes and league maintenance share a PostgreSQL session advisory lock. It is acquired
atomically, stays held across loader commits, and is released on exit. A contender
prints a skip message and exits successfully. A job older than three hours cannot
be displaced while it holds this lock. Once the lock is free, a leftover RUNNING
record from an interrupted updater can be marked FAILED before the next run.

The lock requires a dedicated direct/session-mode connection. Supabase transaction
pooling (normally port 6543) is rejected. API services may keep their own connection
mode, provided the job services point at the SAME database. A long full refresh will
also delay scores and league maintenance; monitor durations and schedule it off-peak.
Railway additionally skips overlap within a single cron service, but that alone
does not protect against other cron services or a local computer.

Disable all old Windows scheduled tasks before enabling Railway cron. Old code
without the advisory lock, direct loader calls, and manual SQL do not participate
in this protection. Use the documented entry points for every scheduled update.
Do not schedule resets, test-league cleanup, projection-upload scripts, or migrations
as recurring jobs. Do not run manual waiver/trade maintenance concurrently with cron.

## Logs and verification

The normal frontend has no system-status route, dashboard, or health badges.
Use the generic `/health` endpoint for Railway's API health check; it returns only
`{"status":"healthy"}` and does not query or disclose pipeline state.

For operator access, configure `SYSTEM_STATUS_TOKEN` on the API service only.
Send it as the `X-Operations-Token` header to `/api/v1/system/status`,
`/api/v1/system/history`, or `/api/v1/system/runs/{run_id}`. These routes are hidden
from OpenAPI and return 404 if the secret is not configured, or 403 without the
correct header. Never put this token in frontend variables, URL parameters, or
normal user sessions. Cron jobs do not need it. No secret is generated or committed
by this configuration change.

Railway captures stdout/stderr. Detailed sync errors remain server-side in
`data_sync_runs` / `data_sync_steps`; keep those tables inaccessible to public
Supabase roles. Internal system status/history/run-detail responses retain statuses,
timestamps, and counts but serialize `error_message` as null, including nested steps.
Never publish `backend/logs`, mount it through StaticFiles, or give cron services a
public log-download endpoint. Use Railway logs or authorized SQL for diagnostics.

The Linux workflow `.github/workflows/backend-jobs.yml` installs dependencies on
Ubuntu, checks both Python CLIs and FastAPI imports, and tests advisory-lock
contention against isolated PostgreSQL. Local checks use Python directly without
PowerShell wrappers. Linux CI must pass before deployment; preparing the workflow
does not mean that a Linux run has already occurred.

Sources:
- https://docs.railway.com/cron-jobs
- https://nflreadr.nflverse.com/articles/nflverse_data_schedule.html
- https://supabase.com/docs/guides/database/connecting-to-postgres
