"""Keep the firmware's twelve kit frame rows aligned with the playground table."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RECIPES = ROOT / "host/tests/golden/face-kit/recipes.json"
DOC = ROOT / "docs/design/kit-poses.md"


def test_firmware_frame_rows_match_playground_recipes():
    tree_value = os.environ.get("MAIPAI_FW_TREE_ROOT")
    if not tree_value:
        pytest.skip("no firmware tree was given; set MAIPAI_FW_TREE_ROOT to a replay of firmware/patches/ORDER")
    tree = Path(tree_value)
    header_dir = tree / "firmware/main/hal"
    if not (header_dir / "maipai_kit_core.h").is_file():
        pytest.skip("no usable firmware tree was given; set MAIPAI_FW_TREE_ROOT")
    compiler = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
    if not compiler:
        pytest.skip("no C compiler is available for the firmware frame check")

    helper = r'''#include <stdio.h>
#include "maipai_kit_core.h"
int main(void) {
    uint8_t poses[MPP_SHELVES];
    for (int frame = 0; frame < 12; ++frame) {
        mk_frame_poses(frame, poses);
        printf("%d %s", frame, MK_ALL_FRAME_NAME[frame]);
        for (int shelf = 0; shelf < MPP_SHELVES; ++shelf) {
            unsigned value = shelf == MPP_SH_EYES || shelf == MPP_SH_BROWS || shelf == MPP_SH_MOUTH || shelf == MPP_SH_PROPS ? poses[shelf] : 0;
            printf(" %u", value);
        }
        putchar('\n');
    }
    return 0;
}
'''
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "frame_rows.c"
        binary = Path(tmp) / "frame_rows"
        source.write_text(helper)
        subprocess.run([compiler, "-std=c99", "-I", str(header_dir), str(source), "-o", str(binary)], check=True, capture_output=True, text=True)
        output = subprocess.run([str(binary)], check=True, capture_output=True, text=True).stdout

    frames = json.loads(RECIPES.read_text())["frames"]
    actual = {}
    for line in output.splitlines():
        words = line.split()
        actual[int(words[0])] = (words[1], [int(value) for value in words[2:]])
    assert set(actual) == set(range(12))
    for frame_id in range(12):
        name, got = actual[frame_id]
        wanted = frames[name]["poses"]   # the row of the frame's own name: the unit's frame order differs from the playground ids
        assert got[0] == wanted[0], f"frame {name} eyes differ"
        assert got[1] == wanted[1], f"frame {name} brows differ"
        assert got[2] == wanted[2], f"frame {name} mouth differs"
        assert got[13] == wanted[13], f"frame {name} props differ"
    by_name = {name: got for name, got in actual.values()}
    assert by_name["sleepy"][0:3] == [4, 4, 4] and by_name["sleepy"][13] == 4   # patch SF241: sleepy is pose 4 on every shelf
    assert by_name["surprised"][0:3] == [3, 3, 3] and by_name["surprised"][13] == 3   # and surprised pose 3
    assert by_name["speaking"][0:3] == [0, 0, 6] and by_name["listening"][0:3] == [6, 3, 12]


def test_kit_pose_docs_name_the_listening_and_muted_rows():
    doc = DOC.read_text()
    assert "listening 6/3/12/0" in doc
    assert "muted 0/7/5/0" in doc
    assert "small (listening)" in doc
    assert "sad (muted)" in doc
