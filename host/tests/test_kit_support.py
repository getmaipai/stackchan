"""The plain notice for a robot whose software cannot show the kit faces."""

from __future__ import annotations

import json
import types
from pathlib import Path

from maipai_body import kit_assets, settings_page

PACK = Path(kit_assets.__file__).with_name("face_kit.mpk2").read_bytes()
UNIT = "aa:bb:cc:00:00:01"


def test_support_from_what_the_robot_reports():
    version = kit_assets.pack_version(PACK)
    assert kit_assets.support(PACK, {"kit_max_version": version, "fw_build": 12270})["supported"] is True
    low = kit_assets.support(PACK, {"kit_max_version": version - 1, "fw_build": 12000})
    assert low["supported"] is False and "version" in low["message"] and "Update the robot's software" in low["message"]
    assert kit_assets.support(PACK, {"tag": "v1.5.0", "fw_build": 116})["message"] == kit_assets.NO_KIT
    assert kit_assets.support(PACK, {"tag": "v1.5.0"})["message"] == kit_assets.NO_KIT
    assert kit_assets.support(PACK, {}) == {"supported": None, "message": ""}


def _backend(tmp_path, answers):
    backend = settings_page.SettingsBackend(devices=lambda: {UNIT: {}})
    backend.store.path = tmp_path / "units.json"

    def call(tool, args, device_id="", timeout=0.0):
        if answers is None:
            raise RuntimeError("offline")
        return answers.get(tool, {})

    backend._extras = types.SimpleNamespace(_tool=types.SimpleNamespace(_call=call))
    return backend


def test_the_route_answers_for_old_new_offline_and_unknown_robots(tmp_path):
    def get(backend, unit=UNIT):
        status, _type, body = backend.route_get(f"/api/stackchan/kit-support/{unit}", "en", True)
        assert status == 200
        return json.loads(body)

    new = _backend(tmp_path, {"self.character.status": {"kit_max_version": kit_assets.pack_version(PACK), "kit_version": kit_assets.pack_version(PACK)}, "self.version.get": {"fw_build": 12270, "tag": "v"}})
    assert get(new)["supported"] is True
    old = _backend(tmp_path, {"self.version.get": {"fw_build": 116, "tag": "v1.5.0"}})
    assert get(old)["supported"] is False and "kit faces" in get(old)["message"]
    assert get(_backend(tmp_path, None))["supported"] is None
    assert get(new, "11:22:33:44:55:66")["supported"] is None
