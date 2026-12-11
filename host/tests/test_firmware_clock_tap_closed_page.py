# ruff: noqa: E501
"""Clock tap on a closed page (firmware patch UX14c). Bench 2026-12-01: a tap reached the clock's tap handler after its page had closed,
the handler asked the display library to lay out a null page, and the library's null check stopped the display task until a power cycle.
The handler must check that a clock page is up, and that the tap came from it, before it changes the style or captures the flip."""

from __future__ import annotations

from pathlib import Path

PATCHES = Path(__file__).resolve().parents[1].parent / "firmware" / "patches"
NAME = "UX14c-clock-tap-on-a-closed-page-does-nothing.patch"


def _added() -> list[str]:
    return [line[1:] for line in (PATCHES / NAME).read_text().splitlines() if line.startswith("+") and not line.startswith("+++")]


def test_the_tap_handler_checks_the_page_before_anything_else():
    text = (PATCHES / NAME).read_text()
    body = text.split("void on_clock_tap(lv_event_t* e)", 1)[1]
    guard = body.index("if (!flip_page_ok() || lv_event_get_current_target(e) != s_page) return;")
    assert guard < body.index("clock_set_style("), "the style must not change for a tap on a closed page"
    assert guard < body.index("s_host == nullptr"), "the page check comes first"


def test_the_flip_capture_never_lays_out_a_null_page():
    text = (PATCHES / NAME).read_text()
    body = text.split("void flip_capture(Flip* f)", 1)[1]
    assert body.index("if (s_page == nullptr) return;") < body.index("lv_obj_update_layout(s_page);")


def test_the_patch_is_on_order_after_the_flip_with_its_header_lines():
    order = (PATCHES / "ORDER").read_text().split()
    assert order.index(NAME) > order.index("UX14b-clock-flip-on-the-card-tween.patch")
    text = (PATCHES / NAME).read_text()
    head = text.split("diff --git", 1)[0]
    for key in ("# Intent:", "# Placement: unit", "# Upstream:", "# Check after a flash", "# Kconfig: none"):
        assert key in head, key
    assert chr(8212) not in text
    assert any("patch UX14c" in line or "Patch UX14c" in line for line in _added())
