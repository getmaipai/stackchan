"""A unit image without the light sensor tool is asked once, then left alone for ten minutes."""
from __future__ import annotations

from maipai_body.bodies.stackchan.xiaozhi import server as xz


def make():
    client = xz.XiaozhiDeviceClient.__new__(xz.XiaozhiDeviceClient)
    client.calls = 0

    def call(name, arguments):
        client.calls += 1
        raise RuntimeError("Unknown tool: self.screen.get_ambient_light")

    client._call = call
    return client


def test_unknown_light_tool_is_not_asked_again_for_ten_minutes(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(xz.time, "monotonic", lambda: now[0])
    client = make()
    assert client.get_ambient_light() is None and client.calls == 1
    assert client.get_ambient_light() is None and client.calls == 1
    now[0] += 601
    assert client.get_ambient_light() is None and client.calls == 2


def test_a_timeout_does_not_stop_the_probe(monkeypatch):
    client = make()
    client._call = lambda name, arguments: (_ for _ in ()).throw(TimeoutError("did not answer"))
    assert client.get_ambient_light() is None
    assert getattr(client, "_light_missing_until", 0.0) == 0.0
