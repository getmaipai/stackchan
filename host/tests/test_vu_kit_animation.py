"""The virtual unit's own kit face follows the simulated unit clock."""
from __future__ import annotations

import importlib.util
import json
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/virtual-unit"))
from vunit import VirtualUnit

RENDERER = ROOT / ".runs/vu-build/render"
pytestmark = pytest.mark.skipif(not RENDERER.exists(), reason="virtual unit renderer is not built; run build-face.sh first")


@contextmanager
def ready_unit():
    unit = VirtualUnit()
    with unit:
        assert unit.set_kit_face("atlas-L1")["ok"]
        unit.advance(2200)
        yield unit


def blink_times():
    with ready_unit() as unit:
        found = []
        previous = "neutral"
        returned = 0
        for _ in range(240):
            unit.advance(50)
            status = unit.kit_status()
            if status["frame_name"] == "blink" and previous != "blink":
                found.append(unit.now_ms)
            if previous == "blink" and status["frame_name"] == "neutral":
                returned += 1
            previous = status["frame_name"]
        for _ in range(10):  # a blink that began in the last step of the window still returns (the SF238 blink is 55 ms closing, 85 ms opening)
            if previous != "blink":
                break
            unit.advance(50)
            previous = unit.kit_status()["frame_name"]
            returned += previous == "neutral"
        return found, returned


def test_kit_blinks_on_clock_and_seed_is_repeatable():
    first, first_returns = blink_times()
    second, second_returns = blink_times()
    assert len(first) >= 2, f"expected at least two blinks in 12 simulated seconds, saw {first}"
    assert first == second, f"blink samples changed for the same seed: {first} vs {second}"
    assert first_returns == len(first) and second_returns == len(second), "a blink did not return to neutral"
    assert all(b - a >= 2500 for a, b in zip(first, first[1:])), f"blink intervals were too short: {first}"


def test_kit_blink_snapshot_speaking_and_emotion_frames():
    with ready_unit() as unit:
        blink_pngs = []
        for _ in range(600):  # 10 ms steps: the SF238 blink closes in 55 ms and opens in 85 ms, so a 50 ms step can land on an open lid
            unit.advance(10)
            if unit.kit_status()["frame_name"] == "blink":
                blink_pngs.append(unit.snapshot())
            elif blink_pngs:
                break
        assert blink_pngs, "the scheduled blink did not appear"
        for _ in range(10):
            if unit.kit_status()["frame_name"] == "neutral":
                break
            unit.advance(50)
        assert unit.kit_status()["frame_name"] == "neutral", "blink did not return to neutral"
        neutral_png = unit.snapshot()
        assert any(png != neutral_png for png in blink_pngs), "blink and neutral snapshots were identical"

        unit.call("self.face.bench_speak", {"level": 60, "seconds": 1})
        unit.advance(50)
        assert unit.kit_status()["frame_name"] == "speaking"
        unit.advance(1000)
        unit.advance(50)  # render the first unit-clock frame after the speaking deadline
        assert unit.kit_status()["frame_name"] == "neutral", "speaking frame did not return to neutral within one second"

        unit.call("self.face.bench_emotion", {"emotion": "happy"})
        unit.advance(50)  # the frame follows on the next unit-clock step
        assert unit.kit_status()["frame_name"] == "happy"


def test_view_state_exposes_kit_animation_fields():
    spec = importlib.util.spec_from_file_location("vu_view_for_kit_test", ROOT / "scripts/virtual-unit/view.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    with ready_unit() as unit:
        payload = json.loads(json.dumps({"kit": module.kit_view_state(unit)}))
        assert set(payload["kit"]) == {"frame", "frame_name", "blinks", "animating", "recipe"}
        assert payload["kit"]["frame_name"] == "neutral"
        assert payload["kit"]["recipe"] == "atlas-L1", "the status names the look the unit was set to"
        assert payload["kit"]["animating"] is True
