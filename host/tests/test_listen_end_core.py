"""The listen end core (patch LG01): no_audio at 1.0 s, turn numbers, pre-roll order, on the header the patch chain leaves."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from firmware_order_cores import cores_dir

HERE = Path(__file__).resolve().parent


@pytest.mark.skipif(shutil.which("cc") is None, reason="no C compiler on this machine")
def test_listen_end_core(tmp_path, tmp_path_factory):
    binary = tmp_path / "listen_end_core_test"
    build = subprocess.run(
        ["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", f"-I{cores_dir(tmp_path_factory)}", str(HERE / "firmware" / "listen_end_core_test.c"), "-o", str(binary)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(binary)], capture_output=True, text=True)
    assert run.returncode == 0, run.stdout
    assert "all passed" in run.stdout
