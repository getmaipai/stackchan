"""Patch UX38 (light-bar patterns for the setup and system screens): the C core's table must equal scripts/virtual-unit/lights_patterns.py (the one definition), the core's host test
passes against the patch text, the patch has its header lines and is not on ORDER, the core stays free of floats, the clock and the hardware, and the driver keeps its guards.
Placement: host-side test. Upstream: none."""
import importlib.util
import re
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PATCH = ROOT / "firmware" / "patches" / "UX38-setup-lights.patch"
CORE = "maipai_ui_lights_core.h"
DRIVER = "maipai_ui_lights.h"

spec = importlib.util.spec_from_file_location("lights_patterns", ROOT / "scripts/virtual-unit/lights_patterns.py")
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)

ROW = re.compile(r"X\((\w+),\s*(\w+),\s*(\w+),\s*(\d+),\s*(\d+),\s*(\d+)\)")
COLOR = re.compile(r"Y\((\w+),\s*0x([0-9a-f]{2}),\s*0x([0-9a-f]{2}),\s*0x([0-9a-f]{2})\)")


def _added(name: str) -> str:
    text = PATCH.read_text()
    block = text.split(f"+++ b/firmware/main/hal/{name}\n", 1)[1].split("\n", 1)[1]
    out = []
    for line in block.splitlines():
        if line.startswith("diff --git"):
            break
        if line.startswith("+"):
            out.append(line[1:])
    return "\n".join(out) + "\n"


def _slug(text: str) -> str:
    """The id words of a state: the text before its bracket, lower case, letters and digits joined by underscores."""
    return re.sub(r"[^a-z0-9]+", "_", re.sub(r"\(.*?\)", "", text).lower()).strip("_")


def c_rows(core_text: str) -> list:
    rows = [m for m in ROW.finditer(core_text) if m.group(1) != "id"]
    return [(m.group(1), m.group(2).lower(), m.group(3).lower(), int(m.group(4)), int(m.group(5)), int(m.group(6))) for m in rows]


def py_rows() -> list:
    return [("%s_%s" % (r["screen"], _slug(r["state"])), r["kind"], r["color"], r["period_ms"], r["peak"], round(r["fill"] * 1000)) for r in L.ROWS]


def differences(c: list, py: list) -> list:
    """Every way the two tables disagree: a row only on one side, or a field that differs."""
    out = []
    c_by = {r[0].lower(): r for r in c}
    py_by = {r[0]: r for r in py}
    for k in sorted(set(c_by) | set(py_by)):
        if k not in c_by:
            out.append(f"{k}: only in lights_patterns.py")
        elif k not in py_by:
            out.append(f"{k}: only in the C table")
        elif tuple(c_by[k][1:]) != tuple(py_by[k][1:]):
            out.append(f"{k}: C {c_by[k][1:]} against Python {py_by[k][1:]}")
    if [r[0].lower() for r in c] != [r[0] for r in py]:
        out.append("the order of the rows differs")
    return out


def test_the_c_table_equals_the_python_definition():
    c = c_rows(_added(CORE))
    assert len(c) == len(L.ROWS) and len(c) > 0
    assert differences(c, py_rows()) == []


def test_a_fake_extra_row_is_caught_on_either_side():
    c = c_rows(_added(CORE))
    assert differences(c + [("FAKE_EXTRA_ROW", "pulse", "cyan", 2000, 60, 0)], py_rows()) != []
    assert differences(c, py_rows() + [("fake_extra_row", "pulse", "cyan", 2000, 60, 0)]) != []
    changed = [(c[0][0], c[0][1], c[0][2], c[0][3] + 1) + c[0][4:]] + c[1:]
    assert differences(changed, py_rows()) != []
    text = _added(CORE).replace("X(RESET_CONFIRM, OFF, WHITE, 0, 0, 0)", "X(RESET_CONFIRM, OFF, WHITE, 0, 0, 0) \\\n    X(FAKE_EXTRA_ROW, PULSE, CYAN, 2000, 60, 0)")
    assert text != _added(CORE) and differences(c_rows(text), py_rows()) != []


def test_the_caps_and_colors_equal_the_python_definition():
    core = _added(CORE)
    assert int(re.search(r"#define MUL_DAY_CAP (\d+)", core).group(1)) == L.DAY_CAP
    assert int(re.search(r"#define MUL_NIGHT_CAP (\d+)", core).group(1)) == L.NIGHT_CAP
    assert int(re.search(r"#define MUL_LIGHTS (\d+)", core).group(1)) == L.LIGHTS
    colors = {m.group(1).lower(): "#" + m.group(2) + m.group(3) + m.group(4) for m in COLOR.finditer(core)}
    assert set(colors) == {"cyan", "white", "amber"}
    for name, hexcode in colors.items():
        assert hexcode == L.COLORS[name], name


def test_the_core_test_passes_against_the_patch_text(tmp_path):
    if shutil.which("cc") is None:
        pytest.skip("no C compiler on this machine")
    (tmp_path / CORE).write_text(_added(CORE))
    binary = tmp_path / "t"
    build = subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", f"-I{tmp_path}", str(HERE / "firmware" / "ui_lights_core_test.c"), "-o", str(binary)], capture_output=True, text=True)
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=120)
    assert run.returncode == 0 and "all passed" in run.stdout, run.stdout + run.stderr


def test_the_patch_has_its_header_lines_and_is_on_order():
    head = PATCH.read_text().split("diff --git", 1)[0]
    for key in ("# Intent:", "# Placement: unit", "# Upstream:", "# Check after a flash:", "# Kconfig:", "# Memory cost:"):
        assert key in head, f"{key} missing from the header of {PATCH.name}"
    assert (ROOT / "firmware" / "patches" / "ORDER").read_text().split().count(PATCH.name) == 1  # landed with the firmware track (fw/faces 1afdb156)


def test_the_core_is_free_of_floats_the_clock_the_heap_and_the_hardware():
    core = _added(CORE)
    assert not re.search(r"esp_|nvs_|hal_bridge|Application|Board::|malloc|calloc|free\(|xTask|vTask|esp_timer|clock\(|time\(|gettimeofday", core)
    assert not re.search(r"\b(float|double)\b|\d\.\d+f?\b", re.sub(r"/\*.*?\*/", "", core, flags=re.S))
    assert "static uint" not in core.replace("static const", "")


def test_the_driver_uses_the_existing_light_calls_and_keeps_its_guards():
    drv = _added(DRIVER)
    for needle in ("hal_bridge::leds_cue(", "hal_bridge::leds_cue_off()", "maipai_timers_ringing()", "maipai_camera_cue_active()", "maipai_quiet()", "MAIPAI_UI_LIGHTS_MIN_GAP_MS 66", "showing"):
        assert needle in drv, f"the driver must contain {needle}"
    code = re.sub(r"//[^\n]*|/\*.*?\*/", "", drv, flags=re.S)
    assert not re.search(r"\b(float|double)\b|malloc|\bnew\b|xTaskCreate", code)
    assert "\u2014" not in PATCH.read_text()
