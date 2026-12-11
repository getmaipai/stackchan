# ruff: noqa: E501
"""Firmware patch SF315 (owner spec 2026-12-03): the page strip loops and the page dots hide about 2 s after the last swipe.
The loop is proven in gesture_core_test.c; this file keeps the patch on ORDER and pins what it states."""

from __future__ import annotations

from pathlib import Path

PATCHES = Path(__file__).resolve().parents[2] / "firmware" / "patches"
NAME = "SF315-pages-loop-clock-face-shortcuts-and-page-dots-hide-after-2-s.patch"


def test_on_order_after_sf314_with_header_lines():
    order = (PATCHES / "ORDER").read_text().split()
    assert order.index(NAME) > order.index("SF314-clock-look-is-chosen-in-the-server-app-no-style-change-on-the-robot.patch")
    text = (PATCHES / NAME).read_text()
    head = text.split("diff --git", 1)[0]
    for key in ("# Intent:", "# Placement: unit", "# Upstream:", "# Check after a flash", "# Kconfig: none"):
        assert key in head
    assert chr(8212) not in text


def test_loop_and_dot_timeout_are_in_the_patch():
    added = "\n".join(x[1:] for x in (PATCHES / NAME).read_text().splitlines() if x.startswith("+") and not x.startswith("+++"))
    assert "g->n_left > 0 && g->n_right > 0" in added  # only a strip with a page on both sides loops
    assert "MPG_DOTS_SHOW_MS 2000" in added
    assert "dots_tick()" in added and "LV_OBJ_FLAG_HIDDEN" in added
