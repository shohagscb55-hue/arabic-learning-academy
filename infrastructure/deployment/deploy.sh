#!/usr/bin/env bash
# Release-based deployment with automatic rollback.
#
#   /home/arabic/repo           bare/mirror clone (git clone --mirror <url> repo)
#   /home/arabic/releases/<id>  one directory per release (code + its own venv + built website)
#   /home/arabic/current  ->    symlink to the live release (systemd units and nginx use this path)
#   /home/arabic/shared/.env    secrets, linked into every release; /home/arabic/media, /home/arabic/logs shared
#
# Usage (as user arabic):   infrastructure/deployment/deploy.sh [git-ref]      (default: main)
#
# Steps: fetch -> unpack release -> install + build -> check --deploy -> backup -> migrate -> switch ->
# restart -> health checks -> keep it, or switch back to the previous release and restart (rollback).
# Database migrations are NOT reversed on rollback, so every migration must be backwards compatible with the
# previous release (add columns/tables first, remove them one release later — see docs/RUNBOOK.md).
set -euo pipefail

REF="${1:-main}"
BASE="${BASE:-/home/arabic}"
RELEASES="$BASE/releases"
CURRENT="$BASE/current"
SHARED="$BASE/shared"
REPO="${REPO:-$BASE/repo}"
KEEP="${KEEP:-5}"
PYTHON="${PYTHON:-python3.12}"
HEALTH_URLS="${HEALTH_URLS:-http://127.0.0.1:8000/api/v1/health/ready/ http://127.0.0.1:3000/bn}"
HEALTH_TRIES="${HEALTH_TRIES:-20}"
RESTART_CMD="${RESTART_CMD:-sudo systemctl restart arabic-backend arabic-frontend}"
BACKUP_CMD="${BACKUP_CMD:-$BASE/current/infrastructure/deployment/backup.sh}"
SKIP_BUILD="${SKIP_BUILD:-0}"        # 1 = code switch only (used by the rollback drill)
SWITCH_MODE="${SWITCH_MODE:-symlink}" # "pointer" writes $BASE/current.release instead (drill on systems without symlinks)

log() { echo "$(date -Is) deploy: $*"; }

current_release() {
  if [[ "$SWITCH_MODE" == "pointer" ]]; then cat "$BASE/current.release" 2>/dev/null || true
  else readlink -f "$CURRENT" 2>/dev/null || true; fi
}

switch_to() {  # atomic: the live pointer is replaced in one rename
  if [[ "$SWITCH_MODE" == "pointer" ]]; then
    echo "$1" > "$BASE/current.release.tmp" && mv -f "$BASE/current.release.tmp" "$BASE/current.release"
  else
    ln -sfn "$1" "$CURRENT.tmp" && mv -Tf "$CURRENT.tmp" "$CURRENT"
  fi
}

healthy() {
  local url
  for url in $HEALTH_URLS; do
    local ok=0 i
    for ((i = 1; i <= HEALTH_TRIES; i++)); do
      if curl -fsS -o /dev/null --max-time 5 "$url"; then ok=1; break; fi
      sleep "${HEALTH_SLEEP:-3}"
    done
    [[ $ok == 1 ]] || { log "health check failed: $url"; return 1; }
  done
}

mkdir -p "$RELEASES"
STAMP="$(date +%Y%m%d%H%M%S)"
NEW="$RELEASES/$STAMP"
PREV="$(current_release)"

log "fetching $REF"
git -C "$REPO" fetch --quiet --prune origin '+refs/heads/*:refs/heads/*' 2>/dev/null || git -C "$REPO" fetch --quiet --prune
COMMIT="$(git -C "$REPO" rev-parse --short "$REF")"
mkdir -p "$NEW"
git -C "$REPO" archive "$REF" | tar -x -C "$NEW"
echo "$COMMIT" > "$NEW/REVISION"
[[ -f "$SHARED/.env" ]] && ln -sfn "$SHARED/.env" "$NEW/.env"
log "release $STAMP = $COMMIT (previous: ${PREV:-none})"

if [[ "$SKIP_BUILD" != "1" ]]; then
  log "backend: venv, dependencies, checks, static files"
  "$PYTHON" -m venv "$NEW/backend/.venv"
  "$NEW/backend/.venv/bin/pip" install --quiet -r "$NEW/backend/requirements.txt"
  # catt-tashkeel declares onnxruntime-gpu; installed without dependencies (CPU onnxruntime is in requirements.txt)
  if [ -f "$NEW/backend/requirements-nodeps.txt" ]; then
    "$NEW/backend/.venv/bin/pip" install --quiet --no-deps -r "$NEW/backend/requirements-nodeps.txt"
  fi
  (cd "$NEW/backend" && .venv/bin/python manage.py check --deploy --fail-level ERROR && .venv/bin/python manage.py collectstatic --noinput >/dev/null)
  log "website: build"
  (cd "$NEW/apps/web" && npm ci --silent && npm run build --silent \
    && cp -r .next/static .next/standalone/.next/static && cp -r public .next/standalone/public)
  if [[ -x "$BACKUP_CMD" && "${SKIP_BACKUP:-0}" != "1" ]]; then
    log "backup before migrating"; "$BACKUP_CMD"
  fi
  log "migrate"
  (cd "$NEW/backend" && .venv/bin/python manage.py migrate --noinput)
fi

switch_to "$NEW"
log "switched to $STAMP; restarting"
eval "$RESTART_CMD"

if healthy; then
  log "healthy: $STAMP ($COMMIT) is live"
  # keep the newest $KEEP releases (never the live or previous one)
  ls -1d "$RELEASES"/*/ 2>/dev/null | sort | head -n -"$KEEP" | while read -r old; do
    old="${old%/}"
    [[ "$old" == "$NEW" || "$old" == "$PREV" ]] || rm -rf "$old"
  done
  exit 0
fi

if [[ -n "$PREV" && -d "$PREV" ]]; then
  log "ROLLBACK to $(basename "$PREV")"
  switch_to "$PREV"
  eval "$RESTART_CMD"
  if healthy; then log "rolled back; previous release is live again"; else log "previous release is unhealthy too — investigate now"; fi
else
  log "no previous release to roll back to"
fi
exit 1
