# Arabic Learning Academy — Production Architecture (for review)

Status: **proposal, awaiting review**. Nothing described here as "new" has been built yet.
Date: 2026-11-29. Scope: public multilingual website, Android app (Expo), shared Django API, CMS,
subscriptions.

---

## A. Existing project analysis

The workspace already contains a working single-learner application built in the previous session
(details in [ARCHITECTURE.md](ARCHITECTURE.md)). It is the starting point; the plan below **evolves it
rather than replacing it**.

### What exists and works (verified by execution)

| Layer | Contents | Verification |
|---|---|---|
| Django 5.2 + DRF API (`backend/`) | 6 apps, 28 models, 6 migrations: `accounts` (User, LearningProfile), `curriculum` (Book, BookVolume, Course, Module, Lesson, Vocabulary, ArabicExpression, AudioResource, LessonPageUpload, CulturalTopic), `assessment` (Exercise, Question, Answer, Exam, ExamAttempt, QuestionResponse), `progress` (LearningProgress, DailyGoal, LearningStreak, SavedWord, LearningNote), `videos` (VideoResource, VideoProgress, VideoWord), `ai_teacher` (AIConversation, AIMessage) | 61 automated tests pass |
| Auth | SimpleJWT, rotation + blacklist, throttled login/register | tests |
| Grading | Server-side, harakat-insensitive Arabic normalisation, answer keys never sent to clients | tests + E2E |
| AI teacher | Provider layer (Anthropic `claude-opus-5-5` + mock), Bengali-first rules, learner memory, daily cap, refusal fallback | mock tests + offline SDK request check; **never run against the live API** |
| Next.js 16 website (`frontend/`) | 26 routes, student-only (behind login), Bengali UI, RTL Arabic blocks, httpOnly-cookie BFF proxy | `tsc`, `eslint`, `next build`, scripted E2E |
| Content | 49 original lessons, 235 words, 78 Saudi expressions, 465 questions, 13 culture topics (seed command) | seed idempotency check |
| Deployment | Nginx vhost, systemd units, backup script, docs | written, **not deployed** |

### Gaps against the new requirements

| Requirement | Current state | Gap |
|---|---|---|
| Public SEO website | All pages require login, client-rendered | Public SSR pages, i18n routes, sitemap, hreflang, structured data |
| Multilingual (bn/ar/en) | Bengali UI hard-coded, `*_bn` columns | Language model, translation tables, UI i18n, Arabic RTL layout |
| Course → Unit → Chapter → Lesson | Course → Module → Lesson | Restructure hierarchy (data migration) |
| Roles & RBAC | `is_staff` only | 6 roles, permission matrix, admin APIs |
| Auth extras | Username + password | Email/phone registration, email verification, password reset, OTP, Google Sign-in, profile photo |
| Android app | None | Entire Expo app |
| CMS / admin dashboard | Django admin only | Drafts → review → publish workflow, 22 admin modules, audit log |
| Subscriptions | None | Plans, entitlements, payment abstraction (disabled) |
| Redis / Celery | None | Caching, background jobs, scheduled tasks |
| Object storage | Local disk | S3-compatible storage + CDN |
| API versioning / OpenAPI | `/api/...`, no schema | `/api/v1/`, drf-spectacular |
| Content not hard-coded | Starter content lives in Python seed files | Move to importable data files + CMS editing |
| Privacy | — | Account deletion, data export, privacy policy, ToS |
| Achievements, calendar, charts | Streak + weekly bars only | Achievement engine, calendar, charts |

### Local environment constraints (found during inspection)

| Tool | Status | Impact |
|---|---|---|
| Node 26, Python 3.12 | present | OK |
| PostgreSQL, Redis, Docker | **missing** | Tests currently run on SQLite; Redis/Celery cannot run locally until installed |
| Java JDK, Android SDK, adb, Expo CLI | **missing** | No local Android build/emulator; use EAS cloud builds or install the SDK |
| git | installed, but the project is **not a repository** | No history to roll back refactors — recommend `git init` first |
| Ports 3000 / 8000 | used by another local project | Dev servers for this project use 3100 / 8100 |

---

## B. Proposed production architecture

