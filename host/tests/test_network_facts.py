"""StackChan's part of the shared Network page (network_facts.py): one step per paired robot from its own network test, never a key, no away card."""

from __future__ import annotations

import json
from types import SimpleNamespace

from maipai_bot_host import network_page, seams
from maipai_body import network_facts


class FakeExtras:
    def __init__(self, replies: dict[str, dict]) -> None:
        self.replies, self.asked = replies, []

    def network_test(self, unit_id: str, lang: str | None = None) -> dict:
        self.asked.append(unit_id)
        reply = self.replies[unit_id]
        if isinstance(reply, Exception):
            raise reply
        return reply


def _backend(devices: dict, replies: dict) -> SimpleNamespace:
    return SimpleNamespace(devices=lambda: devices, extras=FakeExtras(replies))


def test_each_paired_robot_gets_a_step_and_its_failing_steps(monkeypatch) -> None:
    backend = _backend(
        {"robot-1": {"name": "Bruno"}, "robot-2": {}},
        {
            "robot-1": {"ok": True, "summary": "Everything works.", "steps": [{"state": "ok", "line": "Wi-Fi joined."}]},
            "robot-2": {"ok": True, "summary": "Home does not answer.", "steps": [{"state": "fail", "line": "No answer from Home at 192.0.2.10."}]},
        },
    )
    monkeypatch.setattr(network_facts, "_backend", lambda: backend)
    facts = network_facts.read()
    assert facts["away"] is None
    assert facts["checks"][0] == {"state": "ok", "line": "Bruno: Everything works."}
    assert {"state": "fail", "line": "robot-2: No answer from Home at 192.0.2.10."} in facts["checks"]
    assert sorted(backend.extras.asked) == ["robot-1", "robot-2"]


def test_a_robot_that_cannot_be_asked_says_what_to_do(monkeypatch) -> None:
    backend = _backend({"robot-1": {}}, {"robot-1": {"ok": False, "summary": "The robot did not answer. Check that it is on.", "steps": []}})
    monkeypatch.setattr(network_facts, "_backend", lambda: backend)
    assert network_facts.read()["checks"] == [{"state": "fail", "line": "robot-1: The robot did not answer. Check that it is on."}]


def test_the_shared_page_carries_it_and_the_body_declares_the_capability(monkeypatch) -> None:
    import maipai_body

    assert network_page.CAPABILITY in maipai_body.DECLARED_CAPABILITIES
    monkeypatch.setattr(network_facts, "_backend", lambda: _backend({"robot-1": {"name": "Bruno"}}, {"robot-1": {"ok": True, "summary": "Fine.", "steps": []}}))
    assert seams.network_facts is not None
    view = network_page.view({"checks": [], "units": [], "summary": "Everything is running.", "advice": []})
    assert {"state": "ok", "line": "Bruno: Fine."} in view["checks"] and view["away"] is None
    assert "tskey" not in json.dumps(view)


def test_a_robot_that_hangs_or_breaks_gets_one_plain_line_and_the_others_still_answer(monkeypatch) -> None:
    backend = _backend(
        {"robot-1": {"name": "Bruno"}, "robot-2": {"name": "Rover"}},
        {"robot-1": TimeoutError("timed out"), "robot-2": {"ok": True, "summary": "Everything works.", "steps": []}},
    )
    monkeypatch.setattr(network_facts, "_backend", lambda: backend)
    checks = network_facts.read()["checks"]
    assert checks[0]["state"] == "fail" and checks[0]["line"].startswith("Bruno: did not answer") and "timed out" not in checks[0]["line"]
    assert checks[1] == {"state": "ok", "line": "Rover: Everything works."}
