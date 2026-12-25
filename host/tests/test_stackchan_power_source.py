"""The unit's battery reading reaches the shared power panel, and the bot declares what its body really does."""

from __future__ import annotations

import pytest
from maipai_body.bodies.stackchan import power_source
from maipai_body.bodies.stackchan.light_service import StackChanLightService
from maipai_body.bodies.stackchan.light_wiring import LightPoller
from maipai_bot_host import capabilities, power_panel, seams


class Ring:
    def set_look(self, look) -> None: ...
    def off(self) -> None: ...
    def tick(self) -> None: ...


def _poll(payload: dict[str, object]) -> None:
    power_source.clear()
    clock = lambda: 100.0  # noqa: E731
    service = StackChanLightService(Ring(), clock=clock)
    LightPoller(service, link_phase=lambda: None, device_connected=lambda: True, battery=lambda: payload, clock=clock).poll()


@pytest.mark.parametrize(
    ("payload", "state", "level"),
    [
        ({"percent": 80, "charging": False}, "battery", 0.8),
        ({"percent": 14, "charging": False}, "low", 0.14),
        ({"percent": 55, "charging": True}, "plugged", 0.55),
    ],
)
def test_a_battery_read_becomes_the_shared_power_record(payload, state, level):
    _poll(payload)
    assert seams.power_source is not None
    record = power_panel.reading()
    assert record["state"] == state
    assert record["battery_level"] == pytest.approx(level)
    assert "updated_at" in record


def test_no_reading_yet_and_an_invalid_one_are_unknown():
    power_source.clear()
    assert power_panel.reading() == {"state": "unknown"}
    _poll({"percent": 0, "charging": False})  # the failed-read zero
    assert power_panel.reading() == {"state": "unknown"}


def test_an_old_reading_is_unknown():
    power_source.clear()
    power_source.note(80, False, False, now=1000.0)
    assert power_panel.reading(now=1000.0 + power_panel.STALE_AFTER_S + 1)["state"] == "unknown"


def test_the_bot_declares_what_its_body_does():
    assert capabilities.declared() == {"camera", "care_mood", "duplex_voice", "hand_gestures", "motion", "power", "pulse", "shared_look", "wake_physical", "wake_stare", "wake_word"}


def test_a_full_battery_that_stops_charging_is_still_on_its_cable():
    """The charger rests at full while the cable stays in: that is not "on battery" (Home flipped on it, 2026-12-24)."""
    power_source.clear()
    assert power_source.on_cable(100, True) is True
    assert power_source.on_cable(100, False) is True  # the charger rested
    assert power_source.on_cable(99, False) is True
    assert power_source.on_cable(100, True) is True  # it topped up again
    assert power_source.on_cable(98, False) is False  # the level really fell: the cable is out
    assert power_source.on_cable(98, False) is False


def test_a_unit_unplugged_before_it_is_full_is_on_battery_at_once():
    power_source.clear()
    assert power_source.on_cable(60, True) is True
    assert power_source.on_cable(60, False) is False
    power_source.clear()
    assert power_source.on_cable(100, False) is False  # nothing seen charging yet: no guess


def test_firmware_that_names_the_cable_is_believed():
    power_source.clear()
    assert power_source.on_cable(100, False, True) is True
    assert power_source.on_cable(100, True, False) is False
    assert power_source.on_cable(50, False, "yes") is False  # not a boolean: the reading decides