```mermaid
flowchart LR
  subgraph Clients
    W[Website<br/>Next.js SSR/ISR]
    M[Android app<br/>Expo / React Native]
  end
  subgraph VPS["Linux VPS (CloudPanel)"]
    N[Nginx + HTTPS]
    NX[Next.js server]
    G[Gunicorn — Django API /api/v1]
    C[Celery worker]
    B[Celery beat]
    R[(Redis<br/>cache + broker)]
    P[(PostgreSQL)]
  end
  S3[(S3-compatible object storage<br/>+ CDN)]
  EXT[External: Claude API · YouTube Data API ·<br/>Google OAuth · Email · SMS OTP · FCM/Expo Push ·<br/>TTS provider · Payment provider]

  W --> N --> NX --> G
  M -->|HTTPS + Bearer JWT| N --> G
  G --> P & R
  C --> P & R & S3 & EXT
  B --> R
  G --> S3
  G --> EXT
  W & M -->|media| S3
```

**Principles**

1. **Modular monolith.** One Django project, one PostgreSQL database, apps with clear boundaries. Website and
   Android use the *same* `/api/v1/` — no separate learning data.
2. **Two auth transports, one identity.** Website: existing BFF (tokens in httpOnly cookies, Next.js proxies).
   Android: Bearer JWT stored in Android Keystore via `expo-secure-store`. Same user, same progress.
3. **Content is data.** All course content lives in the database, edited in the CMS, versioned through a
   publishing workflow. Starter content ships as import files, clearly labelled as original, not textbook text.
4. **Interface language ≠ learning content.** UI strings live in the frontend/mobile message catalogues
   (`bn`, `en`, `ar`). Learning content translations live in the database (`*Translation` tables).
5. **Entitlements on the server.** Free/premium is checked in the API on every gated request; clients only hide UI.
6. **Payment disabled by default** behind a feature flag and provider abstraction.
7. **Honest speech features.** The AI only comments on pronunciation when audio was actually processed
   (speech-to-text transcript or a scoring service); otherwise it says it only saw text. Manual practice
   (listen → record → compare) always works without speech services.

### Key technology choices

| Concern | Choice | Reason |
|---|---|---|
| Web i18n | Next.js built-in pattern (typed dictionaries, `[locale]` root layout, `next/root-params`), locale-prefixed routes `/bn`, `/en`, `/ar` | SSR + hreflang + per-locale metadata; `dir="rtl"` on `<html>` for `ar`. Chosen over `next-intl` during milestone 5: no extra dependency, same result for a 3-locale site |
| Public pages | Server Components + ISR, revalidated by a webhook when content is published | Fast, SEO-friendly, low server load |
| OpenAPI | drf-spectacular → generated TypeScript types in `packages/shared` | One contract for web and mobile |
| Background jobs | Celery + Redis | Email/SMS, TTS generation, push reminders, data export, account purge, AI usage roll-ups |
| Media | `django-storages` (S3 API: Cloudflare R2 / Backblaze B2 / DO Spaces) + CDN, signed URLs for premium/private files | CDN-ready, cheap egress for Saudi/Bangladesh |
| Mobile data | TanStack Query + `expo-sqlite` lesson cache + `expo-file-system` audio cache, offline progress queue with idempotency keys | Offline lessons, safe sync |
| Mobile audio | `expo-audio` (playback, speed, recording), `expo-speech` (device TTS) | Native, no WebView |
| Push | Expo Push Service → FCM | Single API for Android |
| Android build | EAS Build → AAB for Google Play; EAS Update for JS-only fixes; force-update check endpoint | No local SDK required |
| Admin UI | Custom admin area in the Next.js app (`/[locale]/admin`) on `/api/v1/admin/`; Django admin kept for superusers only | Content workflow, RBAC, reuses design system |
| Errors/monitoring | Sentry (backend, web, mobile), uptime monitor, structured JSON logs | Production visibility |

---

## C. Folder structure (owner's layout, adopted 2026-11-29)

