"""Step 26: the bench scripts run through the lab host with no cable (scripts/fw_link.py, MAIPAI_LINK=1). A tiny fake lab host stands in for the robot."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UNIT = "aa:bb:cc:00:00:01"


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class Lab:
    """GET dev/logs and POST dev/tool, dev/look like the real lab host; counts the tool calls it got."""

    def __init__(self):
        self.calls: list[str] = []
        self.uptime = 100
        lab = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, body):
                data = json.dumps(body).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                lab.calls.append("GET " + self.path.split("?")[0].rsplit("/", 1)[-1])
                self._send({"ok": True, "lines": ["W (10) MAIPAI-BOOT: reset reason SW (3)", "W (20) x: y"], "lost": False})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
                lab.calls.append(body.get("name", "look"))
                if self.path.endswith("/dev/tool"):
                    name = body["name"]
                    if name == "self.version.get":
                        lab.uptime += 10
                        return self._send({"ok": True, "answer": {"ok": True, "internal_free": 80000, "internal_min": 40000, "internal_big": 30000, "psram_free": 7000000, "psram_min": 6900000, "psram_big": 6000000, "uptime_s": lab.uptime}})
                    if name == "self.system.crash_info":
                        return self._send({"ok": True, "answer": {"ok": True, "crash": None}})
                    return self._send({"ok": True, "answer": {"ok": True, "muted": 1, "volume_now": 0}})
                return self._send({"ok": False, "screen": {"error": "x"}})

        self.server = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        self.server.shutdown()


def _env(lab: Lab, monkeypatch):
    monkeypatch.setenv("MAIPAI_LINK", "1")
    monkeypatch.setenv("MAIPAI_LAB_URL", lab.url)
    monkeypatch.setenv("MAIPAI_DEV_UNIT", UNIT)


def test_fw_serial_ask_goes_through_the_lab_host_and_never_opens_the_port(monkeypatch):
    lab = Lab()
    _env(lab, monkeypatch)
    try:
        serial = _load("fw_serial_t", "fw-serial.py")
        answer, snaps = serial.ask("self.privacy.get", {}, 5.0)
        assert answer["muted"] == 1 and snaps == [] and lab.calls == ["self.privacy.get"]
        try:
            serial.ask("self.face.snapshot", {}, 5.0)
        except RuntimeError as error:
            assert "cable" in str(error) and "snap" in str(error)
        else:
            raise AssertionError("the face snapshot rows only exist on the cable")
    finally:
        lab.stop()


def test_fw_link_memory_and_logs(monkeypatch):
    lab = Lab()
    _env(lab, monkeypatch)
    try:
        link = _load("fw_link_t", "fw_link.py")
        assert link.memory()["internal_free"] == 80000 and link.logs(2)[0].startswith("W (10)")
    finally:
        lab.stop()


def test_link_unit_answers_heap_info_from_the_version_numbers_and_counts_a_restart(monkeypatch, tmp_path):
    lab = Lab()
    _env(lab, monkeypatch)
    try:
        train = _load("bench_train_t", "bench-train.py")
        unit = train.LinkUnit(tmp_path)
        assert unit.call("self.bench.heap_info")["internal_free"] == 80000
        assert train.scan_console(unit.console())["boots"] == 1
        lab.uptime = 5  # the robot restarted: the uptime went back
        assert train.scan_console(unit.console())["boots"] == 2
    finally:
        lab.stop()


def test_stress_report_reads_what_the_link_writes(monkeypatch, tmp_path):
    lab = Lab()
    _env(lab, monkeypatch)
    monkeypatch.setenv("MAIPAI_STRESS_QUIET", "1")
    try:
        stress = _load("fw_stress_t", "fw-stress.py")
        out = tmp_path / "s.log"
        import time

        stop = threading.Event()
        threading.Timer(0.5, stop.set).start()
        stress.link_reader(str(out), time.time(), 5.0, stop)
        text = out.read_text()
        assert text.startswith("rst:0x") and "mem internal_free=80000 internal_min=40000 int_big=30000" in text and "MAIPAI-BOOT" in text
        assert stress.QUIET and "beep" in stress.SOUND_ACTIONS and "dance" in stress.SOUND_ACTIONS
    finally:
        lab.stop()


def test_voice_bench_says_it_needs_the_cable():
    result = subprocess.run([sys.executable, str(ROOT / "scripts" / "fw-voice-bench.py")], capture_output=True, text=True, env={**os.environ, "MAIPAI_LINK": "1"})
    assert result.returncode == 3 and "needs the cable" in result.stderr


def test_link_gate_manifest_uses_only_dev_image_tools():
    man = json.loads((ROOT / "scripts/bench-trains/link-gate.json").read_text())
    assert "build_dir" not in man and man["checks"] and all("snapshot" not in c for c in man["checks"])
    from maipai_body.settings_page import SettingsBackend

    for check in man["checks"]:
        name = check["tool"]
        assert name in SettingsBackend.DEV_TOOLS or name.startswith(SettingsBackend.DEV_TOOL_PREFIXES), name
