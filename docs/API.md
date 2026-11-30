# API v1

One REST API for the website and the Android app. The full, always-current contract is the OpenAPI file
[api/openapi.yaml](api/openapi.yaml) (generated from the code; 82 paths). Interactive docs:
`/api/v1/docs/` (Swagger UI) and `/api/v1/schema/` — public in development, staff-only when `DEBUG` is off.

## Base URL and clients

| Client | How it calls the API | Auth |
|---|---|---|
| Android app | `https://<domain>/api/v1/...` directly | `Authorization: Bearer <access>`; refresh via `POST /api/v1/auth/refresh/` |
| Website (browser) | `/api/backend/<path>` on the Next.js server, which forwards to `/api/v1/<path>` | httpOnly cookies set by `/api/auth/login|register|google|otp` (tokens never reach JavaScript) |

Access tokens last 30 minutes (configurable), refresh tokens 7 days; refresh tokens rotate and the old one
is blacklisted, so a client must store the new refresh token from every refresh response.

## Conventions

- **Trailing slashes** on every path (`/api/v1/lessons/12/`).
- **Lists** are paginated: `{"count", "next", "previous", "results"}`, `?page=` and `?page_size=` (max 200).
  Small fixed collections (courses, units, chapters, books, culture topics, exams) are returned as plain arrays.
- **Filtering / search**: `?field=value` as listed per endpoint in the schema; `?search=` where supported.
- **Language**: `Accept-Language: bn|en|ar` or `?lang=`; localized fields (`title`, `description`,
  `explanation`, block `title`/`body`) fall back to Bengali. `*_bn` fields are always present.
  `available_languages` lists the languages a lesson's *text* fully exists in (a translated title alone
  does not count); blocks report their own `body_language`.
- **Caching**: GET responses carry an `ETag`; send `If-None-Match` to get `304 Not Modified` (useful for the
  mobile offline lesson cache).
- **Rate limits** (per IP or user, shared through Redis): auth 10/min, verification codes 5/min, AI 20/min and
  a daily AI message cap, YouTube search 30/min, data export 5/hour. Exceeding one returns 429.

## Errors

Every error has the same shape:

```json
{"error": {"code": "validation_error", "message": "Invalid input.",
           "message_bn": "ইমেইল অথবা মোবাইল নম্বর দিন।",
           "fields": {"email": ["ইমেইল অথবা মোবাইল নম্বর দিন।"]}}}
```

- `code` is stable — use it in client logic. `message_bn` is safe to show to learners.
- `fields` only appears for `validation_error`; `retry_after` (seconds) for `throttled`.

| code | HTTP | meaning |
|---|---|---|
| `validation_error` | 400 | see `fields` |
| `invalid_code` | 400 | verification / reset / OTP code wrong or expired |
| `invalid_credentials` | 401 | login failed (same message whether or not the account exists) |
| `not_authenticated` / `authentication_failed` | 401 | missing / expired token |
| `permission_denied`, `role_change_forbidden` | 403 | not allowed |
| `not_found` | 404 | missing or not visible to this user |
| `not_enough_questions` | 409 | weekly exam cannot be generated yet |
| `throttled`, `rate_limited` | 429 | slow down (`retry_after`) |
| `ai_provider_error` | 4xx/5xx | AI teacher unavailable (`retryable` tells whether to retry) |
| `sms_unavailable`, `youtube_not_configured`, `google_disabled` | 503 | feature not configured on this server |
| `youtube_unavailable`, `backend_unreachable` | 502 | upstream service failed |
| `server_error` | 500 | logged on the server |

## Groups

| Prefix | Purpose |
|---|---|
| `auth/` | register, login, refresh, logout, google, otp, verify (email/phone), password forgot/reset/change |
| `users/me/` | account (`GET/PATCH`), `export/` (JSON download), `delete/` |
| `profiles/me/` | learning profile, `photo/` (private image) |
| `courses/`, `units/`, `chapters/`, `lessons/` | curriculum tree; lesson detail has `blocks` (typed lesson body: text, grammar, tip, vocabulary, expressions, dialogue, audio, exercise, revision); learners can add private textbook-reference lessons (optionally from a verified `toc_entry`) |
| `lesson-blocks/` | compose lessons from blocks (content roles write) |
| `books/`, `books/editions/` (+ `{id}/verify-toc/`), `books/volumes/`, `books/toc/`, `books/page-uploads/` | textbook metadata, tables of contents typed from the printed editions (`?verified=true`), private page images |
| `vocabulary/`, `vocabulary/saved/` | words with translations and audio; spaced-repetition review (`due/`, `{id}/review/`) |
| `saudi/expressions/`, `saudi/dialogues/` | Saudi phrases (filter `situation`, `register`, `region`, `variant_of`; main phrases list their published regional `variants`) and dialogues |
| `culture/topics/`, `culture/topics/{slug}/mark-checked/` | customs and legal topics; legal ones carry `review_status` (unverified / verified / review_due), `source_checked_on`, `review_due_on`; content roles record source checks |
| `exercises/`, `exercises/questions/{id}/check/` | practice with instant Bengali feedback; answer keys never leave the server |
| `exams/`, `exams/weekly/`, `exams/{id}/start/`, `exams/attempts/{id}/submit/` | examinations |
| `revision/` | today's revision: wrongly answered questions due again (spaced 1/2/4/8/16 days), due saved words, weak topics |
| `progress/` | dashboard, goals, activity, lesson progress, notes, monthly report, weak topics |
| `videos/` | library, YouTube search (official API), progress, transcript word lists |
| `ai/` | AI teacher conversations in 7 modes (`{id}/send/`), provider status, `usage/` (today's allowance) |
| `audio/transcribe/`, `audio/jobs/` | server speech-to-text fallback; text-to-speech queue (content roles) |
| `public/` | **no login**: `courses/`, `courses/{slug}/` (outline), `lessons/{id}/`, `saudi/expressions/`, `culture/topics/`, `culture/topics/{slug}/` — published shared content only, no progress or answer keys, `Cache-Control: public`; used by the website's SEO pages and the app's guest mode. Each item says which languages its text really exists in (`available_languages`, `explanation_language`) |
| `notifications/devices/`, `app/version/` | push-token registration for the Android app; minimum / latest app version (public) |
| `subscriptions/` | plans (public), `me/` (status, entitlements), `google-play/verify/`, `google-play/rtdn/` (Pub/Sub push) |
| `cms/` | content panel: dashboard, review queue, transitions, preview, history (teachers and content roles) |
| `admin/` | administration (admins only): user roles, `ai-usage/` (daily calls, tokens, estimated cost) |

Learners only ever see published content; content roles also see drafts.

## Keeping clients in sync

```bash
cd backend && python manage.py spectacular --file ../docs/api/openapi.yaml --validate   # must report 0/0
cd apps/web && npm run api:types && npx tsc --noEmit
```

`apps/web/src/lib/api-contract.ts` makes `tsc` fail when a response no longer fits the types the UI relies on.
The Android app generates its types from the same `docs/api/openapi.yaml`.
