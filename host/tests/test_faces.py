"""Recipe-owned face looks and unrelated face settings."""
import json
from pathlib import Path

import pytest

from maipai_body import kit_faces
from maipai_body import settings_ui, settings_ui_p_home
from maipai_bot_host.hal.errors import BodyLost
from maipai_body.faces import FaceConfig, FaceError, FaceService, FaceStore, clean, settings_view

UNIT = "AA:BB:CC:00:00:01"
OTHER = "AA:BB:CC:00:00:02"


class FakeFirmware:
    """Stands in for the unit: same rules as self.face.set_config, and a switchable lost link."""

    def __init__(
        self,
        features: tuple[str, ...] = ("config", "captions", "tod", "clock", "thinking", "timers"),
    ) -> None:
        self.link = True
        self.features = list(features)
        self.state = FaceConfig().to_wire()
        self.calls: list[tuple[str, dict, str]] = []
        self.refuse: str | None = None
        self.has_tools = True

    def __call__(self, name: str, arguments: dict, *, device_id: str, timeout: float) -> object:
        self.calls.append((name, arguments, device_id))
        if not self.link:
            raise BodyLost("the unit is not connected")
        if not self.has_tools:
            return json.dumps({"ok": False, "error": "unknown tool"})
        if self.refuse:
            return {"ok": False, "error": self.refuse}
        if name == "self.face.set_config":
            self.state.update(json.loads(arguments["config"]))
            return json.dumps({"ok": True, **self.state, "features": self.features})
        if name == "self.face.get_config":
            return {"ok": True, **self.state, "features": self.features}
        return {"ok": True}

    def names(self) -> list[str]:
        return [c[0] for c in self.calls]


def test_face_configuration_contains_no_look_words():
    cfg = FaceConfig()
    for obj in (cfg.__dataclass_fields__, cfg.to_json(), cfg.to_wire()):
        assert not {"style", "color", "background"}.intersection(obj)
    with pytest.raises(FaceError):
        clean(cfg, {"style": "round"})
    with pytest.raises(FaceError):
        clean(cfg, {"color": "mint"})


def test_store_round_trip_and_view_only_carries_nonlook_settings(tmp_path: Path):
    store = FaceStore(tmp_path / "faces.json")
    service = FaceService(lambda *_args, **_kwargs: {"ok": True}, store)
    result = service.update(UNIT, {"captions": True, "tod": True})
    assert result["config"]["captions"] is True
    assert "style" not in store.get(UNIT).to_json()
    view = settings_view(service, UNIT)
    assert "style" not in view["choices"]
    default = kit_faces.default_face()
    assert view["look"] == {"mode": "character", "label": str(default["name"]).capitalize(), "recipe": default["id"]}


def test_sync_and_push_send_no_face_configuration_to_the_unit():
    calls = []

    def call(name, arguments, **kwargs):
        calls.append(name)
        return {"ok": True}

    service = FaceService(call, FaceStore(Path("/tmp/unused-faces.json")))
    assert service.sync(UNIT)["pushed"] is False and service.push(UNIT)["pushed"] is False
    assert not [name for name in calls if name.startswith("self.face.")]


def test_set_recipe_installs_if_needed_then_sets_snapshot_character(monkeypatch, tmp_path: Path):
    events = []
    monkeypatch.setattr("maipai_body.faces.kit_assets.install_face_if_needed", lambda call, unit, face: events.append("install") or "")
    recipe = kit_faces.record("atlas-L3")
    def call(name, arguments, **kwargs):
        events.append((name, arguments))
        if name == "self.character.status":
            return {"state": "ready", "recipe": "atlas-L3", "ids": ",".join(map(str, recipe["ids"])), "error": ""}
        return {"ok": True}
    service = FaceService(call, FaceStore(tmp_path / "faces.json"))
    result = service.set_recipe(UNIT, "atlas-L3")
    assert result["ok"] is True
    events[:] = [e for e in events if e not in (("self.assets.list", {}), ("self.character.status", {}))]  # the pack check and the already-showing check only read
    assert events[0] == ("self.version.get", {})
    assert events[1] == "install"
    name, args = events[2]
    assert name == "self.character.set"
    assert args["ids"] == ",".join(map(str, recipe["ids"]))
    assert args["palette"] == recipe["palette"]
    assert service.look(UNIT) == {"mode": "character", "label": "Atlas full look", "recipe": "atlas-L3"}


