"""A touch resets the rest clock even while the robot is awake (owner report: it fell asleep
while being petted)."""

from __future__ import annotations

from types import SimpleNamespace


def _ev(kind, **extra):
    return SimpleNamespace(kind=kind, extra=extra or None)


def _app_with_queue(queue):
    from maipai_body.app import StackChanBehavior
    from maipai_body.bodies.stackchan.adapter import StackChanRobotAdapter
    from maipai_body.bodies.stackchan.fake import FakeStackChanDeviceClient

    behavior = StackChanBehavior(StackChanRobotAdapter(FakeStackChanDeviceClient()).robot)
    behavior.event_poll = lambda: queue.pop(0) if queue else []
    behavior.reaction = lambda kinds: None
    return behavior


def test_a_touch_while_awake_updates_the_rest_clock():
    behavior = _app_with_queue([[], [_ev("shake")]])
    try:
        assert behavior._rest.stage == "awake"
        behavior._last_person_seen = 0.0  # quiet for a long time
        behavior.wake_on_touch(100.0)  # first look: drains the queue
        assert behavior.wake_on_touch(100.5) is False  # awake: no wake-up to report
        assert behavior._last_person_seen == 100.5  # the shake is a person: clock reset
    finally:
        behavior.close()


def test_a_second_touch_inside_the_wake_cooldown_still_updates_the_rest_clock():
    behavior = _app_with_queue([[], [_ev("shake")], [_ev("shake")]])
    try:
        assert behavior._rest.stage == "awake"
        behavior._last_person_seen = 0.0
        behavior.wake_on_touch(100.0)  # first look: drains the queue
        behavior.wake_on_touch(100.5)  # first shake
        assert behavior._last_person_seen == 100.5
        behavior.wake_on_touch(105.5)  # second shake, 5 s later, inside the 30 s cooldown
        assert behavior._last_person_seen == 105.5
    finally:
        behavior.close()
