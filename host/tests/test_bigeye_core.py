"""Host test of the live Big eyes geometry core (patch SF244).

The header comes from the patch itself (a new file in ``firmware/patches/SF244-bigeye-live-core.patch``), so the test does not depend on where the patch
sits in ``ORDER``: it is compiled as soon as the patch exists, and keeps working after the patch is listed."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PATCH = ROOT / "firmware" / "patches" / "SF244-bigeye-live-core.patch"
SOURCE = Path(__file__).resolve().parent / "firmware" / "bigeye_core_test.c"
needs_cc = pytest.mark.skipif(shutil.which("cc") is None or shutil.which("git") is None, reason="no C compiler or git on this machine")


def _extract_header(work: Path) -> Path:
    """Applies only the core header of the patch to an empty folder and returns the folder that holds it."""
    text = PATCH.read_text()
    diff = work / "p.diff"
    diff.write_text(text[text.index("diff --git"):])
    run = subprocess.run(
        ["git", "apply", "--include=firmware/main/hal/maipai_bigeye_core.h", str(diff)],
        cwd=work,
        capture_output=True,
        text=True,
    )
    assert run.returncode == 0, run.stderr
    return work / "firmware" / "main" / "hal"


@needs_cc
def test_bigeye_core_numbers(tmp_path):
    assert PATCH.exists(), "firmware/patches/SF244-bigeye-live-core.patch is missing: the core header comes from it"
    hal = _extract_header(tmp_path)
    binary = tmp_path / "bigeye_core_test"
    build = subprocess.run(
        ["cc", "-std=gnu99", "-Wall", "-Wextra", "-Werror", f"-I{hal}", str(SOURCE), "-o", str(binary), "-lm"],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr[-2000:]
    run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, (run.stdout + run.stderr)[-2000:]
    assert run.stdout.strip().endswith("ok")
