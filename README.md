# Arabic Learning Academy — আরবি একাডেমি

A personal Arabic learning platform for a Bengali-speaking learner living in Saudi Arabia. Bengali is the
explanation language everywhere; Arabic is always rendered RTL in its own block.

| Area | What it does |
|---|---|
| Foundations | 28 letters with sounds and examples, harakat, long vowels, hard sounds for Bengali speakers, numbers, days |
| Madinah track | Original Bengali grammar lessons in the Madinah topic order (demonstratives → verbs) + the learner's own textbook references and private page uploads |
| Bayna Yadayk track | Original thematic Fusha dialogues: greetings, family, home, work, shopping, transport, food, travel, visits |
| Saudi Arabic | 78 everyday Saudi expressions across 14 situations, each with Arabic, Bengali pronunciation, meaning, English, audio, example, Fusha and Saudi forms |
| Practice & exams | 465 server-graded questions (MCQ, translation both ways, fill-in, sentence building, listening, conversation replies); weekly exam from recent lessons + weak topics |
| AI teacher | Claude via the backend only; Bengali-first teaching rules, one exercise at a time, remembers completed lessons / saved words / weak topics, Saudi role-plays, speech input |
| Audio | Browser Arabic TTS (or recorded files), speech recognition with pronunciation scoring, voice recording for self-comparison |
| YouTube | Official YouTube Data API search, private library, watched/favourite tracking, notes, word lists from manually entered transcripts |
| Progress | Daily 45-minute plan (10/10/10/10/5), streaks, spaced-repetition word review, weak-topic detection, monthly report |
| Culture | Saudi customs and legal topics kept separate; legal topics cite official sources and show whether they were verified |

**Stack:** Django 5.2 + DRF + SimpleJWT + PostgreSQL · Next.js 16 (App Router) + TypeScript + Tailwind v4 + shadcn/ui · Anthropic Claude API.

- Install locally: [docs/INSTALL.md](docs/INSTALL.md)
- Deploy to a VPS / CloudPanel: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)
- Architecture and database: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- API v1 (conventions, errors, groups): [docs/API.md](docs/API.md) — OpenAPI: [docs/api/openapi.yaml](docs/api/openapi.yaml)
- Production plan and milestones: [docs/PRODUCTION_ARCHITECTURE.md](docs/PRODUCTION_ARCHITECTURE.md)
- Content files, lesson blocks, textbook TOC, revision: [docs/CONTENT.md](docs/CONTENT.md)
- AI teacher (modes, quotas, costs) and audio engine: [docs/AI_AUDIO.md](docs/AI_AUDIO.md)
- Android app: [docs/MOBILE.md](docs/MOBILE.md)
- Admin, roles and content workflow: [docs/CMS.md](docs/CMS.md)
- Subscriptions (off by default) and Google Play Billing: [docs/SUBSCRIPTIONS.md](docs/SUBSCRIPTIONS.md)
- Security, integration and load test report: [docs/SECURITY_REPORT.md](docs/SECURITY_REPORT.md)
- Operations runbook (deploy, rollback, backup/restore, incidents): [docs/RUNBOOK.md](docs/RUNBOOK.md)

## Copyright

No textbook text or audio from the Madinah Arabic Course or Al-Arabiyyah Bayna Yadayk is included. Their
tracks contain original lessons on the same kinds of topics; the learner can add references to their own
copy and upload pages privately (visible only to them, served through an authenticated endpoint).
