# ruff: noqa: E501
"""Firmware patch SF248: the dance reaches the live Big eyes face (the eyes swing on the beat, the reaction faces show).

Seen on the unit 2026-11-22 (build 12446): during a dance the eyes never swung left and right and no dance face changed. The live face ignores the
avatar eye position the dance wrote and ignores the avatar shell a reaction face set; both now reach it through its own gaze and word calls.
The unit run is the proof; these checks keep the two calls from being dropped."""

from __future__ import annotations

from pathlib import Path

PATCHES = Path(__file__).resolve().parents[2] / "firmware" / "patches"
NAME = "SF248-bigeye-dance-eyes-and-reaction-faces.patch"


def _added(path_part: str) -> str:
    """The added lines of one file's diff in the patch."""
    text = (PATCHES / NAME).read_text()
    block = text.split(f"diff --git a/firmware/main/{path_part} ")[1].split("\ndiff --git ")[0]
    return "\n".join(line[1:] for line in block.splitlines() if line.startswith("+") and not line.startswith("+++"))


def test_patch_is_last_on_order_and_has_its_header_lines():
    names = [n.strip() for n in (PATCHES / "ORDER").read_text().splitlines() if n.strip() and not n.startswith("#")]
    assert NAME in names and names.index(NAME) > names.index("SF247-bigeye-gaze-and-frame-recorder.patch")
    head = (PATCHES / NAME).read_text().split("diff --git")[0]
    for key in ("# Intent:", "# Placement:", "# Upstream:", "# Check after a flash:", "# Kconfig:"):
        assert key in head, key


def test_the_dance_eyes_are_handed_to_the_live_face_each_beat_and_let_go_at_the_end():
    added = _added("stackchan/modifiers/beat_dance.h")
    assert "maipai_kitface_set_gaze(x, y, hold_ms)" in added, "the beat's eye position must reach the live face"
    assert "gaze(stackchan, pose.eye_x, pose.eye_y, mdl_gaze_hold_ms(period))" in added
    assert "maipai_kitface_set_gaze(0, 0, 0)" in added, "the end of the dance lets the eyes go"
    assert "maipai_kitface_set_gaze(0, 0, 0)" in _added("hal/hal_mcp.cpp"), "stopping the ladder looks ahead again"


def test_a_reaction_face_is_held_on_the_live_face_before_any_early_return():
    added = _added("hal/board/stackchan_display.cc")
    assert "maipai_kitface_show_named(emotion," in added
    # ReactFace used to return for serene, laughing, wink, silly and excited before drawing anything; the live word call comes first
    text = (PATCHES / NAME).read_text()
    block = text.split("diff --git a/firmware/main/hal/board/stackchan_display.cc ")[1].split("\ndiff --git ")[0]
    assert block.index("maipai_kitface_show_named") < block.index("Emotion e = Emotion::Neutral;")
