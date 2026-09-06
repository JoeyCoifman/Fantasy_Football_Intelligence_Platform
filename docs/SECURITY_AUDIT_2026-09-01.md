# Security Audit - 2026-09-01

## Blocking credential action

The local backend configuration used a Supabase `service_role` JWT in the
`SUPABASE_ANON_KEY` variable. The public `/api/v1/auth/config` endpoint could
therefore return an administrative credential. The endpoint now rejects any
privileged key, but the exposed key and database password must be rotated in
Supabase before deployment.

Required configuration after rotation:

- `SUPABASE_BROWSER_KEY`: publishable/anon key only.
- `SUPABASE_SERVICE_ROLE_KEY`: server secret only; never use `NEXT_PUBLIC_*`.
- `DATABASE_URL`: new password after database credential rotation.

## Remediated findings

- Public auth configuration can no longer return service/admin keys.
- Registration and invitation administration no longer falls back to an anon
  variable, and provider errors are no longer returned verbatim.
- AI endpoints require authentication.
- Standalone draft sessions and draft simulations have authenticated owners;
  cross-user access returns not found/forbidden.
- CORS methods and headers are restricted.
- API and frontend responses include anti-sniffing, anti-framing, referrer,
  and permissions-policy headers.
- Outbound provider/feed URLs are scheme validated and response-size limited.
- RSS/Atom parsing uses `defusedxml`.
- Password minimum length increased to 10 characters.
- Vulnerable `sharp`, `postcss`, and `nanoid` transitive versions were pinned
  to patched versions.
- Direct Supabase REST access is denied: blanket `anon`/`authenticated` table,
  sequence, and function grants were revoked, future default grants were
  removed, and RLS was enabled on every public table.

## Verification

- `npm audit --omit=dev`: 0 known vulnerabilities.
- `pip-audit --local`: 0 known vulnerabilities.
- Bandit medium/high scan: 0 findings after remediation.
- Backend: 189 tests and 13 subtests passed.
- Frontend: ESLint, TypeScript, and production build passed.
- Anonymous AI, draft-session, and simulation requests return 401.
- Public auth config returns 503 until a safe browser key is configured.
- Supabase public schema: 30/30 tables have RLS enabled and direct table and
  sequence grants for `anon`/`authenticated` are zero.

## Remaining deployment controls

- Enable Supabase leaked-password protection, MFA for administrators, email
  confirmation, CAPTCHA, and registration rate limits.
- Store production secrets in the hosting platform secret manager, not files.
- Use HTTPS and enable HSTS at the reverse proxy/CDN.
- Add centralized rate limiting for registration and expensive AI endpoints.
- Move browser sessions from local storage to secure HttpOnly cookies before
  a public high-risk deployment; current storage increases impact if an XSS
  vulnerability is introduced later.
