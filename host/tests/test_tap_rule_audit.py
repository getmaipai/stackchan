"""One tap rule on every touch surface of the firmware (patch SF316).

A finger that drags past the slop never clicks anything and never leaves a button looking pressed.
The checks read the patch text (the only copy of the firmware source this repo holds), one per page type.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATCH = next((ROOT / "firmware" / "patches").glob("SF316-*.patch")).read_text(encoding="utf-8")


def _file_section(name: str) -> str:
    """The added and context lines of one file's hunks inside the patch."""
    parts = re.split(r"^diff --git ", PATCH, flags=re.M)
    for part in parts:
        if part.startswith(f"a/firmware/main/hal/{name} "):
            return part
    raise AssertionError(f"{name} is not part of the SF316 patch. Add it back or update this test.")


def _added(name: str) -> list[str]:
    return [line[1:] for line in _file_section(name).splitlines() if line.startswith("+") and not line.startswith("+++")]


def test_pages_and_apps_and_more_use_the_one_guard_and_no_bare_click_gate():
    for name in ("maipai_pages.cc", "maipai_apps.cc", "maipai_more.cc"):
        added = "\n".join(_added(name))
        assert "maipai_pages_guard(" in added, f"{name} has no tap guard on its tappable objects."
        bare = re.findall(r"lv_obj_add_event_cb\((\w+), maipai_pages_tap_gate, LV_EVENT_CLICKED", added)
        allowed = ["o"] if name == "maipai_pages.cc" else []  # the guard function itself
        assert bare == allowed, f"{name} registers the bare click gate on {bare}; use maipai_pages_guard so the press look also goes away on a drag."


def test_every_new_click_handler_in_pages_apps_more_is_guarded_first():
    for name in ("maipai_pages.cc", "maipai_apps.cc", "maipai_more.cc"):
        lines = _added(name)
        for i, line in enumerate(lines):
            if "LV_EVENT_CLICKED" in line and "lv_obj_add_event_cb" in line and "tap_gate" not in line:
                window = "\n".join(lines[max(0, i - 2) : i])
                assert "maipai_pages_guard(" in window, f"{name}: a click handler without the tap guard right before it: {line.strip()}"


def test_the_guard_removes_the_press_look_on_a_drag_and_stops_a_dragged_click():
    body = "\n".join(_added("maipai_pages.cc"))
    assert "LV_EVENT_PRESSING" in body and "lv_obj_remove_state" in body and "LV_STATE_PRESSED" in body
    assert "lv_event_stop_processing" in body and "maipai_pages_click_is_tap" in body


def test_every_touch_object_is_gated_centrally_at_the_input_device():
    body = "\n".join(_added("maipai_pages_unit.cc"))
    assert "on_indev_click" in body and "lv_indev_stop_processing" in body
    assert "LV_EVENT_CLICKED" in body and "LV_EVENT_SHORT_CLICKED" in body, "both click events must be gated at the input device."
    assert "s_down_x" in body, "the press point is kept for every screen, the lock and first-run screens included."


def test_a_running_game_takes_a_tap_only_when_the_finger_lifts_where_it_began():
    games = "\n".join(_added("maipai_games.cc"))
    assert "s_pend" in games and "maipai_games_tap" in games, "a press on a game must wait for its lift."
    assert re.search(r"MGS_TAP_MAX_PX", games), "the lift decides with the shared slop."
    assert "maipai_games_tap(x, y)" in games, "the bench tap must act as a whole tap."
    header = "\n".join(_added("maipai_games.h"))
    assert "maipai_games_tap" in header


def test_shortcut_buttons_and_wall_tiles_stay_guarded():
    def body(name: str) -> str:  # added and unchanged lines, diff marks removed
        return "\n".join(line[1:] for line in _file_section(name).splitlines() if line[:1] in "+ ")

    pages, apps = body("maipai_pages.cc"), body("maipai_apps.cc")
    assert re.search(r"maipai_pages_guard\(b\);[^\n]*\n\s*lv_obj_add_event_cb\(b, on_shortcut", pages), "a Shortcuts button is guarded before its handler."
    assert re.search(r"maipai_pages_guard\(b\);[^\n]*\n\s*lv_obj_add_event_cb\(b, on_wall_tile", apps), "a wall tile is guarded before its handler."
