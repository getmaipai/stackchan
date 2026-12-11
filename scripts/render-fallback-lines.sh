#!/usr/bin/env bash
# Intent: render the robot's fallback lines (maipai_bot_host/speech/fallback_lines.py in the commons bot-host package) through the local speech server while it is up, so the robot can answer when the server is down.
# Usage: bash scripts/render-fallback-lines.sh [OUT_DIR]   (default: $MAIPAI_FALLBACK_LINES_DIR, else ~/stackchan-models/fallback-lines; it survives lab data resets, and the host reads the same folder)
# Placement: host tooling. Upstream: none.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
URL="${MAIPAI_SPEECH_URL:-http://127.0.0.1:18001}"
OUT="${1:-${MAIPAI_FALLBACK_LINES_DIR:-}}"
OUT="${OUT:-$HOME/stackchan-models/fallback-lines}"
PY="$HOME/stackchan-models/venv/bin/python"; [ -x "$PY" ] || PY="$ROOT/host/.venv/bin/python"; [ -x "$PY" ] || PY=python3  # standard library only: the table is read from the module's source, nothing is imported
mkdir -p "$OUT"
SPEECH="$(ls -d "$ROOT"/host/.venv/lib/python*/site-packages/maipai_bot_host/speech 2>/dev/null | head -1)"  # the shared speech package (maipai_bot_host.speech) lives in the host venv; run uv sync in host/ if this is empty
[ -n "$SPEECH" ] || { echo "fallback lines: the shared speech package is not installed. Run uv sync in host/, then run this again." >&2; exit 1; }
exec "$PY" -I - "$URL" "$OUT" "$SPEECH" <<'PYEOF'
import ast, hashlib, json, os, sys, urllib.request
url, out, speech = sys.argv[1], sys.argv[2], sys.argv[3]
voice = json.load(open(f"{speech}/clip_voice.json"))  # the one voice source (owner rule 2026-11-25)
manifest = {"voice": {"id": voice["id"]}, "clips": {}}
LINES = {}
for node in ast.parse(open(f"{speech}/fallback_lines.py").read()).body:
    if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == "LINES":
        LINES = ast.literal_eval(node.value)
if not LINES:
    print("fallback lines: could not read the line table from fallback_lines.py. Check the file, then run this again.", file=sys.stderr); sys.exit(1)
done = 0
for stem, text in LINES.items():
    req = urllib.request.Request(url + "/v1/audio/speech", data=json.dumps({"input": text, "speed": float(voice["speed"])}).encode(), headers={"Content-Type": "application/json"})
    try:
        wav = urllib.request.urlopen(req, timeout=60).read()
    except Exception as exc:
        print(f"fallback lines: the speech server at {url} did not answer ({exc}). Run scripts/speech-health.sh --fix, then run this again.", file=sys.stderr)
        sys.exit(1)
    if wav[:4] != b"RIFF":
        print(f"fallback lines: the speech server answered {stem} with something that is not audio. Read ~/stackchan-models/speech.log.", file=sys.stderr)
        sys.exit(1)
    with open(f"{out}/{stem}.wav.tmp", "wb") as f:
        f.write(wav)
    os.replace(f"{out}/{stem}.wav.tmp", f"{out}/{stem}.wav")
    manifest["clips"][f"{stem}.wav"] = {"text_sha256": hashlib.sha256(text.encode()).hexdigest(), "sha256": hashlib.sha256(wav).hexdigest()}
    done += 1
with open(f"{out}/manifest.json.tmp", "w") as f:
    json.dump(manifest, f, indent=2)
os.replace(f"{out}/manifest.json.tmp", f"{out}/manifest.json")
print(f"fallback lines: rendered {done} lines into {out}")
PYEOF
