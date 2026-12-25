"""MOVE-HANDLE-01 on StackChan: the unit's orientation events feed the shared handling report.

The unit's accelerometer axes are (x: its left, y: up, z: out of the screen), in milli-g. The
shared module reads x forward, y left, z up, so the host maps (gx, gy, gz) -> (gz, gx, gy).
"""

import math
import random

import pytest
from maipai_bot_host.presence.handling import HandlingMonitor, Posture

from maipai_body.bodies.stackchan.orientation import (
    HELP_LINES,
    OrientationReactions,
    handling_head_rpy,
    imu_reading_from_event,
)

G = 9.80665

# (pose, gx, gy, gz in milli-g, shared posture): measured 2026-10-22, see orientation.AXIS_POSES.
CASES = [
    ("upright", 0, 1000, 0, Posture.UPRIGHT),
    ("upside_down", 0, -1000, 0, Posture.UPSIDE_DOWN),
    ("right_side", 1000, 0, 0, Posture.ON_RIGHT_SIDE),
    ("left_side", -1000, 0, 0, Posture.ON_LEFT_SIDE),
    ("face_down", 0, 0, -1000, Posture.FACE_DOWN),
    ("on_back", 0, 0, 1000, Posture.ON_BACK),
]


class Harness:
    def __init__(self):
        self.now = 100.0
        self.faces, self.lines, self.holds = [], [], []
        self.quiet = False
        self.pitch = 0.0
        self.reactions = OrientationReactions(
            face=self.faces.append,
            say=lambda line: self.lines.append(line) or True,
            rotate=lambda _d: None,
            hold_motion=self.holds.append,
            quiet=lambda: self.quiet,
            clock=lambda: self.now,
            rng=random.Random(1),
            head_pitch_deg=lambda: self.pitch,
        )

    def event(self, gx, gy, gz):
        return self.reactions.on_event({"axis": "?", "gx": gx, "gy": gy, "gz": gz})

    def run(self, seconds, step=1.0):
        end = self.now + seconds
        while self.now < end:
            self.now += step
            self.reactions.tick()


@pytest.mark.parametrize("pose,gx,gy,gz,posture", CASES)
def test_axes_match_the_shared_frame(pose, gx, gy, gz, posture):
    reading = imu_reading_from_event({"gx": gx, "gy": gy, "gz": gz})
    assert reading is not None
    mon = HandlingMonitor()
    mon.update(reading, 0.0)
    assert mon.update(reading, 1.0).posture is posture


def test_reading_is_in_m_s2_and_missing_values_give_none():
    ax, ay, az = imu_reading_from_event({"gx": 0, "gy": 1000, "gz": 0}).accelerometer
    assert (ax, ay, az) == pytest.approx((0.0, 0.0, G), abs=0.01)
    assert imu_reading_from_event({"axis": "+y"}) is None
    assert imu_reading_from_event({"gx": 1, "gy": "x", "gz": 2}) is None


@pytest.mark.parametrize("pose,gx,gy,gz,posture", CASES)
def test_pose_follows_the_shared_posture_after_the_hold(pose, gx, gy, gz, posture):
    h = Harness()
    h.event(gx, gy, gz)
    h.run(1.5)
    assert h.reactions.pose == pose


def test_head_tilted_up_does_not_read_as_a_fall():
    # head up 60 degrees on an upright body: the sensor's up vector leans toward the screen normal
    theta = math.radians(60)
    gy, gz = 1000 * math.cos(theta), 1000 * math.sin(theta)
    reading = imu_reading_from_event({"gx": 0, "gy": gy, "gz": gz})
    mon = HandlingMonitor()
    rpy = handling_head_rpy(60.0, 0.0)
    mon.update(reading, 0.0, rpy)
    assert mon.update(reading, 1.0, rpy).posture is Posture.UPRIGHT
    assert HandlingMonitor().update(reading, 0.0).posture is Posture.UPRIGHT  # before the hold
    bare = HandlingMonitor()
    bare.update(reading, 0.0)
    assert bare.update(reading, 1.0).posture is Posture.ON_BACK


def test_head_rpy_pitch_up_is_negative_and_yaw_left_negative_turns_positive():
    roll, pitch, yaw = handling_head_rpy(30.0, -10.0)
    assert roll == 0.0
    assert pitch == pytest.approx(-math.radians(30.0))
    assert yaw == pytest.approx(math.radians(10.0))


def test_fall_turns_motors_off_and_asks_for_help_once():
    h = Harness()
    h.event(1000, 0, 0)  # onto its right ear
    h.run(2.0)
    assert h.reactions.fallen is False  # fallen needs 2 s still after the half second hold
    h.run(4.0)
    assert h.reactions.fallen is True
    assert h.holds and h.holds[-1] is True
    assert len(h.lines) == 1  # one remark per fall: the pose line, so no help line on top of it (owner, 2026-12-25)
    h.run(130.0)  # it stays down for two more minutes: nothing more is said
    assert len(h.lines) == 1


def test_help_line_is_not_spoken_while_quiet_but_motors_stay_off():
    h = Harness()
    h.quiet = "night mode is on"
    h.event(1000, 0, 0)
    h.run(8.0)
    assert h.reactions.fallen is True
    assert not [line for line in h.lines if line in HELP_LINES]
    assert h.holds[-1] is True


def test_picked_up_upright_and_set_down_releases_the_hold():
    h = Harness()
    h.event(1000, 0, 0)
    h.run(8.0)
    h.event(0, 1000, 0)
    h.run(3.0)
    assert h.reactions.pose == "upright"
    assert h.reactions.fallen is False
    assert h.holds[-1] is False
    said = len(h.lines)
    h.now += 130.0  # past the two minute gap of one pose
    h.event(1000, 0, 0)  # a second fall gets its own one remark
    h.run(8.0)
    assert len(h.lines) == said + 1


def test_being_carried_holds_the_motors():
    h = Harness()
    h.event(0, 1000, 0)
    h.run(2.0)
    # lifted: the pull swings 0.8 g and 1.2 g every second reading, for longer than the lift time
    for i in range(6):
        g = 1180 if i % 2 else 830
        h.now += 0.25
        h.event(0, g, 0)
    assert h.reactions.holding is True
    assert h.holds[-1] is True