```
arabic-learning-academy/
├── apps/
│   ├── web/                  Next.js website          ← current frontend/ (moved)
│   └── mobile/               React Native / Expo app  ← new
├── backend/
│   ├── config/               settings (base/dev/prod/test), urls, celery, wsgi
│   ├── core/                 (kept, see note 1) Language, base models, soft delete/publishing,
│   │                         permissions, error format, AuditLog, site pages/blog/teachers/contact
│   ├── accounts/             User, UserProfile, UserRole, verification, OTP, Google, deletion/export
│   ├── courses/              Course(+Translation), Unit, Chapter, Lesson(+Translation), lesson blocks
│   ├── textbooks/            Book, BookEdition, BookVolume, verified TOC, private page uploads
│   ├── vocabulary/           Vocabulary(+Translation), SavedVocabulary, spaced repetition
│   ├── saudi_arabic/         Expression(+Translation, region), Dialogue, DialogueLine
│   ├── culture/              CulturalTopic(+Translation), legal sources + review dates
│   ├── ai_teacher/           AIConversation, AIMessage, AIUsage, provider config, 7 modes
│   ├── audio/                AudioResource, object storage, TTS/STT services
│   ├── youtube/              VideoResource, playlists, progress, history, transcript words
│   ├── examinations/         Exercise, Question, Answer, Exam, ExamAttempt, QuestionResponse, grading
│   ├── progress/             LearningProgress, DailyGoal, LearningStreak, Achievement, notes, sync
│   ├── subscriptions/        Plan, Subscription, Payment, Entitlement, provider adapters (disabled)
│   └── notifications/        Notification, DeviceToken, push/email channels
├── infrastructure/
│   ├── nginx/                vhost config                       ← current deploy/nginx.conf
│   ├── docker/               docker-compose for local PostgreSQL + Redis (+ optional full stack)
│   └── deployment/           systemd units, backup/restore, release/rollback scripts ← current deploy/
├── docs/
│   ├── ARCHITECTURE.md       merged with this proposal
│   ├── DATABASE.md           ERD + model notes (section D)
│   ├── API.md                API spec (section E)
│   └── DEPLOYMENT.md
├── .env.example              single template with backend / web / mobile sections
└── README.md
```

### Where the existing code goes

| Today | Moves to |
|---|---|
| `frontend/` | `apps/web/` |
| `deploy/nginx.conf` | `infrastructure/nginx/` |
| `deploy/*.service`, `deploy/backup.sh` | `infrastructure/deployment/` |
| `curriculum`: Course, Module, Lesson | `courses` (Module becomes Unit + Chapter) |
| `curriculum`: Book, BookVolume, LessonPageUpload | `textbooks` |
| `curriculum`: Vocabulary · `progress`: SavedWord | `vocabulary` (SavedWord → SavedVocabulary) |
| `curriculum`: ArabicExpression | `saudi_arabic` (→ Expression) |
| `curriculum`: CulturalTopic | `culture` |
| `curriculum`: AudioResource | `audio` |
| `videos` | `youtube` |
| `assessment` | `examinations` |
| `accounts`, `progress`, `ai_teacher`, `core` | same names, extended |
| `curriculum/seed/*.py` starter content | data files imported by a management command (no content in code) |
| `backend/.env.example`, `frontend/.env.example` | root `.env.example` |

### Notes

1. **`core/` stays** although it is not in the outline: Language, AuditLog, shared base models, permissions
   and the error format are used by every app. Public site content (blog, static pages, teachers, contact)
   also lives here so the outline does not need a separate app.
2. **No separate admin app:** each app exposes its own admin endpoints, mounted together under
   `/api/v1/admin/`.
3. **Shared TypeScript API types** (generated from OpenAPI) are generated into `apps/web` and `apps/mobile`
   from the same schema; a `packages/shared` workspace can be added later if duplication grows.
4. **Moving models between Django apps.** The current database only holds starter content and test
   accounts, so the cleanest path is fresh initial migrations for the new apps followed by re-importing the
   starter content. This drops the local development database (including the `student` test account, which
   would be recreated). The alternative — preserving rows through `SeparateDatabaseAndState` migrations — is
   possible but adds complexity with no real data to protect. **Needs owner approval.**

---

## D. Database ERD

Conventions: every content table has `created_at`, `updated_at`; content tables also have
`status` (`draft` → `in_review` → `published` → `archived`), `published_at`, `deleted_at` (soft delete),
`created_by`, `updated_by`. Unique constraints on slugs and `(parent, order)`.

