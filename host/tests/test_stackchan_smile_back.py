# ruff: noqa: E501
# Placement: host (this robot's face and camera frames)
"""Smile back on StackChan: the shared gate with this robot's face crop and happy face; nothing is built while no model is pinned."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np

from maipai_body.bodies.stackchan import smile_back
from maipai_body.bodies.stackchan.smile_back import SmileBack


def test_with_no_expression_model_nothing_is_built() -> None:
    assert smile_back.classifier() is None
    assert smile_back.build(lambda: None, held=lambda: False, asleep=lambda: False) is None


def seam(crops, shown, now, **state):
    made = SmileBack(lambda crop: crops.append(crop.shape) or True, lambda: shown.append("happy"), held=lambda: state.get("held", False), asleep=lambda: state.get("asleep", False), clock=lambda: now[0])
    made.apply_settings({"robot.perception.attributes": True})
    return made


FRAME = np.zeros((240, 320, 3), dtype=np.uint8)
FACE = [SimpleNamespace(bbox=(100, 60, 80, 90))]


def test_a_held_smile_shows_the_happy_face_once_and_reads_only_the_face() -> None:
    crops, shown, now = [], [], [10.0]
    smile = seam(crops, shown, now)
    assert smile.see(FRAME, FACE) is False
    now[0] += 0.5
    assert smile.see(FRAME, FACE) is True and shown == ["happy"] and smile.count == 1
    assert crops == [(90, 80, 3), (90, 80, 3)]
    now[0] += 0.5
    assert smile.see(FRAME, FACE) is False  # at most once a minute


def test_off_until_home_allows_it_and_never_while_held_or_asleep() -> None:
    crops, shown, now = [], [], [10.0]
    off = SmileBack(lambda crop: True, lambda: shown.append("happy"), held=lambda: False, asleep=lambda: False, clock=lambda: now[0])
    for _ in range(3):
        now[0] += 0.5
        assert off.see(FRAME, FACE) is False
    off.apply_settings({"robot.perception.attributes": True, "robot.vision": "asked"})
    assert off.on is False
    for state in ({"held": True}, {"asleep": True}):
        smile = seam(crops, shown, now, **state)
        for _ in range(3):
            now[0] += 0.5
            assert smile.see(FRAME, FACE) is False
    assert seam(crops, shown, now).see(FRAME, []) is False
    assert shown == []


def test_the_camera_loop_hands_each_frame_to_the_seam_when_one_exists() -> None:
    import inspect

    from maipai_body import app
    from maipai_body.bodies.stackchan import vision_bridge

    assert "self.smile.see(frame, faces)" in inspect.getsource(vision_bridge)
    assert "vision.smile = smile_back.build(" in inspect.getsource(app)
