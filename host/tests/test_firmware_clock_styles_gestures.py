# ruff: noqa: E501
"""Firmware patches SF307 to SF312 (owner reports and asks 2026-12-03): the clock style changes only on a real tap, the time is centered by ink,
desk and flip styles, clock color and digit shape packed in the style byte, swipe up on the clock opens the sheet, 40 px edge band."""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PATCHES = ROOT / "firmware" / "patches"
NAMES = sorted(p.name for p in PATCHES.glob("SF3[01][0-9]-*.patch") if int(p.name[2:5]) in range(307, 313) and "audio-input" not in p.name)  # SF310 is also the audio counters patch


def _added(name: str) -> str:
    return "\n".join(line[1:] for line in (PATCHES / name).read_text().splitlines() if line.startswith("+") and not line.startswith("+++"))


def _one(num: int) -> str:
    (name,) = [n for n in NAMES if n.startswith(f"SF{num}-")]
    return name


def test_six_patches_exist_and_follow_sf306_on_order():
    assert len(NAMES) == 6
    order = (PATCHES / "ORDER").read_text().split()
    prev = order.index("SF306-clock-centered-between-the-bar-and-the-dots.patch") if "SF306-clock-centered-between-the-bar-and-the-dots.patch" in order else max(i for i, n in enumerate(order) if n.startswith("SF306"))
    for n in NAMES:
        assert order.index(n) > prev
        prev = order.index(n)


@pytest.mark.parametrize("name", NAMES)
def test_header_lines_and_no_em_dash(name):
    text = (PATCHES / name).read_text()
    head = text.split("diff --git", 1)[0]
    for key in ("# Intent:", "# Placement: unit", "# Upstream:", "# Check after a flash", "# Kconfig: none"):
        assert key in head, (name, key)
    assert chr(8212) not in text


def test_sf307_a_swipe_is_not_a_tap():
    assert "mgs_is_tap" in _added(_one(307))


def test_sf309_four_styles_desk_and_flip():
    text = _added(_one(309))
    assert "#define MPG_CLOCK_STYLES 4" in text


def test_sf310_look_is_packed_in_one_byte_and_validated():
    text = _added(_one(310))
    assert "MF_CLK_PACK" in text and "MF_CLK_COLOR" in text and "MF_CLK_FONT" in text
    assert "c->clock_style >= 0x60" in text


def test_sf311_swipe_up_opens_the_sheet():
    assert "sheet" in _added(_one(311)).lower()


def test_sf312_edge_band_is_40_px():
    assert "40" in _added(_one(312))
