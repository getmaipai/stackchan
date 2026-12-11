"""UX41: Paddle Ball takes drags that begin in the side strips and does not read a drag down as the stop swipe."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAME = "UX41-paddle-ball-takes-drags-in-the-side-strips-and-down.patch"
TEXT = (ROOT / "firmware/patches" / NAME).read_text()


def test_headers_and_order():
    head = TEXT.split("diff --git", 1)[0]
    for key in ("# Intent:", "# Placement:", "# Upstream:", "# Check after a flash:", "# Kconfig:"):
        assert key in head
    assert "\u2014" not in TEXT  # no em dash
    order = (ROOT / "firmware/patches/ORDER").read_text().split()
    assert order.index(NAME) > order.index("UX39-paddleball-follows-the-finger-and-says-how.patch")


def test_paddle_game_sets_vertical_flag():
    assert "pg_init(&g->paddleball, g->seed); s_vertical.store(true); }" in TEXT


def test_side_strip_touch_reaches_the_game_on_all_three_paths():
    assert TEXT.count("game_takes_touch()") >= 4  # the helper line plus press, pressing, release
    assert "maipai_grid_paddle_takes(s_trace.y0)" in TEXT
    assert "y >= 28 && y < 220" in TEXT  # the top and bottom strips stay the unit's


def test_screen_is_not_clickable_so_the_face_panel_gets_the_touch():
    assert "lv_obj_remove_flag(r, LV_OBJ_FLAG_CLICKABLE);  // patch UX41" in TEXT
