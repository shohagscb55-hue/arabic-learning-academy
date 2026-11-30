#!/usr/bin/env bash
# Rollback drill: runs deploy.sh / rollback.sh for real against a throw-away directory.
# Builds are skipped (SKIP_BUILD=1) and services are simulated: a small health server answers 503 while the
# live release is the one marked "bad", so the automatic rollback path is exercised.
#   infrastructure/deployment/drills/rollback_drill.sh [repo-path]
set -uo pipefail
SRC="$(cd "${1:-$(dirname "$0")/../../..}" && pwd)"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
PY="${PY:-python3}"
BASE="$(mktemp -d)"
PORT="${PORT:-18765}"
export BASE SKIP_BUILD=1 SWITCH_MODE="${SWITCH_MODE:-symlink}" HEALTH_URLS="http://127.0.0.1:$PORT/" HEALTH_TRIES=3 HEALTH_SLEEP=0.3
export RESTART_CMD="bash $BASE/restart.sh"
fail=0
check() { if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; fail=1; fi; }
live() { if [[ "$SWITCH_MODE" == "pointer" ]]; then cat "$BASE/current.release"; else readlink -f "$BASE/current"; fi; }

git clone --quiet --mirror "$SRC" "$BASE/repo"
GOOD="$(git -C "$BASE/repo" rev-parse --short HEAD~1)"
BAD="$(git -C "$BASE/repo" rev-parse --short HEAD)"

# "Restarting" = the health server starts answering for the live release: 503 if it is the bad commit.
cat > "$BASE/restart.sh" <<'EOF'
if [[ "$SWITCH_MODE" == "pointer" ]]; then live="$(cat "$BASE/current.release")"; else live="$(readlink -f "$BASE/current")"; fi
rev="$(cat "$live/REVISION")"
if [[ -n "${BAD_COMMIT:-}" && "$rev" == "$BAD_COMMIT" ]]; then echo 503 > "$BASE/health"; else echo 200 > "$BASE/health"; fi
EOF
# Python may be a Windows build: give it a native path.
PYBASE="$BASE"; command -v cygpath >/dev/null && PYBASE="$(cygpath -m "$BASE")"
cat > "$BASE/health.py" <<EOF
import http.server, pathlib
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        code = int((pathlib.Path(r"$PYBASE") / "health").read_text() or 503)
        self.send_response(code); self.end_headers(); self.wfile.write(b"ok" if code == 200 else b"fail")
    def log_message(self, *a): pass
http.server.HTTPServer(("127.0.0.1", $PORT), H).serve_forever()
EOF
echo 503 > "$BASE/health"
"$PY" "$BASE/health.py" & SERVER=$!
trap 'kill $SERVER 2>/dev/null; rm -rf "$BASE"' EXIT
sleep 1

echo "--- 1. deploy a good release ($GOOD)"
BAD_COMMIT="$BAD" "$HERE/deploy.sh" "$GOOD" > "$BASE/log1" 2>&1; rc=$?
R1="$(live)"
check "good release deployed (exit 0)" '[[ $rc == 0 ]]'
check "live release is $GOOD" '[[ "$(cat "$R1/REVISION")" == "$GOOD" ]]'
sleep 1

echo "--- 2. deploy a release whose health check fails ($BAD)"
BAD_COMMIT="$BAD" "$HERE/deploy.sh" "$BAD" > "$BASE/log2" 2>&1; rc=$?
check "failed deploy exits non-zero" '[[ $rc != 0 ]]'
check "automatic rollback: previous release live again" '[[ "$(live)" == "$R1" ]]'
check "deploy log says ROLLBACK" 'grep -q "ROLLBACK" "$BASE/log2"'
check "site healthy after rollback" '[[ "$(cat "$BASE/health")" == 200 ]]'
sleep 1

echo "--- 3. deploy the fixed release ($BAD now healthy)"
BAD_COMMIT="" "$HERE/deploy.sh" "$BAD" > "$BASE/log3" 2>&1; rc=$?
R3="$(live)"
check "fixed release deployed" '[[ $rc == 0 && "$(cat "$R3/REVISION")" == "$BAD" ]]'

echo "--- 4. manual rollback to the previous release"
BAD_COMMIT="" "$HERE/rollback.sh" > "$BASE/log4" 2>&1; rc=$?
check "manual rollback succeeded" '[[ $rc == 0 ]]'
check "live release is the one before ($GOOD or the failed $BAD)" '[[ "$(live)" != "$R3" ]]'

echo "--- logs"
sed 's/^/  /' "$BASE/log2"
[[ $fail == 0 ]] && echo "ROLLBACK DRILL PASSED" || echo "ROLLBACK DRILL FAILED"
exit $fail
