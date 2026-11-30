#!/usr/bin/env bash
# Restore a backup made by backup.sh into the database named by DATABASE_URL (and media into MEDIA_DIR).
#   STOP THE SITE FIRST:  sudo systemctl stop arabic-backend arabic-frontend
#   infrastructure/deployment/restore.sh /home/arabic/backups/db-20261130-031500.dump [/home/arabic/backups/media-....tar.gz]
# PostgreSQL: pg_restore --clean into the target database. SQLite: the file is copied into place.
# Refuses to run without CONFIRM=yes when the target is the production database URL from the .env file.
set -euo pipefail
DB_FILE="${1:?usage: restore.sh <db-file> [media-file]}"
MEDIA_FILE="${2:-}"
MEDIA_DIR="${MEDIA_DIR:-/home/arabic/media}"
ENV_FILE="${ENV_FILE:-/home/arabic/shared/.env}"
PYTHON="${PYTHON:-python3}"

PROD_URL="$( [[ -f "$ENV_FILE" ]] && grep -E '^DATABASE_URL=' "$ENV_FILE" | cut -d= -f2- || true)"
TARGET="${DATABASE_URL:-$PROD_URL}"
[[ -n "$TARGET" ]] || { echo "DATABASE_URL not set" >&2; exit 1; }
if [[ "$TARGET" == "$PROD_URL" && "${CONFIRM:-}" != "yes" ]]; then
  echo "This overwrites the PRODUCTION database. Re-run with CONFIRM=yes after stopping the site." >&2
  exit 2
fi

case "$TARGET" in
  postgres://*|postgresql://*)
    pg_restore --clean --if-exists --no-owner --dbname="$TARGET" "$DB_FILE"
    ;;
  sqlite://*)
    DST="${TARGET#sqlite://}"; DST="${DST#/}"; [[ "$DST" == [A-Za-z]:* ]] || DST="/$DST"
    "$PYTHON" - "$DB_FILE" "$DST" <<'PY'
import sqlite3, sys
src, dst = sqlite3.connect(sys.argv[1]), sqlite3.connect(sys.argv[2])
src.backup(dst)
ok = dst.execute("PRAGMA integrity_check").fetchone()[0]
dst.close(); src.close()
sys.exit(0 if ok == "ok" else f"integrity check failed: {ok}")
PY
    ;;
  *) echo "unsupported DATABASE_URL scheme" >&2; exit 1 ;;
esac
echo "database restored from $(basename "$DB_FILE")"

if [[ -n "$MEDIA_FILE" ]]; then
  mkdir -p "$MEDIA_DIR"
  tar -xzf "$MEDIA_FILE" -C "$(dirname "$MEDIA_DIR")"
  echo "media restored into $MEDIA_DIR"
fi
echo "next: run 'manage.py migrate' (if the backup is older than the code), then start the site and check /api/v1/health/ready/"
