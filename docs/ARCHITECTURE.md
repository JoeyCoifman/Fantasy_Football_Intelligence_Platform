# Fantasy IQ Architecture

Fantasy IQ V1 uses three decision layers:

```text
Data Pipeline
  -> PostgreSQL
  -> Analytics Engine
  -> Context Engine
  -> AI Advisor
  -> Feature UI
```

The Analytics Engine owns deterministic numerical work: player value, value over replacement, scarcity, roster need, draft score, and trade score.

The Context Engine adds schedule and matchup evidence: opponent, home/away, bye week, venue, stored weather, betting context, recent production, workload, target share, WOPR, and defensive matchup.

The AI Advisor interprets compact Analytics and Context evidence. It can agree, disagree, or remain uncertain. AI never recalculates numeric scores.

## Final Decision Rule

The deterministic algorithm is the default final recommendation.

AI becomes the final user-facing recommendation only when all of these are true:

- `agreement_with_algorithm` is `disagree`
- the AI response passes schema validation
- `confidence >= 0.65`
- the AI-selected draft player is one of the supplied candidates, or the AI trade action is one of `accept`, `reject`, or `hold`

If AI is unavailable, malformed, uncertain, low-confidence, or selects an invalid candidate, Fantasy IQ keeps the deterministic recommendation.

Draft and trade responses preserve the numerical recommendation and add final-decision metadata, including `recommendation_source` and final action/player fields.
