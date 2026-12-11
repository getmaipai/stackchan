# ruff: noqa: E501
"""Patches UX39 (Paddle Ball follows the finger and says how) and UX40 (Say hi speaks through the host), plus the host's greeter.

The patch tests run against the patch text: the core hunk of UX39 is applied to the UX24 core and compiled with a C test; the wiring is checked
by text (a press moves the paddle, a PRESSING callback hands the finger to the running game, the how-to line is in both languages, no em dash).
The host half is tested with a fake voice."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from maipai_body.bodies.stackchan.hello import GREETINGS, RETRY_FOR_S, Greeter

HERE = Path(__file__).resolve().parent
PATCHES = HERE.parents[1] / "firmware" / "patches"
UX39 = "UX39-paddleball-follows-the-finger-and-says-how.patch"
UX40 = "UX40-say-hi-speaks-through-the-host.patch"
HEADER = ("# Intent:", "# Placement:", "# Upstream:", "# Check after a flash:", "# Kconfig:")


def _added(name: str, path: str) -> str:
    text = (PATCHES / name).read_text()
    block = text.split(f"+++ b/{path}\n", 1)[1].split("\n", 1)[1]
    out = []
    for line in block.splitlines():
        if line.startswith("diff --git"):
            break
        if line.startswith("+"):
            out.append(line[1:])
    return "\n".join(out) + "\n"


def _file_diff(name: str, path: str) -> str:
    text = (PATCHES / name).read_text()
    start = text.index(f"diff --git a/{path} ")
    end = text.find("\ndiff --git", start + 1)
    return text[start:] if end < 0 else text[start : end + 1]


@pytest.mark.parametrize("name", [UX39, UX40])
def test_patches_have_header_lines_and_are_on_order_after_their_base(name):
    text = (PATCHES / name).read_text()
    assert all(line in text for line in HEADER)
    assert "\u2014" not in text
    order = (PATCHES / "ORDER").read_text().split()
    assert name in order
    assert order.index(name) > order.index("UX24-paddleball.patch")
    assert order.index(name) > order.index("P13-pages-wiring-tools-and-switch.patch")


def test_the_hint_rule_passes_its_c_test_against_the_patched_core(tmp_path):
    if shutil.which("cc") is None or shutil.which("git") is None:
        pytest.skip("no C compiler or git on this machine")
    core = "firmware/main/hal/maipai_paddleball_core.h"
    target = tmp_path / core
    target.parent.mkdir(parents=True)
    target.write_text(_added("UX24-paddleball.patch", core))
    (tmp_path / "core.diff").write_text(_file_diff(UX39, core))
    applied = subprocess.run(["git", "apply", "--unsafe-paths", "-C1", str(tmp_path / "core.diff")], cwd=tmp_path, capture_output=True, text=True)
    assert applied.returncode == 0, applied.stderr
    binary = tmp_path / "t"
    build = subprocess.run(
        ["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", f"-I{target.parent}", str(HERE / "firmware" / "paddleball_hint_test.c"), "-o", str(binary)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0 and "all passed" in run.stdout, run.stdout + run.stderr


def test_the_finger_reaches_the_paddle_while_it_is_down_and_on_the_press():
    text = (PATCHES / UX39).read_text()
    assert "LV_EVENT_PRESSING" in text and "maipai_games_drag(p.x, p.y)" in text
    assert "s_trace.region0 == MTC_REGION_EDGE) return;" in text  # the screen edges stay the unit's
    assert "maipai_grid_drag" in text
    assert "if (g->kind == kPaddleBall) {  // patch UX39: the paddle goes to the finger the moment it lands" in text
    assert "mg_drag_press_dead(y)" in text  # the drag bar's top strip never moves the paddle
    assert "pgs::hide_hint(g->root, g->paddleball);" in text
    for line in ("Drag your finger up and down to move your paddle", "Arrastra el dedo arriba y abajo para mover tu paleta"):
        assert line in text


def test_say_hi_asks_the_host_and_explains_when_it_cannot():
    text = (PATCHES / UX40).read_text()
    assert 'device_events_push("page_hello"' in text
    assert "hal_bridge::hub_link_up()" in text
    assert "No voice: the robot is not connected to its host. Check that the host is on." in text
    assert "Sin voz:" in text and "Revisa que el host este encendido." in text  # Spanish, plain characters


def _greeter(*, busy_for=0, silenced=False):
    said: list[str] = []
    state = {"busy": busy_for, "now": 0.0}

    def say(text: str) -> bool:
        if state["busy"] > 0:
            state["busy"] -= 1
            return False
        said.append(text)
        return True

    def sleep(seconds: float) -> None:
        state["now"] += seconds

    return Greeter(say=say, silenced=lambda: silenced, clock=lambda: state["now"], sleep=sleep, background=False), said


def test_a_page_hello_event_says_a_greeting_in_the_unit_language():
    greeter, said = _greeter()
    greeter.on_event("page_hello", {"lang": "en"})
    greeter.on_event("page_hello", {"lang": "es"})
    assert said[0] in GREETINGS["en"] and said[1] in GREETINGS["es"]


def test_never_the_same_greeting_twice_in_a_row():
    greeter, said = _greeter()
    for _ in range(20):
        greeter.on_event("page_hello", {"lang": "en"})
    assert all(a != b for a, b in zip(said, said[1:], strict=False)) and len(set(said)) == len(GREETINGS["en"])


def test_other_events_muted_and_unknown_language():
    greeter, said = _greeter()
    greeter.on_event("wifi", {})
    assert said == []
    greeter.on_event("page_hello", {"lang": "xx"})
    assert said and said[0] in GREETINGS["en"]
    quiet, said_quiet = _greeter(silenced=True)
    quiet.on_event("page_hello", {"lang": "en"})
    assert said_quiet == []


def test_a_busy_robot_is_retried_then_the_greeting_is_dropped():
    greeter, said = _greeter(busy_for=3)
    assert greeter.deliver("Hi!") is True and said == ["Hi!"]
    stuck, said2 = _greeter(busy_for=10_000)
    assert stuck.deliver("Hi!") is False and said2 == []
    assert RETRY_FOR_S <= 5.0
