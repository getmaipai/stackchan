#!/usr/bin/env bash
# Intent: the host's local speech engines (speech-to-text and text-to-speech) run as a small program on this computer (~/stackchan-models/speech_server.py, port 18001) when
# robot.toml [llm] stt_url or tts_url points at 127.0.0.1. After a reboot nothing starts it, and the robot hears the wake word but never answers (2026-11-20). This starts it when
# robot.toml points at this computer and nothing listens on that port; it never touches a program it did not start, never pattern-kills, records its pid in speech.pid and logs to speech.log.
# Usage: bash scripts/start-speech-server.sh [path/to/robot.toml]   (default ~/.config/maipai/robot.toml; MAIPAI_ROBOT_TOML wins)
# Test hooks: MAIPAI_SPEECH_DIR (default ~/stackchan-models), MAIPAI_SPEECH_CMD (the command to run, default venv python + speech_server.py).
# When the launchd job is installed (scripts/install-speech-launchagent.sh) this asks launchd to start it; either way only the venv Python runs it, never the system Python.
# Placement: host tooling. Upstream: none.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/host/.venv/bin/python"; [ -x "$PY" ] || PY="$(command -v python3.13 || command -v python3.12 || command -v python3.11 || echo python3)"  # tomllib needs 3.11 or newer (the system python3 is older)
TOML="${1:-${MAIPAI_ROBOT_TOML:-$HOME/.config/maipai/robot.toml}}"
DIR="${MAIPAI_SPEECH_DIR:-$HOME/stackchan-models}"
if [ ! -f "$TOML" ]; then echo "speech server: no robot.toml at $TOML, nothing to do"; exit 0; fi
PORT="$("$PY" - "$TOML" <<'PYEOF'
import sys, tomllib, urllib.parse
try:
    llm = tomllib.load(open(sys.argv[1], "rb")).get("llm", {})
except Exception:
    sys.exit(0)
for key in ("stt_url", "tts_url"):
    url = llm.get(key) or ""
    u = urllib.parse.urlparse(url)
    if u.hostname in ("127.0.0.1", "localhost") and u.port:
        print(u.port)
        break
PYEOF
)"
if [ -z "$PORT" ]; then echo "speech server: robot.toml does not point the speech engines at this computer, nothing to do"; exit 0; fi
if "$PY" - "$PORT" <<'PYEOF'
import socket, sys
s = socket.socket(); s.settimeout(1)
try:
    s.connect(("127.0.0.1", int(sys.argv[1])))
except OSError:
    sys.exit(1)
sys.exit(0)
PYEOF
then echo "speech server: port $PORT already has a listener, left alone"; exit 0; fi
CMD="${MAIPAI_SPEECH_CMD:-}"
LABEL="com.maipai.stackchan-speech"
if [ -z "$CMD" ] && [ -z "${MAIPAI_SPEECH_DIR:-}" ] && launchctl print "gui/$(id -u)/$LABEL" >/dev/null 2>&1; then
  launchctl kickstart "gui/$(id -u)/$LABEL" >/dev/null 2>&1
  for _ in $(seq 1 60); do
    if "$PY" - "$PORT" <<'PYEOF'
import socket, sys
s = socket.socket(); s.settimeout(1)
try:
    s.connect(("127.0.0.1", int(sys.argv[1])))
except OSError:
    sys.exit(1)
PYEOF
    then echo "speech server: started by launchd ($LABEL) on port $PORT"; exit 0; fi
    sleep 0.5
  done
  echo "speech server: launchd job $LABEL did not open port $PORT in 30 s. Read $DIR/speech.log, then run scripts/speech-health.sh --fix." >&2; exit 4
fi
if [ -z "$CMD" ]; then
  if [ ! -x "$DIR/venv/bin/python" ] || [ ! -f "$DIR/speech_server.py" ]; then
    echo "speech server: robot.toml wants one on port $PORT but $DIR/speech_server.py is missing. Put it there, then run this again." >&2; exit 3
  fi
  CMD="$DIR/venv/bin/python $DIR/speech_server.py"
fi
mkdir -p "$DIR"
# shellcheck disable=SC2086
nohup nice -n 5 $CMD >> "$DIR/speech.log" 2>&1 &
echo $! > "$DIR/speech.pid"
for _ in $(seq 1 40); do
  if "$PY" - "$PORT" <<'PYEOF'
import socket, sys
s = socket.socket(); s.settimeout(1)
try:
    s.connect(("127.0.0.1", int(sys.argv[1])))
except OSError:
    sys.exit(1)
PYEOF
  then echo "speech server: started (pid $(cat "$DIR/speech.pid")) on port $PORT"; exit 0; fi
  sleep 0.5
done
echo "speech server: started pid $(cat "$DIR/speech.pid") but port $PORT did not answer in 20 s. Read $DIR/speech.log." >&2
exit 4
