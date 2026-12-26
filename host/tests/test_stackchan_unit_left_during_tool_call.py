"""A robot that leaves while the host sends it a tool call is one plain log line, not a traceback (0.3.5 gate, fleet_10 about one run in four)."""

import asyncio
import itertools
import logging
import threading
from types import SimpleNamespace

import pytest
from websockets.exceptions import ConnectionClosedError

from maipai_body import faces
from maipai_body.bodies.stackchan.xiaozhi import server


def _loop_in_thread():
    loop = asyncio.new_event_loop()
    threading.Thread(target=loop.run_forever, daemon=True).start()
    return loop


def test_a_tool_call_to_a_unit_that_left_raises_a_plain_connection_error():
    loop = _loop_in_thread()

    async def register(*_a):
        return None

    async def send(*_a):
        raise ConnectionClosedError(None, None)

    async def discard(*_a):
        return None

    fake = SimpleNamespace(
        refuse_on_loop=lambda *_a: None,
        _resolve_unit=lambda device_id: ("unit-1", object()),
        _session_authorized=lambda _d: True,
        remote_host_id="host",
        _next_device_request_id=itertools.count(1),
        _loop=loop,
        _register_device_reply=register,
        _send_device_tool=send,
        _discard_pending=discard,
        watchdog=SimpleNamespace(note_tool=lambda *a, **k: None),
    )
    try:
        with pytest.raises(ConnectionError) as error:
            server.XiaozhiServer.call_device_tool(fake, "self.page.clock_style", {}, timeout=2.0, device_id="unit-1")
    finally:
        loop.call_soon_threadsafe(loop.stop)
    assert "disconnected" in str(error.value) and "retry" in str(error.value)


def test_face_settings_for_a_unit_that_left_are_one_plain_info_line(caplog):
    def sync(_unit):
        raise ConnectionError("StackChan disconnected before it answered self.page.clock_style. Wait for it to reconnect and retry.")

    service = SimpleNamespace(sync=sync, heal_faceless=lambda _u: None)
    with caplog.at_level(logging.INFO, logger=faces.logger.name):
        faces.sync_on_connect(service, "02:00:00:00:00:01")
    lines = [r for r in caplog.records if "face settings" in r.getMessage()]
    assert len(lines) == 1 and lines[0].exc_info is None and lines[0].levelno == logging.INFO


def test_any_other_face_sync_failure_keeps_its_traceback(caplog):
    def sync(_unit):
        raise KeyError("a real bug")

    service = SimpleNamespace(sync=sync, heal_faceless=lambda _u: None)
    with caplog.at_level(logging.INFO, logger=faces.logger.name):
        faces.sync_on_connect(service, "02:00:00:00:00:01")
    lines = [r for r in caplog.records if "face settings" in r.getMessage()]
    assert len(lines) == 1 and lines[0].exc_info is not None and lines[0].levelno == logging.WARNING
