"""The virtual unit's setup states: the provisioning record, adoption, the three setup screens, hotspot services, host discovery and self.adoption.finish
(firmware patches SF139, SF144, SF147, SF149, SF150, read from the notes in docs/design/provisioning.md and hotspot-setup.md). Nothing ran on a unit.
Placement: host-side test. Upstream: none."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("vunit_setup_test", ROOT / "scripts/virtual-unit/vunit.py")
vunit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vunit)
GOOD = {"ver": 1, "ssid0": "Home Wi-Fi", "pass0": "correct horse", "host": "192.0.2.10", "name": 6, "lang": "en"}


@pytest.fixture()
def u():
    with vunit.VirtualUnit() as unit:
        yield unit


def st(u):
    return u.call("sim.setup.state", {})


def test_a_new_robot_shows_start_setup_and_opens_no_hotspot(u):
    u.call("sim.setup.boot", {"wifi_ok": False})
    v = st(u)
    assert v["screen"] == "connect_computer_start" and v["services"] == [] and not v["adopted"] and v["state"] == "unadopted_no_usb"
    assert u.call("sim.setup.usb", {"connected": True})["state"] == "unadopted_no_usb"     # not yet: the computer counts after 1,000 ms steady
    assert u.call("sim.setup.wifi", {"ssid": "x", "password": "y"})["error"] == "no_hotspot"


def test_a_record_with_no_applied_mark_says_finish_setup(u):
    assert u.call("sim.setup.record", {"record": GOOD})["ok"]
    u.call("sim.setup.boot", {"valid_app": False, "wifi_ok": False})
    assert st(u)["screen"] == "connect_computer_finish"          # record written, no valid app


def test_applying_the_record_adopts_and_erases_secrets(u):
    rec = dict(GOOD, pairkey="00" * 32, token="abc", tskey="tskey-x", hub="100.64.0.7")
    assert u.call("sim.setup.record", {"record": rec})["ok"]
    v = u.call("sim.setup.boot", {"wifi_ok": True})
    assert v["screen"] == "adopting" and v["adopted"] and v["adopting"] and v["record_done"] == 1
    s = u.state["setup"]
    assert all(k not in s["record"] for k in ("pairkey", "token", "tskey", "pass0")) and s["networks"] == [("Home Wi-Fi", "correct horse")]
    assert u.state["link"]["key"] == bytes(32)                   # the pairing key now lives where the firmware reads it


def test_finish_clears_adopting_and_the_regular_screen_returns(u):
    u.call("sim.setup.record", {"record": GOOD})
    u.call("sim.setup.boot", {"wifi_ok": True})
    assert st(u)["screen"] == "adopting"
    assert u.call("self.adoption.finish", {}) == {"ok": True}
    assert st(u)["screen"] == "regular"
    assert u.call("self.adoption.finish", {}) == {"ok": True}            # twice is fine


def test_adopting_gives_way_after_ten_minutes(u):
    u.call("sim.setup.record", {"record": GOOD})
    u.call("sim.setup.boot", {"wifi_ok": True})
    u.advance(9 * 60 * 1000)
    assert st(u)["screen"] == "adopting"
    u.advance(2 * 60 * 1000)
    assert st(u)["screen"] == "regular"


def test_an_adopted_robot_without_wifi_opens_the_hotspot_and_a_failed_join_returns_to_the_qr(u):
    u.call("sim.setup.record", {"record": GOOD})
    u.call("sim.setup.boot", {"wifi_ok": True})
    u.call("self.adoption.finish", {})
    u.call("sim.setup.boot", {"wifi_ok": False})
    v = st(u)
    assert v["screen"] == "wifi_setup" and v["services"] == ["ap", "dns", "portal", "improv"] and v["hotspot_name"].startswith("stackchan-") and v["state"] == "adopted_needs_wifi"
    r = u.call("sim.setup.wifi", {"ssid": "Garage", "password": "nope", "result": "wrong_password"})
    assert not r["ok"] and r["screen"] == "wifi_setup" and r["state"] == "adopted_wifi_failed:wrong_password"
    r = u.call("sim.setup.wifi", {"ssid": "Home Wi-Fi", "password": "correct horse", "result": "ok"})
    assert r["ok"] and r["screen"] == "regular" and r["services"] == []


@pytest.mark.parametrize("change,word", [({"pass0": "short"}, "password of 5 characters"), ({"ver": 2}, "version"), ({"ssid0": ""}, "network 1"),
                                          ({"host": "bad host!"}, "host must be"), ({"name": 9}, "name must be"), ({"lang": "xx"}, "language"),
                                          ({"hub": "100.64.0.7"}, "need each other"), ({"finish": 1}, "finish needs"), ({"zzz": 1}, "unknown key")])
def test_bad_records_are_refused_with_a_plain_line_and_nothing_applied(u, change, word):
    r = u.call("sim.setup.record", {"record": dict(GOOD, **change)})
    assert not r["ok"] and any(word in p for p in r["problems"]) and u.state["setup"]["record"] is None
    assert "correct horse" not in json.dumps(r)             # never echoes a value


def test_networks_must_be_filled_in_order(u):
    r = u.call("sim.setup.record", {"record": dict(GOOD, ssid2="Third", pass2="12345678")})
    assert not r["ok"] and any("in order" in p for p in r["problems"])


def test_host_find_prefers_the_saved_host_then_mdns_then_reports_missing(u):
    u.call("sim.setup.discovery", {"hubs": [{"host": "192.0.2.20", "port": 8765, "name": "office-pc"}]})
    assert u.call("sim.setup.find_host", {})["found"]["how"] == "mdns"
    u.call("sim.setup.record", {"record": GOOD})
    u.call("sim.setup.boot", {"wifi_ok": True})
    assert u.call("sim.setup.find_host", {})["found"] == {"host": "192.0.2.10", "how": "saved"}
    u.state["setup"]["host"], u.state["setup"]["hubs"] = "", []
    assert u.call("sim.setup.find_host", {})["state"] == "host_missing"


def test_the_tool_is_in_the_schema_and_no_longer_pending():
    pending = json.loads((ROOT / "scripts/virtual-unit/tools-pending.json").read_text())
    schema = json.loads((ROOT / "schema/tools.json").read_text())
    names = {t["name"] if isinstance(t, dict) else t for t in (schema["tools"] if isinstance(schema, dict) and "tools" in schema else schema)}
    assert "self.adoption.finish" in names and "self.adoption.finish" not in pending["tools"], "the schema lists it since patch SF147 landed: it stays off tools-pending.json"


def test_a_computer_on_the_port_shows_waiting_for_adoption_after_the_debounce_and_a_charger_never_does(u):
    u.call("sim.setup.boot", {"wifi_ok": False})
    u.call("sim.setup.usb", {"kind": "charger"})
    u.advance(5000)
    assert st(u)["screen"] == "connect_computer_start" and not st(u)["usb"]
    u.call("sim.setup.usb", {"connected": False})
    u.call("sim.setup.usb", {"kind": "computer"})
    u.advance(900)
    assert st(u)["screen"] == "connect_computer_start"
    u.advance(200)
    v = st(u)
    assert v["screen"] == "wait_adopt" and v["state"] == "unadopted_usb_connected" and v["usb"] and v["hub_banner"] == "hidden"
    u.call("sim.setup.usb", {"connected": False})
    u.advance(300)
    assert st(u)["screen"] == "wait_adopt"                  # off only after 500 ms without
    u.advance(300)
    assert st(u)["screen"] == "connect_computer_start"


def test_the_first_run_gate_and_the_banner_follow_the_record_and_adoption(u):
    assert st(u)["first_run_screen"] == "language"
    u.call("sim.setup.record", {"record": GOOD})
    u.call("sim.setup.boot", {"wifi_ok": True})
    v = st(u)
    assert v["first_run_screen"] == "skipped" and v["screen"] == "adopting" and v["hub_banner"] == "hidden"
    u.call("self.adoption.finish", {})
    assert st(u)["screen"] == "regular" and st(u)["hub_banner"] == "normal"


def test_the_bench_tool_forces_each_setup_screen_and_refuses_an_unknown_state(u):
    for state, screen in (("unadopted", "connect_computer_start"), ("unadopted_finish", "connect_computer_finish"), ("waiting_adoption", "wait_adopt"),
                          ("adopting", "adopting"), ("wifi_setup", "wifi_setup"), ("wifi_failed", "wifi_setup"), ("normal", "regular")):
        assert u.call("self.bench.setup_state", {"state": state, "step": 2})["screen"] == screen
    r = u.call("self.bench.setup_state", {"state": "bogus"})
    assert r["ok"] is False and "Use one of" in r["error"]
