"""Patch HS01: the hearing and speaking icons of the top status row. Source rules the owner set (2026-11-25): no red, no large buffer, the unit owns the states."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
PATCH = ROOT / "firmware" / "patches" / "HS01-hearing-and-speaking-icons-in-the-status-row.patch"


def _added() -> str:
    return "\n".join(line[1:] for line in PATCH.read_text().splitlines() if line.startswith("+") and not line.startswith("+++"))


def test_the_patch_is_in_the_replay_list_after_the_banner_patches_and_says_where_it_runs() -> None:
    order = [line.strip() for line in (ROOT / "firmware" / "patches" / "ORDER").read_text().splitlines() if line.strip() and not line.startswith("#")]
    assert PATCH.name in order
    assert order.index(PATCH.name) > order.index("UI07-remote-chip-short-text-status-never-covers-it.patch")
    head = PATCH.read_text().split("diff --git", 1)[0]
    assert re.search(r"^# Placement: unit$", head, re.M) and "# Check after a flash:" in head


def test_the_icons_use_no_red_and_no_buffer() -> None:
    added = _added()
    assert "255, 90, 80" not in added  # red is for security alerts: the icons draw dim gray and amber only
    for forbidden in ("heap_caps", "malloc", "lv_canvas", "lv_draw_buf", "lv_image", "new (", "std::vector"):
        assert forbidden not in added, forbidden


def test_the_unit_owns_every_state_and_the_host_only_reports_the_engines() -> None:
    added = _added()
    for needed in ("GetDeviceState", "maipai_privacy_bits", "maipai_dance_session_active", "output_volume", "self.speech.health", "mhs_health_bits"):
        assert needed in added, needed
    tools = json.loads((ROOT / "schema" / "tools.json").read_text())
    assert tools["tools"]["self.speech.health"] == PATCH.name
    assert tools["arguments"]["self.speech.health"] == {"stt": "boolean", "tts": "boolean", "check": "boolean"}


def test_the_core_test_passes_against_the_core_the_patch_adds(tmp_path: Path) -> None:
    if shutil.which("cc") is None:
        pytest.skip("no C compiler on this machine")
    include = tmp_path / "hal"
    include.mkdir()
    text = PATCH.read_text()
    for name in ("maipai_hearspeak_core.h",):
        block = text[text.index(f"+++ b/firmware/main/hal/{name}") :]
        block = block[block.index("\n@@") + 1 :]
        body = []
        for line in block.splitlines()[1:]:
            if line.startswith("diff --git"):
                break
            body.append(line[1:])
        (include / name).write_text("\n".join(body) + "\n")
    out = tmp_path / "t"
    probe = tmp_path / "probe.c"
    probe.write_text('#include <stdio.h>\n#include "maipai_hearspeak_core.h"\nint main(void){mhs_in_t i={0};i.volume=50;return mhs_hear(&i)==MHS_IDLE&&mhs_speak(&i)==MHS_IDLE?0:1;}\n')
    build = subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", f"-I{include}", str(probe), "-o", str(out)], capture_output=True, text=True)
    assert build.returncode == 0, build.stderr
    assert subprocess.run([str(out)]).returncode == 0
