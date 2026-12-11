# ruff: noqa: E501
"""scripts/start-speech-server.sh: starts the local speech engines only when robot.toml points at this computer and nothing listens there (2026-11-20: after a reboot the robot heard its
wake word and never answered, because the speech server was not running). A fake port and a stub command stand in for the real program; the test stops only the pid the script recorded.
Placement: host tests."""

from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "start-speech-server.sh"


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def run(tmp: Path, toml_text: str, **env: str) -> subprocess.CompletedProcess[str]:
    toml = tmp / "robot.toml"
    toml.write_text(toml_text, encoding="utf-8")
    full = {**os.environ, "MAIPAI_SPEECH_DIR": str(tmp / "models"), **env}
    return subprocess.run(["bash", str(SCRIPT), str(toml)], capture_output=True, text=True, env=full, timeout=60, check=False)


def stub(tmp: Path, port: int) -> str:
    program = tmp / "stub_server.py"
    program.write_text(f"import socket, time\ns = socket.socket()\ns.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)\ns.bind(('127.0.0.1', {port}))\ns.listen(5)\ntime.sleep(60)\n", encoding="utf-8")
    return f"{sys.executable} {program}"


def test_nothing_happens_when_robot_toml_does_not_point_at_this_computer(tmp_path: Path) -> None:
    done = run(tmp_path, '[llm]\nurl = "http://192.0.2.10:8080"\nstt_url = "http://192.0.2.10:9000"\ntts_url = "http://192.0.2.10:9001"\n')
    assert done.returncode == 0 and "does not point the speech engines at this computer" in done.stdout
    assert not (tmp_path / "models" / "speech.pid").exists()


def test_a_port_that_already_has_a_listener_is_left_alone(tmp_path: Path) -> None:
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    try:
        port = server.getsockname()[1]
        done = run(tmp_path, f'[llm]\nstt_url = "http://127.0.0.1:{port}"\ntts_url = "http://127.0.0.1:{port}"\n', MAIPAI_SPEECH_CMD="false")
        assert done.returncode == 0 and "already has a listener, left alone" in done.stdout
        assert not (tmp_path / "models" / "speech.pid").exists()
    finally:
        server.close()


def test_a_free_port_starts_the_server_records_its_pid_and_logs(tmp_path: Path) -> None:
    port = free_port()
    done = run(tmp_path, f'[llm]\nstt_url = "http://127.0.0.1:{port}"\ntts_url = "http://127.0.0.1:{port}"\n', MAIPAI_SPEECH_CMD=stub(tmp_path, port))
    pid_file = tmp_path / "models" / "speech.pid"
    try:
        assert done.returncode == 0 and f"started (pid" in done.stdout and f"port {port}" in done.stdout, done.stdout + done.stderr
        pid = int(pid_file.read_text())
        os.kill(pid, 0)  # alive
        assert (tmp_path / "models" / "speech.log").exists()
        again = run(tmp_path, f'[llm]\nstt_url = "http://127.0.0.1:{port}"\n', MAIPAI_SPEECH_CMD="false")
        assert "already has a listener" in again.stdout, "a second run does not start a second one"
    finally:
        if pid_file.exists():
            try:
                os.kill(int(pid_file.read_text()), signal.SIGTERM)  # only the pid the script recorded
            except OSError:
                pass


def test_a_missing_server_says_what_to_do(tmp_path: Path) -> None:
    port = free_port()
    done = run(tmp_path, f'[llm]\ntts_url = "http://127.0.0.1:{port}"\n')
    assert done.returncode == 3 and "speech_server.py is missing" in done.stderr and "Put it there" in done.stderr
    assert not (tmp_path / "models" / "speech.pid").exists()


def test_the_lab_and_restore_scripts_call_it() -> None:
    assert "start-speech-server.sh" in (ROOT / "scripts" / "run-host-lab.sh").read_text() and "start-speech-server.sh" in (ROOT / "scripts" / "restore-live-host.sh").read_text()
