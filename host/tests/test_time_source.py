# ruff: noqa: E501
"""System > Time: the time source choice (host half in unit_extras.py, the page in settings_ui_p_time.py).

The firmware's tools (SF135): self.time.set_source {source}, self.time.get_source and self.time.status (both {ok, source, last_sync_age_s, offset_ms, error}), feature word time_source.
Fakes only: the stand-in units of settings_sim, and a fake UDP time server for the Test button."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from maipai_body import settings_sim, unit_extras
from maipai_body.settings_sim import DEN, KITCHEN

BASE = f"/api/stackchan/unit/{KITCHEN}"
BAD = "That is not a server name or address. Use a name like time.example.com or an address like 192.0.2.10."


def _build(tmp_path: Path, **kwargs):
    return settings_sim.build(tmp_path, **kwargs)


def _get(backend, path: str, lang: str = "en"):
    status, _, body = backend.route_get(path, lang, True)
    return status, json.loads(body)


def _time_calls(unit) -> list[tuple[str, dict]]:
    return [c for c in unit.calls if c[0].startswith("self.time.")]


# ---- the names are one constant each ----


def test_the_tool_names_and_the_feature_word_are_one_constant_each() -> None:
    assert unit_extras.TIME_SET_SOURCE == "self.time.set_source"
    assert unit_extras.TIME_GET_SOURCE == "self.time.get_source"
    assert unit_extras.TIME_STATUS == "self.time.status"
    assert unit_extras.TIME_FEATURE == "time_source"
    source = Path(unit_extras.__file__).read_text()
    for name in ("self.time.set_source", "self.time.get_source", "self.time.status"):
        assert source.count(f'"{name}"') == 1, name  # defined once, used by constant everywhere else


def test_the_time_tools_are_firmware_tools_for_the_parity_check() -> None:
    import json

    from maipai_body.bodies.stackchan import tool_parity as tp

    names = {"self.time.set_source", "self.time.get_source", "self.time.status"}
    schema = json.loads((Path(__file__).resolve().parents[2] / "schema" / "tools.json").read_text())
    listed = {t["name"] if isinstance(t, dict) else t for t in (schema["tools"] if isinstance(schema, dict) and "tools" in schema else schema)}
    assert names <= listed and not names & tp.HOST_HALF_ONLY  # patch SF135 landed, so the firmware answers them


# ---- saving, per robot, with the call shape ----


def test_a_chosen_server_is_saved_and_sent_in_the_firmware_call_shape(tmp_path: Path) -> None:
    backend, units = _build(tmp_path, time_source=True)
    status, done = backend.route_post(f"{BASE}/time", {"source": "time.google.com"}, True)
    assert status == 200 and done["pushed"] is True, done
    assert _time_calls(units[KITCHEN]) == [("self.time.set_source", {"source": "time.google.com"})]
    status, view = _get(backend, f"{BASE}/time")
    assert status == 200 and view["source"] == "time.google.com" and view["saved"] is True and view["supported"] is True


def test_host_in_any_case_is_sent_as_lower_case_host(tmp_path: Path) -> None:
    backend, units = _build(tmp_path, time_source=True)
    backend.route_post(f"{BASE}/time", {"source": "time.apple.com"}, True)
    status, done = backend.route_post(f"{BASE}/time", {"source": "HoSt"}, True)
    assert status == 200 and _time_calls(units[KITCHEN])[-1] == ("self.time.set_source", {"source": "host"})
    assert _get(backend, f"{BASE}/time")[1]["source"] == "host"


def test_the_choice_is_per_robot(tmp_path: Path) -> None:
    backend, units = _build(tmp_path, time_source=True, den_online=True)
    units[DEN].time_source = True
    backend.route_post(f"{BASE}/time", {"source": "time.cloudflare.com"}, True)
    den = f"/api/stackchan/unit/{DEN}"
    assert _get(backend, f"{den}/time")[1]["source"] == "host" and _get(backend, f"{den}/time")[1]["saved"] is False
    backend.route_post(f"{den}/time", {"source": "pool.ntp.org"}, True)
    assert _get(backend, f"{BASE}/time")[1]["source"] == "time.cloudflare.com"
    assert _get(backend, f"{den}/time")[1]["source"] == "pool.ntp.org"
    assert [c[1]["source"] for c in _time_calls(units[KITCHEN]) if c[0] == "self.time.set_source"] == ["time.cloudflare.com"]


def test_the_zone_and_the_source_share_one_store_without_touching_each_other(tmp_path: Path) -> None:
    backend, _units = _build(tmp_path, time_source=True)
    backend.route_post(f"{BASE}/clock", {"zone": "europe_berlin"}, True)
    backend.route_post(f"{BASE}/time", {"source": "time.nist.gov"}, True)
    assert _get(backend, f"{BASE}/clock")[1]["zone"] == "europe_berlin"
    assert _get(backend, f"{BASE}/time")[1]["source"] == "time.nist.gov"
    store = unit_extras.ClockStore(tmp_path / "clock.json")
    assert store.get(KITCHEN) == "europe_berlin" and store.get_source(KITCHEN) == "time.nist.gov"


# ---- validation on the host: the unit never has to refuse ----


@pytest.mark.parametrize("text", ["http://time.google.com", "time server", "a_b", "999.1.1.1", "-x.com"])
def test_a_bad_name_gets_the_plain_error_and_nothing_is_sent(tmp_path: Path, text: str) -> None:
    backend, units = _build(tmp_path, time_source=True)
    backend.route_post(f"{BASE}/time", {"source": "time.google.com"}, True)
    before = len(_time_calls(units[KITCHEN]))
    status, bad = backend.route_post(f"{BASE}/time", {"source": text}, True)
    assert status == 400 and bad["error"] == BAD
    assert len(_time_calls(units[KITCHEN])) == before
    assert _get(backend, f"{BASE}/time")[1]["source"] == "time.google.com"  # the saved choice is kept


def test_empty_and_too_long_say_what_to_do(tmp_path: Path) -> None:
    backend, units = _build(tmp_path, time_source=True)
    status, empty = backend.route_post(f"{BASE}/time", {"source": ""}, True)
    assert status == 400 and "Type a server name or address" in empty["error"]
    status, long = backend.route_post(f"{BASE}/time", {"source": "x" * 64}, True)
    assert status == 400 and "63" in long["error"] and "shorter" in long["error"]
    assert not _time_calls(units[KITCHEN])


def test_the_error_is_in_the_page_language(tmp_path: Path) -> None:
    backend, _units = _build(tmp_path, time_source=True)
    status, bad = backend.route_post(f"{BASE}/time", {"source": "no good!", "lang": "es"}, True)
    assert status == 400 and bad["error"] != BAD and "time.example.com" in bad["error"]


# ---- what the robot answers ----


@pytest.mark.parametrize(
    "code,words",
    [
        ("source_empty", "Type a server name"),
        ("source_too_long", "63"),
        ("source_bad_character", "letters, digits"),
        ("source_not_an_address", "not a server name or address"),
        ("source_not_saved", "could not save"),
    ],
)
def test_each_refusal_of_the_robot_becomes_a_plain_sentence(tmp_path: Path, code: str, words: str) -> None:
    backend, units = _build(tmp_path, time_source=True)
    units[KITCHEN].time_error = code
    status, bad = backend.route_post(f"{BASE}/time", {"source": "time.google.com"}, True)
    assert status == 400 and words in bad["error"], bad
    assert code not in bad["error"]  # never the raw word
    assert _get(backend, f"{BASE}/time")[1]["saved"] is False  # a refused choice is not kept as if it were set


def test_the_status_lines_are_plain(tmp_path: Path) -> None:
    backend, units = _build(tmp_path, time_source=True)
    unit = units[KITCHEN]
    backend.route_post(f"{BASE}/time", {"source": "time.google.com"}, True)
    cases = [
        ({"last_sync_age_s": 180, "offset_ms": 12, "error": "none"}, "synced", "Last synced 3 minutes ago, 12 ms off"),
        ({"last_sync_age_s": 30, "offset_ms": -4, "error": "none"}, "synced", "Last synced 30 seconds ago, 4 ms off"),
        ({"last_sync_age_s": 7200, "offset_ms": 1, "error": "none"}, "synced", "Last synced 2 hours ago, 1 ms off"),
        ({"last_sync_age_s": None, "offset_ms": None, "error": "none"}, "not_yet", "Has not synced yet"),
        ({"last_sync_age_s": None, "offset_ms": None, "error": "no_reply"}, "no_reply", "No reply from the server"),
        ({"last_sync_age_s": None, "offset_ms": None, "error": "network_down"}, "network_down", "The network is down"),
        ({"last_sync_age_s": 259200, "offset_ms": 30, "error": "stale"}, "stale", "Last synced 3 days ago, 30 ms off"),
    ]
    for fields, state, line in cases:
        unit.time_status = fields
        view = _get(backend, f"{BASE}/time")[1]
        assert view["state"] == state and view["line"].startswith(line), (fields, view["line"])
    assert "old" in view["line"]  # a stale sync says so


def test_the_default_host_source_says_nothing_outside_the_home_is_contacted(tmp_path: Path) -> None:
    backend, _units = _build(tmp_path, time_source=True)
    view = _get(backend, f"{BASE}/time")[1]
    assert view["source"] == "host" and view["state"] == "host" and "this computer" in view["line"].lower()


# ---- old firmware, an offline robot ----


def test_old_firmware_shows_the_plain_line_keeps_the_choice_and_changes_nothing(tmp_path: Path) -> None:
    backend, units = _build(tmp_path, time_source=False)  # the unit answers Unknown tool
    view = _get(backend, f"{BASE}/time")[1]
    assert view["supported"] is False and view["line"] == "This robot's firmware cannot change its time server yet. Update the firmware."
    status, done = backend.route_post(f"{BASE}/time", {"source": "time.google.com"}, True)
    assert status == 200 and done["pushed"] is False and done["message"] == view["line"]
    after = _get(backend, f"{BASE}/time")[1]
    assert after["source"] == "time.google.com" and after["saved"] is True and after["supported"] is False  # the saved choice is kept


def test_a_robot_with_the_feature_word_but_no_status_still_counts_as_supported(tmp_path: Path) -> None:
    backend, units = _build(tmp_path, time_source=True)
    units[KITCHEN].time_status_tool = False  # no self.time.status, only the word in self.version.get features
    view = _get(backend, f"{BASE}/time")[1]
    assert view["supported"] is True


def test_an_offline_robot_keeps_the_choice_and_gets_it_when_it_connects(tmp_path: Path) -> None:
    backend, units = _build(tmp_path, time_source=True)  # the Den stand-in is offline
    den = f"/api/stackchan/unit/{DEN}"
    view = _get(backend, f"{den}/time")[1]
    assert view["supported"] is None and view["state"] == "offline"
    status, done = backend.route_post(f"{den}/time", {"source": "time.windows.com"}, True)
    assert status == 200 and done["pushed"] is False and "reconnects" in done["message"]
    units[DEN].online, units[DEN].time_source = True, True
    backend.extras.sync(DEN)
    assert _time_calls(units[DEN])[-1] == ("self.time.set_source", {"source": "time.windows.com"})
    before = len(_time_calls(units[DEN]))
    backend.extras.sync(DEN)  # the robot already reports it: nothing is sent again
    assert [c for c in _time_calls(units[DEN])[before:] if c[0] == "self.time.set_source"] == []


def test_a_robot_with_no_saved_choice_is_left_alone_on_connect(tmp_path: Path) -> None:
    backend, units = _build(tmp_path, time_source=True)
    backend.extras.sync(KITCHEN)
    assert not [c for c in _time_calls(units[KITCHEN]) if c[0] == "self.time.set_source"]


def test_old_firmware_on_connect_is_quiet(tmp_path: Path) -> None:
    backend, units = _build(tmp_path, time_source=False)
    backend.route_post(f"{BASE}/time", {"source": "time.google.com"}, True)
    backend.extras.sync(KITCHEN)  # must not raise
