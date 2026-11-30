# AI teacher and audio engine

## AI teacher

All AI calls go through the Django backend (`ai_teacher/`); the API key never reaches a browser or the app.

**Modes** (`AIConversation.mode`): `free` (ask anything), `lesson` (teach one lesson step by step), `quiz`
(one question at a time), `roleplay` (Saudi scenarios: taxi, shop, restaurant, manager, customer, colleague,
clinic, directions, neighbour), `grammar` (correct the learner's Arabic and explain in Bengali),
`pronunciation` (coach for sounds that are hard for Bengali speakers; works with speech transcripts),
`review` (revises the learner's recent wrong answers, weak topics and saved words).

**Model and fallback.** `AI_MODEL` (default `claude-opus-5-5`, adaptive thinking, effort `AI_EFFORT`).
If the primary model is overloaded or the API returns a server error after the SDK's own retries, the turn
is retried once on `AI_FALLBACK_MODEL` (default `claude-sonnet-5-5`; empty = no fallback). Rate limits (429)
are not retried on the fallback. With `AI_SERVER_FALLBACKS=1` the API itself re-runs a turn declined by a
safety classifier on a suitable model. Without `ANTHROPIC_API_KEY` a mock teacher answers and the UI says so.

**Usage ledger.** Every provider call writes an `AIUsage` row: user, model, status (`ok` / `refused` /
`error`), input / output / cache-read / cache-write tokens, latency, whether the fallback answered, and an
estimated cost from `AI_PRICES` (USD per million tokens; override with `AI_PRICES_JSON` when prices change —
the Anthropic invoice is authoritative). Admins see daily totals at `GET /api/v1/admin/ai-usage/?days=30`
and individual rows in the Django admin.

**Quotas** (checked before anything is spent):

| | free | premium (`premium_student`, content roles) |
|---|---|---|
| messages per day | `AI_DAILY_MESSAGES_FREE` (30) | `AI_DAILY_MESSAGES_PREMIUM` (200) |
| estimated cost per day | `AI_DAILY_COST_USD_FREE` ($0.50) | `AI_DAILY_COST_USD_PREMIUM` ($3.00) |

The whole site stops at `AI_MONTHLY_BUDGET_USD` per calendar month (0 = no cap). Errors: `ai_daily_limit`
(429), `ai_budget_exhausted` (503), `ai_provider_error` (with `retryable`). Learners see their allowance at
`GET /api/v1/ai/usage/`. There is also a per-minute throttle (`THROTTLE_AI`).

## Audio engine

**Storage.** Pronunciation audio uses the `audio` storage, everything else (learners' book pages, profile
photos) the private `default` storage. `MEDIA_STORAGE=local` keeps files under `MEDIA_ROOT` (Nginx serves
`/media/audio/` only). `MEDIA_STORAGE=s3` uses any S3-compatible store: private files get signed URLs that
expire after 10 minutes and are still served through the authenticated API; audio is public, cacheable for
7 days and can sit behind a CDN domain (`S3_AUDIO_DOMAIN`). Moving existing files: copy `media/audio/` to
`public/audio/` in the bucket and `media/` private folders to `private/`.

**Text-to-speech queue.** Saving a new or changed word / phrase queues a `TTSJob` (`TTS_AUTO_ENQUEUE`);
`manage.py enqueue_audio` queues everything that has no audio yet. Nothing is spent until the worker runs:

```bash
*/5 * * * * cd /home/arabic/current/backend && .venv/bin/python manage.py run_tts_jobs --limit 50 --budget 3000
```

Temporary provider errors are retried after 5, then 10 minutes, and the job fails after 3 attempts;
permanent errors (e.g. a voice that needs a paid plan) fail at once and can be re-queued from the API
(`POST /api/v1/audio/jobs/enqueue/`, content roles) or the admin. When a text changes, its new recording
replaces the old one. Licence fields (free plan = non-commercial with attribution) are stored on every file.

**Speech-to-text.** The app first uses the browser's speech recognition. Where a browser has none (Firefox,
many Android web views) it records the learner and posts the recording to `POST /api/v1/audio/transcribe/`,
which tries each provider in `STT_PROVIDERS` in turn (currently ElevenLabs Scribe; ≤ `STT_MAX_UPLOAD_MB`,
`THROTTLE_STT`). If none works the learner is told to use Chrome or type the answer. Server STT is off by
default: the current ElevenLabs key only has the text-to-speech permission (a live test returned 401).
