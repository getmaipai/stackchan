#!/usr/bin/env bash
# Intent: supervise the local speech server with a user LaunchAgent (com.maipai.stackchan-speech): starts at login, restarts within 5 s whenever it dies, always with the venv Python.
# Hands over cleanly from a speech server somebody started by hand (pid in speech.pid): the old process is stopped only when it is that server, then the job starts the new one.
# Usage: bash scripts/install-speech-launchagent.sh [--uninstall]
# Test hooks: MAIPAI_SPEECH_DIR (default ~/stackchan-models), MAIPAI_LAUNCH_DIR (default ~/Library/LaunchAgents).
# Placement: host tooling. Upstream: none.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIR="${MAIPAI_SPEECH_DIR:-$HOME/stackchan-models}"
LAUNCH_DIR="${MAIPAI_LAUNCH_DIR:-$HOME/Library/LaunchAgents}"
LABEL="com.maipai.stackchan-speech"
PLIST="$LAUNCH_DIR/$LABEL.plist"
DOMAIN="gui/$(id -u)"
if [ "${1:-}" = "--uninstall" ]; then
  launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null; rm -f "$PLIST"; echo "speech server: launchd job removed"; exit 0
fi
case "$DIR/venv/bin/python" in *"/usr/bin/python"*) echo "speech server: refusing the system Python." >&2; exit 2 ;; esac
if [ ! -x "$DIR/venv/bin/python" ] || [ ! -f "$DIR/speech_server.py" ]; then
  echo "speech server: $DIR/venv/bin/python or $DIR/speech_server.py is missing. Put them there, then run this again." >&2; exit 3
fi
if ! "$DIR/venv/bin/python" -I -c 'import numpy, sherpa_onnx, aiohttp' 2>/dev/null; then
  echo "speech server: the venv at $DIR/venv lacks numpy, sherpa_onnx or aiohttp. Reinstall them into that venv, then run this again." >&2; exit 3
fi
mkdir -p "$LAUNCH_DIR"
sed "s#__DIR__#$DIR#g" "$ROOT/scripts/launchd/$LABEL.plist.template" > "$PLIST.new"
plutil -lint "$PLIST.new" >/dev/null || { rm -f "$PLIST.new"; echo "speech server: the generated job file is invalid; check scripts/launchd/$LABEL.plist.template." >&2; exit 4; }
mv "$PLIST.new" "$PLIST"
# 1. unload a previous version of this job, if any
launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null && sleep 1
# 2. stop the hand-started server (only a program that is speech_server.py, never anything else on the port)
if [ -f "$DIR/speech.pid" ]; then
  old="$(cat "$DIR/speech.pid" 2>/dev/null)"
  if [ -n "$old" ] && ps -o command= -p "$old" 2>/dev/null | grep -q speech_server.py; then
    kill "$old" 2>/dev/null
    for _ in $(seq 1 20); do kill -0 "$old" 2>/dev/null || break; sleep 0.5; done
    kill -0 "$old" 2>/dev/null && kill -9 "$old" 2>/dev/null
    echo "speech server: stopped the hand-started server (pid $old)"
  fi
  rm -f "$DIR/speech.pid"
fi
# 3. start the supervised one
launchctl bootstrap "$DOMAIN" "$PLIST" || { echo "speech server: launchd refused the job. Read: launchctl print $DOMAIN/$LABEL" >&2; exit 5; }
launchctl enable "$DOMAIN/$LABEL" 2>/dev/null
for _ in $(seq 1 90); do
  pid="$(launchctl print "$DOMAIN/$LABEL" 2>/dev/null | awk '/^[[:space:]]*pid = /{print $3; exit}')"
  [ -n "${pid:-}" ] && curl -fs -m2 "http://127.0.0.1:${MAIPAI_SPEECH_PORT:-18001}/health" >/dev/null 2>&1 && break
  sleep 1
done
[ -n "${pid:-}" ] && echo "$pid" > "$DIR/speech.pid"
bash "$ROOT/scripts/speech-health.sh"
