"""A touch always ends a dance (firmware patch DS03, owner test 2026-11-25): the core's rules, the patch's hooks, and the host's handling of the unit's dance_stop event."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from test_stackchan_dance import Ev, World

HERE = Path(__file__).resolve().parent
PATCH = HERE.parents[1] / "firmware/patches/DS03-touch-ends-a-dance.patch"
C_TEST = HERE / "firmware" / "dance_touch_core_test.c"


def _added(path: str) -> str:
    text = PATCH.read_text()
    block = text.split(f"+++ b/{path}\n", 1)[1]
    body = block.split("\n", 1)[1]
    lines = []
    for line in body.splitlines():
        if line.startswith("diff --git"):
            break
        if line.startswith("+"):
            lines.append(line[1:])
    return "\n".join(lines) + "\n"


@pytest.mark.skipif(shutil.which("cc") is None, reason="no C compiler on this machine")
def test_dance_touch_core_c_test_passes(tmp_path):
    (tmp_path / "maipai_dance_touch_core.h").write_text(_added("firmware/main/hal/maipai_dance_touch_core.h"))
    binary = tmp_path / "t"
    build = subprocess.run(
        ["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", f"-I{tmp_path}", str(C_TEST), "-o", str(binary)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(binary)], capture_output=True, text=True)
    assert run.returncode == 0 and "all passed" in run.stdout, run.stdout + run.stderr


def test_patch_hooks_the_glass_the_strip_and_the_event_and_is_last_on_order():
    text = PATCH.read_text()
    assert "# Placement:" in text
    assert re.search(r'^\+\s+maipai_dance_touch_stop\("glass"\)', text, re.M)  # maipai_screen_touch: every finger down
    assert re.search(r"^\+\s+if \(mdt_strip_ends_dance\(data\.get_max_intensity\(\)\)\)", text, re.M)  # one firm strip sample
    assert 'PushDeviceEvent("head_touch", "\\"strong\\":1,\\"tap\\":1,\\"dance_stop\\":1")' in text
    assert "s_touch_stop_busy.exchange(true)" in text  # one stop at a time
    order = [n for n in (PATCH.parent / "ORDER").read_text().split() if n.endswith(".patch")]
    assert order.index(PATCH.name) > order.index("T06-low-battery-words-level-and-light.patch")


def test_unit_dance_stop_event_ends_the_host_dance_even_inside_the_start_grace():
    world = World()
    runner = world.build()
    # 0.3 s after the start: inside the start grace, where a plain touch is ignored as the dance's own motion.
    world.at(0.3, lambda: runner.on_events([Ev("head_touch", 0, {"strong": 1, "tap": 1, "dance_stop": 1})], world.t))
    runner.request("hub")
    assert runner.last_end_reason == "touch"
    assert world.names("stop_dance")


PATCH4 = HERE.parents[1] / "firmware/patches/DS04-dance-stops-on-weak-touch-and-shake.patch"
C_TEST4 = HERE / "firmware" / "dance_touch_rules_test.c"


@pytest.mark.skipif(shutil.which("cc") is None, reason="no C compiler on this machine")
def test_ds04_rules_c_test_passes(tmp_path):
    text = PATCH4.read_text()
    block = text.split("+++ b/firmware/main/hal/maipai_dance_touch_rules.h\n", 1)[1].split("\n", 1)[1]
    body = "\n".join(line[1:] for line in block.splitlines() if line.startswith("+")) + "\n"
    (tmp_path / "maipai_dance_touch_rules.h").write_text(body)
    binary = tmp_path / "t"
    build = subprocess.run(
        ["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", f"-I{tmp_path}", str(C_TEST4), "-o", str(binary)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(binary)], capture_output=True, text=True)
    assert run.returncode == 0 and "all passed" in run.stdout, run.stdout + run.stderr


def test_ds04_patch_hooks_weak_run_shake_priority_and_log_and_follows_ds03():
    text = PATCH4.read_text()
    assert "# Placement:" in text
    assert "mdr_strip_update(&dance_strip, reading)" in text  # weak runs end a dance
    assert "maipai_dance_shake_stop();" in text  # the IMU backup
    assert re.search(r"^\+.*si12t, 10 ", text, re.M)  # the strip task no longer starves at priority 2
    assert "strip during a dance: reading" in text  # evidence for the next test
    order = [n for n in (PATCH4.parent / "ORDER").read_text().split() if n.endswith(".patch")]
    assert order.index(PATCH4.name) > order.index("DS03-touch-ends-a-dance.patch")
