"""Host test of the tall eyes core (patch SF249): taller than wide, no mouth, inside the face area, the Board's spring, blink and voice numbers.

The headers come from the patches themselves (new files in SF244 and SF249), so the test does not depend on where they sit in ``ORDER``. It also pins the wiring facts a
C test cannot see: the tall eyes are the default variant and the Big eyes stay selectable."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PATCHES = ROOT / "firmware" / "patches"
SF244 = PATCHES / "SF244-bigeye-live-core.patch"
SF249 = PATCHES / "SF249-tall-eyes.patch"
SF250 = PATCHES / "SF250-tall-eyes-every-state.patch"
SF251 = PATCHES / "SF251-tall-eyes-dance-gaze.patch"
SF252 = PATCHES / "SF252-tall-eyes-happy-arch.patch"
SF255B = PATCHES / "SF255b-board-face-sprite-player.patch"
SF258 = PATCHES / "SF258-sprite-decor-drifts-with-the-eyes.patch"
SOURCE = Path(__file__).resolve().parent / "firmware" / "twineyes_core_test.c"
needs_cc = pytest.mark.skipif(shutil.which("cc") is None or shutil.which("git") is None, reason="no C compiler or git on this machine")


def _extract(work: Path, patch: Path, include: str) -> None:
    text = patch.read_text()
    diff = work / (patch.stem + ".diff")
    diff.write_text(text[text.index("diff --git"):])
    run = subprocess.run(["git", "apply", f"--include={include}", str(diff)], cwd=work, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr


@needs_cc
def test_twineyes_core_numbers(tmp_path):
    assert SF249.exists(), "firmware/patches/SF249-tall-eyes.patch is missing: the core header comes from it"
    _extract(tmp_path, SF244, "firmware/main/hal/maipai_bigeye_core.h")
    _extract(tmp_path, SF249, "firmware/main/hal/maipai_twineyes_core.h")
    _extract(tmp_path, SF250, "firmware/main/hal/maipai_twineyes_core.h")
    _extract(tmp_path, SF251, "firmware/main/hal/maipai_twineyes_core.h")
    _extract(tmp_path, SF252, "firmware/main/hal/maipai_twineyes_core.h")
    _extract(tmp_path, SF255B, "firmware/main/hal/maipai_twineyes_core.h")
    _extract(tmp_path, SF258, "firmware/main/hal/maipai_drift_core.h")   # the shared drift core is a new file of SF258
    _extract(tmp_path, SF258, "firmware/main/hal/maipai_twineyes_core.h")
    hal = tmp_path / "firmware" / "main" / "hal"
    binary = tmp_path / "twineyes_core_test"
    build = subprocess.run(
        ["cc", "-std=gnu99", "-Wall", "-Wextra", "-Werror", f"-I{hal}", str(SOURCE), "-o", str(binary), "-lm"],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr[-2000:]
    run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, (run.stdout + run.stderr)[-2000:]
    assert run.stdout.strip().endswith("ok")


def test_tall_eyes_are_the_default_and_in_the_order():
    order = [line.strip() for line in (PATCHES / "ORDER").read_text().splitlines() if line.strip() and not line.startswith("#")]
    assert "SF249-tall-eyes.patch" in order and "SF250-tall-eyes-every-state.patch" in order and "SF251-tall-eyes-dance-gaze.patch" in order and "SF252-tall-eyes-happy-arch.patch" in order
    assert order.index("SF250-tall-eyes-every-state.patch") > order.index("SF249-tall-eyes.patch")
    assert order.index("SF249-tall-eyes.patch") > order.index("SF248-bigeye-dance-eyes-and-reaction-faces.patch")
    text = SF249.read_text()
    assert "std::atomic<int> s_face_variant{0};" in text, "SF249 starts with the tall eyes; SF254 flips the default to the Big eyes"
    sf254 = (PATCHES / "SF254-bigeyes-default.patch").read_text()
    assert "std::atomic<int> s_face_variant{1};" in sf254, "the Big eyes (variant 1) must be the default face (owner, 2026-11-26)"
    assert order.index("SF254-bigeyes-default.patch") > order.index("SF253-bigeyes-classic-restored.patch")
    assert "std::atomic<bool> s_mouth_on{false};" in text, "the mouth switch must be off by default"
    assert "maipai_kitface_set_variant" in text, "the Big eyes must stay selectable"
    assert "self.face.set" in SF250.read_text(), "the face options need a tool"
    assert "#define TWE_HAS_MOUTH 0" in text
