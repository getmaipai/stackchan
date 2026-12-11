"""The head's home pose: the last speaker's bearing for a while, else straight ahead and slightly up."""

from __future__ import annotations

from maipai_body.bodies.stackchan.head_commands import CENTER_PITCH, HeadCommander
from maipai_body.bodies.stackchan.home_pose import (
    DEFAULT_PITCH_DEG,
    MAX_YAW_DEG,
    SPEAKER_TTL_S,
    HomePose,
)


class _Clock:
    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


def test_default_home_is_straight_ahead_and_slightly_up():
    home = HomePose(_Clock())
    assert home.target() == (0.0, DEFAULT_PITCH_DEG) and DEFAULT_PITCH_DEG > 0
    assert home.source() == "default"


def test_the_speakers_bearing_is_home_until_it_goes_stale():
    clock = _Clock()
    home = HomePose(clock)
    home.note_speaker(-18.0)
    assert home.target()[0] == -18.0 and home.source() == "speaker"
    clock.t += SPEAKER_TTL_S - 1
    assert home.target()[0] == -18.0
    clock.t += 2
    assert home.target() == (0.0, DEFAULT_PITCH_DEG) and home.source() == "default"


def test_a_far_bearing_is_clamped_and_a_newer_speaker_replaces_the_old():
    home = HomePose(_Clock())
    home.note_speaker(120.0)
    assert home.target()[0] == MAX_YAW_DEG
    home.note_speaker(10.0)
    assert home.target()[0] == 10.0
    home.forget_speaker()
    assert home.source() == "default"


def test_a_look_command_returns_to_home_not_to_dead_center():
    moves = []
    home = HomePose(_Clock())
    home.note_speaker(15.0)
    commander = HeadCommander(
        lambda yaw, pitch, speed: moves.append((yaw, pitch)), home=home.target
    )
    commander._return_to_center()
    assert moves == [(15.0, CENTER_PITCH + home.target()[1])]


def test_without_a_home_the_return_is_straight_ahead():
    moves = []
    commander = HeadCommander(lambda yaw, pitch, speed: moves.append((yaw, pitch)))
    commander._return_to_center()
    assert moves == [(0, CENTER_PITCH)]
