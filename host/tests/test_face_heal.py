"""A robot that holds its face in flash but shows none gets the face sent again (host side)."""
import json

from maipai_body import faces as faces_mod
from maipai_body.faces import FACELESS_COOLDOWN_S, FACELESS_RECHECK_S, FaceService, FaceStore, unit_faceless

UNIT = "AA:BB:CC:00:00:01"


def _service(tmp_path, statuses):
    calls = []

    def call(name, arguments, *, device_id, timeout):
        calls.append(name)
        if name == "self.character.status":
            return json.dumps(statuses[0])
        return json.dumps({"ok": True})

    service = FaceService(call, FaceStore(tmp_path / "faces.json"))
    sent = []
    service.set_recipe = lambda unit, recipe: sent.append((unit, recipe)) or {"ok": True}  # type: ignore[method-assign]
    return service, calls, sent


FACELESS = {"state": "idle", "frames_ready": 0, "error": ""}
SHOWN = {"state": "ready", "frames_ready": 39, "error": ""}


def test_only_a_robot_with_no_frame_and_nothing_drawing_is_faceless():
    assert unit_faceless(FACELESS)
    assert not unit_faceless(SHOWN)
    assert not unit_faceless({"state": "composing", "frames_ready": 0, "error": ""})  # being drawn
    assert not unit_faceless({"state": "idle", "frames_ready": 0, "error": "no room"})  # a shown error is the person's to read
    assert not unit_faceless(None)  # the robot did not answer
    assert not unit_faceless({"state": "idle"})


def test_two_faceless_looks_apart_send_the_face_once_and_never_inside_the_cooldown(tmp_path):
    status = [dict(FACELESS)]
    service, _calls, sent = _service(tmp_path, status)
    assert service.heal_faceless(UNIT, now=1000.0) is False  # the first look only notes it
    assert service.heal_faceless(UNIT, now=1000.0 + FACELESS_RECHECK_S - 1) is False
    assert service.heal_faceless(UNIT, now=1000.0 + FACELESS_RECHECK_S) is True
    assert len(sent) == 1 and sent[0][0] == UNIT and sent[0][1]
    again = 1000.0 + FACELESS_RECHECK_S
    assert service.heal_faceless(UNIT, now=again + 1) is False
    assert service.heal_faceless(UNIT, now=again + FACELESS_RECHECK_S + 1) is False  # still inside the cooldown
    assert service.heal_faceless(UNIT, now=again + FACELESS_COOLDOWN_S + 1) is True  # faceless all the while: after the cooldown it is sent again
    assert len(sent) == 2


def test_a_face_that_comes_back_clears_the_first_look(tmp_path):
    status = [dict(FACELESS)]
    service, _calls, sent = _service(tmp_path, status)
    service.heal_faceless(UNIT, now=1.0)
    status[0] = dict(SHOWN)
    assert service.heal_faceless(UNIT, now=5.0) is False
    status[0] = dict(FACELESS)
    assert service.heal_faceless(UNIT, now=100.0) is False  # a new spell starts again at the first look
    assert not sent


def test_a_robot_that_does_not_answer_is_left_alone(tmp_path):
    def call(name, arguments, *, device_id, timeout):
        raise faces_mod.BodyLost("not connected")

    service = FaceService(call, FaceStore(tmp_path / "faces.json"))
    assert service.heal_faceless(UNIT, now=1.0) is False
    assert service.heal_faceless(UNIT, now=100.0) is False


def test_the_heal_sends_only_the_face_never_a_page(tmp_path):
    status = [dict(FACELESS)]
    service, calls, _sent = _service(tmp_path, status)
    service.heal_faceless(UNIT, now=1.0)
    service.heal_faceless(UNIT, now=1.0 + FACELESS_RECHECK_S)
    assert all(name == "self.character.status" for name in calls), "the heal asks the robot for its face state and nothing else (set_recipe is the only sender)"


def test_the_saved_clock_look_goes_to_a_unit_once_when_it_first_connects(tmp_path):
    service, calls, _sent = _service(tmp_path, [dict(SHOWN)])
    seen = []
    real = service._tool
    service._tool = lambda unit, name, args: seen.append((name, dict(args))) or real(unit, name, args)  # type: ignore[method-assign]
    service.update(UNIT, {"clock_style": "flip", "clock_color": "cyan"})
    seen.clear()
    service.sync(UNIT)
    service.sync(UNIT)
    looks = [a for n, a in seen if n == "self.page.clock_style"]
    assert len(looks) == 1 and looks[0]["style"] == 3 and looks[0]["show"] == 0 and looks[0]["save"] == 1
