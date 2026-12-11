"""Step 23: the last log lines of a development robot over the link (firmware patch FM07): the host reader, the lab route, and the proof that a release has neither ring nor tool."""

from __future__ import annotations

import json
import re
import types
from pathlib import Path

import pytest

from maipai_body import settings_page, unit_logs

ROOT = Path(__file__).resolve().parents[2]
UNIT = "aa:bb:cc:00:00:01"
PATCH = (ROOT / "firmware/patches/FM07-dev-log-ring.patch").read_text()


class FakeRing:
    """Answers self.logs.read the way the firmware does: whole text, cut into pieces of at most 40 bytes after the start."""

    def __init__(self, text: str, lost: int = 0):
        self.text, self.lost = text, lost

    def __call__(self, tool, args):
        assert tool == "self.logs.read"
        start = 0
        if args["from"] == 0 and args["lines"]:
            start = len("".join(self.text.splitlines(True)[:-args["lines"]]))
        elif args["from"]:
            start = args["from"]
        end = len(self.text)
        nxt = min(end, start + 40)
        return {"ok": True, "start": start, "next": nxt, "end": end, "lost": self.lost, "text": self.text[start:nxt]}


def test_last_lines_are_joined_from_pieces():
    text = "".join(f"I ({i}) boot: line {i}\n" for i in range(30))
    got = unit_logs.read_tail(FakeRing(text), 5)
    assert got["lines"] == [f"I ({i}) boot: line {i}" for i in range(25, 30)]
    assert got["lost"] is False


def test_lost_is_reported():
    assert unit_logs.read_tail(FakeRing("a\nb\n", lost=1), 2)["lost"] is True


@pytest.mark.parametrize("bad", [0, 1001, True, "7"])
def test_line_count_is_checked(bad):
    with pytest.raises(unit_logs.LogsError):
        unit_logs.read_tail(FakeRing("a\n"), bad)


def test_image_without_the_tool_says_what_to_do():
    def call(tool, args):
        return "Unknown tool: self.logs.read"

    with pytest.raises(unit_logs.LogsError, match="fw-ship-dev"):
        unit_logs.read_tail(call, 10)


def test_runaway_robot_is_stopped():
    def call(tool, args):
        return {"ok": True, "start": 0, "next": 1, "end": 99, "lost": 0, "text": "x"}

    with pytest.raises(unit_logs.LogsError, match="without an end"):
        unit_logs.read_tail(call, 10)


def _backend(call):
    backend = settings_page.SettingsBackend(devices=lambda: {UNIT: {}})
    backend._extras = types.SimpleNamespace(_tool=types.SimpleNamespace(_call=lambda name, args, device_id="", timeout=0.0: call(name, args)))
    return backend


def test_route_returns_lines_and_needs_the_lab_switch_and_local_admin(monkeypatch):
    backend = _backend(FakeRing("one\ntwo\nthree\n"))
    path = f"/api/stackchan/unit/{UNIT}/dev/logs"
    monkeypatch.delenv("MAIPAI_DEV_UNIT_TOOLS", raising=False)
    assert backend.route_get(path, "en", True, "lines=2") is None or backend.route_get(path, "en", True, "lines=2")[0] != 200
    monkeypatch.setenv("MAIPAI_DEV_UNIT_TOOLS", "1")
    status, _type, body = backend.route_get(path, "en", True, "lines=2")
    assert status == 200 and json.loads(body)["lines"] == ["two", "three"]
    assert backend.route_get(path, "en", False, "lines=2")[0] == 403
    assert backend.route_get(path, "en", True, "lines=abc")[0] == 400


def test_release_has_neither_ring_nor_tool():
    kconfig = re.search(r"config MAIPAI_DEV_LOGS(.*?)(?=\n\+?config |\n\+\n|\Z)", PATCH, re.S)
    assert kconfig and "default n" in kconfig.group(1)
    for overlay in [ROOT / "firmware/sdkconfig.nofont.defaults", *sorted((ROOT / "firmware/configs").glob("*"))]:
        if overlay.is_file():
            assert "MAIPAI_DEV_LOGS" not in overlay.read_text(), overlay
    # the code is behind the option, and the calls in the hal files are empty inline functions without it
    assert PATCH.count("#if CONFIG_MAIPAI_DEV_LOGS") >= 2
    assert "inline void maipai_logring_start() {}" in PATCH and "inline void maipai_logring_register_tools() {}" in PATCH
    assert 'maipai_remote_gate("logs"' in PATCH
    # only a build with the developer key turns it on
    build = (ROOT / "scripts/fw-build.sh").read_text()
    lines = [line for line in build.splitlines() if "CONFIG_MAIPAI_DEV_LOGS=y" in line and "printf" in line]
    assert len(lines) == 1
    inside = build.split('if [ -n "${FW_DEV_PUBKEY:-}" ]; then', 1)[1].split("\nelif", 1)[0]
    assert "CONFIG_MAIPAI_DEV_LOGS=y" in inside


# step 24: the report in the update status


def test_report_has_what_a_failed_update_needs():
    from maipai_body import dev_ota

    version = {"version": "1.6.2", "fw_build": 12500, "slot": "ota_0", "reset_reason": "panic", "uptime_s": 9}
    crash = {"reason": "LoadProhibited", "task": "camera", "pc": "0x400"}
    report = dev_ota.DevOta.report(version, crash, {"lines": ["W boot"], "lost": False})
    assert report["answering"] and report["reset_reason"] == "panic" and report["uptime_s"] == 9
    assert report["crash"] == {"reason": "LoadProhibited", "task": "camera", "pc": "0x400"} and report["log_tail"] == ["W boot"] and report["note"] == ""


def test_report_says_plainly_when_the_robot_or_the_logs_are_missing():
    from maipai_body import dev_ota

    assert "not answering" in dev_ota.DevOta.report(None, None, None)["note"]
    assert "fw-ship-dev" in dev_ota.DevOta.report({"version": "x"}, None, None, "This robot image has no log reader. Load a development image with scripts/fw-ship-dev.sh.")["note"]


def test_status_route_adds_the_report_only_when_asked(monkeypatch, tmp_path):
    monkeypatch.setenv("MAIPAI_DEV_UNIT_TOOLS", "1")
    monkeypatch.setenv("MAIPAI_DEV_RELEASE_DIR", str(tmp_path))

    def call(name, args):
        if name == "self.version.get":
            return {"ok": True, "version": "1.6.2", "fw_build": 12500, "reset_reason": "software", "uptime_s": 21}
        if name == "self.system.crash_info":
            return {"ok": True, "crash": None}
        return {"ok": True, "start": 0, "next": 6, "end": 6, "lost": 0, "text": "a\nb\n"}

    backend = _backend(call)
    backend.store.path = tmp_path / "units.json"
    path = f"/api/stackchan/unit/{UNIT}/dev/ota/status"
    plain = json.loads(backend.route_get(path, "en", True, "")[2])
    assert "report" not in plain
    full = json.loads(backend.route_get(path, "en", True, "report=1")[2])["report"]
    assert full["reset_reason"] == "software" and full["log_tail"] == ["a", "b"] and full["crash"] is None
