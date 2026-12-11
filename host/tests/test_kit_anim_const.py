"""maipai_kit_anim_const.h is generated from docs/design/kit-animation-spec.json: one definition of every animation number."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HEADER = ROOT / "docs/design/maipai_kit_anim_const.h"
SPEC = json.loads((ROOT / "docs/design/kit-animation-spec.json").read_text())


def test_the_committed_header_is_what_the_generator_makes():
    run = subprocess.run(["python3", str(ROOT / "scripts/kit-anim-const-gen.py"), "--check"], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr


def test_blink_and_mouth_numbers_are_in_the_header():
    text = HEADER.read_text()
    assert f"MKA_BLINK_GAP_MIN_MS" in text and f"{SPEC['blink']['gap_min_ms']}" in text
    assert "MKA_MOUTH_RMS_EDGES_N" in text and "MKA_MOUTH_RMS_EDGES_3" in text
    assert "MKA_MOUTH_LEVEL_NAME" in text


def test_the_header_compiles_as_plain_c99(tmp_path):
    cc = shutil.which("cc")
    if cc is None:
        pytest.skip("no C compiler")
    src = tmp_path / "t.c"
    src.write_text('#include "maipai_kit_anim_const.h"\nint main(void) { return MKA_BLINK_GAP_MIN_MS == 2600 && MKA_MOUTH_RMS_EDGES_N == 4 ? 0 : 1; }\n')
    run = subprocess.run([cc, "-std=c99", "-Wall", "-Wextra", "-Werror", "-I", str(HEADER.parent), "-o", str(tmp_path / "t"), str(src)], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    assert subprocess.run([str(tmp_path / "t")]).returncode == 0


def test_the_firmware_copy_is_the_same_bytes(tmp_path_factory):
    """The unit builds firmware/main/hal/maipai_kit_anim_const.h (added by the SF229 patch); it must never differ from the generated header."""
    from firmware_order_cores import cores_dir

    copy = cores_dir(tmp_path_factory) / "maipai_kit_anim_const.h"
    assert copy.exists(), "No firmware copy of maipai_kit_anim_const.h in the ordered patches. Add it to the patch that includes maipai_kitmotion_core.h."
    assert copy.read_bytes() == HEADER.read_bytes(), "The firmware copy differs from docs/design/maipai_kit_anim_const.h. Copy the generated header over it and update the patch."
