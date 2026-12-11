#!/usr/bin/env python3
# Intent: fail when a pre-recorded speech clip lacks a manifest voice id matching clip_voice.json of the shared speech package (commons bot-host), or its text or file no longer matches the manifest (owner rule 2026-11-25).
# Usage: python3 scripts/voice-clips-check.py   (check.sh runs it; the host fallback lines are checked too when their folder exists)
# Placement: host tooling. Upstream: none.
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEECH = next(ROOT.glob("host/.venv/lib/python*/site-packages/maipai_bot_host/speech"), None)  # the shared speech package, installed in the host venv
if SPEECH is None:
    sys.exit("voice clips: the shared speech package is not installed. Run uv sync in host/, then run this again.")
VOICE = json.loads((SPEECH / "clip_voice.json").read_text())["id"]
PHRASES = ROOT / "host/maipai_body/bodies/stackchan/firmware/assets/phrases"
FALLBACK_PY = SPEECH / "fallback_lines.py"
problems: list[str] = []
FIX = "Run bash scripts/render-voice-clips.sh with the speech server up, then check again."


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


doc = json.loads((PHRASES / "phrases.json").read_text())
if doc.get("voice", {}).get("id") != VOICE:
    problems.append(f"phrases.json names voice {doc.get('voice', {}).get('id')!r}, not {VOICE!r}.")
for clip in doc["clips"]:
    path = PHRASES / clip["file"]
    if not path.is_file() or sha(path.read_bytes()) != clip["sha256"]:
        problems.append(f"{clip['file']} is missing or differs from its manifest checksum.")
    if clip.get("text_sha256") != sha(clip["text"].encode()):
        problems.append(f"{clip['file']} has no text hash matching its text.")
stray = {p.name for p in PHRASES.glob("ph_*.ogg")} - {c["file"] for c in doc["clips"]}
problems += [f"{name} is a clip with no manifest entry." for name in sorted(stray)]

# The host fallback lines live outside the repo (the host data folder); check them when present.
folder = Path(os.environ.get("MAIPAI_FALLBACK_LINES_DIR") or Path.home() / "stackchan-models/fallback-lines")
if folder.is_dir() and any(folder.glob("*.wav")):
    text = FALLBACK_PY.read_text()
    manifest_path = folder / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.is_file() else {}
    if manifest.get("voice", {}).get("id") != VOICE:
        problems.append(f"{folder} lines have voice {manifest.get('voice', {}).get('id')!r}, not {VOICE!r}.")
    for wav in sorted(folder.glob("*.wav")):
        entry = manifest.get("clips", {}).get(wav.name)
        if not entry or entry["sha256"] != sha(wav.read_bytes()):
            problems.append(f"{wav.name} has no manifest entry matching the file.")

if problems:
    print("voice clips: FAIL (every clip must be in the character voice " + VOICE + ")")
    for item in problems:
        print("  " + item)
    print(FIX)
    sys.exit(1)
print(f"voice clips: ok ({len(doc['clips'])} unit phrases, voice {VOICE})")
