#!/usr/bin/env bash
# Nightly backup: database + uploaded media, verified, kept for KEEP_DAYS, optionally copied off the server.
# Cron (as user arabic):  15 3 * * *  /home/arabic/current/infrastructure/deployment/backup.sh >> /home/arabic/logs/backup.log 2>&1
#
# PostgreSQL (production): pg_dump custom format, verified with pg_restore --list.
# SQLite (development / tiny installs): consistent online copy with the sqlite3 backup API, verified with
# PRAGMA integrity_check.
# Off-site: set RCLONE_REMOTE (e.g. "b2:arabic-backups") — a backup on the same disk is not enough.
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/home/arabic/backups}"
MEDIA_DIR="${MEDIA_DIR:-/home/arabic/media}"
ENV_FILE="${ENV_FILE:-/home/arabic/shared/.env}"
KEEP_DAYS="${KEEP_DAYS:-14}"
PYTHON="${PYTHON:-python3}"
STAMP="$(date +%Y%m%d-%H%M%S)"

# DATABASE_URL from the environment, else from the .env file (without exporting other secrets).
if [[ -z "${DATABASE_URL:-}" && -f "$ENV_FILE" ]]; then
  DATABASE_URL="$(grep -E '^DATABASE_URL=' "$ENV_FILE" | cut -d= -f2- || true)"
fi
if [[ -z "${DATABASE_URL:-}" ]]; then
  echo "DATABASE_URL not set (environment or $ENV_FILE)" >&2
  exit 1
fi

mkdir -p "$BACKUP_DIR"
umask 077   # backups contain personal data

case "$DATABASE_URL" in
  postgres://*|postgresql://*)
    DB_FILE="$BACKUP_DIR/db-$STAMP.dump"
    pg_dump --format=custom --no-owner --dbname="$DATABASE_URL" --file="$DB_FILE"
    pg_restore --list "$DB_FILE" > /dev/null   # verify the archive is readable
    ;;
  sqlite://*)
    SRC="${DATABASE_URL#sqlite://}"; SRC="${SRC#/}"   # sqlite:///abs/path -> /abs/path (Windows: C:/...)
    [[ "$SRC" == [A-Za-z]:* ]] || SRC="/$SRC"
    DB_FILE="$BACKUP_DIR/db-$STAMP.sqlite3"
    "$PYTHON" - "$SRC" "$DB_FILE" <<'PY'
import sqlite3, sys
src, dst = sqlite3.connect(sys.argv[1]), sqlite3.connect(sys.argv[2])
src.backup(dst)                      # consistent copy even while the site is writing (WAL)
ok = dst.execute("PRAGMA integrity_check").fetchone()[0]
dst.close(); src.close()
sys.exit(0 if ok == "ok" else f"integrity check failed: {ok}")
PY
    ;;
  *)
    echo "unsupported DATABASE_URL scheme" >&2
    exit 1
    ;;
esac

MEDIA_FILE="$BACKUP_DIR/media-$STAMP.tar.gz"
tar -czf "$MEDIA_FILE" -C "$(dirname "$MEDIA_DIR")" "$(basename "$MEDIA_DIR")"
tar -tzf "$MEDIA_FILE" > /dev/null   # verify

if [[ -n "${RCLONE_REMOTE:-}" ]]; then
  rclone copy "$DB_FILE" "$RCLONE_REMOTE/" && rclone copy "$MEDIA_FILE" "$RCLONE_REMOTE/"
fi

find "$BACKUP_DIR" -type f \( -name 'db-*' -o -name 'media-*.tar.gz' \) -mtime +"$KEEP_DAYS" -delete
echo "$(date -Is) backup ok: $(basename "$DB_FILE") $(du -h "$DB_FILE" | cut -f1), $(basename "$MEDIA_FILE") $(du -h "$MEDIA_FILE" | cut -f1)"

# Restore: infrastructure/deployment/restore.sh <db-file> [media-file]   (see docs/RUNBOOK.md)