def test_set_recipe_refuses_robot_status_error_and_does_not_remember_the_face(monkeypatch, tmp_path: Path):
    monkeypatch.setattr("maipai_body.faces.kit_assets.install_face_if_needed", lambda call, unit, face: "")
    default = kit_faces.default_face()

    def call(name, arguments, **kwargs):
        if name == "self.character.status":
            return {"mode": "kit", "recipe": "bigeyes", "ids": "17,0,13", "error": "The face kit on this robot could not show this look (it lacks a part this look needs), so it shows its built-in face. Install the newest face kit."}
        return {"ok": True}

    service = FaceService(call, FaceStore(tmp_path / "faces.json"))
    with pytest.raises(FaceError, match="Install the newest face kit"):
        service.set_recipe(UNIT, "atlas")
    assert service.look(UNIT) == {"mode": "character", "label": str(default["name"]).capitalize(), "recipe": default["id"]}


def test_set_recipe_reports_composing_as_pending_and_does_not_remember_it(monkeypatch, tmp_path: Path):
    monkeypatch.setattr("maipai_body.faces.kit_assets.install_face_if_needed", lambda call, unit, face: "")
    default = kit_faces.default_face()
    recipe = kit_faces.record("atlas")
    robot_status = {"state": "composing", "recipe": "", "ids": "", "error": ""}

    def call(name, arguments, **kwargs):
        if name == "self.character.status":
            return dict(robot_status)
        return {"ok": True}

    service = FaceService(call, FaceStore(tmp_path / "faces-composing.json"))
    result = service.set_recipe(UNIT, "atlas")
    assert result["ok"] is True and result["pending"] is True
    assert result["message"] == "The robot is drawing this face now. It takes a few seconds."
    assert service.look(UNIT) == {"mode": "character", "label": str(default["name"]).capitalize(), "recipe": default["id"]}
    assert service.page_look(UNIT)["message"] == "The robot is drawing the new face. It takes a few seconds."
    robot_status.update(state="ready", recipe="atlas", ids=",".join(map(str, recipe["ids"])))
    with service._lock:
        service._status_cache[UNIT] = (0.0, dict(robot_status))
    assert service.page_look(UNIT) == {"mode": "character", "label": "Atlas", "recipe": "atlas"}
    assert service.look(UNIT) == {"mode": "character", "label": "Atlas", "recipe": "atlas"}


def test_page_look_records_the_pick_once_the_first_frame_is_shown(monkeypatch, tmp_path: Path):
    """Firmware SF260: first_shown means the new neutral is on the robot while the other frames are still drawn."""
    monkeypatch.setattr("maipai_body.faces.kit_assets.install_face_if_needed", lambda call, unit, face: "")
    robot_status = {"state": "composing", "recipe": "", "ids": "", "error": "", "first_shown": False}

    def call(name, arguments, **kwargs):
        if name == "self.character.status":
            return dict(robot_status)
        return {"ok": True}

    service = FaceService(call, FaceStore(tmp_path / "faces-first.json"))
    assert service.set_recipe(UNIT, "atlas")["pending"] is True
    assert "few seconds" in service.page_look(UNIT)["message"]
    robot_status["first_shown"] = True
    with service._lock:
        service._status_cache[UNIT] = (0.0, dict(robot_status))
    look = service.page_look(UNIT)
    assert look["recipe"] == "atlas" and "shows the new face" in look["message"]
    assert service.look(UNIT)["recipe"] == "atlas"


def test_set_recipe_rejects_ready_status_with_a_different_recipe(monkeypatch, tmp_path: Path):
    monkeypatch.setattr("maipai_body.faces.kit_assets.install_face_if_needed", lambda call, unit, face: "")

    def call(name, arguments, **kwargs):
        if name == "self.character.status":
            return {"state": "ready", "recipe": "bigeyes", "ids": "17,0,13", "error": ""}
        return {"ok": True}

    service = FaceService(call, FaceStore(tmp_path / "faces-mismatch.json"))
    with pytest.raises(FaceError, match="did not show the face it accepted"):
        service.set_recipe(UNIT, "atlas")


