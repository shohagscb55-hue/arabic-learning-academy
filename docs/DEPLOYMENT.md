# Production deployment (VPS + CloudPanel + Nginx + HTTPS)

Linux user `arabic`, domain `arabic.example.com` (adjust). Only Nginx is public; Next.js listens on
`127.0.0.1:3000`, Django (gunicorn) on `127.0.0.1:8000`.

```
browser / Android app ──HTTPS──> Nginx ──> Next.js :3000 ──> Django :8000 ──> PostgreSQL, Redis
                                   ├──> /api/v1/  (Android app, direct)
                                   └──> /admin, /static, /media/audio
```

Release layout (deploys are atomic and can be rolled back):

```
/home/arabic/repo            mirror clone of the git repository
/home/arabic/releases/<id>   one directory per release (code, its venv, built website)
/home/arabic/current  ->     the live release (systemd units and nginx point here)
/home/arabic/shared/.env     secrets (chmod 600), linked into every release
/home/arabic/media  /logs  /backups
```

## 1. Server packages and databases

```bash
sudo apt update
sudo apt install -y python3.12 python3.12-venv postgresql redis-server nodejs npm git curl rclone
sudo -u postgres psql -c "CREATE USER arabic WITH PASSWORD 'STRONG_PASSWORD';"
sudo -u postgres psql -c "CREATE DATABASE arabic_academy OWNER arabic;"
```
Node.js must be ≥ 20.9. CloudPanel's *Databases* screen manages MySQL only, so PostgreSQL is managed with
the commands above. Redis is required in production (shared rate limits and cache).

## 2. First install

```bash
sudo -iu arabic
mkdir -p shared media logs backups releases
git clone --mirror <your repo url> repo
cp <checkout>/.env.example shared/.env && chmod 600 shared/.env && nano shared/.env
#   DJANGO_SECRET_KEY, DJANGO_DEBUG=0, DJANGO_ALLOWED_HOSTS, DATABASE_URL=postgres://..., REDIS_URL,
#   DJANGO_MEDIA_ROOT=/home/arabic/media, DJANGO_LOG_DIR=/home/arabic/logs, SITE_URL, ADMIN_EMAILS,
#   e-mail settings, API keys (see the comments in .env.example)
echo "REVALIDATE_SECRET=$(openssl rand -hex 32)" > shared/web.env   # put the same value in WEB_REVALIDATE_SECRET
echo "ANDROID_SHA256_FINGERPRINTS=" >> shared/web.env
chmod 600 shared/web.env   # website-only values (the Next.js process never sees shared/.env)
```

Simplest first deploy: check out the repository once anywhere and run its deploy script with the services not
installed yet (`RESTART_CMD=true`, health checks skipped):

```bash
git clone <your repo url> /tmp/bootstrap
SKIP_BACKUP=1 RESTART_CMD=true HEALTH_URLS="" /tmp/bootstrap/infrastructure/deployment/deploy.sh main
cd /home/arabic/current/backend
.venv/bin/python manage.py seed_content          # starter curriculum from content/starter
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py check --deploy
```

Then the services:

```bash
sudo cp /home/arabic/current/infrastructure/deployment/arabic-*.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now arabic-backend arabic-frontend
# allow the deploy script to restart them without a password:
echo 'arabic ALL=(root) NOPASSWD: /usr/bin/systemctl restart arabic-backend arabic-frontend' | sudo tee /etc/sudoers.d/arabic
```

## 3. Nginx / CloudPanel / HTTPS

1. CloudPanel → *Add Site* → *Create a Reverse Proxy* → domain, reverse proxy URL `http://127.0.0.1:3000`.
2. *SSL/TLS* → *New Let's Encrypt Certificate*.
3. *Vhost* → add the location blocks from [infrastructure/nginx/nginx.conf](../infrastructure/nginx/nginx.conf)
   (`/api/v1/`, `/api/revalidate` (local only), `/admin/`, `/static/`, `/media/audio/`, `/media/`), plus
   `client_max_body_size 12m;` and `proxy_read_timeout 180s;`.

Without CloudPanel, use `nginx.conf` directly with certbot. Nginx must pass
`X-Forwarded-For $proxy_add_x_forwarded_for` and the backend must have `DRF_NUM_PROXIES=1` and
`DJANGO_SECURE_SSL_REDIRECT=0` (Nginx does the https redirect; Next.js reaches Django over plain HTTP on
127.0.0.1). When Nginx cannot read the site user's home directory (CloudPanel: home is `0770`), proxy
`/static/` to Django instead of `alias` — whitenoise serves it.

### Live installation: arabicla.mehedihasan.digital (2026-11-30)