```mermaid
erDiagram
  User ||--|| UserProfile : has
  User ||--o{ UserRole : has
  Language ||--o{ UserProfile : "interface / native"

  Course ||--o{ CourseTranslation : ""
  Language ||--o{ CourseTranslation : ""
  Book ||--o{ BookEdition : ""
  BookEdition ||--o{ BookVolume : ""
  Course }o--o| BookEdition : "based on"
  Course ||--o{ Unit : ""
  Unit ||--o{ Chapter : ""
  Chapter }o--o| BookVolume : "textbook reference"
  Chapter ||--o{ Lesson : ""
  Lesson ||--o{ LessonTranslation : ""
  Lesson ||--o{ LessonBlock : "vocab/grammar/dialogue/revision blocks"
  Lesson ||--o{ Vocabulary : ""
  Vocabulary ||--o{ VocabularyTranslation : ""
  Lesson ||--o{ Expression : ""
  Expression ||--o{ ExpressionTranslation : ""
  Lesson ||--o{ Dialogue : ""
  Dialogue ||--o{ DialogueLine : ""
  AudioResource }o--o| Vocabulary : ""
  AudioResource }o--o| Expression : ""
  AudioResource }o--o| DialogueLine : ""

  Lesson ||--o{ Exercise : ""
  Exercise ||--o{ Question : ""
  Question ||--o{ Answer : ""
  Exam }o--o{ Question : ""
  User ||--o{ ExamAttempt : ""
  ExamAttempt ||--o{ QuestionResponse : ""

  User ||--o{ LearningProgress : ""
  Lesson ||--o{ LearningProgress : ""
  User ||--o{ DailyGoal : ""
  User ||--|| LearningStreak : ""
  User ||--o{ UserAchievement : ""
  Achievement ||--o{ UserAchievement : ""
  User ||--o{ SavedVocabulary : ""
  Vocabulary ||--o{ SavedVocabulary : ""
  User ||--o{ LearningNote : ""

  User ||--o{ AIConversation : ""
  AIConversation ||--o{ AIMessage : ""
  User ||--o{ AIUsage : "tokens + cost per day"

  VideoResource ||--o{ VideoProgress : ""
  CulturalTopic ||--o{ CulturalTopicTranslation : ""

  Plan ||--o{ Subscription : ""
  User ||--o{ Subscription : ""
  Subscription ||--o{ Payment : ""
  User ||--o{ Notification : ""
  User ||--o{ DeviceToken : ""
  User ||--o{ AuditLog : "actor"
```

### Model notes

| Model | Key fields / rules |
|---|---|
| `Language` | `code` (bn/ar/en, unique), `name_native`, `direction` (ltr/rtl), `is_active`, `is_ui`, `is_content` |
| `UserRole` | `role` ∈ super_admin, admin, content_manager, teacher, student, premium_student; unique `(user, role)`. `premium_student` is **managed automatically from the active Subscription** to avoid drift |
| `UserProfile` | photo (validated image, stored in object storage), interface_language, native_language, country, phone (E.164, unique, verified flag), level, goals, address_form, preferences |
| `BookEdition` | publisher, year, ISBN, `toc_verified_by`, `toc_verified_at`. Chapters referencing a book carry `source_page_range` and `verified` flags. **Chapter names/sequence are entered by an admin from the physical edition; nothing is invented.** |
| `Lesson` / `LessonBlock` | lesson body is a list of typed blocks (vocabulary, grammar, dialogue, audio, exercise, revision) so admins compose lessons without code |
| `*Translation` | unique `(parent, language)`; `pronunciation` stored per language script (Bengali script for bn, Latin transliteration for en) |
| `Expression` | + `region` (najdi, hijazi, eastern, southern, general), `register` (fusha/saudi/both), `usage_context` |
| `QuestionResponse` | indexed `(user, created_at)`, feeds weakness analysis and spaced repetition |
| `LearningProgress` & sync | client events carry `client_event_id` (UUID, unique) so offline mobile replays are idempotent |
| `AIUsage` | user, date, provider, model, input/output tokens, estimated cost; daily/monthly quotas from the plan |
| `Subscription` | plan, status (trialing/active/past_due/cancelled/expired), period start/end, provider, provider_ref; one active per user (partial unique index) |
| `AuditLog` | actor, action, object type/id, before/after diff (JSON), IP, user agent; append-only |

### Migration strategy

Current data is starter content plus test accounts, but migrations are still done properly:

1. **Expand:** add new tables (Language, translations, Unit/Chapter, roles…) alongside existing ones.
2. **Data migration:** `Module` → `Unit` (one `Chapter` per old module), copy `*_bn` / `*_en` columns into
   translation rows, `is_staff` → `UserRole`.
3. **Switch** code to the new structure; keep old columns read-only for one release.
4. **Contract:** drop old columns in a later migration after verification.
Every migration is tested on a copy of the database (PostgreSQL) before production.

---

## E. API architecture

Base `/api/v1/`. JSON. OpenAPI 3 at `/api/v1/schema/`, Swagger UI at `/api/v1/docs/` (staff-only in production).

