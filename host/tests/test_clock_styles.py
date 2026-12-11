"""Patches UX14, SF313, SF314 on the virtual unit: the clock page never changes style on a tap (the host picks the look); the styles each draw; the flip clock's cards flip when a digit changes.
Needs the screens renderer (bash scripts/virtual-unit/build-screens.sh). Placement: host-side test."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("vunit", ROOT / "scripts" / "virtual-unit" / "vunit.py")
vunit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vunit)

pytestmark = pytest.mark.skipif(not (ROOT / ".runs" / "vu-screens" / "render").exists(), reason="screens renderer not built")
SETUP = ["bbar always", "bstatus 80 0 1 1 1", "pset hh 9", "pset mm 41"]


def shot(u, ms=600):
    u.advance(ms)
    return u.snapshot()


def open_clock(u, extra=()):
    for line in SETUP + list(extra):
        u.raw(line)
    u.raw("pshow clock")


def test_each_style_draws_differently_and_a_tap_changes_nothing():
    frames = []
    for style in range(4):
        with vunit.VirtualUnit(profile="screens") as u:
            open_clock(u, [f"pset cstyle {style}"])
            frames.append(shot(u))
            u.raw("pclick 20 60")
            assert shot(u) == frames[-1], "a tap on the clock must not change the look (patch SF314)"
    assert len(set(frames)) == 4, "classic, ring, desk and flip each look different"


def test_tap_on_a_sleeping_unit_changes_nothing():
    with vunit.VirtualUnit(profile="screens") as u:
        open_clock(u, ["pset asleep 1"])
        before = shot(u)
        u.raw("pclick 20 60")
        after = shot(u)
        assert before == after, "a tap on a sleeping unit must leave the style alone"


def _bbox(png):
    import thumbnails as tn
    w, h, rows = tn._rows(png)
    cols = [(y, x // 3) for y, r in enumerate(rows[30:200], 30) for x in range(0, len(r), 3) if r[x] > 200]
    return cols


def test_a_flip_card_closes_to_its_middle_line_and_opens_on_the_new_digit():
    import sys
    sys.path.insert(0, str(ROOT / "scripts" / "virtual-unit"))
    with vunit.VirtualUnit(profile="screens") as u:
        open_clock(u, ["pset cstyle 3"])
        u.advance(700)
        before = _bbox(u.snapshot_now())
        u.raw("pset mm 42")
        heights = []
        for _ in range(10):
            u.raw("advance 33")
            ys = [y for y, x in _bbox(u.snapshot_now()) if x > 168]   # the minute card's digits
            heights.append(0 if not ys else max(ys) - min(ys))
        full = max(y for y, x in before if x > 168) - min(y for y, x in before if x > 168)
        assert min(heights) < full // 3, "the minute card's digits must close to near the middle line"
        assert heights.index(min(heights)) > 0, "the card narrows over several frames, not at once"
        assert heights[-1] >= full - 4, "the new digits open to full height"


def test_the_hour_card_does_not_flip_when_only_the_minute_changes():
    with vunit.VirtualUnit(profile="screens") as u:
        open_clock(u, ["pset cstyle 3"])
        u.advance(700)
        u.raw("pset mm 42")
        left = []
        for _ in range(9):
            u.raw("advance 33")
            ys = [y for y, x in _bbox(u.snapshot_now()) if x < 150]
            left.append(max(ys) - min(ys) if ys else 0)
        assert max(left) - min(left) <= 2, "the hour card must stay still"