def test_set_recipe_records_only_a_ready_matching_face(monkeypatch, tmp_path: Path):
    monkeypatch.setattr("maipai_body.faces.kit_assets.install_face_if_needed", lambda call, unit, face: "")
    recipe = kit_faces.record("atlas")

    def call(name, arguments, **kwargs):
        if name == "self.character.status":
            return {"state": "ready", "recipe": "atlas", "ids": ",".join(map(str, recipe["ids"])), "error": ""}
        return {"ok": True}

    service = FaceService(call, FaceStore(tmp_path / "faces-ready.json"))
    result = service.set_recipe(UNIT, "atlas")
    assert result["ok"] is True and result.get("pending") is not True
    assert service.look(UNIT) == {"mode": "character", "label": "Atlas", "recipe": "atlas"}


def test_set_recipe_rejects_robot_error_text(monkeypatch, tmp_path: Path):
    monkeypatch.setattr("maipai_body.faces.kit_assets.install_face_if_needed", lambda call, unit, face: "")

    def call(name, arguments, **kwargs):
        if name == "self.character.status":
            return {"state": "composing", "recipe": "", "ids": "", "error": "Kit frames could not be built. Check the face kit."}
        return {"ok": True}

    service = FaceService(call, FaceStore(tmp_path / "faces-error-text.json"))
    with pytest.raises(FaceError, match="Kit frames could not be built"):
        service.set_recipe(UNIT, "atlas")


def test_settings_view_uses_reported_recipe_and_caches_robot_status_for_five_seconds(tmp_path: Path):
    calls = []

    def call(name, arguments, **kwargs):
        calls.append(name)
        if name == "self.character.status":
            return {"mode": "kit", "recipe": "atlas", "ids": ",".join(map(str, kit_faces.record("atlas")["ids"]))}
        raise BodyLost("offline")

    service = FaceService(call, FaceStore(tmp_path / "faces.json"))
    first = settings_view(service, UNIT)
    second = settings_view(service, UNIT)
    assert first["look"]["recipe"] == "atlas" and first["look"]["label"] == "Atlas"
    assert second["look"] == first["look"]
    assert calls.count("self.character.status") == 1


def test_settings_view_explains_when_the_robot_falls_back_to_its_built_in_face(tmp_path: Path):
    error = "The face kit on this robot could not show this look (it lacks a part this look needs), so it shows its built-in face. Install the newest face kit."

    def call(name, arguments, **kwargs):
        if name == "self.character.status":
            return {"mode": "kit", "recipe": "bigeyes", "ids": "17,0,13", "error": error}
        raise BodyLost("offline")

    service = FaceService(call, FaceStore(tmp_path / "faces-look-error.json"))
    look = settings_view(service, UNIT)["look"]
    assert look["message"] == "The robot shows its built-in face. Install the newest face kit."
    assert "fv.look&&fv.look.message" in settings_ui.JS
    assert "look&&look.message" in settings_ui_p_home.JS


def test_default_recipe_is_snapshot_bigeyes():
    assert kit_faces.default_face()["id"] == "bigeyes"
    assert kit_faces.levels("atlas") == [0, 1, 2, 3]


def test_picking_a_face_while_the_robot_is_not_connected_says_so(tmp_path: Path):
    """The picker used to answer 'unexpected problem' (an uncaught BodyLost, or a robot that looked like old software)."""
    from maipai_body.faces import ROBOT_NOT_CONNECTED
    from maipai_bot_host.hal.errors import BodyLost

    for failure in (BodyLost("lost"), ConnectionError("StackChan avatar channel is not connected."), TimeoutError("StackChan did not answer")):
        def call(*_args, _failure=failure, **_kwargs):
            raise _failure

        service = FaceService(call, FaceStore(tmp_path / "faces.json"))
        with pytest.raises(FaceError) as caught:
            service.set_recipe(UNIT, "atlas")
        assert str(caught.value) == ROBOT_NOT_CONNECTED
    assert ROBOT_NOT_CONNECTED == "The robot is not connected to this host, so the face was not changed. Check it has power and Wi-Fi, then try again."


def _readback_service(tmp_path: Path, status: dict):
    return FaceService(lambda name, arguments, **kwargs: dict(status) if name == "self.character.status" else {"ok": True}, FaceStore(tmp_path / "faces-readback.json"))