**Conventions**
- Success: the resource itself; lists use `{count, next, previous, results}` (page-number pagination, `page_size` ≤ 100).
- Errors: `{"error": {"code": "validation_error", "message": "...", "message_bn": "...", "fields": {...}}}`.
- Localisation: `Accept-Language: bn|en|ar` selects translations and error messages.
- Auth: `Authorization: Bearer <access>` (mobile) or BFF cookies (web). Access 15 min, refresh 30 days, rotated and blacklisted.
- Mobile caching: `ETag` / `If-None-Match` on lesson payloads; `?updated_since=` for incremental sync.
- Rate limits per scope (anon, auth, otp, ai, search) via Redis.

| Group | Main endpoints | Access |
|---|---|---|
| `/auth/` | register (email or phone), login, refresh, logout, verify-email, resend-verification, otp/request, otp/verify, password/forgot, password/reset, google | public / throttled |
| `/users/` | me, me/delete (grace period), me/export (async), sessions | authenticated |
| `/profiles/` | me (GET/PATCH), me/photo | authenticated |
| `/courses/` | list, detail (units → chapters → lessons), enroll | public read (published), progress fields when signed in |
| `/books/` | list, editions, volumes, table of contents | public read |
| `/lessons/` | detail (blocks, translations), complete, notes | free lessons public/registered; premium gated |
| `/vocabulary/` | search, saved (CRUD), review queue (spaced repetition), review | authenticated |
| `/audio/` | metadata, signed URL, TTS request (staff) | per entitlement |
| `/videos/` | library, search (YouTube API proxy), playlists, progress, favourites, history | authenticated |
| `/exercises/` | detail, questions/{id}/check, finish | authenticated |
| `/exams/` | list, weekly, start, attempts/{id}/submit, history, weakness report | authenticated |
| `/progress/` | dashboard, goals (daily/weekly/monthly), activity, sync (batched offline events), calendar, achievements, reports | authenticated |
| `/ai/` | conversations (CRUD), send, modes, usage | authenticated, quota by plan |
| `/culture/` | topics, detail | public read |
| `/subscriptions/` | plans, me, checkout (feature-flagged), webhook/{provider}, verify (Play Billing) | mixed |
| `/notifications/` | list, mark-read, devices (register push token), preferences | authenticated |
| `/site/` | pages, blog, teachers, contact, app-version | public |
| `/admin/` | users, roles, courses/units/chapters/lessons (draft/review/publish), media upload, exams, culture, AI config, plans, payments, notifications broadcast, reports, settings, audit-logs | role-based only |

**RBAC (excerpt)**

| Capability | Super admin | Admin | Content manager | Teacher | Student | Premium |
|---|:-:|:-:|:-:|:-:|:-:|:-:|
| Manage users & roles | ✓ | ✓ (not super admins) | | | | |
| Create/edit content (draft) | ✓ | ✓ | ✓ | ✓ (own courses) | | |
| Approve & publish | ✓ | ✓ | ✓ | | | |
| AI provider config, plans, payments | ✓ | ✓ | | | | |
| Audit log | ✓ | ✓ (read) | | | | |
| Learn free content / premium content | ✓/✓ | ✓/✓ | ✓/✓ | ✓/✓ | ✓/✗ | ✓/✓ |

Admin endpoints live under a separate router with a mandatory role permission class — students receive 403
on every `/admin/` route (covered by automated tests).

---

## F. Security plan

| Area | Measures |
|---|---|
| Transport | HTTPS only, HSTS, secure + httpOnly + SameSite cookies on web |
| Tokens | Short access tokens, rotating refresh tokens with blacklist, logout everywhere, Keystore storage on Android, no tokens in web JS |
| Passwords | Django PBKDF2 (Argon2 optional), validators, breach-style common-password check, throttled login/reset/OTP |
| Verification | Signed, expiring email tokens; OTP codes hashed, 5-attempt limit, 10-minute expiry |
| Google Sign-in | Server-side ID-token verification (audience + issuer checks) |
| Authorisation | Role permission classes on every view, object-level ownership, queryset scoping; tests that students cannot reach admin APIs |
| Input & files | DRF validation everywhere; uploads checked by extension, MIME sniffing and size; images re-encoded; private files via signed URLs only |
| Web | CSRF for cookie flows, strict CORS allow-list, CSP, X-Frame-Options, React escaping; Markdown rendered without raw HTML |
| Data | ORM only (no raw SQL with user input), PostgreSQL least-privilege user, encrypted off-site backups |
| Secrets | Environment files outside git (`chmod 600`), CI secrets store, AI/payment keys only on the backend |
| AI | Per-user rate limits and daily/monthly quotas, cost ledger with alerts, system prompt held server-side, user content treated as data, provider fallback config |
| Audit | AuditLog for admin/content/role/payment actions and logins |
| Privacy | Account deletion (30-day grace, then anonymisation by Celery), JSON data export, privacy policy and terms pages, consent for notifications, minimal data collection. **Policies must be reviewed by a lawyer** (Saudi PDPL, Bangladesh, GDPR for EU visitors) |
| Supply chain | `pip-audit`, `npm audit`, Dependabot, pinned versions |
| Checks | `manage.py check --deploy`, bandit, OWASP ZAP baseline scan in CI |

