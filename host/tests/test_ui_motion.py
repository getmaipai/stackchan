"""Patch UX36, the motion of the setup and system screens (docs/design/unit-ui-motion.md). The motion core (firmware/main/hal/maipai_ui_motion_core.h, pure C99) has its own C test against the patch text:
easing endpoints and monotonic, every frame's dirty rectangles inside the animation's region, quiet gives the still, same time same frame. The renderer tests (they run when boot_render is built) play every
animation at its own frame rate over a full loop and measure it against the rule: at most 6,500 px mean and 16,000 px worst changed per frame, the frame drawn from the dirty rectangles equal to a full
redraw (no pixel off), state bytes, and quiet showing the still. The review sheet must play every animation."""
import re
import shutil
import subprocess
import os
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PATCH = ROOT / "firmware" / "patches" / "UX36-first-boot-ui.patch"
FILES = ["maipai_ui_kit.h", "maipai_boot_ui_core.h", "maipai_ui_motion_core.h", "maipai_boot_ui.h"]
RENDER = ROOT / ".runs" / "vu-screens" / "boot" / "boot_render"
CORE = "firmware/main/hal/maipai_ui_motion_core.h"
ANIMS = {  # name: (fps, loop ms) as the motion core's table says; the renderer prints the same
    "wifi_pulse": (10, 1800), "adopt_run": (15, 10000), "usb_plug": (15, 2400), "boot_logo": (15, 2400), "update_shine": (15, 7500), "done_check": (15, 1200), "reset_ring": (15, 1800), "dots": (8, 2400), "wait_dots": (8, 2400),
}
RULE_MEAN, RULE_WORST = 6500, 16000


def _added(path: str) -> str:
    text = PATCH.read_text().split(f"+++ b/{path}\n", 1)[1].split("\n", 1)[1]
    out = []
    for line in text.splitlines():
        if line.startswith("diff --git"):
            break
        if line.startswith("+"):
            out.append(line[1:])
    return "\n".join(out) + "\n"


def _run_c(tmp: Path, edit=None):
    if shutil.which("cc") is None:
        pytest.skip("no C compiler on this machine")
    for f in FILES:
        text = _added(f"firmware/main/hal/{f}")
        if edit and f == "maipai_ui_motion_core.h":
            text = edit(text)
        (tmp / f).write_text(text)
    binary = tmp / "t"
    build = subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", f"-I{tmp}", str(HERE / "firmware" / "ui_motion_core_test.c"), "-o", str(binary), "-lm"], capture_output=True, text=True)
    assert build.returncode == 0, build.stderr
    return subprocess.run([str(binary)], capture_output=True, text=True, timeout=120)


def test_the_motion_core_test_passes_against_the_patch_text(tmp_path):
    run = _run_c(tmp_path)
    assert run.returncode == 0 and "all passed" in run.stdout, run.stdout + run.stderr


def test_the_motion_test_can_fail_on_a_rectangle_outside_the_region(tmp_path):
    # an animation that invalidates the whole screen on every name step must be caught by the region check
    run = _run_c(tmp_path, lambda t: t.replace("if (prev == NULL || prev->name != out->name) mum_add(d, mum_wifi_chip_box());", "if (prev == NULL || prev->name != out->name) mum_add(d, mum_rc(0, 0, 320, 240));", 1))
    assert run.returncode != 0
    assert "outside the region: wifi_pulse" in run.stdout, run.stdout


def test_the_motion_test_can_fail_on_a_wrong_easing_endpoint(tmp_path):
    run = _run_c(tmp_path, lambda t: t.replace("return (int)(1000 - (u * u * u) / 1000000);", "return (int)(990 - (u * u * u) / 1000000);", 1))
    assert run.returncode != 0 and "mum_ease_out(0) == 0" in run.stdout, run.stdout


def test_the_motion_test_can_fail_when_quiet_does_not_give_the_still(tmp_path):
    # a loop that ignores the quiet flag moves the Wi-Fi arcs in quiet mode
    run = _run_c(tmp_path, lambda t: t.replace("    if (quiet) {\n        mum_wifi_still(out);\n    } else {", "    if (quiet && in->ms == 0xFFFFFFFFu) {\n        mum_wifi_still(out);\n    } else {", 1))
    assert run.returncode != 0, run.stdout


