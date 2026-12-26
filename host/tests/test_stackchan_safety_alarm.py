"""Home's safety alarm on a StackChan: the shared controller with this body's seams (bodies/stackchan/safety_alarm.py)."""

from __future__ import annotations

import inspect
from types import SimpleNamespace

from maipai_bot_host.initiative.alarm import VOLUME_FLOOR

from maipai_body.bodies.stackchan import safety_alarm
from maipai_body.bodies.stackchan.light_service import LightFacts

UNITS = ["aa:bb:cc:dd:ee:01", "aa:bb:cc:dd:ee:02"]


class Bundle:
    def __init__(self, clips):
        self.manifest = SimpleNamespace(clips=[SimpleNamespace(id=i, text=t) for i, t in clips])
        self._ids = {i for i, _t in clips}

    def has(self, clip_id):
        return clip_id in self._ids


class Rig:
    def __init__(self, clips=(("alarm-generic", "There is an alarm."), ("alarm-child", "Go and find a grown-up.")), bundle_error=None):
        self.said, self.chimes, self.sent, self.looks, self.level, self.now = [], 0, [], [], 30, 100.0
        self.bundle = Bundle(list(clips))
        self.bundle_error = bundle_error
        self.player = safety_alarm.Player(lambda: UNITS, self.say, self.chime, start_worker=False)
        self.alarm = safety_alarm.build(
            bundle=self.get_bundle, devices=lambda: UNITS, say_clips=self.say, chime=self.chime, send=self.send,
            get_volume=lambda: self.level, set_volume=self.set_level, present=self.looks.append, player=self.player,
            clock=lambda: self.now,
        )

    def get_bundle(self):
        if self.bundle_error:
            raise self.bundle_error
        return self.bundle

    def say(self, device_id, clip_ids):
        self.said.append((device_id, list(clip_ids)))
        return True

    def chime(self):
        self.chimes += 1

    def send(self, frame):
        self.sent.append(frame)
        return True

    def set_level(self, level):
        self.level = level

    def start(self, **extra):
        payload = {"alarm_id": "a1", "area": None, "kind": "smoke", "state": "active", **extra}
        out = safety_alarm.handler(self.alarm)(payload)
        self.player.run_pending()
        return out


def test_an_alarm_chimes_then_says_homes_line_and_the_child_line_on_every_unit():
    rig = Rig()
    assert rig.start() == {"result": "ok"}
    assert rig.chimes == 1
    assert rig.said == [
        (UNITS[0], ["alarm-generic"]), (UNITS[1], ["alarm-generic"]),
        (UNITS[0], ["alarm-child"]), (UNITS[1], ["alarm-child"]),
    ]
    assert rig.looks == [True]


def test_the_line_that_names_the_room_is_chosen_when_home_recorded_one():
    rig = Rig(clips=(("alarm-generic", "There is an alarm."), ("alarm-smoke-kitchen", "Smoke in the kitchen.")))
    rig.start(area="Kitchen")
    assert rig.said[0] == (UNITS[0], ["alarm-smoke-kitchen"])


def test_the_volume_rises_to_the_floor_and_comes_back_when_home_clears_the_alarm():
    rig = Rig()
    rig.start()
    assert rig.level >= VOLUME_FLOOR
    safety_alarm.handler(rig.alarm)({"alarm_id": "a1", "area": None, "kind": "smoke", "state": "cleared"})
    assert rig.level == 30 and rig.looks == [True, False]


def test_clearing_drops_lines_that_have_not_started():
    rig = Rig()
    safety_alarm.handler(rig.alarm)({"alarm_id": "a1", "area": None, "kind": "smoke", "state": "active"})
    safety_alarm.handler(rig.alarm)({"alarm_id": "a1", "area": None, "kind": "smoke", "state": "false_alarm"})
    rig.player.run_pending()
    assert rig.said == [] and rig.chimes == 0


def test_with_no_clip_bundle_the_chime_still_plays():
    rig = Rig(bundle_error=RuntimeError("the hub has not installed the robot clip bundle"))
    assert rig.start() == {"result": "ok"}
    assert rig.chimes == 1 and rig.said == []


def test_a_bad_command_is_refused_with_the_reason():
    rig = Rig()
    out = safety_alarm.handler(rig.alarm)({"state": "active"})
    assert out["result"].startswith("refused:") and "alarm_id" in out["result"]


def test_a_spoken_stop_tells_home_once_and_silences_nothing():
    rig = Rig()
    rig.start()
    assert rig.alarm.on_spoken("stop") is True
    assert rig.alarm.on_spoken("stop") is False
    assert [frame["type"] for frame in rig.sent] == ["alarm_action"] and rig.sent[0]["alarm_id"] == "a1"
    assert rig.looks == [True]


def test_the_backstop_replays_when_homes_repeat_does_not_come():
    rig = Rig()
    rig.start()
    rig.now += 3600
    rig.alarm.tick()
    rig.player.run_pending()
    assert rig.chimes == 2


