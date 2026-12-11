"""scripts/dev-ota.sh BUILD_DIR SF [n] [--unit ID] [--dry-run]: sign the app image, push it to the lab host's dev OTA route, poll until the robot confirms.
Build number = 10000 + 10 * SF + n. The signer and the lab host are replaced here by a fake signer script and a tiny local server."""
import json
import os
import stat
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "dev-ota.sh"


def _fake_signer(tmp: Path) -> Path:
    s = tmp / "fake-signer.sh"
    s.write_text('#!/usr/bin/env bash\nbuild=""; while (($#)); do case "$1" in --build) build="$2"; shift 2;; *) shift;; esac; done\n'
                 'mkdir -p "$FAKE_OUT/build-$build"; echo "dev-ota: build $build ready in $FAKE_OUT/build-$build"\n')
    s.chmod(s.stat().st_mode | stat.S_IEXEC)
    return s


def _build_dir(tmp: Path) -> Path:
    b = tmp / "build"
    b.mkdir()
    (b / "maipai-stackchan.bin").write_bytes(b"\0" * 64)
    (b / "DEV-KEY-BUILD").write_text("dev key\n")
    return b


def _run(args, env=None, **kw):
    e = dict(os.environ)
    e.update(env or {})
    return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, env=e, timeout=60, **kw)


def test_build_number_scheme_and_dry_run(tmp_path):
    b = _build_dir(tmp_path)
    r = _run([str(b), "208", "--unit", "aa:bb:cc:dd:ee:ff", "--dry-run"])
    assert r.returncode == 0, r.stderr
    assert "build 12080" in r.stdout
    r = _run([str(b), "213", "2", "--unit", "aa:bb:cc:dd:ee:ff", "--dry-run"])
    assert "build 12132" in r.stdout


def test_refusals_are_plain_and_exit_2(tmp_path):
    r = _run([])
    assert r.returncode == 2 and "Usage" in r.stderr
    r = _run([str(tmp_path / "nope"), "208", "--unit", "aa:bb:cc:dd:ee:ff"])
    assert r.returncode == 2 and "maipai-stackchan.bin" in r.stderr
    b = _build_dir(tmp_path)
    r = _run([str(b), "abc", "--unit", "aa:bb:cc:dd:ee:ff"])
    assert r.returncode == 2 and "SF" in r.stderr
    r = _run([str(b), "208", "10", "--unit", "aa:bb:cc:dd:ee:ff"])
    assert r.returncode == 2 and "0 to 9" in r.stderr


def test_image_without_the_dev_key_marker_is_refused(tmp_path):
    b = _build_dir(tmp_path)
    (b / "DEV-KEY-BUILD").unlink()
    r = _run([str(b), "208", "--unit", "aa:bb:cc:dd:ee:ff", "--dry-run"])
    assert r.returncode == 2 and "developer update key" in r.stderr


def _server(events, verdict="v"):
    state = {"posted": None, "polls": 0, "auth": [], "paths": []}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0))
            state["auth"].append(self.headers.get("Authorization"))
            state["paths"].append(self.path)
            if self.path.endswith("/dev/ota/upload"):
                state["uploaded"] = json.loads(self.rfile.read(n) or b"{}")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"ok": True, "folder": "/host/ota/upload-abc"}).encode())
                return
            state["posted"] = json.loads(self.rfile.read(n) or b"{}")
            state["path"] = self.path
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": True, "build": 12080, "started_at": 1}).encode())

        def do_GET(self):
            state["auth"].append(self.headers.get("Authorization"))
            i = min(state["polls"], len(events) - 1)
            state["polls"] += 1
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            ev = events[i]
            self.wfile.write(json.dumps({"event": ev, "started_at": 1, "build": 12080, "verdict": verdict}).encode())

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, state


