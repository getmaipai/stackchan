"""The live face options (patch SF250): the settings keys, the host call to self.face.set, and the virtual unit's answer."""
from pathlib import Path

import pytest

from maipai_body.faces import FaceError, FaceService, FaceStore
from maipai_bot_host.settings_keys import (
    FACE_BROWS_KEY,
    FACE_MOUTH_KEY,
    FACE_NIGHT_KEY,
    FACE_VARIANT_KEY,
    face_options,
)

UNIT = "AA:BB:CC:00:00:01"


def test_defaults_are_the_big_eyes_with_no_mouth_switch_and_no_brows():
    assert face_options({}) == {"variant": 1, "mouth": 0, "brows": 0, "night": 0}
    assert face_options(None) == {"variant": 1, "mouth": 0, "brows": 0, "night": 0}
    assert face_options({FACE_VARIANT_KEY: 7, FACE_MOUTH_KEY: "yes"}) == {"variant": 1, "mouth": 0, "brows": 0, "night": 0}


def test_the_switches_are_read():
    values = {FACE_VARIANT_KEY: "tall_eyes", FACE_MOUTH_KEY: True, FACE_BROWS_KEY: True, FACE_NIGHT_KEY: True}
    assert face_options(values) == {"variant": 0, "mouth": 1, "brows": 1, "night": 1}


def test_the_service_sends_the_options_to_the_unit(tmp_path: Path):
    calls = []

    def call(name, arguments, *, device_id, timeout):
        calls.append((name, arguments, device_id))
        return {"ok": True, **arguments}

    service = FaceService(call, FaceStore(tmp_path / "faces.json"))
    answer = service.set_options(UNIT, {FACE_BROWS_KEY: True})
    assert calls == [("self.face.set", {"variant": 1, "mouth": 0, "brows": 1, "night": 0}, UNIT)]
    assert answer["ok"] is True and answer["brows"] == 1


def test_a_refusal_says_what_to_do(tmp_path: Path):
    service = FaceService(lambda *_a, **_k: {"ok": False, "error": "no such tool"}, FaceStore(tmp_path / "faces.json"))
    with pytest.raises(FaceError):
        service.set_options(UNIT, {})


def test_the_tool_is_in_the_firmware_list_and_the_virtual_unit_answers():
    import json

    root = Path(__file__).resolve().parents[2]
    tools = json.loads((root / "schema" / "tools.json").read_text())
    names = tools["tools"] if "tools" in tools else tools
    assert "self.face.set" in (names if isinstance(names, dict) else {n: 0 for n in names})
    handler = (root / "scripts" / "virtual-unit" / "tools" / "face.py").read_text()
    assert '@tool("self.face.set")' in handler


def test_every_face_variant_has_a_name():
    """Patch SF255b: the sprite faces are variants 2 (round eyes) and 3 (Eyes only)."""
    assert [face_options({FACE_VARIANT_KEY: n})["variant"] for n in ("tall_eyes", "bigeyes", "round_eyes", "eyes_only")] == [0, 1, 2, 3]
