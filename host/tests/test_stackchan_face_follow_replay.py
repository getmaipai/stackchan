"""Replay of synthetic face tracks (224 ms looks, dim-room dropouts) against the person tracker, with the
head modelled as a spring that moves the camera: numbers for time to turn, rest jitter, dropouts and a walker."""

from __future__ import annotations

import random

from maipai_body.bodies.stackchan.person_tracker import FOLLOW_MAX_RATE_DEG_S, PersonTracker
from maipai_body.bodies.stackchan.profile import FOLLOW_YAW_SIGN, FOLLOW_YAW_SPAN_DEG

DT = 0.224


def replay(person_x_deg, *, seconds, drop=0.0, noise=0.0, appear_at=0.0, seed=1):
    """person_x_deg(t): where the person is, in degrees from straight ahead. Returns the run's numbers."""
    rng = random.Random(seed)
    tracker = PersonTracker()
    head, target_head, head_ready_at = 0.0, 0.0, 0.0  # degrees; the head arrives after a short delay
    moves, first_move_at, centered_at, t = 0, None, None, 0.0
    previous_command = (0.0, 0.0)
    max_rate = 0.0
    for _ in range(int(seconds / DT)):
        t += DT
        if t >= head_ready_at:
            head = target_head
        x_deg = person_x_deg(t)
        seen = t >= appear_at and rng.random() >= drop
        if seen:
            err = (x_deg - head) * FOLLOW_YAW_SIGN
            fx = 0.5 + err / FOLLOW_YAW_SPAN_DEG + rng.uniform(-noise, noise)
            fy = 0.5 + rng.uniform(-noise, noise)
            action = tracker.observe(t, [], face_age=0.0, look_at=t, face_xy=(fx, fy))
        else:
            action = tracker.observe(t, [], face_age=None, look_at=t)
        if action.kind == "move":
            moves += 1
            first_move_at = first_move_at if first_move_at is not None else t
            delta = max(
                abs(action.move.yaw_deg - previous_command[0]),
                abs(action.move.pitch_deg - previous_command[1]),
            )
            max_rate = max(max_rate, delta / action.move.duration_s)
            previous_command = (action.move.yaw_deg, action.move.pitch_deg)
            target_head = action.move.yaw_deg
            head_ready_at = t + action.move.duration_s
        if centered_at is None and seen and abs(x_deg - head) < 6.0 and t > appear_at:
            centered_at = t
    return {
        "moves": moves,
        "moves_per_min": moves * 60.0 / seconds,
        "max_rate_deg_s": max_rate,
        "first_move_s": None if first_move_at is None else first_move_at - appear_at,
        "centered_s": None if centered_at is None else centered_at - appear_at,
        "head": head,
        "stage": tracker.stage,
    }


def test_someone_appearing_to_the_right_is_turned_to_within_two_seconds():
    r = replay(lambda t: 25.0, seconds=12, appear_at=2.0)
    assert r["first_move_s"] is not None and r["first_move_s"] <= 0.5
    assert r["centered_s"] is not None and r["centered_s"] <= 2.0, r
    assert abs(r["head"] - 25.0) < 6.0
    assert r["max_rate_deg_s"] <= FOLLOW_MAX_RATE_DEG_S


def test_a_still_face_with_detector_jitter_never_moves_the_head():
    r = replay(lambda t: 0.0, seconds=60, noise=0.03, appear_at=0.0)
    assert r["moves"] == 0, r  # zero degrees a second at rest


def test_a_still_face_off_center_settles_with_few_moves_even_with_dropouts():
    r = replay(lambda t: 20.0, seconds=60, drop=0.35, noise=0.04, appear_at=0.0)
    assert r["moves"] <= 6 and abs(r["head"] - 20.0) < 8.0, r


def test_a_person_walking_across_the_room_is_followed_without_losing_them():
    r = replay(lambda t: -30.0 + 6.0 * min(t, 10.0), seconds=14, drop=0.2, noise=0.03)
    assert r["stage"] == "follow" and abs(r["head"] - 30.0) < 12.0, r


def test_a_noisy_detector_at_five_percent_of_the_frame_still_leaves_a_resting_head_alone():
    # Replay 2026-12-05: the 3% dead zone stays still under 5% detector noise after smoothing.
    r = replay(lambda t: 0.0, seconds=60, noise=0.05)
    assert r["moves_per_min"] == 0, r