def test_the_motion_test_can_fail_when_a_changed_frame_is_not_invalidated(tmp_path):
    run = _run_c(tmp_path, lambda t: t.replace("if (prev == NULL || prev->check != out->check) mum_add(d, mum_done_box());", "if (prev == NULL) mum_add(d, mum_done_box());", 1))
    assert run.returncode != 0 and "no dirty rectangle for a changed frame: done_check" in run.stdout, run.stdout


def test_the_core_has_no_lvgl_clock_math_library_or_heap():
    core = re.sub(r"/\*.*?\*/", "", _added(CORE), flags=re.S)
    core = re.sub(r"//[^\n]*", "", core)
    for banned in ("lvgl", "lv_", "#include <math.h>", "sinf", "cosf", "lroundf", "malloc", "calloc", "millis", "esp_timer", "clock(", "time(", "gettimeofday", "float", "double"):
        assert banned not in core, f"the pure motion core uses {banned}"
    assert "#include <stdint.h>" in core


def test_the_draw_hooks_use_dirty_rectangles_and_no_per_frame_allocation():
    ui = re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", _added("firmware/main/hal/maipai_boot_ui.h"), flags=re.S))
    assert ui.count("lv_obj_add_event_cb(s.canvas, draw_cb, LV_EVENT_DRAW_MAIN") == 1   # one draw callback
    assert "lv_obj_invalidate_area(s.canvas, &a)" in ui and "lv_obj_invalidate(" not in ui.replace("lv_obj_invalidate_area(", "")
    advance = ui.split("inline mum_dirty_t advance(", 1)[1].split("\n}\n", 1)[0]
    for banned in ("lv_malloc", "lv_free", "lv_timer", "lv_image", "lv_canvas", "new ", "snprintf"):
        assert banned not in advance, f"a frame allocates or draws a bitmap: {banned}"
    assert "d.full" in advance and "for (int i = 0; i < d.n; i++) invalidate(" in advance
    kit = _added("firmware/main/hal/maipai_ui_kit.h")
    assert "lv_obj_invalidate" not in kit


def test_every_screen_names_an_animation_the_core_has():
    core = _added("firmware/main/hal/maipai_boot_ui_core.h")
    block = core.split("static const mbu_screen_t MBU_SCREENS[MBU_SCR_COUNT] = {", 1)[1].split("\n};", 1)[0]
    used = set(re.findall(r", (MBU_ANIM_\w+)\},$", block, re.M))
    assert used == {"MBU_ANIM_WIFI_PULSE", "MBU_ANIM_ADOPT", "MBU_ANIM_USB_PLUG", "MBU_ANIM_BOOT_LOGO", "MBU_ANIM_UPDATE_SHINE", "MBU_ANIM_DONE_CHECK", "MBU_ANIM_RESET_RING", "MBU_ANIM_DOTS", "MBU_ANIM_WAIT_DOTS", "MBU_ANIM_NONE"}


# ---- the renderer ----
needs_render = pytest.mark.skipif(not RENDER.exists(), reason="boot_render is not built (bash scripts/virtual-unit/build-screens.sh with UX36 in the overlay tree)")


def _render(script: str, perf: bool = False) -> list:
    env = dict(os.environ)
    if perf:
        env["PERF"] = "1"
    res = subprocess.run([str(RENDER)], input=script, text=True, capture_output=True, env=env, timeout=300)
    assert res.returncode == 0, res.stderr
    return res.stdout.splitlines()


def _cost(name: str, extra: str = "") -> dict:
    fps, loop = ANIMS[name]
    frames = loop * fps // 1000
    script = f"anim {name} 0 {extra}\ndiffbegin\n" + "".join(f"anim {name} {i}\n" for i in range(1, frames)) + f"diffend {name}\n"
    line = [l for l in _render(script, perf=True) if l.startswith("cost")][0].split()
    return dict(zip(line[2::2], map(int, line[3::2])))


@needs_render
def test_the_renderer_lists_every_animation_with_the_cores_numbers():
    lines = [l.split() for l in _render("anims\n") if l.startswith("anim ")]
    got = {f[1]: (int(f[3]), int(f[5])) for f in lines}
    assert got == ANIMS
    for f in lines:
        assert int(f[3]) <= 15, "15 fps is the ceiling"
        assert int(f[9]) <= 16, f"{f[1]} keeps {f[9]} state bytes"
        assert int(f[11]) <= 512, "the screen's State stays small"


