"""Kit faces on the virtual unit use firmware core rendering and frame selection."""
from __future__ import annotations

import sys
import struct
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/virtual-unit"))
import kit_core_render
from vunit import RendererMissing, VirtualUnit

RENDERER = ROOT / ".runs/vu-build/render"
KIT_RENDERER = ROOT / ".runs/vu-build/kit_render"
pytestmark = pytest.mark.skipif(not RENDERER.exists() or not KIT_RENDERER.exists(), reason="virtual unit renderers are not built; run build-face.sh first")


def pixels(png):
    width = height = None
    pos, data = 8, bytearray()
    while pos < len(png):
        size = struct.unpack(">I", png[pos : pos + 4])[0]
        kind = png[pos + 4 : pos + 8]
        chunk = png[pos + 8 : pos + 8 + size]
        pos += size + 12
        if kind == b"IHDR":
            width, height = struct.unpack(">II", chunk[:8])
        elif kind == b"IDAT":
            data.extend(chunk)
    raw = zlib.decompress(data)
    stride = width * 3
    if any(raw[y * (stride + 1)] != 0 for y in range(height)):
        raise AssertionError("renderer PNG uses an unsupported filter")
    return width, height, b"".join(raw[y * (stride + 1) + 1 : (y + 1) * (stride + 1)] for y in range(height))


def mean_abs(a, b):
    assert a[:2] == b[:2]
    return sum(abs(x - y) for x, y in zip(a[2], b[2])) / len(a[2])


def test_kit_face_recipe_emotion_blink_and_status():
    with VirtualUnit() as unit:
        stock = pixels(unit.snapshot())
        result = unit.set_kit_face("atlas-L1")
        assert result["ok"]
        status = unit.call("self.character.status")
        assert status["ids"] == "2,1,1,0,0,2,0,0,0,0,0,0,1"
        assert status["ready_frames"] == 1
        neutral = pixels(unit.snapshot())
        assert neutral[2] != stock[2]
        core_neutral = kit_core_render.render("atlas-L1", 0)
        diff = mean_abs(neutral, core_neutral)
        assert diff < 12, f"unit panel differs from firmware core by {diff:.3f}/255 per channel"

        assert unit.call("self.face.bench_emotion", {"emotion": "happy"})["ok"]
        unit.advance(100)   # the kit face owner swaps the frame on the next unit-clock step
        happy = pixels(unit.snapshot())
        core_happy = kit_core_render.render("atlas-L1", 1)
        assert happy[2] != neutral[2]
        assert mean_abs(happy, core_happy) < 12
        unit.call("self.face.bench_emotion", {"emotion": "neutral"})
        unit.advance(100)
        unit.advance(7000)
        assert 11 in unit.kit_status()["seen_frames"], "blink frame did not appear within 10 simulated seconds"


def test_kit_face_status_and_asset_are_firmware_shaped():
    with VirtualUnit() as unit:
        assert unit.set_kit_face("atlas-L1")["ok"]
        assert unit.assets.active["kit"] == 0
        assert unit.kit_status()["state"] == "composing"
        unit.advance(2300)
        status = unit.call("self.character.status")
        assert status["state"] == "ready"
        assert status["ready_frames"] == 12


def test_iris_recipe_resolves_and_composes_all_frames():
    with VirtualUnit() as unit:
        assert unit.set_kit_face("iris")["ok"]
        assert unit.call("self.character.status")["ids"] == "16,5,12,0,0,0,0,0,0,0,0,0,10"
        unit.advance(2300)
        assert unit.kit_status()["state"] == "ready"
        assert unit.kit_status()["ready_frames"] == 12


def test_the_playground_boots_on_the_default_look_from_the_shared_data():
    import importlib.util
    import json
    from pathlib import Path
    vu = Path(__file__).resolve().parents[2] / "scripts/virtual-unit"
    spec = importlib.util.spec_from_file_location("vu_view_default", vu / "view.py")
    view = importlib.util.module_from_spec(spec)
    import sys
    sys.path.insert(0, str(vu))
    spec.loader.exec_module(view)
    data = json.loads((vu.parent.parent / "host/tests/golden/face-kit/recipes.json").read_text())
    assert view.kit_default_name() == data["demo"]["name"] == "atlas"
    full = next(r for r in data["recipes"] if r["name"] == "atlas")
    assert data["demo"]["ids"] == full["ids"] and full["ids"][4] == 3 and full["ids"][5] == 2, "the default look has the hair swoop and the square glasses"
