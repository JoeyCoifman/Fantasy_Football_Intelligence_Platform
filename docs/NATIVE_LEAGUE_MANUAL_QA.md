# Native League Two-User QA

## Prerequisites

1. Apply the latest Alembic migration in the target environment.
2. Start the backend and frontend with the normal local environment variables.
3. Use one commissioner account in a normal browser and one member account in a
   private/incognito browser.
4. Use League 19 or a newly created native league with at least two joined teams.

## Commissioner And Membership

1. Commissioner opens `/leagues/19`, creates an invitation, and sends/copies it.
2. Member accepts it and claims an unused team spot.
3. Confirm both users see the same member/team list.
4. Confirm the member cannot save settings or drag the draft order.
5. Commissioner drags team cards into the intended order and saves it.

## Draft

1. Commissioner chooses `Save & Start Countdown`.
2. Confirm the URL is `/leagues/19/draft/<draft_session_id>` and Copy Draft Link
   copies that exact URL.
3. Confirm the member sees the countdown on league home and Draft, then enters the
   same room immediately.
4. Make one pick from each account. Confirm the next team and timer update without a
   page refresh.
5. Let one clock expire. Confirm the highest-valued available legal player is auto-picked.
6. Refresh one browser and open an older draft URL in another tab. Confirm both resolve
   to authoritative state and an old room cannot submit a pick.
7. Complete the draft. Confirm the final board, every team's grade, and each team's
   roster remain visible after refresh.

## Rosters And Lineups

1. Each user opens My Team and confirms only that user's drafted roster is shown.
2. Move eligible players among starters and bench, then save Week 1.
3. Attempt an illegal position, duplicate slot, or missing starter and confirm a clear error.
4. From the member account, attempt to alter the commissioner's team through API/devtools;
   confirm a 403 or `Not your team` response.
5. With a started NFL game fixture, confirm only that game's players are locked.

## Players, Add/Drop, And Waivers

1. Open Players from both accounts and confirm ownership is identical and server-derived.
2. Directly add a free agent when league rules allow it.
3. With a full roster, submit Add plus Drop and confirm both happen or neither happens.
4. Drop a player and confirm the player shows a waiver-clear timestamp.
5. Submit competing claims. For FAAB, use different bids and confirm only the winner's
   budget is reduced. For priority, confirm the higher-priority team wins and order updates.
6. Commissioner runs Process Due Waivers twice; the second run must create no duplicate award.

## Trades

1. Member proposes a multi-player trade to the commissioner.
2. Confirm it appears as outgoing for the member and incoming for the commissioner.
3. Reject one offer, then submit another and accept it.
4. With review hours set to zero, confirm ownership swaps immediately.
5. With positive review hours, confirm the trade enters Review and only the commissioner
   can approve or veto it.
6. Change ownership of a proposed player before acceptance and confirm the trade becomes invalid.

## Matchups, Standings, And Playoffs

1. Commissioner generates the schedule once. Run it again and confirm no duplicates.
2. Both users open Matchup and confirm the same scores, starter details, and status.
3. Load known Week 1 stats and confirm only starters contribute under league scoring.
4. Commissioner finalizes Week 1 twice. Confirm records/PF/PA update once only.
5. Confirm Standings order is win percentage, points for, points against, then team ID.
6. Finalize through the regular-season end. Confirm configured playoff seeds and bracket.
7. Finalize each playoff round and confirm winners advance, then champion and runner-up persist.

## Reset And Permissions

1. Commissioner deletes/resets the draft only in a disposable QA league.
2. Confirm picks, drafted rosters, lineups, matchups, standings, claims, trades, and derived
   season state reset while league memberships and team identities remain.
3. Confirm the member cannot launch, pause, reset, delete, finalize, process waivers,
   review trades, generate schedules, or change settings.

## Automation

Run from `backend`:

```powershell
.\.venv\Scripts\python.exe scripts\run_league_jobs.py --league-id 19
```

Run it twice. Waiver awards and expired-trade execution must remain idempotent; open
matchup totals may be recalculated without changing finalized results. A production
scheduler still needs to invoke this command and the existing NFL ingestion jobs.
