"""The head gate asks the shared motion policy; no host path sends a head move around the firmware limiter."""

from __future__ import annotations

import re
from pathlib import Path

from maipai_body.bodies.stackchan import head_gate

HOST = Path(__file__).resolve().parents[1] / "maipai_body"


def test_the_gate_decides_with_the_shared_policy():
    assert head_gate.decide.__module__ == "maipai_bot_host.motion_policy"


def test_the_gate_keeps_no_copy_of_the_order_of_reasons():
    text = Path(head_gate.__file__).read_text()
    assert "must be still (" not in text and "not while listening" not in text


def test_only_the_head_driver_sends_a_head_angle_to_the_unit():
    """The firmware limiter (ML01) is the speed limit; the host must not send a head move around the gate."""
    callers = {
        str(p.relative_to(HOST))
        for p in HOST.rglob("*.py")
        if re.search(r"\.set_head_angles\(", p.read_text())
    }
    assert callers == {"bodies/stackchan/adapter.py"}


def test_a_refused_set_or_goto_never_reaches_the_unit():
    from maipai_body.bodies.fake.client_profile import FAKE_CLIENT_PROFILE
    from maipai_body.bodies.stackchan.adapter import _HeadAdapter

    class _Client:
        sent = 0

        def set_head_angles(self, yaw, pitch, speed):
            _Client.sent += 1

        def get_head_angles(self):
            return {"yaw": 0, "pitch": 0}

        def cancel_pending(self):
            pass

    head = _HeadAdapter(_Client(), FAKE_CLIENT_PROFILE)
    head.guard = lambda verb: "movement limited (held or carried)"
    for verb in ("set", "goto"):
        out = head.command(verb, pose={"yaw": 0.1, "pitch": 0.0})
        assert out["blocked"] == "movement limited (held or carried)"
    assert _Client.sent == 0
