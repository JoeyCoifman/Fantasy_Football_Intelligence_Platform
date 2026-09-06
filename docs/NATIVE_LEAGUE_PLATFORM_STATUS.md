# Native League Platform Status

## Implemented V1 Flow

Authenticated create/invite/join/team ownership, authoritative multiplayer draft,
drafted rosters and all-team grades, weekly lineup snapshots, per-player locks,
league-specific starter scoring, persisted schedules/matchups, idempotent weekly
results and standings, atomic add/drop, waivers/FAAB/priority, multi-player trades,
4/6-team playoffs, champion history, notifications, activity, league calendar, and
polling-based shared UI are integrated.

The database migration is additive and preserves League 19, memberships, teams,
rosters, and draft history. Destructive reset behavior runs only after an explicit
commissioner draft reset/delete/new-draft action and preserves team identities and
memberships.

## Deployment Requirements

1. Back up the production database and apply Alembic migration
   `f4c81b2a9d10_add_native_league_season_platform.py`.
2. Configure a recurring scheduler for `backend/scripts/run_league_jobs.py`.
3. Keep the existing NFL schedule/stat ingestion current; live scoring cannot be
   fresher than `WeeklyFantasyStat`.
4. Perform the two-user QA in `NATIVE_LEAGUE_MANUAL_QA.md` against a staging copy.
5. Monitor migration duplicate-room cleanup and the one-active-draft partial index.

## Known V1 Limits And Risks

- NFL game times have no stored source timezone. Locks use a deterministic UTC
  interpretation until timezone-aware kickoff timestamps are ingested.
- Game-time waiver mode does not yet sweep every undrafted player onto waivers at
  individual kickoff; dropped-player waivers and lineup locks are enforced.
- A production scheduler is not configured by repository code. The repeat-safe job
  command is the integration point.
- Week finalization is an explicit commissioner/admin operation; automatic final-stat
  detection is not available from the current ingestion model.
- Native configurable kicker slots, consolation brackets, commissioner score/roster
  correction tools, head-to-head standings tiebreakers, and email/SMS notification
  delivery are deferred.
- The frontend uses polling rather than WebSockets. This is appropriate for V1 but
  can show data up to the polling interval late.
- The trade proposal player selector currently loads the first 100 league players;
  a search-backed selector is recommended before leagues use unusually large pools.
