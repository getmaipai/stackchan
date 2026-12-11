"""The sprite face (patches SF255a and SF255b, docs/design/faces/glass-fidelity-plan.md): what the unit decodes is exactly what the exporter rendered.

The chain that failed before the 12536 flash was: the Board, an offline render nobody had checked against the unit, and the unit's own shape drawing. Now
the exporter renders the Board's numbers into masks, the data patch carries those masks, the C core decodes them, and scripts/glass-diff.py compares the
glass with the exporter's composite. These tests pin every link that can be checked off the unit:
  - the data patch and the reference pictures are current with docs/design/faces/board-face.json (the exporter's --check);
  - the C core decodes every sprite to the exporter's mask byte for byte (the core test dumps its A8 planes);
  - the Board's own pictures pass glass-diff against the export, and the 12536 glass (the shape-drawn face) fails it;
  - the sprite Big eyes are the default face and every state can be set from the lab route.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
PATCHES = ROOT / "firmware" / "patches"
SF244 = PATCHES / "SF244-bigeye-live-core.patch"
SF254A = PATCHES / "SF255a-board-face-sprite-data.patch"
SF254B = PATCHES / "SF255b-board-face-sprite-player.patch"
SF256 = PATCHES / "SF256-fixed-blink-interval.patch"
SF258 = PATCHES / "SF258-sprite-decor-drifts-with-the-eyes.patch"
SOURCE = Path(__file__).resolve().parent / "firmware" / "facesprite_core_test.c"
GLASS = ROOT / "docs" / "images" / "on-glass"
needs_cc = pytest.mark.skipif(shutil.which("cc") is None or shutil.which("git") is None, reason="no C compiler or git on this machine")


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


exporter = _load("export_face_sprites", ROOT / "scripts" / "export-face-sprites.py")
glassdiff = _load("glass_diff", ROOT / "scripts" / "glass-diff.py")


def _extract(work: Path, patch: Path, include: str) -> None:
    text = patch.read_text()
    diff = work / (patch.stem + ".diff")
    diff.write_text(text[text.index("diff --git"):])
    run = subprocess.run(["git", "apply", f"--include={include}", str(diff)], cwd=work, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr


def test_the_data_patch_and_the_reference_pictures_are_current():
    assert exporter.main(["--check"]) == 0, "run host/.venv/bin/python scripts/export-face-sprites.py and commit what it writes"


@needs_cc
def test_the_core_decodes_exactly_what_the_exporter_rendered(tmp_path):
    _extract(tmp_path, SF244, "firmware/main/hal/maipai_bigeye_core.h")
    _extract(tmp_path, SF254A, "firmware/main/hal/maipai_facesprite_data.h")
    _extract(tmp_path, SF254B, "firmware/main/hal/maipai_facesprite_core.h")
    _extract(tmp_path, SF256, "firmware/main/hal/maipai_bigeye_core.h")   # the fixed blink gap (SF256) comes before the drift edit
    _extract(tmp_path, SF256, "firmware/main/hal/maipai_facesprite_core.h")
    _extract(tmp_path, SF258, "firmware/main/hal/maipai_drift_core.h")   # the shared drift core is a new file of SF258
    _extract(tmp_path, SF258, "firmware/main/hal/maipai_facesprite_core.h")
    hal = tmp_path / "firmware" / "main" / "hal"
    binary = tmp_path / "facesprite_core_test"
    build = subprocess.run(["cc", "-std=gnu99", "-Wall", "-Wextra", "-Werror", f"-I{hal}", str(SOURCE), "-o", str(binary)], capture_output=True, text=True)
    assert build.returncode == 0, build.stderr[-2000:]
    dump = tmp_path / "dump"
    dump.mkdir()
    run = subprocess.run([str(binary), str(dump)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, (run.stdout + run.stderr)[-2000:]
    params = json.loads(exporter.PARAMS.read_text())
    states, blobs, entries, _refs, _boxes = exporter.build(params)
    for i, (_style, _state, _level, _kind, _x, _y, w, h, blob, mirror) in enumerate(entries):
        want = exporter.unrle(blobs[blob], w, h)
        if mirror:
            want = want[:, ::-1]
        got = np.frombuffer((dump / f"{i}.a8").read_bytes(), dtype=np.uint8).reshape(h, w)
        assert np.array_equal(got, want), f"sprite {i} decodes differently on the unit than the exporter rendered it"


def test_the_flash_cost_fits_the_update_margin():
    params = json.loads(exporter.PARAMS.read_text())
    _states, blobs, _entries, _refs, _boxes = exporter.build(params)
    assert sum(len(b) for b in blobs) < 96 * 1024, "the sprite data grew past 96 KB; the update margin was 267 KB before SF255"


def test_the_boards_pictures_pass_and_the_shape_drawn_glass_fails():
    """The gate tells the Board's look from the 12536 glass: Board captures at rest pass against the export, the faceted glass fails."""
    for state in ("neutral", "sad", "sleepy", "surprised", "love", "sleeping"):
        assert glassdiff.main([str(GLASS / "board" / f"board-{state}.png"), "--style", "eyes_only", "--state", state]) == 0, state
    for state in ("neutral", "happy", "thinking", "surprised"):
        assert glassdiff.main([str(GLASS / f"{state}.png"), "--style", "eyes_only", "--state", state]) == 1, state


def test_the_sprite_face_is_selectable_and_every_state_is_settable():
    order = [line.strip() for line in (PATCHES / "ORDER").read_text().splitlines() if line.strip() and not line.startswith("#")]
    assert order.index("SF255a-board-face-sprite-data.patch") < order.index("SF255b-board-face-sprite-player.patch")
    assert order.index("SF254-bigeyes-default.patch") < order.index("SF255a-board-face-sprite-data.patch")
    text = SF254B.read_text()
    assert "s_face_variant{2}" not in text, "the Big eyes (SF254) stay the default until the sprite face passes on glass"
    assert "variant >= 0 && variant <= 3" in text, "self.face.set must reach the sprite face (variants 2 and 3)"
    assert "maipai_kitface_hold_state(name.c_str()" in text, "self.character.pose must show every sprite state by name"
    assert 'Property("still", kPropertyTypeInteger, -1, -1, 1)' in text, "captures need the still pose"
    params = json.loads(exporter.PARAMS.read_text())
    for state in params["states"]:
        assert f'{{"{state}", MFS_' in text, f"the state {state} has no name in MFS_WORDS"
