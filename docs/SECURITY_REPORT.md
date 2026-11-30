# Security, integration and performance testing (milestone 12)

Run on 2026-11-30 on the development machine (Windows 11, Python 3.12, Node 26, Django dev server on SQLite,
Next.js production build). Everything below was executed; tools that could not run here are listed as such.

## 1. Dependency vulnerabilities

| scope | tool | result |
|---|---|---|
| backend (`requirements.txt`, 59 packages) | pip-audit 2.9.0 | **0 known vulnerabilities** |
| website (`apps/web`, production dependencies) | npm audit | **0** |
| Android app (`apps/mobile`, production dependencies) | npm audit | 20 moderate — all in build/test tooling (`glob`/`minimatch` via `@expo/fingerprint`, Jest). They do not ship in the app; npm's only "fix" is downgrading Expo to SDK 52. **Accepted**, re-check with each Expo SDK update. |

## 2. Static analysis (bandit 1.9.4, backend, tests excluded)

| finding | verdict |
|---|---|
| B324 SHA-1 in `audio/services.py` | only part of a file name → marked `usedforsecurity=False` (**fixed**) |
| B310 `urlopen` in TTS, STT, push, YouTube | fixed `https://` hosts — accepted |
| B310 `urlopen` in `core/revalidate.py` | URL comes from configuration → now refuses anything but http(s) (**fixed**) |
| B105 "hard-coded password" (7×) | Bengali error messages and the DEBUG-only development key (production refuses to start without `DJANGO_SECRET_KEY`) — false positives |
| B311 `random` (4×) | shuffling answer options / daily words — not security-relevant; verification codes use `secrets` |

## 3. Django deployment check

`manage.py check --deploy` with production settings: 1 warning, `SECURE_HSTS_PRELOAD` not set. Intentional:
joining the browser preload list is hard to undo; enable it once HTTPS is stable on the final domain.

## 4. HTTP security checks against the running site — 47/47 passed

`backend/scripts/security_check.py` (a scripted subset of what OWASP ZAP checks), against Next.js and Django:

- headers: `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, no `X-Powered-By`, new baseline
  **Content-Security-Policy** (`frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'`)
- no CORS grant for foreign origins; session cookies HttpOnly + SameSite (Secure in production)
- 10 private endpoints require login; forged bearer token rejected
- IDOR: a second learner cannot read, use or delete another learner's AI conversation or notes (404)
- RBAC: learners get 403 on CMS, admin, AI usage, TTS queue, lesson / block edits, workflow transitions
- answer keys never reach the browser; private book pages not served as media
- path traversal through the website's API proxy (plain and URL-encoded) does not reach the backend
- SQL-shaped search text handled as data; non-string login fields rejected
- **stored XSS through structured data: found and fixed.** The JSON-LD escaping on public pages was a no-op
  (the replacement string was written as backslash-u003c inside a JavaScript string literal, which the language turns back into a plain `<`, so nothing was escaped), so a content title containing `</script>` could have
  run script on public pages — relevant now that teachers write content. Fixed in
  `components/public/content.tsx` (`jsonForScript`), verified by the check that publishes such a title
- login rate limit returns 429 with `retry_after`

**Not run:** OWASP ZAP itself (needs Java or Docker, neither available here). Run a ZAP baseline scan against
staging before launch: `docker run -t ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t https://<staging>`.

## 5. Integration tests

211 backend tests, 23 mobile tests, TypeScript contract checks, and the end-to-end scripts of milestones 5–10
(website proxy → Django) were run after each milestone.

## 6. Load test

`backend/scripts/loadtest.py` (thread-based; Locust is included as `scripts/locustfile.py` but its gevent
library was blocked by this machine's Windows Application Control policy). Mix: 60 % visitors on cached public
pages, 40 % signed-in learners on the API (dashboard, lesson, answer checking, revision, phrases).

| users | req/s | errors | public pages p95 | lesson detail p95 | answer check p95 | dashboard p95 |
|---|---|---|---|---|---|---|
| 30 | 13.4 | 0 | ≤ 36 ms | 120 ms | 70 ms | 56 ms |
| 100 (before fix) | 38.7 | **2 × HTTP 500** | ≤ 30 ms | 354 ms | 157 ms | 279 ms |
| 100 (after fix) | 39.2 | 0 | ≤ 31 ms | 232 ms | 86 ms | 152 ms |

The two errors were SQLite "database is locked" under concurrent answer writes. **Fixed** for SQLite
installs (WAL journal, immediate transactions, 20 s busy timeout). Production uses PostgreSQL, which does not
have this limitation.

These are development-machine numbers (single-process dev server, SQLite): they show the code has no
pathological queries and the website cache works, not production capacity. Repeat against staging with
gunicorn + PostgreSQL + Redis before launch (milestone 13).

## Open items

- ZAP baseline scan and load test on staging (PostgreSQL, Redis, gunicorn, nginx)
- A script-src CSP with per-request nonces (Next.js middleware) — currently only the baseline CSP above
- `SECURE_HSTS_PRELOAD` once the final domain is stable
- Rotate the ElevenLabs key that was pasted in chat during development