---

## G. Development milestones

Each milestone ends with executed tests and a short report; nothing is reported as done without running it.

| # | Milestone | Builds on existing | Acceptance (executed) |
|---|---|---|---|
| 0 | Repository & tooling: `git init`, owner's folder layout, backend app split, Docker services for PostgreSQL + Redis, root `.env.example`; later: CI skeleton, settings split | — | **Partly done (2026-11-29):** layout + app split done, 61 tests pass on SQLite, E2E unchanged. **Open:** tests on PostgreSQL (waiting for Docker Desktop), CI, settings split |
| 1 | Architecture docs (this file) + OpenAPI skeleton | — | Review approval |
| 2 | Accounts v2: roles, profile, email/phone, verification, reset, OTP, Google, deletion/export | `accounts` | **Done (2026-11-29):** 26 new tests, 100 backend tests pass, 15-step account E2E. **Pending owner input:** email provider (SMTP), SMS provider (+966/+880), Google OAuth client IDs; Google button and OTP-login UI follow once configured |
| 3 | Data model v2: Language, translations, Unit/Chapter, BookEdition, Dialogue, soft delete, publishing, AuditLog + data migrations | `curriculum`, `core` | **Done (2026-11-29) on SQLite:** data migration verified on the dev DB (49/49 lessons), 113 backend tests, 21-step E2E. **Open:** run migrations on a PostgreSQL copy (needs Docker), automated migration tests |
| 4 | API v1 + OpenAPI, error format, caching, generated TS client | all apps | **Done (2026-11-29):** schema 0 errors / 0 warnings (82 paths), 9 contract tests, 122 backend tests, TS contract check (21 response types), 21-step + 15-step E2E, upload / private file / ETag / Accept-Language via the web proxy. **Open:** Redis-backed throttling verified only after Docker is installed; mobile client generation in milestone 9 |
| 5 | Website: i18n, public SSR pages, SEO (sitemap, hreflang, OG, JSON-LD), student area migrated | `frontend` | **Done (2026-11-29):** public API `/api/v1/public/` (8 tests), `/bn` `/en` `/ar` ISR pages (home, courses, course, lesson, Saudi phrases, culture, about), lang/dir per locale, canonical + hreflang (untranslated content canonicalised to Bengali), Open Graph, JSON-LD (WebSite, Course, LearningResource, Article, BreadcrumbList), sitemap.xml, robots.txt, publish → revalidate hook; 39-check HTML test, both E2E suites, 130 backend tests. **Open:** browser tests (Playwright) and Lighthouse not run (no browser installed here); student area UI stays Bengali-only; English/Arabic *content* translations do not exist yet (pages say so); OG images not made |
| 6 | Learning engine: lesson blocks, textbook TOC tooling, revision, starter content moved to import files | `curriculum`, `assessment` | **Done (2026-11-29):** 49 lessons migrated to 175 typed blocks (text preserved exactly, migration reversible, checked on a DB copy first); TOC CSV template/import/validation + verify-toc (any edit withdraws verification); Leitner revision of wrongly answered questions; starter content in `backend/content/starter/*.json` with import/export (round trip identical in tests), Python seed files removed. 20 new tests, 150 backend tests, 8-step M6 E2E + earlier suites, 39 public-site checks. **Open:** no real TOC entered yet (needs the printed editions); block editing UI is the Django admin until the CMS (milestone 10); `audio` blocks are not carried in content files. See docs/CONTENT.md |
| 7 | Saudi dialect (regions, 14 categories, dialogues) + culture (legal review dates) | existing content | **Done (2026-11-29):** regional variants (`variant_of`, rules enforced in model, API, import and checks; Najdi وش لونك linked, Hijazi/Najdi forms added), one Saudi dialogue per situation (14, as dialogue blocks), `validate_content` (scripts, forms, examples, variants, dialogues, official legal sources, situation coverage), legal review interval + `review_status` + mark-checked API/admin + `culture_review_due` cron command. 17 new tests (starter content passes all checks), 167 backend tests, M7 E2E, earlier suites. **Open:** the 14 dialogues and 7 regional forms are `in_review` until a native Saudi speaker checks them; the 3 legal topics are still unverified (needs a person to read the official pages) |
| 8 | AI teacher v2 (7 modes, usage ledger, quotas, fallback config) + audio engine (object storage, TTS jobs, STT with fallbacks) | `ai_teacher` | **Done (2026-11-29):** 7 modes (grammar, pronunciation, review added), AIUsage ledger with cost estimate, per-tier daily message/cost quotas + monthly site budget, fallback model on overload, admin usage report; S3-compatible storage (public audio / private uploads), TTSJob queue with auto-enqueue, budget, back-off, re-queue; server STT chain with browser fallback. 21 new tests, see docs/AI_AUDIO.md. **Open:** live Claude smoke test not run (no ANTHROPIC_API_KEY on this machine); live ElevenLabs STT returned 401 (key lacks the permission) so server STT is off by default; S3 tested for configuration and URL signing only, not against a real bucket |
| 9 | Android app (all screens, offline cache, push, deep links, audio) | API v1 | **Done in code (2026-11-30):** `apps/mobile` (Expo SDK 58, Expo Router): login/register, home, courses, lesson blocks, practice, Saudi phrasebook, revision, AI teacher (7 modes), reminders; ETag offline cache, keystore tokens with rotation, push via Expo + `send_study_reminders`, deep links + assetlinks.json, forced-update check; backend PushDevice/PushMessage + typed dashboard. Verified: tsc, 23 Jest/RNTL tests, expo-doctor 20/20, Android JS bundle export, 5 backend tests. **Open:** EAS preview build (needs an Expo account) and Maestro flows on a device were not run; see docs/MOBILE.md |
| 10 | Admin dashboard & CMS (22 modules, draft→review→publish, preview) | Django admin | **Done (2026-11-30):** role-derived Django-admin permissions (teacher / content manager / admin / super admin; 37 admin modules), author vs publisher rules in the API and admin, workflow engine with audit-log history (submit, approve, publish, reject with note, archive, reopen), CMS API (dashboard, queue, lists, preview incl. unpublished parts, history) and the `/cms` content panel. 8 new tests, 12-step workflow E2E through the website (it found a real hole: lessons had their own permission check, now fixed with a regression test). See docs/CMS.md. **Open:** a richer in-panel editor (editing is in the Django admin) |
| 11 | Subscriptions (plans, entitlements, provider adapters, Play Billing verification) — disabled by flag | — | **Done, off by flag (2026-11-30):** Plan / Subscription / PaymentEvent, entitlements (premium_content, ai_plus; everything open while disabled), Google Play verification (subscriptionsv2.get, owner check, acknowledge) and RTDN (secret URL, dedup, revocation, linked tokens), manual grants in the admin, premium gating of lessons / exercises / public pages and the AI tier. 9 tests incl. flag on/off. **Open:** no plans/prices, no real Play Console test, no purchase UI in the app, no web payment provider (owner decisions); see docs/SUBSCRIPTIONS.md |
| 12 | Security, integration, performance testing (ZAP, pip-audit, Locust) | — | **Done (2026-11-30), report in docs/SECURITY_REPORT.md:** pip-audit 0, npm audit web 0 / mobile 20 moderate (build tooling, accepted), bandit (2 fixed), check --deploy, 47 HTTP security checks (found and fixed a stored-XSS in JSON-LD), load test 30/100 users (found and fixed SQLite locking 500s). **Not run here:** OWASP ZAP (no Java/Docker), Locust (gevent blocked by Windows policy; thread-based equivalent used), staging tests |
| 13 | Production deployment, monitoring, runbook, rollback drill, restore drill | `deploy/` | **Done as far as possible without a server (2026-11-30):** release-based `deploy.sh` (backup before migrate, health checks, automatic rollback), `rollback.sh`, verified `backup.sh` (PostgreSQL + SQLite, off-site via rclone), `restore.sh` (production guard), readiness endpoint, `ops_check` cron with admin e-mail, 503 noise filtered from error logs, logrotate, website-only env file, docs/RUNBOOK.md. Drills executed: rollback 10/10, restore (59 tables identical, 420/420 media). 4 new tests. **Open:** no staging/production server exists yet, so no real deploy, no PostgreSQL restore, no drills on Linux |

