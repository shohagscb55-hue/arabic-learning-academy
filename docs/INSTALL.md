# Local installation

Requirements: Python 3.12+, Node.js 20.9+ (tested on 26), npm, Docker Desktop (for PostgreSQL + Redis).

## 0. Local services (PostgreSQL + Redis)

```bash
docker compose -f infrastructure/docker/docker-compose.yml up -d
```
Then in the root `.env`:
`DATABASE_URL=postgres://arabic:arabic_dev_password@127.0.0.1:5433/arabic_academy` and
`REDIS_URL=redis://127.0.0.1:6380/0`. Without `DATABASE_URL` the backend falls back to SQLite.

## 1. Backend (Django API)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt

cp ../.env.example ../.env  # repository-root .env; then edit: for local dev set DJANGO_DEBUG=1, DRF_NUM_PROXIES=0,
                            # remove DATABASE_URL to use SQLite, add ANTHROPIC_API_KEY if you have one
python manage.py migrate
python manage.py seed_content          # original starter curriculum (safe to re-run)
python manage.py createsuperuser       # for /admin content management
python manage.py runserver 127.0.0.1:8000
```

Without `ANTHROPIC_API_KEY` the AI teacher runs in a clearly labelled offline mock mode.
Without `YOUTUBE_API_KEY` in-app YouTube search is disabled; adding videos by link still works.

Run the tests:

```bash
python manage.py test        # 61 tests: auth, permissions, grading, progress, AI provider, videos
```

## 2. Frontend (Next.js)

```bash
cd apps/web
npm install
# create .env.local with:
#   BACKEND_URL=http://127.0.0.1:8000
#   COOKIE_INSECURE=1          (local http only)
npm run dev                  # http://localhost:3000
```

Production build check: `npm run lint && npm run build`.

> If port 3000 or 8000 is already used by another project, pick other ports
> (`runserver 127.0.0.1:8100`, `npm run dev -- -p 3100`) and set `BACKEND_URL` to match.

## Pronunciation audio (ElevenLabs)

Put `ELEVENLABS_API_KEY` (a key with only the Text-to-Speech permission is enough) and
`ELEVENLABS_PLAN=free` in the root `.env`, then:

```bash
cd backend
python manage.py generate_audio --dry-run              # shows what would be generated and the cost
python manage.py generate_audio --budget 3000          # generates missing audio, never above the budget
```

Each text is synthesised once and stored under `media/audio/`; re-running only fills gaps. Free-plan
files are stored with `commercial_use_allowed=False` and an attribution line — they must not be used
on the public commercial site. Saudi-dialect phrases should be checked by ear (TTS tends toward Fusha
pronunciation); a human recording uploaded in the admin always plays before TTS audio.

## Speech features

Text-to-speech and speech recognition use the browser's Web Speech API. Chrome / Edge on desktop and
Chrome on Android work best. Install an Arabic voice in the operating system for better TTS
(Windows: Settings → Time & language → Speech → add Arabic (Saudi Arabia)). The microphone requires
HTTPS (or localhost).
