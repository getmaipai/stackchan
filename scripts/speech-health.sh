#!/usr/bin/env bash
# Intent: say in one line whether the local speech server (speech-to-text and text-to-speech, 127.0.0.1:18001) works: one listener, an HTTP answer on /health and a real tiny speech-to-text call.
# Usage: bash scripts/speech-health.sh [--fix]   Exit 0 healthy, 1 not. --fix asks launchd to restart the job (scripts/install-speech-launchagent.sh) and checks again.
# Test hooks: MAIPAI_SPEECH_DIR (default ~/stackchan-models), MAIPAI_SPEECH_PORT (default 18001), MAIPAI_SPEECH_LABEL.
# Placement: host tooling. Upstream: none.
set -u
DIR="${MAIPAI_SPEECH_DIR:-$HOME/stackchan-models}"
PORT="${MAIPAI_SPEECH_PORT:-18001}"
LABEL="${MAIPAI_SPEECH_LABEL:-com.maipai.stackchan-speech}"
FIX=0; [ "${1:-}" = "--fix" ] && FIX=1
VENV_PY="$DIR/venv/bin/python"

probe() {  # prints "ok <pid> <ms>" or "bad <reason and what to do>"
  if [ ! -x "$VENV_PY" ]; then echo "bad the speech Python environment $VENV_PY is missing; recreate it, then run scripts/install-speech-launchagent.sh"; return; fi
  local pids n
  pids="$(lsof -nP -iTCP:"$PORT" -sTCP:LISTEN -t 2>/dev/null | sort -u)"
  n="$(printf '%s' "$pids" | grep -c . || true)"
  if [ "$n" = 0 ]; then echo "bad nothing listens on port $PORT; run scripts/speech-health.sh --fix"; return; fi
  if [ "$n" != 1 ]; then echo "bad $n programs listen on port $PORT (pids $(echo $pids)); stop the extra ones, then run scripts/install-speech-launchagent.sh"; return; fi
  "$VENV_PY" -I - "$PORT" "$pids" <<'PYEOF'
import io, json, sys, time, urllib.request, uuid, wave
port, pid = sys.argv[1], sys.argv[2]
base = f"http://127.0.0.1:{port}"
try:
    if json.load(urllib.request.urlopen(base + "/health", timeout=5)).get("ok") is not True:
        print("bad /health did not say ok; read speech.log and run scripts/speech-health.sh --fix"); sys.exit(0)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b"\0\0" * 8000)  # half a second of silence
    b = uuid.uuid4().hex
    body = (f"--{b}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"t.wav\"\r\nContent-Type: audio/wav\r\n\r\n").encode() + buf.getvalue() + f"\r\n--{b}--\r\n".encode()
    t = time.monotonic()
    req = urllib.request.Request(base + "/v1/audio/transcriptions", data=body, headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    if "text" not in json.load(urllib.request.urlopen(req, timeout=30)):
        print("bad the speech-to-text call answered without text; read speech.log and run scripts/speech-health.sh --fix"); sys.exit(0)
    print(f"ok {pid} {int((time.monotonic() - t) * 1000)}")
except Exception as exc:
    print(f"bad the speech server did not answer a real call ({type(exc).__name__}); run scripts/speech-health.sh --fix")
PYEOF
}

out="$(probe)"
if [ "${out%% *}" != ok ] && [ "$FIX" = 1 ]; then
  if launchctl print "gui/$(id -u)/$LABEL" >/dev/null 2>&1; then
    launchctl kickstart -k "gui/$(id -u)/$LABEL" >/dev/null 2>&1
    for _ in $(seq 1 60); do out="$(probe)"; [ "${out%% *}" = ok ] && break; sleep 1; done
  else
    out="bad the launchd job $LABEL is not installed; run scripts/install-speech-launchagent.sh"
  fi
fi
if [ "${out%% *}" = ok ]; then
  set -- $out
  echo "speech server: healthy (pid $2, port $PORT, speech-to-text answered in $3 ms)"
  exit 0
fi
echo "speech server: DOWN (${out#bad }). Log: $DIR/speech.log"
exit 1
