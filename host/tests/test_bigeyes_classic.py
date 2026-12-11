"""The old Big eyes stay exactly as they were before commit 228135b0 (owner, 2026-11-26: "did you change Big eyes, he looks different").

Static checks always run: the pupil, glints and ring are in the shared shape code, the mouth is not behind the tall eyes' mouth switch, the tall eyes never call the Big eyes eye
drawing. The render check runs when a kit-real renderer is built (MAIPAI_RENDER, or .runs/kitreal-build/render): it renders the Big eyes variant across 21 states and compares
the default face of a build (no switch sent) with host/tests/golden/bigeyes-classic, which was rendered from the tree as it was before 228135b0. Regenerate those goldens only from such a tree:
python3 scripts/virtual-unit/bigeyes_classic.py golden RENDERER."""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PATCHES = ROOT / "firmware" / "patches"
SF244 = (PATCHES / "SF244-bigeye-live-core.patch").read_text()
GOLDEN = ROOT / "host" / "tests" / "golden" / "bigeyes-classic"


def _module():
    spec = importlib.util.spec_from_file_location("bigeyes_classic", ROOT / "scripts" / "virtual-unit" / "bigeyes_classic.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_big_eyes_keep_their_pupil_glints_and_ring():
    assert "MBE_SH_CIRCLE" in SF244 and "MBE_SH_RING" in SF244
    assert "the ring mask" in SF244 or "ring" in SF244
    assert "MBE_SPECIAL" not in SF244 and "mbe_is_special" not in SF244, "the clean-eyes rule belongs to the tall eyes, not to the Big eyes"
    assert "pupil" in SF244.lower() and "highlight" in SF244.lower()


def test_the_big_eyes_test_asserts_the_pupil_again():
    text = (ROOT / "host" / "tests" / "firmware" / "bigeye_core_test.c").read_text()
    assert "test_clean_eyes" not in text
    assert "MBE_SH_CIRCLE" in text


def test_the_big_eyes_variant_draws_its_mouth_whatever_the_tall_eyes_switch_says():
    text = (PATCHES / "SF250-tall-eyes-every-state.patch").read_text() + (PATCHES / "SF253-bigeyes-classic-restored.patch").read_text()
    assert "s_mouth_on.load() ? mbe_mouth_frame" in text  # added by SF250 ...
    assert "+        int n = mbe_mouth_frame(&m, phase, mon, lk.tongue, lf->sh, MBE_MAX_SHAPES);" in text  # ... and taken out again by SF253
    order = [line.strip() for line in (PATCHES / "ORDER").read_text().splitlines() if line.strip() and not line.startswith("#")]
    assert order.index("SF253-bigeyes-classic-restored.patch") > order.index("SF250-tall-eyes-every-state.patch")


def test_the_tall_eyes_do_not_use_the_big_eyes_eye_drawing():
    for name in ("SF249-tall-eyes.patch", "SF250-tall-eyes-every-state.patch", "SF251-tall-eyes-dance-gaze.patch", "SF252-tall-eyes-happy-arch.patch"):
        added = "\n".join(line for line in (PATCHES / name).read_text().splitlines() if line.startswith("+"))
        assert "mbe_eye_frame(" not in added and "mbe_eye_shapes(" not in added, f"{name} calls the Big eyes eye drawing"


def _renderer() -> Path | None:
    path = Path(os.environ.get("MAIPAI_RENDER", ROOT / ".runs" / "kitreal-build" / "render"))
    return path if path.is_file() else None


def test_the_big_eyes_are_the_default_variant():
    text = (PATCHES / "SF254-bigeyes-default.patch").read_text()
    assert "+std::atomic<int> s_face_variant{1};" in text


def test_the_goldens_exist():
    assert len(list(GOLDEN.glob("*.png"))) >= 20, "host/tests/golden/bigeyes-classic is missing: see this file's docstring"


@pytest.mark.skipif(_renderer() is None, reason="build the renderer with MAIPAI_RENDER_KITREAL=1 (scripts/fw-face-render/build.sh)")
def test_the_big_eyes_variant_matches_the_commit_before_clean_eyes():
    mod = _module()
    problems = mod.check(_renderer())
    assert problems == [], "\n".join(problems)