def test_pushes_then_polls_until_validated(tmp_path):
    b, out = _build_dir(tmp_path), tmp_path / "ota"
    srv, state = _server([None, {"kind": "firmware_update_started"}, {"kind": "firmware_update_done"}, {"kind": "firmware_update_validated"}])
    env = {"MAIPAI_DEV_OTA_SIGNER": str(_fake_signer(tmp_path)), "FAKE_OUT": str(out), "MAIPAI_LAB_URL": f"http://127.0.0.1:{srv.server_port}", "MAIPAI_DEV_OTA_POLL_S": "0.05"}
    r = _run([str(b), "208", "--unit", "AA:BB:CC:DD:EE:FF"], env)
    srv.shutdown()
    assert r.returncode == 0, r.stderr + r.stdout
    assert state["posted"] == {"folder": str(out / "build-12080")}
    assert state["path"] == "/api/stackchan/unit/aa:bb:cc:dd:ee:ff/dev/ota"
    assert "validated" in r.stdout.splitlines()[-1]


def test_rolled_back_and_failed_exit_nonzero(tmp_path):
    for kind, code in (("firmware_update_rolled_back", 4), ("firmware_update_failed", 5)):
        b, out = _build_dir(tmp_path / kind[-6:]) if False else None, None
        d = tmp_path / kind
        d.mkdir()
        b, out = _build_dir(d), d / "ota"
        srv, _ = _server([{"kind": kind, "extra": {"reason": "because"}}])
        env = {"MAIPAI_DEV_OTA_SIGNER": str(_fake_signer(d)), "FAKE_OUT": str(out), "MAIPAI_LAB_URL": f"http://127.0.0.1:{srv.server_port}", "MAIPAI_DEV_OTA_POLL_S": "0.05"}
        r = _run([str(b), "208", "--unit", "aa:bb:cc:dd:ee:ff"], env)
        srv.shutdown()
        assert r.returncode == code, (kind, r.returncode, r.stderr)


def test_done_alone_is_not_success(tmp_path):
    """The host's verdict text after "done" only repeats the event: the robot may have rolled back. Success needs firmware_update_validated."""
    b, out = _build_dir(tmp_path), tmp_path / "ota"
    srv, _ = _server([{"kind": "firmware_update_done"}], verdict="Installed and running: the update finished, the robot rebooted, and it answers with the new image.")
    env = {"MAIPAI_DEV_OTA_SIGNER": str(_fake_signer(tmp_path)), "FAKE_OUT": str(out), "MAIPAI_LAB_URL": f"http://127.0.0.1:{srv.server_port}", "MAIPAI_DEV_OTA_POLL_S": "0.05", "MAIPAI_DEV_OTA_TIMEOUT_S": "1"}
    r = _run([str(b), "208", "--unit", "aa:bb:cc:dd:ee:ff"], env)
    srv.shutdown()
    assert r.returncode == 7


def test_away_from_home_uploads_the_folder_and_sends_the_token_in_a_header(tmp_path):
    b, out = _build_dir(tmp_path), tmp_path / "ota"
    srv, state = _server([{"kind": "firmware_update_validated"}])
    # the fake signer's folder gets one file so there is something to upload
    signer = _fake_signer(tmp_path)
    signer.write_text(signer.read_text() + 'echo "imagebytes" > "$FAKE_OUT/build-$build/maipai-stackchan.bin"\n')
    env = {"MAIPAI_DEV_OTA_SIGNER": str(signer), "FAKE_OUT": str(out), "MAIPAI_LAB_URL": f"http://127.0.0.1:{srv.server_port}", "MAIPAI_DEV_OTA_POLL_S": "0.05", "MAIPAI_LAB_TOKEN": "secret-token-value"}
    r = _run([str(b), "208", "--unit", "aa:bb:cc:dd:ee:ff"], env)
    srv.shutdown()
    assert r.returncode == 0, r.stderr + r.stdout
    assert list(state["uploaded"]["files"]) == ["maipai-stackchan.bin"]
    assert state["posted"] == {"folder": "/host/ota/upload-abc"}  # the host's folder, not this machine's
    assert state["auth"] and all(a == "Bearer secret-token-value" for a in state["auth"])
    assert "secret-token-value" not in r.stdout + r.stderr