@needs_render
@pytest.mark.parametrize("name", sorted(ANIMS))
def test_every_animation_meets_the_rule_over_a_full_loop_at_its_frame_rate(name):
    c = _cost(name)
    assert c["frames"] >= ANIMS[name][0] * ANIMS[name][1] // 1000 - 3
    assert c["changed_px"] <= RULE_MEAN and c["changed_px_max"] <= RULE_WORST, f"{name}: changed px mean {c['changed_px']} worst {c['changed_px_max']}"
    assert c["tile_px"] <= RULE_MEAN and c["tile_px_max"] <= RULE_WORST, f"{name}: 16 px tiles mean {c['tile_px']} worst {c['tile_px_max']}"
    assert c["flushed_px_mean"] <= RULE_MEAN and c["flushed_px_max"] <= RULE_WORST, f"{name}: flushed mean {c['flushed_px_mean']} worst {c['flushed_px_max']}"
    assert c["changed_px"] > 0, f"{name} does not move"
    assert c["mismatch_px"] == 0, f"{name}: the frame drawn from its dirty rectangles differs from a full redraw in {c['mismatch_px']} px"
    assert c["full_frames"] <= (1 if name == "adopt_run" else 0), f"{name} repaints the whole glass {c['full_frames']} times in a loop"


@needs_render
def test_the_adopting_hello_is_the_only_full_frame_and_the_one_entry_cost():
    c = _cost("adopt_run")
    assert c["full_frames"] == 1 and c["full_tile_px"] <= 76800


@needs_render
@pytest.mark.parametrize("lang", ["fr", "de", "es"])
def test_the_adopting_captions_and_the_connect_screen_meet_the_rule_in_other_languages(lang):
    fps, loop = ANIMS["adopt_run"]
    frames = loop * fps // 1000
    script = f"anim adopt_run 0 lang={lang}\ndiffbegin\n" + "".join(f"anim adopt_run {i} lang={lang}\n" for i in range(1, frames)) + "diffend a\n"
    c = dict(zip(*(lambda f: (f[2::2], map(int, f[3::2])))([l for l in _render(script, perf=True) if l.startswith("cost")][0].split())))
    assert c["changed_px_max"] <= RULE_WORST and c["tile_px"] <= RULE_MEAN and c["mismatch_px"] == 0


@needs_render
def test_quiet_shows_the_still_frame_whatever_the_time(tmp_path):
    # quiet is the default of `screen`: the frame at 0 ms, at 700 ms and after a long run are the same picture, for every screen that has an animation
    for name in ("wifi_setup", "change_wifi", "adopting", "connect_computer", "boot", "conn_wifi", "update", "update_done", "reset", "wait_adopt"):
        extra = "pct=62" if name == "update" else ""
        a, b, c = tmp_path / f"{name}a.png", tmp_path / f"{name}b.png", tmp_path / f"{name}c.png"
        _render(f"screen {name} en {extra}\ntick 0\nsnap {a}\ntick 700\nsnap {b}\nadvance 9000\nsnap {c}\n")
        assert a.read_bytes() == b.read_bytes() == c.read_bytes(), f"{name} moves in quiet mode"
    # and the quiet command switches a playing screen to its still
    p, q, s = tmp_path / "p.png", tmp_path / "q.png", tmp_path / "s.png"
    _render(f"screen boot en quiet=0\ntick 0\nsnap {p}\nquiet 1\nsnap {q}\n")
    _render(f"screen boot en\nsnap {s}\n")
    assert q.read_bytes() == s.read_bytes() and p.read_bytes() != q.read_bytes()


@needs_render
def test_a_playing_frame_differs_from_the_still_and_the_same_time_gives_the_same_frame(tmp_path):
    for name in ANIMS:
        if name in ("dots", "wait_dots", "update_shine"):
            at = "500ms" if name != "update_shine" else "450ms"
        else:
            at = "300ms" if name != "adopt_run" else "2300ms"
        a, b = tmp_path / f"{name}1.png", tmp_path / f"{name}2.png"
        _render(f"anim {name} {at}\nsnap {a}\n")
        _render(f"anim {name} {at}\nsnap {b}\n")
        assert a.read_bytes() == b.read_bytes(), f"{name} at {at} is not the same frame twice"
    # the plug at 300 ms is small and far; at the click it is full size
    small, full = tmp_path / "small.png", tmp_path / "full.png"
    _render(f"anim usb_plug 300ms\nsnap {small}\n")
    _render(f"anim usb_plug 1500ms\nsnap {full}\n")
    still = tmp_path / "still.png"
    _render(f"screen connect_computer en\nsnap {still}\n")
    assert full.read_bytes() == still.read_bytes(), "the held frame of the plug is the still frame (plug seated, port lit)"
    assert small.read_bytes() != still.read_bytes()


