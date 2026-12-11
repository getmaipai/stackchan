"""The lab restart script refuses to run while a flash tool runs or the robot's serial port is held."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "run-host-lab.sh"


def run(tmp_path, ps_text: str, serial_glob: str = ""):
    ps = tmp_path / "ps.sh"
    ps.write_text("#!/bin/sh\ncat <<'EOF'\n" + ps_text + "\nEOF\n")
    ps.chmod(0o755)
    env = dict(os.environ, MAIPAI_LAB_PS_CMD=str(ps), MAIPAI_LAB_GATE_ONLY="1", MAIPAI_LAB_SERIAL_GLOB=serial_glob or str(tmp_path / "none*"), TMPDIR=str(tmp_path))
    return subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True, timeout=30)


def test_refuses_while_esptool_runs(tmp_path):
    result = run(tmp_path, "100 /bin/zsh -c ls\n200 /Users/x/.espressif/python_env/bin/python /Users/x/.espressif/python_env/bin/esptool --port /dev/cu.usbmodem1 write-flash 0x20000 app.bin")
    assert result.returncode == 7 and "flash tool is running" in result.stderr and "Wait until it ends" in result.stderr


def test_refuses_while_the_fuse_tool_runs(tmp_path):
    assert run(tmp_path, "300 esp" + "efuse.py --port /dev/cu.usbmodem1 summary").returncode == 7


def test_refuses_while_something_holds_the_serial_port(tmp_path):
    port = tmp_path / "cu.usbmodem99"
    port.write_text("")
    holder = subprocess.Popen(["sleep", "20"], stdout=open(port, "w"))
    try:
        result = run(tmp_path, "1 /sbin/launchd", serial_glob=str(port))
    finally:
        holder.kill()
    assert result.returncode == 7 and "serial port is in use" in result.stderr


def test_passes_with_no_flash_tool_and_a_free_port(tmp_path):
    result = run(tmp_path, "1 /sbin/launchd\n2 grep -r esptool_notes docs\n3 vim esptool-notes.md")
    assert result.returncode == 0, result.stderr
