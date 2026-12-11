from __future__ import annotations

import importlib.util
import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/virtual-unit/anim_audit.py"
SPEC = importlib.util.spec_from_file_location("anim_audit", SCRIPT)
AA = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(AA)


def test_animation_audit_two_faces_and_committed_report():
    try:
        result = AA.audit(["atlas", "glow"])
    except RuntimeError as exc:
        if str(exc) == "renderer-unavailable":
            pytest.skip("Firmware parts core unavailable; set MAIPAI_PARTS_CORE to maipai_parts_core.h.")
        raise
    assert set(result) == {"version", "faces", "face_names", "thresholds"}
    assert result["face_names"] == ["atlas", "glow"]
    for face in result["faces"]:
        assert {"name", "verdict", "flags", "signature", "frames", "speaking", "emotions", "pairwise"} <= set(face)
    glow = next(face for face in result["faces"] if face["name"] == "glow")
    assert glow["speaking"]["verdict"] == "NO MOUTH (halo or eyes carry speech)"
    assert AA.mouth_level_flags([3, 9, 20, 20], mouth_band_pixels=1000)
    assert not AA.mouth_level_flags([3, 9, 20, 30], mouth_band_pixels=1000)
    assert chr(0x2014) not in AA.html_page(result)
    report = json.loads((ROOT / "docs/dev/anim-audit.json").read_text())
    assert report["face_names"] == [face["name"] for face in report["faces"]]
    assert len(report["faces"]) == 15