CloudPanel Node.js site, site user `mehedihasan-arabicla` (so `BASE=/home/mehedihasan-arabicla` instead of
`/home/arabic`), Django on `127.0.0.1:8002`, Next.js on `127.0.0.1:30002` (the port CloudPanel's vhost already
proxies to), PostgreSQL database `arabicla`, Redis db 5, services `arabicla-backend` / `arabicla-frontend`.
Server-only helpers: `~/shared/deploy.conf` (paths, ports, restart command) and `~/bin/deploy`, `~/bin/backup`,
`~/bin/rollback`, which load it before running the scripts from this repository. Backups: `~/app-backups`
(the `~/backups` folder belongs to CloudPanel). The same server hosts other sites on 3000/8000/30001 —
never reuse those ports.

Guest mode is on there (`GUEST_ACCESS_ENABLED=1` in `~/shared/.env`, `GUEST_MODE=1` in `~/shared/web.env`): visitors
learn as anonymous guests, the sign-in forms are hidden, staff sign in at `/login?staff=1` or `/admin/`. To turn
normal accounts back on (after e-mail is configured), set both to 0 and restart the two services.

The website build does not call the API: public pages are rendered on first visit and cached (ISR, refreshed
every 5 minutes and immediately on content changes when `WEB_REVALIDATE_URL`/`WEB_REVALIDATE_SECRET` and
`REVALIDATE_SECRET` are set). Submit `https://<domain>/sitemap.xml` in Google Search Console.

## 4. Updating (and rolling back)

```bash
/home/arabic/current/infrastructure/deployment/deploy.sh main      # or a tag / commit
```

Builds the new release next to the live one, backs up the database, migrates, switches, restarts and checks
`/api/v1/health/ready/` and the home page. If a check fails it switches back to the previous release by
itself (exit code 1). Manual rollback: `infrastructure/deployment/rollback.sh [release-id]`. Details and the
rules for safe migrations: [RUNBOOK.md](RUNBOOK.md).

## 5. Scheduled jobs (crontab of user arabic)

```bash
# backups (database + media, verified, copied off-site when RCLONE_REMOTE is set)
15 3 * * * /home/arabic/current/infrastructure/deployment/backup.sh >> /home/arabic/logs/backup.log 2>&1
# operational checks; e-mails ADMIN_EMAILS when something fails
*/15 * * * * cd /home/arabic/current/backend && BACKUP_DIR=/home/arabic/backups .venv/bin/python manage.py ops_check --quiet --mail >> /home/arabic/logs/ops.log 2>&1
30 3 * * * cd /home/arabic/current/backend && .venv/bin/python manage.py purge_deleted_accounts >> /home/arabic/logs/purge.log 2>&1
# Daily study reminder push for app users who have not studied today (Riyadh evening)
0 19 * * * cd /home/arabic/current/backend && .venv/bin/python manage.py send_study_reminders >> /home/arabic/logs/push.log 2>&1
# Text-to-speech queue (spends provider credits within the budget)
*/5 * * * * cd /home/arabic/current/backend && .venv/bin/python manage.py run_tts_jobs --limit 50 --budget 3000 >> /home/arabic/logs/tts.log 2>&1
# Legal culture topics whose official source must be checked again (exit code 1 = action needed)
0 7 * * * cd /home/arabic/current/backend && .venv/bin/python manage.py culture_review_due --fail >> /home/arabic/logs/culture-review.log 2>&1
```

Log rotation: `sudo cp /home/arabic/current/infrastructure/deployment/logrotate.conf /etc/logrotate.d/arabic`.

## 6. Monitoring

- Uptime monitor (UptimeRobot, Better Stack, …) on `https://<domain>/api/v1/health/ready/` (database,
  migrations, cache, disk; 503 when any fails) and on `https://<domain>/bn`.
- `ops_check` every 15 minutes (above): backup age, failed TTS jobs, overdue legal reviews, AI budget, recent
  server errors.
- Server errors (HTTP 500) are e-mailed to `ADMIN_EMAILS` once e-mail is configured; deliberate 503s
  ("feature not configured") are not.
- AI cost: `/api/v1/admin/ai-usage/` and the content panel; set a spend limit in the Anthropic Console too.

## Security checklist

- [ ] `DJANGO_DEBUG=0`, unique `DJANGO_SECRET_KEY` (≥ 50 random characters), correct `DJANGO_ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS`
- [ ] `shared/.env` is `chmod 600` and not in git
- [ ] Firewall: only 80/443 and SSH open (3000 / 8000 / 5432 / 6379 closed)
- [ ] HTTPS active, HSTS header present
- [ ] `ANTHROPIC_API_KEY` only in `.env`; monthly spend limit set in the Anthropic Console
- [ ] AI quotas (`AI_DAILY_*`, `AI_MONTHLY_BUDGET_USD`) and throttles set
- [ ] Backups running, copied off-server, restore drill done (RUNBOOK.md)
- [ ] Legal culture topics checked against official sources (content panel / admin)
- [ ] ZAP baseline scan against staging (docs/SECURITY_REPORT.md)