def test_a_unit_that_cannot_say_the_line_does_not_stop_the_others():
    rig = Rig()
    rig.say = lambda device_id, clip_ids: (rig.said.append((device_id, list(clip_ids))), device_id != UNITS[0])[1]
    rig.player._say_clips = rig.say
    rig.start()
    assert (UNITS[1], ["alarm-generic"]) in rig.said


def test_the_look_is_the_rings_amber_row_and_the_head_faces_front_once():
    facts, moves = [], []
    show = safety_alarm.presenter(lambda **kw: facts.append(kw), lambda: moves.append("front"))
    show(True)
    show(False)
    assert facts == [{"alarm": True}, {"alarm": False}] and moves == ["front"]


def test_a_head_that_fails_to_move_keeps_the_ring():
    facts = []

    def broken():
        raise RuntimeError("another part of the robot is using the head")

    safety_alarm.presenter(lambda **kw: facts.append(kw), broken)(True)
    assert facts == [{"alarm": True}]


def test_the_ring_shows_the_alarm_as_its_one_amber_row():
    from maipai_body.bodies.stackchan.light_service import StackChanLightService

    assert LightFacts().alarm is False
    assert "fault=facts.fault or facts.alarm" in inspect.getsource(StackChanLightService._apply)


def test_the_host_answers_homes_alarm_command_and_a_spoken_stop():
    from maipai_body import app

    wiring = inspect.getsource(app._wire_safety_alarm)
    assert '{"alarm": safety_alarm.handler(controller)}' in wiring
    assert "found.say_clips(device_id, clip_ids)" in wiring and "controller.apply_settings" in wiring
    assert 'behavior.head_gate.allow("safety:alarm-pose", essential=True)' in wiring  # the pose asks the one head gate (shared motion_policy)
    serve = inspect.getsource(app._serve_stackchan_channels)
    assert "**alarm}" in serve
    assert 'alarm.on_spoken("stop")' in inspect.getsource(app.StackChanBehavior)


def test_homes_alarm_command_runs_the_whole_host_path(monkeypatch):
    """The runtime path: the command handler the host registers, the real controller and behavior, the turn bridge's say_clips."""
    import threading

    from maipai_body import app
    from maipai_body.bodies.stackchan.adapter import StackChanRobotAdapter
    from maipai_body.bodies.stackchan.fake import FakeStackChanDeviceClient

    said, chimes, ring, levels, done = [], [], [], [], threading.Event()

    def say_clips(device_id, clip_ids):
        said.append((device_id, list(clip_ids)))
        if clip_ids == ["alarm-child"]:
            done.set()
        return True

    monkeypatch.setattr("maipai_bot_host.speech.offline_clips.ensure_clip_bundle", lambda cache: Bundle([("alarm-generic", "There is an alarm."), ("alarm-child", "Go and find a grown-up.")]))
    device = FakeStackChanDeviceClient()
    robot = StackChanRobotAdapter(device).robot
    behavior = app.StackChanBehavior(robot)
    behavior.night_active = lambda: False
    behavior.privacy_light = SimpleNamespace(update=lambda **facts: ring.append(facts))
    client = SimpleNamespace(_call=lambda name, args: {"volume": 30}, set_volume=levels.append)
    voice = SimpleNamespace(
        robot=SimpleNamespace(robot=robot, client=client),
        connected_devices=lambda: [UNITS[0]],
        gate_bridge=SimpleNamespace(cache_dir=None, say_clips=say_clips),
    )
    sounds = SimpleNamespace(play=lambda name, urgent=False: chimes.append((name, urgent)))
    stop = threading.Event()
    try:
        handlers = app._wire_safety_alarm(voice, behavior, sounds, stop)
        assert handlers["alarm"]({"alarm_id": "a1", "area": None, "kind": "smoke", "state": "active"}) == {"result": "ok"}
        assert done.wait(10), "the alarm line never reached the unit"
        assert chimes == [("needs_you", True)]
        assert said == [(UNITS[0], ["alarm-generic"]), (UNITS[0], ["alarm-child"])]
        assert ring[0] == {"alarm": True} and levels and levels[0] >= VOLUME_FLOOR
        assert behavior.safety_alarm.active and behavior.render_primitive("nod") is False  # no cue moves the body during an alarm
        assert handlers["alarm"]({"alarm_id": "a1", "area": None, "kind": "smoke", "state": "cleared"}) == {"result": "ok"}
        assert ring[-1] == {"alarm": False} and not behavior.safety_alarm.active
    finally:
        stop.set()
        behavior.close()


def test_the_alarm_worker_ends_when_the_service_stops():
    """No alarm thread may outlive the service (test_service_startup_pin lists what is left after a stop)."""
    import threading
    import time

    player = safety_alarm.Player(lambda: [], lambda device_id, clip_ids: True, lambda: None)
    worker = next(t for t in threading.enumerate() if t.name == "stackchan-safety-alarm" and t.is_alive())
    player.close()
    deadline = time.monotonic() + 5
    while worker.is_alive() and time.monotonic() < deadline:
        worker.join(0.1)
    assert not worker.is_alive()
    player.chime()  # a late call after the stop is dropped quietly, never raised
