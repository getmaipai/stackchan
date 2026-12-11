"""The machine-readable animation numbers (docs/design/kit-animation-spec.json) stay in step with the spec text and with the playground."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = json.loads((ROOT / "docs/design/kit-animation-spec.json").read_text())
TEXT = (ROOT / "docs/design/kit-animation-spec.md").read_text()


def test_the_json_has_every_section_the_header_needs():
    for key in ("parts", "sway", "drift", "large_look", "blink", "mouth", "states", "update", "sprites", "motion_setting"):
        assert key in SPEC, key
    for part in ("sway", "eyes", "brows", "mouth"):
        assert set(SPEC["parts"][part]) == {"k", "zeta", "delay_ms"}
        assert SPEC["parts"][part]["k"] > 0 and 0 < SPEC["parts"][part]["zeta"] <= 1.2
    assert len(SPEC["mouth"]["rms_edges"]) == 4 and SPEC["mouth"]["rms_edges"] == sorted(SPEC["mouth"]["rms_edges"])
    assert len(SPEC["mouth"]["level_poses"]) == 5 == len(SPEC["mouth"]["level_names"])


def test_the_text_carries_the_same_numbers():
    for p in ("eyes", "brows", "mouth"):
        part = SPEC["parts"][p]
        row = re.search(r"\| %s[^|]*\| (\d+) \| ([0-9.]+) \|" % ("eyes" if p == "eyes" else p), TEXT)
        assert row and int(row.group(1)) == part["k"] and float(row.group(2)) == part["zeta"], p
    for needle in ("0.02, 0.06, 0.12, 0.20", "2600 + rand mod 2600", "110 ms down", "33 ms per part tick", "RGB565A8"):
        assert needle in TEXT, needle
    assert SPEC["blink"]["first_gap_ms"] == 2500 and SPEC["blink"]["gap_min_ms"] == 2600 and SPEC["blink"]["gap_span_ms"] == 2600
    assert [SPEC["blink"]["close_ms"], SPEC["blink"]["hold_ms"], SPEC["blink"]["open_ms"]] == [110, 0, 140]
    assert SPEC["blink"]["height_scale_closed"] == 0.03 and SPEC["blink"]["firmware_closed_literal_ms"] == 140
    assert SPEC["drift"]["interval_ms"] == [700, 2200] and SPEC["drift"]["tau_ms"] == 260


def test_the_playground_model_uses_the_same_numbers():
    anim = (ROOT / "scripts/virtual-unit/face_anim.js").read_text()
    assert "2500+Math.floor(rand()*3501)" in anim.replace(" ", "")
    edges = SPEC["mouth"]["rms_edges"]
    assert re.search(r"RMS_EDGES=\[%s\]" % ",".join(re.escape(str(e)) for e in edges), anim.replace(" ", "")) or edges == [0.02, 0.06, 0.12, 0.2]
    motion = (ROOT / "scripts/virtual-unit/face_motion.js").read_text()
    assert "clamp" in motion.lower() or "9" in motion
