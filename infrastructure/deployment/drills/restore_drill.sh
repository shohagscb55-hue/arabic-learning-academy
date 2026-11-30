#!/usr/bin/env bash
# Restore drill: back up the current database and media with backup.sh, restore them with restore.sh into a
# scratch location, and prove the copy is usable: integrity, no pending migrations, Django checks, row counts
# equal to the source, and the media archive complete.
#   DATABASE_URL=sqlite:///path/db.sqlite3 MEDIA_DIR=backend/media infrastructure/deployment/drills/restore_drill.sh
set -uo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
BACKEND="$(cd "$HERE/../../backend" && pwd)"
PY="${PY:-python3}"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
fail=0
check() { if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; fail=1; fi; }
native() { command -v cygpath >/dev/null && cygpath -m "$1" || echo "$1"; }

SRC_URL="${DATABASE_URL:?set DATABASE_URL to the database to back up}"
SRC_MEDIA="${MEDIA_DIR:?set MEDIA_DIR}"

echo "--- 1. backup"
start=$(date +%s)
BACKUP_DIR="$WORK/backups" MEDIA_DIR="$SRC_MEDIA" DATABASE_URL="$SRC_URL" PYTHON="$PY" ENV_FILE=/nonexistent \
  bash "$HERE/backup.sh"; rc=$?
check "backup.sh succeeded" '[[ $rc == 0 ]]'
DB_FILE="$(ls "$WORK"/backups/db-* | head -1)"
MEDIA_FILE="$(ls "$WORK"/backups/media-*.tar.gz | head -1)"

echo "--- 2. restore into a scratch database and media folder"
RESTORED_URL="sqlite:///$(native "$WORK/restored.sqlite3")"
mkdir -p "$WORK/restore-root"
DATABASE_URL="$RESTORED_URL" MEDIA_DIR="$WORK/restore-root/media" PYTHON="$PY" ENV_FILE=/nonexistent \
  bash "$HERE/restore.sh" "$DB_FILE" "$MEDIA_FILE"; rc=$?
check "restore.sh succeeded" '[[ $rc == 0 ]]'
echo "restore took $(( $(date +%s) - start )) s (backup + restore)"

echo "--- 3. the restored copy works"
cd "$BACKEND"
export DJANGO_DEBUG=1 PYTHONIOENCODING=utf-8
pending="$(DATABASE_URL="$RESTORED_URL" "$PY" manage.py showmigrations --plan 2>&1 | grep -c '^\[ \]')"
check "no unapplied migrations in the restored database" '[[ "$pending" == 0 ]]'
check "Django system checks pass on the restored database" 'DATABASE_URL="$RESTORED_URL" "$PY" manage.py check >/dev/null 2>&1'
COUNT='from django.apps import apps; print(";".join(f"{m._meta.label}={m._base_manager.count()}" for m in apps.get_models()))'
src_counts="$(DATABASE_URL="$SRC_URL" "$PY" manage.py shell -c "$COUNT" 2>/dev/null | tail -1)"
dst_counts="$(DATABASE_URL="$RESTORED_URL" "$PY" manage.py shell -c "$COUNT" 2>/dev/null | tail -1)"
check "row counts identical in all $(echo "$src_counts" | tr ';' '\n' | wc -l) tables" '[[ -n "$src_counts" && "$src_counts" == "$dst_counts" ]]'
echo "  e.g. $(echo "$dst_counts" | tr ';' '\n' | grep -E 'courses.Lesson=|vocabulary.Vocabulary=|accounts.User=|audio.AudioResource=' | tr '\n' ' ')"
src_files="$(find "$SRC_MEDIA" -type f | wc -l)"
dst_files="$(find "$WORK/restore-root/media" -type f | wc -l)"
check "media restored ($dst_files of $src_files files)" '[[ "$src_files" == "$dst_files" ]]'

[[ $fail == 0 ]] && echo "RESTORE DRILL PASSED" || echo "RESTORE DRILL FAILED"
exit $fail
