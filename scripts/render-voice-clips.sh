#!/usr/bin/env bash
# Intent: render every pre-recorded speech clip (the unit's offline phrases and the host fallback lines) in the one character voice named in clip_voice.json of the shared speech package (commons bot-host); a voice change regenerates everything.
# Usage: bash scripts/render-voice-clips.sh   (the local speech server must be up: scripts/speech-health.sh)
# Placement: host tooling. Upstream: none. Firmware clips (assets/phrases) reach the robot at the next flash.
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
URL="${MAIPAI_SPEECH_URL:-http://127.0.0.1:18001}"
RUN=(/opt/homebrew/bin/uv run --no-project --python 3.12 --with numpy python); command -v uv >/dev/null 2>&1 && RUN=(uv run --no-project --python 3.12 --with numpy python)  # the host venv is not needed: the renderer uses numpy and the standard library
echo "voice: $(python3 -c "import json,sys,glob;print(json.load(open(glob.glob(sys.argv[1])[0]))['id'])" "$ROOT/host/.venv/lib/python*/site-packages/maipai_bot_host/speech/clip_voice.json")"
PYTHONPATH="$ROOT/host/scripts" "${RUN[@]}" "$ROOT/host/scripts/render_unit_phrases.py" --tts "$URL"
bash "$ROOT/scripts/render-fallback-lines.sh"
python3 "$ROOT/scripts/voice-clips-check.py"
