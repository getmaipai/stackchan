#!/usr/bin/env bash
# Intent: undo scripts/run-host-lab.sh: stop the lab host, prove the live data folder is byte-identical to what it was, and start the live login job again.
# Usage: bash scripts/restore-live-host.sh
# Placement: host tooling. Upstream: none.
set -euo pipefail
bash "$(cd "$(dirname "$0")" && pwd)/robot-lease.sh" gate "restore-live-host.sh" || exit 7   # the robot lease: one session at a time (docs/design/robot-lease.md)
LIVE_DATA="${MAIPAI_LIVE_DATA:-$HOME/stackchan-models/hostdata}"
STATE="${TMPDIR:-/tmp}/stackchan-lab"
LABEL="com.maipai.stackchan-host"
mkdir -p "$STATE"
# One lab or restore at a time: two sessions running these at once is how the old host came back (a lock folder, removed on exit)
if ! mkdir "$STATE/lock" 2>/dev/null; then
  echo "Another lab or restore run is in progress (lock $STATE/lock). Wait for it to finish; if none is running, remove that folder and run this again." >&2; exit 6
fi
trap 'rmdir "$STATE/lock" 2>/dev/null || true' EXIT
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
[ -f "$STATE/guard.pid" ] && kill "$(cat "$STATE/guard.pid")" 2>/dev/null || true
rm -f "$STATE/guard.pid"
if [ -f "$STATE/lab.pid" ] && kill -0 "$(cat "$STATE/lab.pid")" 2>/dev/null; then
  kill "$(cat "$STATE/lab.pid")" 2>/dev/null || true
  for i in 1 2 3 4 5 6 7 8 9 10; do kill -0 "$(cat "$STATE/lab.pid")" 2>/dev/null || break; sleep 1; done
  echo "stopped the lab host"
fi
rm -f "$STATE/lab.pid"
if [ -f "$STATE/live-before.sha" ]; then
  (cd "$LIVE_DATA" && find . -type f ! -name '*.log' ! -path './logs/*' -print0 | sort -z | xargs -0 shasum -a 256 2>/dev/null) > "$STATE/live-after.sha"
  if diff -q "$STATE/live-before.sha" "$STATE/live-after.sha" >/dev/null; then
    echo "live data folder: byte-identical to before ($(wc -l < "$STATE/live-after.sha" | tr -d ' ') files)"
  else
    echo "WARNING: the live data folder changed while the lab ran:" >&2
    diff "$STATE/live-before.sha" "$STATE/live-after.sha" >&2 || true
  fi
fi
if [ ! -f "$PLIST" ]; then
  echo "The login job file $PLIST is missing, so the live host was not started. Recreate it (docs/user/run-as-a-service.md, Run the host from a checkout), then run this again." >&2; exit 5
fi
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
bash "$(cd "$(dirname "$0")" && pwd)/start-speech-server.sh" "$HOME/.config/maipai/robot.toml" || echo "  (the speech server did not start; read ~/stackchan-models/speech.log)"
RESTART_EPOCH=$(date +%s)
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "started the live login job $LABEL"
HOST_ENV="${MAIPAI_HOST_ENV:-$HOME/.config/maipai/stackchan-host.env}"
SETTINGS_PORT=$( { grep '^export MAIPAI_STACKCHAN_SETTINGS_PORT=' "$HOST_ENV" 2>/dev/null || true; } | tail -n 1 | sed 's/^export MAIPAI_STACKCHAN_SETTINGS_PORT=//' )
[[ "$SETTINGS_PORT" =~ ^[0-9]+$ ]] || SETTINGS_PORT=9782
FACE_PRESENT=0
FACE_WAIT_SECONDS="${MAIPAI_FACE_WAIT_SECONDS:-180}"
FACE_RETRY_SECONDS="${MAIPAI_FACE_RETRY_SECONDS:-5}"
FACE_DEADLINE=$((SECONDS + FACE_WAIT_SECONDS))
while [ "$SECONDS" -lt "$FACE_DEADLINE" ]; do
  if python3 - "$SETTINGS_PORT" <<'PY'
import json
import sys
from urllib.parse import quote
import urllib.request

try:
    root = f"http://127.0.0.1:{int(sys.argv[1])}"
    with urllib.request.urlopen(root + "/api/stackchan/health", timeout=1) as response:
        health = json.loads(response.read())
    unit = next((item.get("unit") for item in health.get("units", []) if item.get("connected") and item.get("unit")), None)
    if unit is None:
        raise SystemExit(1)
    with urllib.request.urlopen(root + "/api/stackchan/faces/" + quote(str(unit), safe=""), timeout=1) as response:
        face = json.loads(response.read())
    look = face.get("look") or {}
    present = face.get("problem") is None and bool(look.get("recipe") or look.get("label"))
    raise SystemExit(0 if present else 1)
except Exception:
    raise SystemExit(1)
PY
  then
    FACE_PRESENT=1
    break
  fi
  sleep "$FACE_RETRY_SECONDS"
done
if [ "$FACE_PRESENT" -eq 1 ]; then
  echo "face: present"
else
  echo "face: MISSING, see host log"
fi
python3 - "$LIVE_DATA/logs/host-launchd.log" "$RESTART_EPOCH" <<'PY'
from datetime import datetime
from pathlib import Path
import sys

try:
    lines = Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace").splitlines()[-200:]
except OSError:
    raise SystemExit(0)

def stamp(line):
    try:
        return datetime.strptime(line[:23], "%Y-%m-%d %H:%M:%S,%f").timestamp()
    except ValueError:
        return 0

restart = float(sys.argv[2])
heal_terms = ("shows no face", "could not heal the missing face")
pending = [(stamp(line), i) for i, line in enumerate(lines) if any(term in line for term in heal_terms) and stamp(line) >= restart]
if pending:
    when, index = pending[-1]
    later_success = any(stamp(line) > when and any(term in line.lower() for term in ("face healed", "face installed", "face repair succeeded")) for line in lines[index + 1:])
    if 0 <= datetime.now().timestamp() - when <= 60 and not later_success:
        print("face: heal still working, see host log")
PY