def test_readback_says_drawing_until_the_robot_is_ready(tmp_path: Path):
    service = _readback_service(tmp_path, {"state": "composing", "recipe": "", "ids": "", "error": ""})
    assert service.readback(UNIT, "atlas")["result"] == "drawing"


def test_readback_ready_needs_the_picked_recipe_and_gives_the_look(tmp_path: Path):
    recipe = kit_faces.record("atlas")
    status = {"state": "ready", "recipe": "atlas", "ids": ",".join(map(str, recipe["ids"])), "error": ""}
    answer = _readback_service(tmp_path, status).readback(UNIT, "atlas")
    assert answer["result"] == "ready" and answer["recipe"] == "atlas" and answer["look"]["recipe"] == "atlas"
    other = _readback_service(tmp_path, {**status, "recipe": "bruno"}).readback(UNIT, "atlas")
    assert other["result"] == "failed" and "Pick the face again" in other["error"]


def test_readback_failed_carries_the_robot_error_and_offline_is_failed(tmp_path: Path):
    service = _readback_service(tmp_path, {"state": "composing", "error": "Kit frames could not be built. Check the face kit."})
    answer = service.readback(UNIT, "atlas")
    assert answer["result"] == "failed" and "Check the face kit" in answer["error"]

    def down(name, arguments, **kwargs):
        raise ConnectionError("down")

    offline = FaceService(down, FaceStore(tmp_path / "faces-offline.json")).readback(UNIT, "atlas")
    assert offline["result"] == "failed" and "not connected" in offline["error"]


def test_readback_composing_with_the_first_frame_shown_is_ready(tmp_path: Path):
    status = {"state": "composing", "recipe": "", "ids": "", "error": "", "first_shown": True, "first_ms": 505, "frames_ready": 4}
    service = _readback_service(tmp_path, status)
    answer = service.readback(UNIT, "atlas-L3")
    assert answer["result"] == "ready" and answer["recipe"] == "atlas-L3"
    assert "background" in answer["message"]
    assert _readback_service(tmp_path, {**status, "first_shown": False}).readback(UNIT, "atlas-L3")["result"] == "drawing"
    assert _readback_service(tmp_path, {**status, "error": "Kit frames could not be built."}).readback(UNIT, "atlas-L3")["result"] == "failed"


def test_readback_matches_a_tab_pack_face_by_ids_when_the_robot_reports_no_recipe_name(tmp_path: Path):
    status = {"state": "ready", "recipe": "", "ids": "1,0,1,1,0", "error": ""}
    service = _readback_service(tmp_path, status)
    service._pending_looks[UNIT] = {"mode": "character", "label": "Goofball", "recipe": "goofball-L1", "ids": "1,0,1,1,0"}
    answer = service.readback(UNIT, "goofball-L1")
    assert answer["result"] == "ready" and answer["recipe"] == "goofball-L1"
    other = _readback_service(tmp_path, {**status, "ids": "2,0,1,1,0"})
    other._pending_looks[UNIT] = {"mode": "character", "label": "Goofball", "recipe": "goofball-L1", "ids": "1,0,1,1,0"}
    assert other.readback(UNIT, "goofball-L1")["result"] == "failed"


def test_set_recipe_leaves_a_face_that_is_already_showing_alone(monkeypatch, tmp_path: Path):
    """Resending the recipe the robot already shows makes it rebuild its frames and flip-book the face for seconds."""
    monkeypatch.setattr("maipai_body.faces.kit_assets.install_face_if_needed", lambda call, unit, face: "")
    recipe = kit_faces.record("atlas")
    sent = []

    def call(name, arguments, **kwargs):
        sent.append(name)
        if name == "self.character.status":
            return {"state": "ready", "recipe": "atlas", "ids": ",".join(map(str, recipe["ids"])), "error": "", "layers_on": True}
        return {"ok": True}

    service = FaceService(call, FaceStore(tmp_path / "faces-same.json"))
    result = service.set_recipe(UNIT, "atlas")
    assert result["ok"] is True and result.get("unchanged") is True
    assert "self.character.set" not in sent
    assert service.look(UNIT) == {"mode": "character", "label": "Atlas", "recipe": "atlas"}
