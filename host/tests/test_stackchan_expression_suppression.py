"""Expression withheld by a reason: the body gives the shared suppression rule its own facts (expression-suppression)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from maipai_body.app import StackChanBehavior
from maipai_body.bodies.stackchan.adapter import StackChanRobotAdapter
from maipai_body.bodies.stackchan.fake import FakeStackChanDeviceClient
from maipai_bot_host.expression.suppression import suppression_reason


@pytest.fixture
def rig():
    fake = FakeStackChanDeviceClient()
    b = StackChanBehavior(StackChanRobotAdapter(fake).robot)
    b.night_active = lambda: False
    try:
        yield SimpleNamespace(b=b, fake=fake)
    finally:
        b.close()


def _moves(rig) -> int:
    return sum(1 for c in rig.fake.calls if c.name == "self.robot.set_head_angles")


def test_a_free_unit_withholds_nothing(rig):
    context = rig.b.suppression_context()
    assert not (context.alarm or context.held or context.muted)
    assert suppression_reason("nod", context) is None


def test_a_live_safety_alarm_holds_every_cue(rig):
    rig.b.safety_alarm = SimpleNamespace(active=True)
    assert suppression_reason("nod", rig.b.suppression_context()) == "alarm"
    rig.b.safety_alarm = SimpleNamespace(active=False)
    assert suppression_reason("nod", rig.b.suppression_context()) is None


def test_a_carried_or_fallen_unit_commands_no_motion(rig):
    rig.b.fallen_reason = lambda: "on its side"
    assert suppression_reason("perk", rig.b.suppression_context()) == "held"


def test_a_muted_unit_shows_no_listening_cue(rig):
    rig.b.privacy = SimpleNamespace(muted=True)
    assert suppression_reason("listen", rig.b.suppression_context()) == "muted"


def test_the_head_does_not_nod_during_an_alarm_through_the_real_render_path(rig):
    rig.b.safety_alarm = SimpleNamespace(active=True)
    before = _moves(rig)
    assert rig.b.render_primitive("nod") is False
    assert _moves(rig) == before


def test_every_ambient_render_asks_the_body_for_its_facts():
    import inspect

    from maipai_body import app

    source = inspect.getsource(app.StackChanBehavior)
    assert "SuppressionContext()" not in source.replace("def suppression_context", "")
    assert source.count("self.suppression_context()") >= 4
