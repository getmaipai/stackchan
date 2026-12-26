"""StackChan's part of the shared Time page (time_facts.py): the robot's own clock through the unit tools, a robot that is not paired refused, a shared route end to end."""

from __future__ import annotations

from pathlib import Path

import pytest
from maipai_bot_host import seams, time_page

from maipai_body import settings_sim, time_facts
from maipai_body.settings_sim import KITCHEN


@pytest.fixture
def paired(tmp_path: Path, monkeypatch):
    backend, units = settings_sim.build(tmp_path, time_source=True)
    monkeypatch.setattr(time_facts, "_backend", lambda: backend)
    return backend, units


def test_read_gives_the_robots_source_line_and_zone(paired) -> None:
    backend, _units = paired
    got = time_facts.read(KITCHEN)
    assert got["supported"] is True and got["source"] == "host" and got["zone"]["zones"] and got["line"]


def test_a_robot_that_is_not_paired_is_refused_with_a_plain_sentence(paired) -> None:
    with pytest.raises(time_page.Refused) as error:
        time_facts.save_source("robot-9", "time.example.com")
    assert "not paired" in str(error.value) and "pick a robot" in str(error.value).lower()
    assert time_facts.read("robot-9")["supported"] is False


def test_the_shared_page_saves_the_source_and_the_zone_through_the_seam(paired) -> None:
    _backend, units = paired
    seams.set_time_facts(time_facts.read, time_facts.save_source, time_facts.save_zone)
    status, reply = time_page.save_source({"source": "time.example.com", "unit": KITCHEN})
    assert status == 200 and reply["pushed"] is True
    assert ("self.time.set_source", {"source": "time.example.com"}) in units[KITCHEN].calls
    assert time_page.view(KITCHEN)["source"] == "time.example.com"
    assert time_page.save_source({"source": "no good!", "unit": KITCHEN})[0] == 400
    assert time_page.save_zone({"zone": "not-a-zone", "unit": KITCHEN})[0] == 400


def test_the_body_declares_the_page() -> None:
    import maipai_body

    assert time_page.CAPABILITY in maipai_body.DECLARED_CAPABILITIES