---

## H. Deployment architecture

| Component | How it runs on the CloudPanel VPS |
|---|---|
| Nginx + Let's Encrypt | Managed by CloudPanel (reverse-proxy site); extra location blocks for `/admin-django/`, `/static/` |
| Next.js | systemd (or PM2) on 127.0.0.1:3000, standalone build |
| Django | Gunicorn via systemd on 127.0.0.1:8000 |
| Celery worker / beat | Two systemd units |
| Redis | apt package, bound to 127.0.0.1, password set |
| PostgreSQL | **apt package installed separately** — CloudPanel's database manager handles MySQL/MariaDB, not PostgreSQL |
| Media | S3-compatible bucket + CDN; private objects via signed URLs |
| Docker | Not required in production (keeps CloudPanel simple); `docker-compose.dev.yml` offered for local PostgreSQL/Redis |
| Releases | GitHub Actions: test → build → upload to `releases/<timestamp>` → migrate → switch `current` symlink → reload services. **Rollback** = switch symlink back (migrations follow expand/contract so old code still runs) |
| Backups | Nightly `pg_dump` (encrypted, off-site), object storage versioning, documented restore script, monthly restore test |
| Monitoring | Sentry, uptime check on `/api/v1/health/`, Celery queue length alert, disk/CPU alerts, journald + logrotate |
| Android | EAS Build → signed AAB → Google Play internal testing → production; EAS Update for JS fixes; `/site/app-version` for forced updates |

