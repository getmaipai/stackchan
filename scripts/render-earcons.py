#!/usr/bin/env python3
"""Render the seven StackChan earcons (needs_you, plug_in, charged, unplug, offline, goodbye, shutter) and their manifest.
Deterministic: synthesized soft-bell sine partials with a short envelope, encoded as Ogg Opus mono 16 kHz (the format the unit's
player already decodes for its five shipped tones). One definition: this script runs host/scripts/render_unit_sounds.py (numpy,
ffmpeg with libopus). Writes host/maipai_body/bodies/stackchan/firmware/assets/sounds/snd_<name>.ogg and sounds.json (name, ms,
bytes, sha256, night/day gate rule). Usage: python3 scripts/render-earcons.py [--check]   (--check fails when committed files differ).
Placement: unit assets (flash, embedded in the app image; no RAM). Upstream: none."""
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.argv[0] = str(ROOT / "host" / "scripts" / "render_unit_sounds.py")
runpy.run_path(sys.argv[0], run_name="__main__")
