"""The host's real wiring: the clip watch over a real turn bridge, with a fake Home link and a fake clock."""

from __future__ import annotations

import threading
from types import SimpleNamespace

from maipai_body import app
from maipai_body.bodies.stackchan import turn as turn_module
from maipai_body.bodies.stackchan.clip_watch import HomeLinkProbe
from maipai_body.bodies.stackchan.turn import StackChanTurnBridge
from maipai_body.bodies.stackchan.unit_speaker import SAFETY, UnitSpeakers

DEVICE = "aa:bb:cc:dd:ee:01"


class _Loop:
    def call_soon_threadsafe(self, fn, *args):
        fn(*args)


class _Playback:
    def __init__(self, *args, **kwargs):
        self.ended = False

    def stop(self):
        pass

    def end(self):
        self.ended = True

    caption = None


class _Lines:
    def __init__(self):
        self.said = []

    def say(self, playback, cls):
        self.said.append(cls)
        return f"the {cls} line"


def _rig(monkeypatch, tmp_path):
    monkeypatch.setattr(turn_module, "StackChanAudioPlayback", _Playback)
    clock = [1000.0]
    server = SimpleNamespace(_sessions={DEVICE: object()}, _session_ids={DEVICE: "s"}, _loop=_Loop())
    bridge = StackChanTurnBridge(server, SimpleNamespace(), SimpleNamespace(), clock=lambda: clock[0])
    bridge._speakers = UnitSpeakers(str(tmp_path))
    bridge.home_lines = _Lines()
    bridge._caption = lambda playback, text, limit=None: None
    started = []
    monkeypatch.setattr(app.service_threads, "start", lambda fn, name, stop: started.append(fn))
    probe = HomeLinkProbe()
    watch = app._start_clip_watch(bridge, probe, threading.Event())
    assert watch is not None and started, "the host did not start the clip watch thread"
    return bridge, probe, clock, watch


def _outage(probe, clock, watch):
    probe.connected = True
    watch.tick()
    probe.connected = False
    watch.tick()
    clock[0] += 2.5
    watch.tick()


def test_unreachable_plays_once_per_outage_and_reconnect_on_return(monkeypatch, tmp_path):
    bridge, probe, clock, watch = _rig(monkeypatch, tmp_path)
    _outage(probe, clock, watch)
    clock[0] += 10
    watch.tick()
    assert bridge.home_lines.said == ["unreachable"]
    probe.connected = True
    clock[0] += 10
    watch.tick()
    assert bridge.home_lines.said == ["unreachable", "reconnect"]


def test_nothing_plays_while_the_unit_is_speaking_or_muted(monkeypatch, tmp_path):
    bridge, probe, clock, watch = _rig(monkeypatch, tmp_path)
    bridge._speaking_since["s"] = clock[0]
    _outage(probe, clock, watch)
    assert bridge.home_lines.said == []
    bridge._speaking_since.clear()
    bridge.muted_reason = lambda: "muted"
    assert bridge.say_home_line("unreachable") is False
    assert bridge.home_lines.said == []


def test_a_safety_line_that_holds_the_speaker_wins(monkeypatch, tmp_path):
    bridge, probe, clock, watch = _rig(monkeypatch, tmp_path)
    lease = bridge._speakers.for_device(DEVICE).claim(SAFETY, 30, "alarm")
    assert lease is not None
    assert bridge.say_home_line("unreachable") is False
    assert bridge.home_lines.said == []


def test_the_probe_reads_home_from_the_state_reports_answer():
    probe = HomeLinkProbe()
    assert probe.connected is None

    from requests import Response

    good = Response()
    good.status_code = 200
    bad = Response()
    bad.status_code = 503
    for response, expected in ((good, True), (bad, False)):
        probe.send = lambda request, **kw: response
        probe.request("PUT", "http://192.0.2.1/api/devices/me/state")
        assert probe.connected is expected
