# Runbook

For whoever operates the site. Server layout and first install: [DEPLOYMENT.md](DEPLOYMENT.md).

## Quick reference

| task | command (as user `arabic`) |
|---|---|
| deploy | `~/current/infrastructure/deployment/deploy.sh main` (or a tag / commit) |
| roll back code | `~/current/infrastructure/deployment/rollback.sh [release-id]` |
| list releases | `ls ~/releases; cat ~/current/REVISION` |
| health | `curl -s https://<domain>/api/v1/health/ready/` |
| everything else | `cd ~/current/backend && .venv/bin/python manage.py ops_check` |
| service status / logs | `systemctl status arabic-backend arabic-frontend`, `journalctl -u arabic-backend -n 200`, `~/logs/errors.log` |
| restart | `sudo systemctl restart arabic-backend arabic-frontend` |
| backup now | `~/current/infrastructure/deployment/backup.sh` |
| restore | see "Restore" below |

## Deploying

`deploy.sh` builds the new release beside the live one (own venv, built website), runs `check --deploy`, makes
a backup, migrates, switches `~/current`, restarts and checks `/api/v1/health/ready/` and `/bn`. If a check
fails it switches back to the previous release and exits with 1 — read its output, fix, deploy again.
Five releases are kept.

**Migrations must work with the previous release** because a rollback does not undo them:
add new columns / tables (nullable or with a default) in one release, start using them in the same or the
next, and remove old columns only one release later. Data migrations must be reversible or harmless to the
old code. The blocks migration of milestone 6 was checked forward and backward on a copy of the data first —
do the same for anything that rewrites data (`docs/CONTENT.md`).

Start `deploy` from a directory the site user can read (e.g. `cd /tmp` first), otherwise the backup step stops
with "Failed to restore initial working directory".

### Heavy one-off commands (TTS audio generation)

The VPS hosts other sites, so commands that load the TTS model (`typing_generate_audio`, `tts_download_model`, bulk
lesson audio) run with limits, as the site user, from the live release:

```sh
B=/home/<site user>
systemd-run --quiet --wait --pipe --uid=$(id -u <site user>) \
  -p MemoryMax=800M -p CPUQuota=100% -p Nice=10 \
  -p WorkingDirectory=$B/current/backend -p EnvironmentFile=$B/shared/.env \
  $B/current/backend/.venv/bin/python manage.py typing_generate_audio
```

After adding or editing typing lessons in the admin, run `typing_generate_audio` again; it only makes missing files
(`--force` remakes all). See [TYPING.md](TYPING.md).

## Rolling back

- Automatic: a failed health check after deploy.
- Manual: `rollback.sh` (previous release) or `rollback.sh <release-id>`. Code only — the database keeps the
  newer schema, which is safe when the migration rule above was followed.
- If a migration itself broke data: stop the site, restore the backup that `deploy.sh` made just before
  migrating (newest `~/backups/db-*` from the deploy time), then roll back the code.

## Backups and restore

Nightly at 03:15 (`backup.sh`): PostgreSQL custom-format dump + media archive, both verified after writing,
kept 14 days, copied off-site when `RCLONE_REMOTE` is set. `ops_check` alerts when the newest backup is
older than 30 hours.

Restore (production):

```bash
sudo systemctl stop arabic-backend arabic-frontend
CONFIRM=yes ~/current/infrastructure/deployment/restore.sh ~/backups/db-YYYYmmdd-HHMMSS.dump ~/backups/media-YYYYmmdd-HHMMSS.tar.gz
cd ~/current/backend && .venv/bin/python manage.py migrate     # if the backup is older than the code
sudo systemctl start arabic-backend arabic-frontend
curl -s https://<domain>/api/v1/health/ready/
```

`restore.sh` refuses to overwrite the database from `shared/.env` without `CONFIRM=yes`. To inspect an old
backup without touching production, restore it into a scratch database
(`DATABASE_URL=postgres://.../scratch restore.sh <file>`).

## Drills (do them every quarter, and before launch on the real server)

| drill | command | last run |
|---|---|---|
| rollback | `infrastructure/deployment/drills/rollback_drill.sh` — deploys a good release, then one that fails its health check (automatic rollback), a fixed one, then a manual rollback | 2026-11-30, development machine: **passed 10/10** (pointer-file switch, see below) |
| restore | `DATABASE_URL=... MEDIA_DIR=... infrastructure/deployment/drills/restore_drill.sh` — backup, restore into scratch, check migrations, Django checks, row counts of every table, media file count | 2026-11-30, development machine (SQLite): **passed** — 59 tables identical, 420/420 media files, 3 s |

The development machine is Windows without symlink rights or WSL, so the rollback drill used
`SWITCH_MODE=pointer` (the live release is recorded in a file instead of the `current` symlink); everything
else in `deploy.sh` / `rollback.sh` ran unchanged. On the Linux server run it with the default symlink mode.
The restore drill ran on SQLite; on the server it exercises `pg_dump` / `pg_restore`.

## Incidents

1. **Site down / 5xx**: `curl /api/v1/health/ready/` → which check fails? `systemctl status`, `journalctl`,
   `~/logs/errors.log`. Recent deploy? → `rollback.sh`.
2. **Database**: `sudo systemctl status postgresql`; disk full? (`df -h`, `ops_check` reports free space).
3. **AI teacher errors**: `/api/v1/admin/ai-usage/` (errors, fallbacks), Anthropic status page; the
   monthly budget (`AI_MONTHLY_BUDGET_USD`) may be used up (`ai_budget_exhausted`).
4. **Too many requests / abuse**: rate limits live in Redis (`THROTTLE_*`); block an IP in Nginx.
5. **Leaked secret**: rotate it at the provider, update `~/shared/.env` (or `web.env`), restart. A new
   `DJANGO_SECRET_KEY` signs everyone out. Known pending rotation: the ElevenLabs key shown in chat during
   development.
6. **Content mistake published**: content panel → archive (or reopen to draft); the public site refreshes
   within seconds.

## Secrets

`~/shared/.env` (backend, chmod 600) and `~/shared/web.env` (website only). Never in git. Backups contain
personal data: they are created with `umask 077` and must be stored encrypted off-site.
