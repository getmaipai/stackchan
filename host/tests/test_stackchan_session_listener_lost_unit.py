"""A robot that leaves while a connect listener is calling it is one plain log line (0.3.4 gate, many-robot run)."""

import logging
from types import SimpleNamespace

from maipai_bot_host.hal.errors import BodyLost

from maipai_body.bodies.stackchan.xiaozhi import server


class _Inline:
    def __init__(self, target, **_kw):
        self._target = target

    def start(self):
        self._target()


def _notify(monkeypatch, caplog, listener):
    monkeypatch.setattr(server.threading, "Thread", _Inline)
    seen = []
    voice = SimpleNamespace(session_listeners=[listener, seen.append])
    with caplog.at_level(logging.INFO, logger=server.LOG.name):
        server.XiaozhiServer._notify_session_listeners(voice, "unit-1")
    return seen, [r for r in caplog.records if "listener" in r.getMessage()]


def test_a_listener_that_meets_a_robot_that_left_logs_one_plain_line_and_the_next_listener_still_runs(monkeypatch, caplog):
    def listener(_device_id):
        try:
            raise ConnectionError("No StackChan is connected. Connect and pair the robot, then retry.")
        except ConnectionError as exc:
            raise BodyLost("StackChan did not complete self.get_device_status. Reconnect it and retry.") from exc

    seen, lines = _notify(monkeypatch, caplog, listener)
    assert seen == ["unit-1"]
    assert len(lines) == 1 and lines[0].exc_info is None and lines[0].levelno == logging.INFO
    assert "disconnected" in lines[0].getMessage()


def test_any_other_listener_failure_keeps_its_traceback(monkeypatch, caplog):
    def listener(_device_id):
        raise KeyError("a real bug")

    seen, lines = _notify(monkeypatch, caplog, listener)
    assert seen == ["unit-1"]
    assert len(lines) == 1 and lines[0].exc_info is not None and lines[0].levelno == logging.WARNING
