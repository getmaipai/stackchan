"""Patch PB01: maipai_privacy_boot() never ran, because it was called after start_xiaozhi_app(), whose run loop never returns (found 2026-11-25)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
PATCHES = ROOT / "firmware" / "patches"
PATCH = PATCHES / "PB01-privacy-boot-runs-at-first-standby.patch"


def test_privacy_boot_leaves_the_code_after_the_never_returning_loop_and_runs_once_at_first_standby() -> None:
    text = PATCH.read_text()
    removed = "\n".join(line[1:] for line in text.splitlines() if line.startswith("-") and not line.startswith("---"))
    added = "\n".join(line[1:] for line in text.splitlines() if line.startswith("+") and not line.startswith("+++"))
    assert "    maipai_privacy_boot();" in removed  # the call after hal_bridge::start_xiaozhi_app() is gone
    assert "mpb_due(privacy_booted, hal_bridge::is_xiaozhi_ready())" in added and "maipai_privacy_boot();" in added
    head = text.split("diff --git", 1)[0]
    assert "# Placement: unit" in head and "# Check after a flash:" in head and "HIGH PRIORITY" in head
    order = [line.strip() for line in (PATCHES / "ORDER").read_text().splitlines() if line.strip() and not line.startswith("#")]
    assert PATCH.name in order


def test_the_core_test_passes_against_the_core_the_patch_adds(tmp_path_factory: pytest.TempPathFactory) -> None:
    if shutil.which("cc") is None:
        pytest.skip("no C compiler on this machine")
    from firmware_order_cores import cores_dir

    include = cores_dir(tmp_path_factory)
    out = include.parent / "boot_once_core_test"
    build = subprocess.run(["cc", "-std=gnu99", "-Wall", "-Wextra", "-Werror", f"-I{include}", str(HERE / "firmware" / "boot_once_core_test.c"), "-o", str(out)], capture_output=True, text=True)
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(out)], capture_output=True, text=True)
    assert run.returncode == 0 and "boot once ok" in run.stdout, run.stdout