@needs_render
def test_the_connect_screen_fades_its_title_and_instruction_when_the_variant_changes(tmp_path):
    mid, end, ref, start = (tmp_path / n for n in ("mid.png", "end.png", "ref.png", "start.png"))
    # from "Start setup" to "Finish setup" at 300 ms: 200 ms fading out, 200 ms fading in; at 900 ms it is the finish screen at the same plug frame as a fresh finish screen
    _render(f"screen connect_computer en quiet=0\nadvance 300\nfinish 1\nadvance 90\nsnap {mid}\nadvance 510\nsnap {end}\n")
    _render(f"screen connect_computer en finish=1 quiet=0\ntick 900\nsnap {ref}\n")
    _render(f"screen connect_computer en quiet=0\ntick 300\nsnap {start}\n")
    assert end.read_bytes() == ref.read_bytes(), "after the swap the screen is the finish screen"
    assert mid.read_bytes() != end.read_bytes() and mid.read_bytes() != start.read_bytes(), "halfway through, the text is fading"


@needs_render
def test_a_step_set_in_quiet_mode_is_the_steps_still_and_in_play_mode_it_arrives(tmp_path):
    a, b, c, d = (tmp_path / n for n in ("a.png", "b.png", "c.png", "d.png"))
    _render(f"screen adopting en step=0\nadopt 2\nsnap {a}\n")
    _render(f"screen adopting en step=2\nsnap {b}\n")
    assert a.read_bytes() == b.read_bytes(), "quiet mode jumps to the step's still"
    _render(f"screen adopting en step=0 quiet=0\nadopt 2\nadvance 2000\nsnap {c}\n")
    _render(f"screen adopting en step=2 quiet=0\ntick 2000\nsnap {d}\n")
    # the caption fade is over and the ring has arrived: the dots turn on their own clock, so compare everything above the dots
    ca, da = _png_rgb_rows(c), _png_rgb_rows(d)
    assert ca[190:] == da[190:], "after the move the caption row is the step's caption at full color"


def _png_rgb_rows(path):
    from test_boot_ui import _png_rgb
    return _png_rgb(path.read_bytes())


@needs_render
def test_an_animation_frame_never_draws_near_the_glass_edge(tmp_path):
    from test_boot_ui import _png_rgb, _edge_clean   # the same check the stills pass
    i = 0
    for name, (fps, loop) in ANIMS.items():
        for k in range(0, loop * fps // 1000, max(1, loop * fps // 1000 // 6)):
            i += 1
            out = tmp_path / f"{i}.png"
            _render(f"anim {name} {k}\nsnap {out}\n")
            _edge_clean(_png_rgb(out.read_bytes()), f"{name} frame {k}")


@needs_render
def test_the_timeit_frame_command_reports_a_cpu_time_a_frame():
    out = _render("anim usb_plug 3\ntimeit frame 60\n", perf=True)
    line = [l for l in out if l.startswith("timeit frame")][0].split()
    assert float(line[3]) > 0 and int(line[5]) == 60


@needs_render
def test_the_sheet_plays_every_animation_beside_its_still_and_shows_the_cost_table(tmp_path):
    out = tmp_path / "sheet.html"
    run = subprocess.run(["python3", str(ROOT / "scripts" / "virtual-unit" / "system_screens_sheet.py"), str(out)], capture_output=True, text=True, timeout=600)
    assert run.returncode == 0, run.stdout + run.stderr
    page = out.read_text()
    assert page.count("data-anim=") >= len(ANIMS), "every animation is a playing element"
    for name in ANIMS:
        assert f'data-anim="{name}' in page, name
    assert "prefers-reduced-motion" in page and "prefers-color-scheme" in page
    assert "play / pause" in page.lower() or "Pause" in page
    assert page.count("STILL") >= len(ANIMS), "every animation sits beside its still"
    stripped = re.sub(r"base64,[A-Za-z0-9+/=]+", "base64,", page)
    assert "http://" not in stripped and "https://" not in stripped and not re.search(r"(src|href)=\"(?!data:)", stripped)
    for must in ("Cost of every animation", "frames a second", "changed px a frame", "6,500", "16,000", "CPU time a frame", "state bytes", "Animations", "still fallback"):
        assert must in page, must
    assert "OVER" not in page
    assert len(page) < 12_000_000, "the sheet stays a reasonable single file"
