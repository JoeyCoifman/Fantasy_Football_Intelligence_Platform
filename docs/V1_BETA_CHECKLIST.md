# Fantasy IQ V1 Beta Checklist

## Backend

- [ ] FastAPI starts
- [ ] Database connects
- [ ] Alembic current
- [ ] Pipeline refresh works
- [ ] Analytics Engine works
- [ ] Context Engine works
- [ ] OpenRouter returns structured AI responses
- [ ] AI fallback works
- [ ] AI override validation works

## Frontend

- [ ] `npm run lint` succeeds
- [ ] `npx tsc --noEmit` succeeds
- [ ] `npm run build` succeeds
- [ ] Navigation works
- [ ] No major console errors
- [ ] Responsive draft and roster screens

## Features

- [ ] Player search
- [ ] Player compare
- [ ] League settings
- [ ] My Team
- [ ] Bye-week indicators
- [ ] Trade Analyzer
- [ ] Draft Assistant
- [ ] Draft Simulator
- [ ] Player AI

## AI Decisions

- [ ] Agreement keeps algorithm recommendation
- [ ] Valid disagreement creates AI override
- [ ] Uncertain keeps algorithm
- [ ] Low-confidence disagreement keeps algorithm
- [ ] Invalid player override rejected
- [ ] Missing trade action rejected
- [ ] OpenRouter unavailable falls back to algorithm

## Demo Data

- [ ] Josh Allen profile check: `00-0034857`, season `2025`, week `10`, PPR
- [ ] Draft checks: 12-team, 10-team, Superflex, stacked WR, RB need, QB already owned in 1QB, QB already owned in Superflex
- [ ] Trade checks: one-for-one, two-for-one, roster need, AI agree, AI disagree, fallback
- [ ] Simulator checks: first/middle/last pick, snake reversal, AI override, manual non-recommended pick, undo, reset, refresh, complete
