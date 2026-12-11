"""The settings page draws its clock preview from host/maipai_body/clock_layouts.json. That table is what the firmware's layout code
(maipai_pages_core.h as the patches leave it) answers for every style and digit shape; this test builds the cores and compares."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.firmware_order_cores import cores_dir

HERE = Path(__file__).resolve().parent
TABLE = HERE.parent / "maipai_body" / "clock_layouts.json"


@pytest.mark.skipif(shutil.which("cc") is None, reason="no C compiler on this machine")
def test_the_preview_table_is_what_the_firmware_layout_code_answers(tmp_path, tmp_path_factory):
    for core in ("maipai_pages_core.h", "maipai_gesture_core.h", "maipai_touch_core.h"):
        shutil.copy(cores_dir(tmp_path_factory) / core, tmp_path / core)
    binary = tmp_path / "dump"
    build = subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", f"-I{tmp_path}", str(HERE / "firmware" / "clock_layouts_dump.c"), "-o", str(binary)], capture_output=True, text=True)
    assert build.returncode == 0, build.stderr
    out = subprocess.run([str(binary)], capture_output=True, text=True, timeout=60).stdout
    assert json.loads(out) == json.loads(TABLE.read_text()), "regenerate: build tests/firmware/clock_layouts_dump.c against the cores and write maipai_body/clock_layouts.json"
