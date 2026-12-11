"""scripts/robot-power-cycle.sh and scripts/power-switch.sh against a fake switch (a local HTTP server). No real device is called."""
import os
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CYCLE = ROOT / "scripts" / "robot-power-cycle.sh"
SWITCH = ROOT / "scripts" / "power-switch.sh"


def _server(status=200):
    seen = []

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            self.send_response(status)
            self.end_headers()

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, seen


def _run(script, args, env=None):
    e = {k: v for k, v in os.environ.items() if not k.startswith("MAIPAI_POWER")}
    e.update(env or {})
    return subprocess.run(["bash", str(script), *args], capture_output=True, text=True, env=e, timeout=90)


def test_switch_calls_on_and_off_addresses():
    srv, seen = _server()
    base = f"http://127.0.0.1:{srv.server_port}"
    env = {"MAIPAI_POWER_OFF_URL": base + "/off", "MAIPAI_POWER_ON_URL": base + "/on"}
    assert _run(SWITCH, ["off"], env).returncode == 0
    assert _run(SWITCH, ["on"], env).returncode == 0
    assert seen == ["/off", "/on"]
    srv.shutdown()


def test_switch_refusals_are_plain():
    r = _run(SWITCH, ["off"])
    assert r.returncode == 2 and "MAIPAI_POWER_OFF_URL" in r.stderr
    r = _run(SWITCH, ["off"], {"MAIPAI_POWER_OFF_URL": "ftp://x"})
    assert r.returncode == 2 and "http" in r.stderr
    srv, _ = _server(status=500)
    r = _run(SWITCH, ["off"], {"MAIPAI_POWER_OFF_URL": f"http://127.0.0.1:{srv.server_port}/x"})
    assert r.returncode == 3 and "500" in r.stderr
    srv.shutdown()


def test_cycle_orders_off_then_on_and_rejects_short_off_time(tmp_path):
    log = tmp_path / "log"
    drv = tmp_path / "drv.sh"
    drv.write_text(f'#!/usr/bin/env bash\necho "$1" >> {log}\n')
    drv.chmod(0o755)
    r = _run(CYCLE, ["--off-seconds", "1"], {"MAIPAI_POWER_DRIVER": str(drv), "MAIPAI_POWER_MIN_OFF": "1"})
    assert r.returncode == 0 and "restored" in r.stdout, r.stderr
    assert log.read_text().split() == ["off", "on"]
    r = _run(CYCLE, ["--off-seconds", "3"], {"MAIPAI_POWER_DRIVER": str(drv)})
    assert r.returncode == 2 and "10" in r.stderr


def test_cycle_reports_when_switch_stays_off(tmp_path):
    drv = tmp_path / "drv.sh"
    drv.write_text('#!/usr/bin/env bash\n[ "$1" = off ]\n')
    drv.chmod(0o755)
    r = _run(CYCLE, ["--off-seconds", "1"], {"MAIPAI_POWER_DRIVER": str(drv), "MAIPAI_POWER_MIN_OFF": "1"})
    assert r.returncode == 3 and "OFF" in r.stderr
