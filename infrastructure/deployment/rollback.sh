#!/usr/bin/env bash
# Manual rollback to an earlier release (code only; the database keeps its current schema).
#   infrastructure/deployment/rollback.sh            -> the release before the live one
#   infrastructure/deployment/rollback.sh 20261130.. -> a specific release
set -euo pipefail
BASE="${BASE:-/home/arabic}"
RELEASES="$BASE/releases"
CURRENT="$BASE/current"
RESTART_CMD="${RESTART_CMD:-sudo systemctl restart arabic-backend arabic-frontend}"
SWITCH_MODE="${SWITCH_MODE:-symlink}"

if [[ "$SWITCH_MODE" == "pointer" ]]; then live="$(cat "$BASE/current.release")"; else live="$(readlink -f "$CURRENT")"; fi
if [[ -n "${1:-}" ]]; then
  target="$RELEASES/$1"
else
  target="$(ls -1d "$RELEASES"/*/ | sed 's:/$::' | sort | grep -B1 -x "$live" | head -1)"
fi
[[ -d "$target" && "$target" != "$live" ]] || { echo "no earlier release found (live: $live)" >&2; exit 1; }

echo "rolling back: $(basename "$live") -> $(basename "$target") ($(cat "$target/REVISION" 2>/dev/null))"
if [[ "$SWITCH_MODE" == "pointer" ]]; then
  echo "$target" > "$BASE/current.release.tmp" && mv -f "$BASE/current.release.tmp" "$BASE/current.release"
else
  ln -sfn "$target" "$CURRENT.tmp" && mv -Tf "$CURRENT.tmp" "$CURRENT"
fi
eval "$RESTART_CMD"
echo "done — check https://<domain>/api/v1/health/ready/"
