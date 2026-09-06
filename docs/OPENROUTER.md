# AI Provider Configuration

All AI workflows use the shared OpenRouter provider: player analysis, draft
recommendations, trade analysis, and the news digest. Algorithmic calculations
remain local; `mock` is available only when explicitly selected for testing.

Set these variables in `backend/.env` for local development, or in the Railway
backend service's Variables panel for deployment:

```env
FANTASY_IQ_AI_PROVIDER=openrouter
OPENROUTER_API_KEY=REPLACE_WITH_YOUR_KEY
OPENROUTER_MODEL=openrouter/free
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
FANTASY_IQ_AI_TIMEOUT_SECONDS=30
```

Restart or redeploy the backend after changing environment variables. Never put
the API key in frontend variables or commit it to source control. Local `.env`
files do not configure Railway automatically.

The authenticated `/api/v1/ai-advisor/status` endpoint checks whether OpenRouter
accepts the key without generating a completion. A ready status does not guarantee
that every generation will succeed: model availability and rate limits still apply.

Requests require JSON-capable routing. `openrouter/free` uses available free
models; it is not the same route as `openrouter/auto`.

Reference: https://openrouter.ai/docs/guides/routing/routers/free-router
