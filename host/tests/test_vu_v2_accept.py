"""The acceptance tool for the robot's V2 animation (scripts/virtual-unit/v2_accept.py)."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/virtual-unit/v2_accept.py"
sys.path.insert(0, str(ROOT / "scripts/virtual-unit"))
spec = importlib.util.spec_from_file_location("v2_accept_mod", SCRIPT)
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)


@pytest.fixture(scope="module")
def looks():
    try:
        return A.Looks()
    except SystemExit:
        pytest.skip("the face renderer cannot be built here (set MAIPAI_PARTS_CORE)")


def _capture(looks, tmp_path, name, frame, offsets, file):
    composed, _ = A.compose(looks.layers("atlas", looks.poses_of(frame)), offsets)
    A.PC.write_png(tmp_path / file, A.W, A.H, composed)


def test_an_unmoved_frame_equals_the_plain_picture(looks):
    layers = looks.layers("atlas", looks.poses_of({"frame": "neutral"}))
    composed, boxes = A.compose(layers, {})
    rows = A.judge(composed, boxes, looks.plain("atlas", {"frame": "neutral"}))
    assert all(r["ok"] for r in rows.values()), rows
    assert rows["whole"]["changed_pct"] == 0.0


def test_a_sequence_passes_when_the_robot_frame_matches_and_fails_when_a_part_is_off(looks, tmp_path):
    offsets = {"eyeL": {"dx": 3, "dy": -1, "sx": 1.0, "sy": 0.8}, "mouth": {"dx": 2, "dy": 1}}
    _capture(looks, tmp_path, "atlas", {"frame": "listening"}, offsets, "good.png")
    _capture(looks, tmp_path, "atlas", {"frame": "listening"}, dict(offsets, eyeL={"dx": 10, "dy": 4, "sx": 1.0, "sy": 0.8}), "bad.png")
    seq = {"recipe": "atlas", "frames": [{"capture": "good.png", "frame": "listening", "offsets": offsets},
                                         {"capture": "bad.png", "frame": "listening", "offsets": offsets}]}
    results = A.check_sequence(seq, tmp_path, looks=looks)
    assert results[0]["ok"] is True
    assert results[1]["ok"] is False and not results[1]["parts"]["eyeL"]["ok"] and results[1]["parts"]["mouth"]["ok"]


def test_the_self_test_and_the_cli_exit_codes(looks, tmp_path):
    assert subprocess.run([sys.executable, str(SCRIPT), "--self-test"], capture_output=True, text=True, timeout=300).returncode == 0
    (tmp_path / "seq.json").write_text(json.dumps({"recipe": "atlas", "frames": [{"capture": "missing.png", "frame": "neutral"}]}))
    res = subprocess.run([sys.executable, str(SCRIPT), "--sequence", str(tmp_path / "seq.json"), "--captures", str(tmp_path)], capture_output=True, text=True, timeout=300)
    assert res.returncode == 2 and "Cannot run" in res.stdout
    assert subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, timeout=60).returncode == 2


def test_a_capture_of_the_wrong_size_is_refused_with_a_sentence(looks, tmp_path):
    A.PC.write_png(tmp_path / "small.png", 8, 8, bytes(8 * 8 * 3))
    with pytest.raises(ValueError, match="must be 320 by 240"):
        A.check_sequence({"recipe": "atlas", "frames": [{"capture": "small.png", "frame": "neutral"}]}, tmp_path, looks=looks)
