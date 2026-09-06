# Native League Settings Matrix

All persisted settings below live on `fantasy_leagues` and are validated by
`schemas/fantasy_league.py`. The main behavior service is
`backend/services/league_season.py`; draft behavior remains in the existing draft
services.

| Setting | Enforced behavior | Display/edit surface | Behavioral coverage |
| --- | --- | --- | --- |
| `name` | League identity returned by every league API | League shell and settings | `test_commissioner_can_patch_league` |
| `season` | Filters games, stats, schedules, lineups, standings, and drafts | General settings | Native draft and season integration suites |
| `team_count` | Draft order, schedule generation, playoff validation, capacity | General settings and league summary | 8-team season test; 10-team native API tests; 12-team schedule supported by generator |
| `scoring_format` | Normalizes standard/half-PPR/PPR defaults | Scoring settings and summaries | Existing scoring and draft tests |
| `reception_points` | Applied per reception by native scoring | Scoring settings | `test_lineup_uses_roster_settings_and_rejects_missing_starter` |
| `passing_yards_per_point` | Applied to passing yards | Scoring settings | Native scoring tests |
| `passing_td_points` | Applied to passing touchdowns | Scoring settings | Native scoring tests |
| `interception_points` | Applied to passing interceptions | Scoring settings | Native scoring tests |
| `rushing_yards_per_point` | Applied to rushing yards | Scoring settings | Native season integration test |
| `rushing_td_points` | Applied to rushing touchdowns | Scoring settings | Native scoring tests |
| `receiving_yards_per_point` | Applied to receiving yards | Scoring settings | Native scoring tests |
| `receiving_td_points` | Applied to receiving touchdowns | Scoring settings | Native scoring tests |
| `qb_slots` | Draft roster and weekly lineup eligibility/capacity | Roster settings, team page | Draft and roster API tests |
| `rb_slots` | Draft roster and weekly lineup eligibility/capacity | Roster settings, team page | Native season lineup test |
| `wr_slots` | Draft roster and weekly lineup eligibility/capacity | Roster settings, team page | Draft and roster API tests |
| `te_slots` | Draft roster and weekly lineup eligibility/capacity | Roster settings, team page | Draft recommendation/roster tests |
| `flex_slots` | Allows RB/WR/TE only | Roster settings, team page | `test_add_valid_qb_to_qb_slot_and_rb_to_flex` |
| `superflex_slots` | Allows QB/RB/WR/TE only | Roster settings, team page | Central eligibility validation |
| `dst_slots` | Allows DST/DEF and synthetic team defense | Roster settings, team page | DST draft and roster tests |
| `bench_slots` | Controls non-starter roster capacity | Roster settings, team page | Draft rounds and roster-capacity tests |
| `ir_slots` | Requires reserve/injury status and controls capacity | Roster settings, team page | Central eligibility validation |
| `draft_type` | Snake reverses even rounds; linear does not | Draft settings and room | Native snake/linear order tests |
| `draft_rounds` | Defines draft completion and final board size | Draft settings and room | Draft completion tests |
| `draft_scheduled_at` | Drives one-minute shared countdown and activation | Draft settings, home, draft tab | Countdown/activation test |
| `draft_pick_seconds` | Starts when each turn becomes available; expiry auto-picks top value | Draft settings and room | Embedded and multiplayer auto-pick tests |
| `draft_order_type` | Uses commissioner drag/drop order; no numeric spot entry | Draft settings and room | Commissioner/member draft-order tests |
| `draft_room_note` | Shared message rendered in draft status | Settings, league home/draft status | API settings coverage |
| `use_faab` | Selects FAAB winner logic instead of priority-only claims | Waiver settings and transactions | Native FAAB integration test |
| `faab_budget` | Initializes team budget and caps bids | Waiver settings and standings | Native FAAB budget/deduction test |
| `waiver_rule` | Controls direct pickup versus required claims | Waiver settings and Players actions | Native transaction service tests |
| `waiver_priority_rule` | Rolling or standings-based deterministic priority update | Waiver settings and standings | Priority processor and finalization paths |
| `waiver_clear_day` | Calculates the next claim processing day | Waiver settings and calendar | Waiver schedule service coverage |
| `waiver_clear_time` | Calculates the next claim processing time | Waiver settings and calendar | Waiver schedule service coverage |
| `dropped_player_waiver_days` | Prevents immediate pickup after a drop | Waiver settings and Players status | Add/drop and waiver service coverage |
| `allow_zero_faab_bids` | Accepts/rejects zero-dollar FAAB claims | Waiver settings | Claim validation coverage |
| `trade_review_hours` | Zero executes on accept; positive enters commissioner review | Transaction settings and trade queue | Immediate trade integration plus review job path |
| `trade_deadline_week` | Rejects proposals after the configured week | Transaction settings and calendar | Trade validation path |
| `playoff_team_count` | Supports deterministic 4- or 6-team seeding | Playoff settings, standings/bracket | 4-team seed/advance/champion integration test |
| `playoff_start_week` | Ends regular schedule at prior week and starts bracket | Playoff settings and calendar | 14-week/56-matchup integration assertion |
| `commissioner_note` | Shared commissioner message | Settings and league home | API settings coverage |

## System-Managed Fields

`status`, `draft_status`, and `draft_order_locked` are no longer editable in the
settings UI. Backend updates reject attempts to change them because lifecycle
services own these values. `active_draft_session_id` is also server-managed.

## Hidden Or Deferred

- `draft_autostart` remains in the legacy database contract but is hidden and not
  used in V1. Drafts start through the explicit one-minute countdown.
- Random draft order is hidden. V1 supports joined-position and custom drag/drop
  order only.
- There is no `k_slots` league setting. Existing legacy/manual K support remains,
  but native league K configuration is deferred until the league model supports it.
- Exact timezone-aware player locking is deferred because `Game.gameday` and
  `Game.gametime` do not store the source timezone. V1 interprets them consistently
  as UTC and locks only the affected player.
- Defense/special-teams scoring categories beyond the current native scoring data
  are not exposed as decorative settings.
- Consolation brackets are deferred and are not shown as implemented.
