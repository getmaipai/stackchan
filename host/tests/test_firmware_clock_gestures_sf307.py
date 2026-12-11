# ruff: noqa: E501
"""Firmware patches SF307 to SF312 (owner reports 2026-12-03): the clock's tap, centering, desk and flip styles, color and shape,
the swipe-up sheet and the 40 px edge band. The C cores are proven in gesture_core_test.c and pages_core_test.c (run by
test_firmware_pages_patches.py); this file keeps the patches on ORDER with their headers and pins the rules each one states."""

from __future__ import annotations

from pathlib import Path

PATCHES = Path(__file__).resolve().parents[2] / "firmware" / "patches"
NAMES = {
    "SF307": "SF307-clock-style-changes-only-on-a-real-tap.patch",
    "SF308": "SF308-clock-time-centered-in-ink-with-even-colon-gaps.patch",
    "SF309": "SF309-clock-desk-and-flip-styles-replace-date-and-time.patch",
    "SF310": "SF310-clock-color-and-digit-shape-choices.patch",
    "SF311": "SF311-swipe-up-on-the-clock-opens-the-sheet-from-anywhere.patch",
    "SF312": "SF312-page-swipes-start-in-the-middle-edges-are-40-px.patch",
    "SF313": "SF313-flip-clock-fixed-digit-slots-and-card-flip-on-change.patch",
    "SF314": "SF314-clock-look-is-chosen-in-the-server-app-no-style-change-on-the-robot.patch",
}


def _added(name: str) -> str:
    return "\n".join(x[1:] for x in (PATCHES / name).read_text().splitlines() if x.startswith("+") and not x.startswith("+++"))


def test_the_patches_are_on_order_in_sequence_with_their_header_lines():
    order = (PATCHES / "ORDER").read_text().split()
    names = list(NAMES.values())
    assert [order.index(n) for n in names] == sorted(order.index(n) for n in names)
    sf306 = next(n for n in order if n.startswith("SF306-"))
    assert order.index(names[0]) > order.index(sf306)
    for n in names:
        text = (PATCHES / n).read_text()
        head = text.split("diff --git", 1)[0]
        for key in ("# Intent:", "# Placement: unit", "# Upstream:", "# Check after a flash", "# Kconfig: none"):
            assert key in head, (n, key)
        assert chr(8212) not in text


def test_a_style_change_needs_a_real_tap():
    text = _added(NAMES["SF307"])
    assert "mgs_is_tap(" in text and "MGS_TAP_MAX_PX" in text and "MGS_TAP_MAX_MS" in text


def test_the_styles_are_classic_ring_desk_flip_and_the_face_config_accepts_four():
    text = _added(NAMES["SF309"])
    assert "#define MPG_CLOCK_STYLES 4" in text
    assert "clock_style > 3" in text and "v > 3" in text


def test_color_and_shape_ride_in_the_clock_style_byte():
    text = _added(NAMES["SF310"])
    for key in ("MF_CLK_PACK", "MF_CLK_COLOR", "MF_CLK_FONT", "MF_CLK_STYLE"):
        assert key in text


def test_a_swipe_up_on_the_clock_opens_the_sheet_from_anywhere():
    text = _added(NAMES["SF311"])
    assert "MGS_F_CLOCK" in text and "(g->flags & MGS_F_CLOCK) != 0" in text


def test_the_edge_band_is_forty_pixels_and_twenty_in_games():
    text = _added(NAMES["SF312"])
    assert "40" in text and "20" in text


def test_the_flip_card_flips_on_a_digit_change_with_no_big_state():
    text = _added(NAMES["SF313"])
    assert "cf_cb" in text and "cf_scale" in text and "lv_timer_create(cf_cb, 30" in text
    assert "FlipItem" not in text and "new (std::nothrow)" not in text   # a few static bytes, no heap
    assert "slot of one digit width" in text


def test_the_robot_has_no_way_to_change_the_clock_look():
    patch = (PATCHES / NAMES["SF314"]).read_text()
    gone = [x[1:] for x in patch.splitlines() if x.startswith("-") and not x.startswith("---")]
    joined = "\n".join(gone)
    for key in ("on_clock_tap", "on_clock_press", "struct Flip {", "arm_clock_save", "clock_set_style"):
        assert key in joined, key
    added = _added(NAMES["SF314"])
    assert "on_clock_tap" not in added and "clock_set_style" not in added
    assert "maipai_pages_refresh_clock" in added
