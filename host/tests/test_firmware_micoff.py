"""Patch PB02: the microphone-off read-back could never verify (register 0x47 reads 0x3f after the power-down write, the check demanded 0xff)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
PATCHES = ROOT / "firmware" / "patches"
PATCH = PATCHES / "PB02-mic-off-readback-and-privacy-boot-log.patch"


def test_the_codec_check_uses_the_core_rule_and_the_boot_step_logs_a_warning() -> None:
    text = PATCH.read_text()
    removed = "\n".join(line[1:] for line in text.splitlines() if line.startswith("-") and not line.startswith("---"))
    added = "\n".join(line[1:] for line in text.splitlines() if line.startswith("+") and not line.startswith("+++"))
    assert "(value & 0xff) != 0xff" in removed  # the strict compare that failed on register 0x47
    assert "mmo_reg_is_off(reg, value)" in added
    assert 'ESP_LOGW(TAG, "privacy boot: ran' in added and "nothing to power down" in added
    head = text.split("diff --git", 1)[0]
    assert "# Placement: unit" in head and "# Check after a flash:" in head and "mic_off_verified" in head
    order = [line.strip() for line in (PATCHES / "ORDER").read_text().splitlines() if line.strip() and not line.startswith("#")]
    assert order.index(PATCH.name) > order.index("PB01-privacy-boot-runs-at-first-standby.patch")


def test_the_core_test_passes_against_the_core_the_patch_adds(tmp_path_factory: pytest.TempPathFactory) -> None:
    if shutil.which("cc") is None:
        pytest.skip("no C compiler on this machine")
    from firmware_order_cores import cores_dir

    include = cores_dir(tmp_path_factory)
    out = include.parent / "micoff_core_test"
    build = subprocess.run(["cc", "-std=gnu99", "-Wall", "-Wextra", "-Werror", f"-I{include}", str(HERE / "firmware" / "micoff_core_test.c"), "-o", str(out)], capture_output=True, text=True)
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(out)], capture_output=True, text=True)
    assert run.returncode == 0 and "micoff core ok" in run.stdout, run.stdout
