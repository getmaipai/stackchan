"""Blink rate on every face the unit can show (docs/design/kit-animation-spec.md: one fixed 5 s gap on every face, no random jitter, no double blink).

The C test runs each face's own blink scheduler (kit layered face, live Big eyes, tall eyes, both sprite faces) for 120 simulated seconds on 60 seeds and fails
when a face blinks fewer than 20 or more than 48 times, or twice within 2.4 s. The tall eyes (SF249) and the sprite faces (SF255b) used to double blink about one
time in seven (gaps of 0.2 s, about 4 extra blinks in 2 minutes); the headers are built from the whole of ``firmware/patches/ORDER``."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from firmware_order_cores import cores_dir

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(__file__).resolve().parent / "firmware" / "blink_rate_core_test.c"
SPRITE_DATA = ROOT / "firmware" / "patches" / "SF255a-board-face-sprite-data.patch"
needs_cc = pytest.mark.skipif(shutil.which("cc") is None or shutil.which("git") is None, reason="no C compiler or git on this machine")


@needs_cc
def test_every_face_blinks_at_the_spec_rate_and_never_twice_in_a_row(tmp_path, tmp_path_factory):
    hal = tmp_path / "hal"
    shutil.copytree(cores_dir(tmp_path_factory), hal)
    work = tmp_path / "data"
    work.mkdir()
    text = SPRITE_DATA.read_text()
    (work / "d.diff").write_text(text[text.index("diff --git"):])
    run = subprocess.run(["git", "apply", "--include=firmware/main/hal/maipai_facesprite_data.h", "d.diff"], cwd=work, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    shutil.copy(work / "firmware" / "main" / "hal" / "maipai_facesprite_data.h", hal / "maipai_facesprite_data.h")
    binary = tmp_path / "blink_rate_core_test"
    build = subprocess.run(["cc", "-std=gnu99", "-Wall", "-Wextra", "-Werror", f"-I{hal}", str(SOURCE), "-o", str(binary), "-lm"], capture_output=True, text=True)
    assert build.returncode == 0, build.stderr[-2000:]
    result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, (result.stdout + result.stderr)[-2000:]
