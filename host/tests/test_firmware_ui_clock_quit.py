# ruff: noqa: E501
"""Firmware patches SF302 and SF303 (owner reports 2026-12-02 and 2026-12-03).
SF302: the game-over screen's root object was clickable and 320 by 240, so it took the press itself and Play again and Quit never heard a tap.
SF303: the clock page sat too high and its digits were small; it now owns the glass under the banner row."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PATCHES = ROOT / "firmware" / "patches"
OVER = "SF302-game-over-root-lets-the-press-through.patch"
CLOCK = "SF303-clock-lower-and-larger.patch"


def _added(name: str) -> list[str]:
    return [line[1:] for line in (PATCHES / name).read_text().splitlines() if line.startswith("+") and not line.startswith("+++")]


def test_both_game_over_looks_make_the_root_not_clickable():
    lines = [x for x in _added(OVER) if "s.root" in x and "LV_OBJ_FLAG_CLICKABLE" in x]
    assert len(lines) == 2, "the old look and the new look both build a root"
    for x in lines:
        assert "LV_OBJ_FLAG_SCROLLABLE" in x


def test_the_patches_are_on_order_with_their_header_lines():
    order = (PATCHES / "ORDER").read_text().split()
    assert order.index(CLOCK) > order.index(OVER) > order.index("SF301-opus-task-priority-8.patch")
    for name in (OVER, CLOCK):
        text = (PATCHES / name).read_text()
        head = text.split("diff --git", 1)[0]
        for key in ("# Intent:", "# Placement: unit", "# Upstream:", "# Check after a flash", "# Kconfig: none"):
            assert key in head, (name, key)
        assert chr(8212) not in text


def test_the_clock_zone_and_dots_are_the_tall_ones():
    text = "\n".join(_added(CLOCK))
    assert "#define MPG_CLOCK_ZONE_H 212" in text
    assert "pager(s_page, MPG_CLOCK_PAGER_Y)" in text
    assert "make_root(type == MPG_P_CLOCK ? MPG_CLOCK_ZONE_H : MPG_ZONE_H)" in text


@pytest.mark.skipif(not (ROOT / ".runs" / "vu-screens" / "render").exists(), reason="screens renderer not built")
def test_the_classic_clock_digits_are_large_and_low_on_the_glass():
    spec = importlib.util.spec_from_file_location("vunit", ROOT / "scripts" / "virtual-unit" / "vunit.py")
    vunit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vunit)
    import sys

    sys.path.insert(0, str(ROOT / "scripts" / "virtual-unit"))
    import thumbnails as tn

    with vunit.VirtualUnit(profile="screens") as u:
        for line in ["bbar always", "bstatus 80 0 1 1 1", "pset hh 9", "pset mm 41", "pshow clock"]:
            u.raw(line)
        u.advance(700)
        w, h, rows = tn._rows(u.snapshot())
    wide = [y for y in range(40, h) if sum(1 for x in range(0, len(rows[y]), 3) if rows[y][x] > 200) >= 30]
    assert wide, "no digit rows found"
    # digit bars: the top bar to the bottom bar; the first layout spanned glass rows 38 to 146 (SF304 centres the block: rows 40 to 168)
    assert min(wide) >= 38 and max(wide) >= 150, (min(wide), max(wide))
    assert max(wide) - min(wide) >= 120


# ---- SF304: centered, whole, and never leaves by itself ----
HOLD = "SF304-clock-centered-whole-and-stays-up.patch"


def test_the_vertical_centering_patch_is_on_order():
    order = (PATCHES / "ORDER").read_text().split()
    assert order.index("SF305-clock-vertically-centered.patch") > order.index(HOLD)


def test_the_clock_page_drops_every_automatic_way_back_to_the_face():
    text = "\n".join(_added(HOLD))
    assert "s_page_type == MPG_P_CLOCK" in text and "!s_host->ringing() && !s_host->game_running()" in text
    body = text.split("const bool hold_clock", 1)[1]
    assert body.index("ev = 0;") < body.index("mgs_event(&s_g, ev, now_ms())") if "mgs_event(&s_g, ev, now_ms())" in body else True
    assert "if (!hold_clock) {" in text and "mgs_tick(&s_g, now_ms())" in text
    order = (PATCHES / "ORDER").read_text().split()
    assert order.index(HOLD) > order.index(CLOCK)


def _bbox_of(png):
    import sys

    sys.path.insert(0, str(ROOT / "scripts" / "virtual-unit"))
    import thumbnails as tn

    w, h, rows = tn._rows(png)
    xs, ys = [], []
    for y in range(37, 226):   # under the grabber bar (ends at row 35) and above the page dots (start at row 228)
        r = rows[y]
        for x in range(0, w):
            if r[x * 3] > 60:
                xs.append(x)
                ys.append(y)
    return min(xs), max(xs), min(ys), max(ys)


@pytest.mark.skipif(not (ROOT / ".runs" / "vu-screens" / "render").exists(), reason="screens renderer not built")
@pytest.mark.parametrize("c24", [1, 0])
@pytest.mark.parametrize("style", [0, 1, 2])
def test_each_clock_style_is_centered_and_nothing_touches_the_screen_edge(style, c24):
    spec = importlib.util.spec_from_file_location("vunit", ROOT / "scripts" / "virtual-unit" / "vunit.py")
    vunit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vunit)
    with vunit.VirtualUnit(profile="screens") as u:
        for line in ["bbar always", "bstatus 80 0 1 1 1", "pset hh 20", "pset mm 8", f"pset c24 {c24}", f"pset cstyle {style}", "pshow clock"]:
            u.raw(line)
        u.advance(700)
        x0, x1, y0, y1 = _bbox_of(u.snapshot())
    assert x0 >= 6 and x1 <= 313, (x0, x1)   # whole inside the screen
    if c24 and style != 1:   # 12 hour time shows a blank leading digit whose slot has no ink; the ring's bright arc depends on the seconds
        assert abs((x0 + x1) / 2 - 160) <= 8, (x0, x1)
    # patch SF306: centered in the band between the swipe bar and the page dots, not on row 120 (measured on the real glass: gaps 19/18, 14/14, 28/28)
    assert abs((y0 - 35) - (228 - y1)) <= 4, (y0, y1)


def test_the_clock_style_bench_tool_and_band_patch_are_on_order():
    name = "SF306-clock-centered-in-the-band-and-style-tool.patch"
    order = (PATCHES / "ORDER").read_text().split()
    assert order.index(name) > order.index("SF305-clock-vertically-centered.patch")
    text = "\n".join(_added(name))
    assert 'AddTool("self.page.clock_style"' in text and "maipai_face_set_clock_style(style)" in text
