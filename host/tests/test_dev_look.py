"""The lab's read-only look check: what the host recorded for a robot against what the robot reports."""

from __future__ import annotations

import json
from pathlib import Path
import types

from maipai_body import kit_assets, kit_faces, settings_page

UNIT = "aa:bb:cc:00:00:01"


def _backend(tmp_path, status):
    backend = settings_page.SettingsBackend(devices=lambda: {UNIT: {}})
    backend.store.path = tmp_path / "units.json"
    calls = []

    def call(name, args, device_id="", timeout=0.0):
        calls.append(name)
        if name == "self.character.status":
            return status
        raise AssertionError(name)

    backend._extras = types.SimpleNamespace(_tool=types.SimpleNamespace(_call=call))
    return backend, calls


def _get(backend, admin=True):
    status, _type, body = backend.route_get(f"/api/stackchan/unit/{UNIT}/look", "en", admin)
    return status, json.loads(body)


_PACK = kit_assets.pack_version((Path(kit_assets.__file__).with_name("face_kit.mpk2")).read_bytes())   # the pack this host installs, so a fresh robot agrees


def _status(recipe: str, **over):
    record = kit_faces.record(recipe)
    out = {"state": "ready", "source": "set", "ids": ",".join(map(str, record["ids"])), "palette": record["palette"], "pack_version": _PACK, "kit_version": _PACK, "saved": True}
    out.update(over)
    return out


def test_the_route_is_off_without_the_switch(tmp_path, monkeypatch):
    backend, _ = _backend(tmp_path, {})
    monkeypatch.delenv("MAIPAI_DEV_UNIT_TOOLS", raising=False)
    assert backend.route_get(f"/api/stackchan/unit/{UNIT}/look", "en", True) is None or backend.route_get(f"/api/stackchan/unit/{UNIT}/look", "en", True)[0] == 404


def test_it_needs_the_local_admin_and_a_paired_robot(tmp_path, monkeypatch):
    backend, _ = _backend(tmp_path, {})
    monkeypatch.setenv("MAIPAI_DEV_UNIT_TOOLS", "1")
    assert _get(backend, admin=False)[0] == 403
    status, _type, _body = backend.route_get("/api/stackchan/unit/11:22:33:44:55:66/look", "en", True)
    assert status == 404


def test_agreeing_and_differing_looks_are_told_in_plain_words(tmp_path, monkeypatch):
    monkeypatch.setenv("MAIPAI_DEV_UNIT_TOOLS", "1")
    backend, calls = _backend(tmp_path, _status("bigeyes"))
    code, payload = _get(backend)
    assert code == 200 and payload["agree"] is True and payload["note"] == "The robot shows the face this host recorded."
    assert calls == ["self.character.status"], "only a read goes to the robot"
    other, _ = _backend(tmp_path, _status("atlas"))
    payload = _get(other)[1]
    assert payload["agree"] is False and "different face" in payload["note"] and "Pick the face again" in payload["note"]


def test_a_robot_still_composing_is_not_called_a_mismatch(tmp_path, monkeypatch):
    monkeypatch.setenv("MAIPAI_DEV_UNIT_TOOLS", "1")
    backend, _ = _backend(tmp_path, _status("bigeyes", state="composing"))
    payload = _get(backend)[1]
    assert payload["agree"] is False and "still drawing" in payload["note"]


def test_the_host_pack_version_is_the_vendored_pack_and_an_older_robot_pack_is_said(tmp_path, monkeypatch):
    from pathlib import Path

    from maipai_body import kit_assets

    vendored = kit_assets.pack_version(Path(kit_assets.__file__).with_name("face_kit.mpk2").read_bytes())
    monkeypatch.setenv("MAIPAI_DEV_UNIT_TOOLS", "1")
    backend, _ = _backend(tmp_path, _status("bigeyes", pack_version=vendored))
    payload = _get(backend)[1]
    assert payload["host"]["pack_version"] == vendored and payload["host"]["pack_bytes"] > 40000
    assert payload["agree"] is True and payload["pack_agree"] is True
    old, _ = _backend(tmp_path, _status("bigeyes", pack_version=vendored - 1))
    payload = _get(old)[1]
    assert payload["pack_agree"] is False and "Pick the face again to install this host's pack" in payload["note"]
