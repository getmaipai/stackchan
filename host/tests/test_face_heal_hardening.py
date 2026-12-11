from __future__ import annotations

import os
import json
import shutil
import subprocess
import threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from maipai_body.degraded_banner import line_for
from maipai_body.faces import FACELESS_RECHECK_S, FaceError, FaceService, FaceStore

UNIT = "AA:BB:CC:00:00:01"
FACELESS = {"state": "idle", "frames_ready": 0, "error": ""}


def test_missing_face_key_warns_hourly_and_adds_the_face_key_health_part(tmp_path, caplog):
    def call(name, arguments, *, device_id, timeout):
        if name == "self.character.status":
            return FACELESS
        return {}

    service = FaceService(call, FaceStore(tmp_path / "faces.json"))

    def fail_set(unit, recipe):
        raise FaceError("No kit signing key is configured on this host, so the face could not be installed.")

    service.set_recipe = fail_set  # type: ignore[method-assign]
    caplog.set_level("WARNING", logger="maipai_body.faces")
    service.heal_faceless(UNIT, now=100)
    service.heal_faceless(UNIT, now=100 + FACELESS_RECHECK_S)
    service.heal_faceless(UNIT, now=415)
    service.heal_faceless(UNIT, now=415 + FACELESS_RECHECK_S)

    warnings = [record for record in caplog.records if "kit signing key" in record.getMessage()]
    assert len(warnings) == 1
    assert "MAIPAI_DEV_KIT_SIGNING_KEY" in warnings[0].getMessage()
    assert "release image" in warnings[0].getMessage()
    document = service.add_health({
        "state": "ok", "summary": "Everything is running.", "parts": [], "advice": [],
    })
    part = next(part for part in document["parts"] if part["part"] == "face-key")
    assert part["state"] == "failed" and part["banner"] is True
    assert line_for(document) == "Needs you: face key"
    assert "host environment" in part["advice"]


def test_run_host_exports_the_dev_key_from_the_release_directory(tmp_path):
    repo = tmp_path / "repo"
    scripts = repo / "scripts"
    host_python = repo / "host" / ".venv" / "bin" / "python"
    scripts.mkdir(parents=True)
    host_python.parent.mkdir(parents=True)
    source_script = Path(__file__).resolve().parents[2] / "scripts" / "run-host.sh"
    shutil.copy2(source_script, scripts / "run-host.sh")
    host_python.write_text(
        "#!/bin/sh\nprintf '%s' \"$MAIPAI_DEV_KIT_SIGNING_KEY\"\n", encoding="utf-8"
    )
    host_python.chmod(0o755)
    home = tmp_path / "home"
    home.mkdir()
    env_file = tmp_path / "host.env"
    env_file.write_text("# empty host settings\n", encoding="utf-8")
    env_file.chmod(0o600)
    release_dir = tmp_path / "dev-release"
    release_dir.mkdir()
    key_path = release_dir / "dev-release-key.pem"
    key_path.write_text("not a real key", encoding="utf-8")
    env = dict(
        os.environ,
        HOME=str(home),
        MAIPAI_HOST_ENV=str(env_file),
        MAIPAI_DEV_RELEASE_DIR=str(release_dir),
    )
    env.pop("MAIPAI_DEV_KIT_SIGNING_KEY", None)

    result = subprocess.run(
        ["bash", str(scripts / "run-host.sh")], env=env, text=True,
        capture_output=True, timeout=10,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout == str(key_path)


def test_owned_face_heal_files_have_no_em_dash():
    root = Path(__file__).resolve().parents[2]
    paths = [
        root / "scripts" / "run-host.sh",
        root / "scripts" / "restore-live-host.sh",
        root / "host" / "maipai_body" / "faces.py",
        root / "host" / "maipai_body" / "app.py",
        Path(__file__),
    ]
    assert all("\u2014" not in path.read_text(encoding="utf-8") for path in paths)


def test_restore_live_host_probes_face_api_and_connected_unit(tmp_path):
    unit = "AA:BB:CC:00:00:01"
    seen = []
    scenario = {"health": {"units": [{"unit": unit, "connected": True}]}, "face": {"problem": None, "look": {"recipe": "bigeyes"}}}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            if self.path == "/api/stackchan/health":
                body = scenario["health"]
            elif self.path == "/api/stackchan/faces/" + unit.replace(":", "%3A"):
                body = scenario["face"]
            else:
                self.send_error(404)
                return
            payload = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_args):
            pass

    class Server(ThreadingHTTPServer):
        allow_reuse_address = True

    server = Server(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        root = tmp_path / "repo"
        scripts = root / "scripts"
        scripts.mkdir(parents=True)
        source = Path(__file__).resolve().parents[2] / "scripts"
        shutil.copy2(source / "restore-live-host.sh", scripts / "restore-live-host.sh")
        (scripts / "robot-lease.sh").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        (scripts / "start-speech-server.sh").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        home = tmp_path / "home"
        (home / "Library" / "LaunchAgents").mkdir(parents=True)
        (home / "Library" / "LaunchAgents" / "com.maipai.stackchan-host.plist").write_text("stub", encoding="utf-8")
        config = home / ".config" / "maipai"
        config.mkdir(parents=True)
        env_file = config / "stackchan-host.env"
        env_file.write_text(f"export PRIVATE_VALUE=do-not-print\nexport MAIPAI_STACKCHAN_SETTINGS_PORT={server.server_port}\n", encoding="utf-8")
        live = home / "stackchan-models" / "hostdata"
        (live / "logs").mkdir(parents=True)
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        launchctl = bin_dir / "launchctl"
        launchctl.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        launchctl.chmod(0o755)
        env = dict(os.environ, HOME=str(home), TMPDIR=str(tmp_path / "state"), PATH=f"{bin_dir}:{os.environ['PATH']}",
                   MAIPAI_HOST_ENV=str(env_file), MAIPAI_LIVE_DATA=str(live), MAIPAI_FACE_WAIT_SECONDS="1", MAIPAI_FACE_RETRY_SECONDS="0")

        def run():
            return subprocess.run(["bash", str(scripts / "restore-live-host.sh")], env=env, text=True, capture_output=True, timeout=10)

        result = run()
        assert result.returncode == 0, result.stderr
        assert "face: present\n" in result.stdout
        assert f"/api/stackchan/faces/{unit.replace(':', '%3A')}" in seen

        scenario["face"] = {"problem": "no look", "look": {"recipe": "bigeyes"}}
        result = run()
        assert "face: MISSING, see host log\n" in result.stdout

        scenario["health"] = {"units": [{"unit": unit, "connected": False}]}
        scenario["face"] = {"problem": None, "look": {"label": "Big eyes"}}
        before = len(seen)
        result = run()
        assert "face: MISSING, see host log\n" in result.stdout
        assert not any(path.startswith("/api/stackchan/faces/") for path in seen[before:])
        assert "do-not-print" not in result.stdout
        assert "\u2014" not in result.stdout
    finally:
        server.shutdown()
        server.server_close()
