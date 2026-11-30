# Production deployment (VPS + CloudPanel + Nginx + HTTPS)

Layout used below (adjust paths/domain): Linux user `arabic`, code in `/home/arabic/app`, domain
`arabic.example.com`. Only Nginx is public; Next.js listens on `127.0.0.1:3000`, Django on `127.0.0.1:8000`.

```
browser ──HTTPS──> Nginx ──> Next.js :3000 ──> Django :8000 ──> PostgreSQL
                     └──> /admin, /static, /media/audio  (Django admin + public audio)
```

## 1. Server packages

```bash
sudo apt update
sudo apt install -y python3.12 python3.12-venv postgresql nodejs npm
```
Node.js must be ≥ 20.9 (use NodeSource or CloudPanel's Node.js site type if the distro version is older).

## 2. PostgreSQL

```bash
sudo -u postgres psql -c "CREATE USER arabic WITH PASSWORD 'STRONG_PASSWORD';"
sudo -u postgres psql -c "CREATE DATABASE arabic_academy OWNER arabic;"
```
Note: CloudPanel's *Databases* screen manages MySQL/MariaDB only, so PostgreSQL is installed and managed
with the commands above, outside CloudPanel.

## 3. Backend

```bash
sudo -iu arabic
git clone <your repo> app && cd app/backend
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp ../.env.example ../.env && nano ../.env   # repository-root .env: SECRET_KEY, DATABASE_URL, domain, API keys
mkdir -p /home/arabic/media /home/arabic/logs /home/arabic/backups
.venv/bin/python manage.py migrate
.venv/bin/python manage.py collectstatic --noinput
.venv/bin/python manage.py seed_content
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py check --deploy
```
Set `DJANGO_MEDIA_ROOT=/home/arabic/media` and `DJANGO_LOG_DIR=/home/arabic/logs` in `.env`.
`chmod 600 /home/arabic/app/.env` — it holds the secret key and API keys.

## 4. Frontend

```bash
cd /home/arabic/app/apps/web
npm ci
npm run build
# standalone output needs static assets copied next to it:
cp -r .next/static .next/standalone/.next/static
cp -r public .next/standalone/public
```

The build does not call the API: public pages (`/bn`, `/en`, `/ar`) are rendered on their first visit and
then cached (ISR). They refresh every 5 minutes, and immediately after an editor changes content when
`WEB_REVALIDATE_URL` + `WEB_REVALIDATE_SECRET` (Django) and `REVALIDATE_SECRET` (Next.js, same value) are set.
Set `SITE_URL` to the real https origin; it is used for canonical links, hreflang, Open Graph and
`/sitemap.xml`. After deploying, submit `https://<domain>/sitemap.xml` in Google Search Console.

## 5. Services

```bash
sudo cp /home/arabic/app/infrastructure/deployment/arabic-backend.service /etc/systemd/system/
sudo cp /home/arabic/app/infrastructure/deployment/arabic-frontend.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now arabic-backend arabic-frontend
systemctl status arabic-backend arabic-frontend
```
(PM2 works too: `pm2 start .next/standalone/server.js --name arabic-frontend` with the same env vars.)

## 6. Nginx / CloudPanel / HTTPS

1. CloudPanel → *Add Site* → *Create a Reverse Proxy* → domain `arabic.example.com`, reverse proxy URL `http://127.0.0.1:3000`.
2. *SSL/TLS* → *New Let's Encrypt Certificate*.
3. *Vhost* → add the `/admin/`, `/static/`, `/media/audio/` and `/media/` location blocks from
   [infrastructure/nginx/nginx.conf](../infrastructure/nginx/nginx.conf), plus `client_max_body_size 12m;` and `proxy_read_timeout 180s;`.

Without CloudPanel, use `infrastructure/nginx/nginx.conf` directly and obtain a certificate with certbot.

Important: Nginx must pass `X-Forwarded-For $proxy_add_x_forwarded_for` and the backend must have
`DRF_NUM_PROXIES=1`, otherwise rate limits apply to all users together.

## 7. Backups

```bash
chmod +x /home/arabic/app/infrastructure/deployment/backup.sh
crontab -e     # as user arabic
15 3 * * * /home/arabic/app/infrastructure/deployment/backup.sh >> /home/arabic/logs/backup.log 2>&1
30 3 * * * cd /home/arabic/app/backend && .venv/bin/python manage.py purge_deleted_accounts >> /home/arabic/logs/purge.log 2>&1
# Daily study reminder push for app users who have not studied today (Riyadh evening)
0 19 * * * cd /home/arabic/app/backend && .venv/bin/python manage.py send_study_reminders >> /home/arabic/logs/push.log 2>&1
# Text-to-speech queue (spends provider credits within the budget)
*/5 * * * * cd /home/arabic/app/backend && .venv/bin/python manage.py run_tts_jobs --limit 50 --budget 3000 >> /home/arabic/logs/tts.log 2>&1
# Legal culture topics whose official source must be checked again (exit code 1 = action needed)
0 7 * * * cd /home/arabic/app/backend && .venv/bin/python manage.py culture_review_due --fail >> /home/arabic/logs/culture-review.log 2>&1
```
Copy `/home/arabic/backups` off the server regularly (rclone, object storage). Test a restore once.

## 8. Updating

```bash
cd /home/arabic/app && git pull
cd backend && .venv/bin/pip install -r requirements.txt && .venv/bin/python manage.py migrate && .venv/bin/python manage.py collectstatic --noinput
cd ../apps/web && npm ci && npm run build && cp -r .next/static .next/standalone/.next/static && cp -r public .next/standalone/public
sudo systemctl restart arabic-backend arabic-frontend
```

## Security checklist

- [ ] `DJANGO_DEBUG=0`, unique `DJANGO_SECRET_KEY`, correct `DJANGO_ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS`
- [ ] `.env` is `chmod 600` and not in git
- [ ] Ports 3000 / 8000 / 5432 closed in the firewall (only 80/443 and SSH open)
- [ ] HTTPS certificate active; HSTS header present
- [ ] `ANTHROPIC_API_KEY` only in backend `.env`; set a monthly spend limit in the Anthropic Console
- [ ] `AI_DAILY_MESSAGE_LIMIT` and throttles set to sensible values
- [ ] Backups running and copied off-server
- [ ] Legal culture topics reviewed against official sources; set `source_checked_on` in /admin
