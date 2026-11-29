# Arabic Learning Academy — Architecture

## 1. Existing project analysis (Phase 1)

Inspected on 2026-11-29: the workspace `c:\arabic-learning-academy` was **empty** (no files, no git
repository). There was no existing functionality to preserve, so this is a greenfield build.

Local tooling found: Node 26, npm 11, Python 3.12, git. **PostgreSQL is not installed locally**, so
development falls back to SQLite through `DATABASE_URL`; production uses PostgreSQL with the same code.

## 2. Folder structure

```
arabic-learning-academy/
├── backend/                     Django + DRF API
│   ├── config/                  settings, urls, wsgi
│   ├── accounts/                User, LearningProfile, registration, JWT
│   ├── curriculum/              Book, BookVolume, Course, Module, Lesson, Vocabulary,
│   │                            ArabicExpression, AudioResource, CulturalTopic, LessonPageUpload
│   ├── videos/                  VideoResource, VideoProgress, YouTube Data API proxy
│   ├── assessment/              Exercise, Question, Answer, Exam, ExamAttempt, QuestionResponse
│   │   └── grading.py           Arabic/Bengali answer normalisation and grading
│   ├── progress/                LearningProgress, DailyGoal, LearningStreak, SavedWord (SRS),
│   │                            LearningNote, dashboard + weak-topic + monthly report
│   ├── ai_teacher/              AIConversation, AIMessage, provider abstraction, Bengali prompts
│   ├── core/                    shared permissions, throttles, Arabic text utilities
│   └── requirements.txt
├── frontend/                    Next.js (App Router) + TypeScript + Tailwind + shadcn/ui
│   ├── src/app/                 routes (dashboard, madinah, bayna-yadayk, saudi, …)
│   ├── src/app/api/             auth route handlers + backend proxy (tokens in httpOnly cookies)
│   ├── src/components/          reusable UI (ArabicText, BengaliText, AudioButton, …)
│   └── src/lib/                 API client, types, speech helpers
├── deploy/                      nginx, systemd, backup script, env examples
└── docs/                        this file, INSTALL.md, DEPLOYMENT.md
```

## 3. Key design decisions

| Concern | Decision |
|---|---|
| Explanation language | Every learner-facing content model has `*_bn` fields (required); `*_en` fields are optional. |
| RTL/LTR | Arabic always rendered by `<ArabicText>` (`dir="rtl" lang="ar"`); Bengali by `<BengaliText>` (`dir="ltr" lang="bn"`). Never mixed in one text node. |
| Fusha vs Saudi | `ArabicExpression.register` = `fusha` / `saudi` / `both`, and each expression carries both `fusha_equivalent` and `saudi_equivalent`. |
| Textbook copyright | `Book`/`BookVolume` hold only bibliographic facts. Textbook lessons are **learner-entered references** (`Lesson.source_reference`) plus learner-uploaded page images (`LessonPageUpload`, private to the uploader). Seed content is original teaching material, never copied textbook text or audio. |
| Legal vs cultural info | `CulturalTopic.kind` = `custom` / `legal`. Legal topics need `source_url` and show `source_checked_on`; unverified legal items are labelled as unverified in the UI. |
| AI | Provider interface (`ai_teacher/providers.py`): `anthropic` (Claude, server-side only) and `mock` (dev/tests). The key lives only in the backend environment. |
| TTS / STT | Browser Web Speech API (`ar-SA` voice) for playback and recognition; MediaRecorder for recordings. Pronunciation check = normalised comparison of the recognised text with the target. `AudioResource` stores real recorded files when available. |
| YouTube | Official YouTube Data API v3 via a backend proxy (`YOUTUBE_API_KEY`). No scraping or downloading. Videos can also be added by URL. |
| Auth | SimpleJWT (access 30 min, refresh 7 days, rotation + blacklist). The Next.js server stores tokens in httpOnly cookies, so browser JS never sees them. |
| Grading | Server-side only. Arabic answers are normalised (diacritics, alef/ya/ta-marbuta variants, tatweel); an answer is correct only on an exact normalised match with an accepted answer, so an incorrect answer is never marked correct. |

## 4. Database architecture

```
User 1─1 LearningProfile
Book 1─* BookVolume
Course *─1 Book (optional)      Course 1─* Module 1─* Lesson
Lesson *─1 BookVolume (optional)
Lesson 1─* Vocabulary, ArabicExpression, Exercise, LessonPageUpload
Vocabulary / ArabicExpression 1─* AudioResource (generic FK-free: two nullable FKs)
Exercise 1─* Question 1─* Answer (answer options / accepted answers)
Exam *─* Question  (weekly / lesson / custom exams)
Exam 1─* ExamAttempt 1─* QuestionResponse
User 1─* LearningProgress (unique user+lesson)
User 1─* DailyGoal (unique user+date)
User 1─1 LearningStreak
User 1─* SavedWord (unique user+vocabulary, SRS fields)
User 1─* LearningNote (optional lesson / video)
User 1─* AIConversation 1─* AIMessage
VideoResource (shared or user-added) 1─* VideoProgress (per user: watched, favourite)
CulturalTopic (custom / legal)
```

Indexes: slugs and ordering keys, `(user, date)`, `(user, due_date)` for SRS, `(module, order)`,
`(course, order)`, `level`, `topic`. All user-owned tables are scoped by `request.user` in querysets.

## 5. Development roadmap

| Phase | Scope | Status / how it was verified |
|---|---|---|
| 1 | Inspect workspace | Done — workspace was empty |
| 2 | Architecture + schema (this doc) | Done |
| 3 | Django backend: models, migrations, serializers, permissions, JWT, throttling | Done — 61 tests pass; `check --deploy` clean except opt-in HSTS preload |
| 4 | Next.js frontend: layout, 14-item navigation, httpOnly-cookie auth, RTL/LTR components | Done — `tsc`, `eslint`, `next build` pass |
| 5 | Textbook tracks (Madinah, Bayna Yadayk) + foundations | Done — 49 seeded lessons, learner references + private uploads tested |
| 6 | Saudi dialect module (78 expressions, all 8 fields) | Done — API tests + end-to-end |
| 7 | AI teacher (Claude, Bengali rules, learner memory, role-play, speech input) | Done — mock-provider tests + offline SDK request check; **not yet run against the live API (needs a key)** |
| 8 | Audio (TTS/STT/recording) + YouTube centre | Done — API tests; **browser speech features need manual testing on a real device** |
| 9 | Exams, grading, progress, streaks, weak topics, reports | Done — grading/progress tests + end-to-end |
| 10 | Hardening, deployment docs, backups | Done — docs + configs written; **not yet deployed to a VPS** |

End-to-end check (real Django + production Next.js build, cookie-jar client): register → dashboard →
lesson → 12 graded answers → finish (70% rule) → AI teacher → weekly exam → token refresh → logout.
