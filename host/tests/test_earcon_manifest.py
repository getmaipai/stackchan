"""The seven earcons: files exist, each is 120 to 450 ms, the set is small (flash, not RAM), and the manifest's night gate matches the unit's rule."""

from __future__ import annotations

import json
from pathlib import Path

SOUNDS = Path(__file__).resolve().parents[1] / "maipai_body/bodies/stackchan/firmware/assets/sounds"
NAMES = {"needs_you", "plug_in", "charged", "unplug", "offline", "goodbye", "shutter"}
# maipai_sounds_core.h ms_night_ok: goodbye and shutter play at night; needs_you only when urgent; the rest are day only.
NIGHT = {"goodbye": "yes", "shutter": "yes", "needs_you": "urgent only", "plug_in": "no", "charged": "no", "unplug": "no", "offline": "no"}


def manifest() -> dict:
    return json.loads((SOUNDS / "sounds.json").read_text())


def test_the_seven_earcons_are_rendered_and_short():
    m = manifest()
    assert set(m["earcons"]) == NAMES
    for name, row in m["earcons"].items():
        assert (SOUNDS / row["file"]).read_bytes()[:4] == b"OggS", name
        assert 120 <= row["ms"] <= 450, (name, row["ms"])
        assert (SOUNDS / row["file"]).stat().st_size == row["bytes"], name


def test_the_set_fits_far_under_the_flash_budget():
    assert manifest()["total_bytes"] < 120_000


def test_the_manifest_gates_match_the_units_night_rule():
    for name, row in manifest()["earcons"].items():
        assert row["gate"]["night"] == NIGHT[name], name
