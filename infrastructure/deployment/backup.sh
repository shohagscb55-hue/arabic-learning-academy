#!/usr/bin/env bash
# Nightly backup: PostgreSQL dump + uploaded media, kept for 14 days.
# Cron (as user arabic):  15 3 * * *  /home/arabic/app/infrastructure/deployment/backup.sh >> /home/arabic/logs/backup.log 2>&1
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/home/arabic/backups}"
MEDIA_DIR="${MEDIA_DIR:-/home/arabic/media}"
ENV_FILE="${ENV_FILE:-/home/arabic/app/.env}"
KEEP_DAYS="${KEEP_DAYS:-14}"
STAMP="$(date +%Y%m%d-%H%M%S)"

# Read DATABASE_URL from the backend .env without exporting other secrets.
DATABASE_URL="$(grep -E '^DATABASE_URL=' "$ENV_FILE" | cut -d= -f2-)"
if [[ -z "$DATABASE_URL" ]]; then
  echo "DATABASE_URL not found in $ENV_FILE" >&2
  exit 1
fi

mkdir -p "$BACKUP_DIR"
umask 077   # backups contain personal data

pg_dump --format=custom --no-owner --dbname="$DATABASE_URL" --file="$BACKUP_DIR/db-$STAMP.dump"
tar -czf "$BACKUP_DIR/media-$STAMP.tar.gz" -C "$(dirname "$MEDIA_DIR")" "$(basename "$MEDIA_DIR")"

find "$BACKUP_DIR" -type f \( -name 'db-*.dump' -o -name 'media-*.tar.gz' \) -mtime +"$KEEP_DAYS" -delete
echo "$(date -Is) backup ok: db-$STAMP.dump media-$STAMP.tar.gz"

# Restore:  pg_restore --clean --no-owner --dbname="$DATABASE_URL" db-YYYYmmdd-HHMMSS.dump
#           tar -xzf media-YYYYmmdd-HHMMSS.tar.gz -C /home/arabic
# Copy backups off the server too (e.g. rclone to cloud storage) — a backup on the same disk is not enough.
