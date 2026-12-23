"""The four unit patches of 2026-12-23 (a conversation is care, the unit sleeps by itself, sound reasons, a host opens the
microphone): each rule is plain C, compiled from the header the whole patch order leaves and run on this machine, and each patch
keeps the rules a patch must keep (its header lines, its place on ORDER, its tool names)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from tests.firmware_order_cores import cores_dir

HERE = Path(__file__).resolve().parent
PATCHES = HERE.parents[1] / "firmware/patches"
NEW = {
    "MC01-mood-care-from-talk.patch": ("mood_core_test.c", "mood core: all passed"),
    "SL01-sleep-face-on-the-unit.patch": ("rest_core_test.c", "rest core: all passed"),
    "SR01-sound-reasons-and-full-once.patch": ("soundlog_core_test.c", "sound log core: all passed"),
    "LW01-host-opens-the-microphone.patch": ("listen_open_core_test.c", "listen open core: all passed"),
}


@pytest.mark.skipif(shutil.which("cc") is None, reason="no C compiler on this machine")
@pytest.mark.parametrize("patch", sorted(NEW))
def test_the_rule_of_each_patch_passes_its_c_test(patch, tmp_path, tmp_path_factory):
    source, verdict = NEW[patch]
    binary = tmp_path / "core_test"
    build = subprocess.run(
        ["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", f"-I{cores_dir(tmp_path_factory)}", str(HERE / "firmware" / source), "-o", str(binary)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(binary)], capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
    assert verdict in run.stdout


def test_the_patches_are_on_order_after_the_mood_rule_and_carry_their_header_lines():
    order = (PATCHES / "ORDER").read_text().split()
    for name in NEW:
        assert order.index(name) > order.index("M02-mood-rule-from-hub.patch"), name
        head = (PATCHES / name).read_text().split("diff --git", 1)[0]
        for line in ("# Intent:", "# Placement: unit", "# Upstream:", "# Check after a flash:", "# Kconfig:", "# Memory cost:"):
            assert line in head, f"{name} has no '{line}' line"
        assert "\u2014" not in (PATCHES / name).read_text()


def test_each_patch_defines_the_tools_its_check_names():
    tools = {
        "MC01-mood-care-from-talk.patch": ("talks_today", "last_care", 'Property("talk"'),
        "SL01-sleep-face-on-the-unit.patch": ('"self.rest.get"', '"self.rest.set"', "config MAIPAI_REST"),
        "SR01-sound-reasons-and-full-once.patch": ('"self.audio.last_sounds"', "MSL_WHY_BATTERY_FULL", "full_done"),
        "LW01-host-opens-the-microphone.patch": ('"self.audio.listen"', "maipai_listen_wake();", "mlo_decide"),
    }
    for name, needles in tools.items():
        added = "\n".join(line[1:] for line in (PATCHES / name).read_text().splitlines() if line.startswith("+"))
        for needle in needles:
            assert needle in added, f"{name} does not add {needle}"


def test_every_sound_the_unit_plays_says_why():
    """After the whole order, no caller plays a named sound without a reason (the two-argument call)."""
    text = (PATCHES / "SR01-sound-reasons-and-full-once.patch").read_text()
    added = [line[1:] for line in text.splitlines() if line.startswith("+") and "maipai_sounds_play(" in line]
    assert len(added) >= 18
    for line in added:
        assert "MSL_WHY_" in line or "int why" in line, line