Recommended VPS for launch: 4 vCPU, 8 GB RAM, 80 GB SSD, located near Saudi Arabia/Bangladesh users
(e.g. a Middle East or Mumbai region), plus a CDN for media.

---

## Decisions needed before building

1. **Evolve, don't rewrite** the existing code (recommended) — confirm.
2. **Run `git init`** and commit the current state before any refactor (recommended for safe rollback).
3. **Local services:** install PostgreSQL + Redis natively, or install Docker Desktop and use `docker-compose.dev.yml`.
4. **Android builds:** EAS cloud builds (needs a free Expo account) or install JDK + Android SDK locally (needed anyway for emulator testing).
5. **Admin UI:** custom Next.js admin (recommended) vs. a themed Django admin (faster, less flexible).
6. **Accounts/credentials to obtain:** domain, Google OAuth client IDs (web + Android), email provider (SMTP/SES/Postmark…), SMS OTP provider (one covering +966 and +880), object storage bucket, Firebase project (FCM), Sentry, Anthropic API key, YouTube API key, optional TTS provider with Saudi Arabic voices.
7. **Payments:** which provider for the web (e.g. Moyasar/Tap/HyperPay for Saudi cards, SSLCommerz/bKash for Bangladesh). **Google Play requires Google Play Billing for in-app digital subscriptions** on Android.
8. **Textbooks:** to build verified chapter structures I need the actual editions (or their official tables of contents) from you. I will not invent chapter names; until then the existing original companion lessons stay labelled as such.
9. **Legal texts:** I can draft privacy policy/terms templates, but they need legal review before going live.


---

## ADR-001: Translation storage during the transition (2026-11-29)

**Decision.** Translation tables (`CourseTranslation`, `LessonTranslation`, `VocabularyTranslation`,
`ExpressionTranslation`, `CulturalTopicTranslation`) exist now. Until the API v1 milestone, the existing
`*_bn` / `*_en` columns remain the canonical source for Bengali and English and are mirrored into the
translation table on every save. Arabic and future languages are written directly as translation rows.

**Why.** Every existing code path (seed data, admin forms, learner-created textbook references, the web
app) writes the legacy columns. Making them canonical for one more milestone avoids two-way sync and keeps
the website working while the API reads translations with `?lang=` / `Accept-Language` and falls back to
Bengali.

**Consequence.** Editing a bn/en translation row directly is overwritten by the next save of its parent;
the admin documents this. In the API v1 milestone the canonical source moves to the translation tables
and the legacy columns are dropped (contract step).
