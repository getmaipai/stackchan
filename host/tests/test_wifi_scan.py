"""The Wi-Fi network picker's scanner: fake scan results for empty, mixed 2.4 and 5 GHz, hidden, permission denied. Placement: host-side test."""
from __future__ import annotations

import json

from maipai_body import wifi_scan as ws


def profiler(networks, current=None, status="spairport_status_connected"):
    card = {"_name": "en1", "spairport_status_information": status, "spairport_airport_other_local_wireless_networks": networks}
    if current:
        card["spairport_current_network_information"] = current
    return json.dumps({"SPAirPortDataType": [{"spairport_airport_interfaces": [card]}]})


def net(name, channel, dbm, mode="spairport_security_mode_wpa2_personal"):
    return {"_name": name, "spairport_network_channel": channel, "spairport_signal_noise": f"{dbm} dBm / -90 dBm", "spairport_security_mode": mode}


def run(text):
    return ws.scan(lambda args: text, platform="darwin")


def test_a_mix_of_bands_is_grouped_sorted_and_marks_five_ghz_only_unavailable():
    out = run(profiler([net("Home", "6 (2GHz, 20MHz)", -70), net("Home", "149 (5GHz, 80MHz)", -45), net("Fast-5G", "36 (5GHz, 40MHz)", -40),
                        net("Cafe", "1 (2GHz, 20MHz)", -60, "spairport_security_mode_none")], current={"_name": "Home", "spairport_network_channel": "149 (5GHz, 80MHz)"}))
    assert out["ok"] is True and [n["ssid"] for n in out["networks"]] == ["Cafe", "Home", "Fast-5G"]
    cafe, home, fast = out["networks"]
    assert cafe["secure"] is False and home["secure"] is True and fast["ok"] is False and home["ok"] is True
    assert home["rssi"] == -70  # the 2.4 GHz signal counts, not the stronger 5 GHz one
    assert out["current"] == "Home" and out["current_ok"] is True and out["suggest"] == ""


def test_a_five_ghz_only_computer_network_suggests_the_matching_24_ghz_name():
    out = run(profiler([net("Home-5G", "149 (5GHz, 80MHz)", -45), net("Home", "6 (2GHz, 20MHz)", -62)], current={"_name": "Home-5G", "spairport_network_channel": "149 (5GHz, 80MHz)"}))
    assert out["current"] == "Home-5G" and out["current_ok"] is False and out["suggest"] == "Home"


def test_empty_result_says_so_in_one_plain_line():
    out = run(profiler([], status="spairport_status_connected"))
    assert out["ok"] is False and out["reason"] == ws.NOTHING


def test_wifi_off_says_so():
    out = run(json.dumps({"SPAirPortDataType": [{"spairport_airport_interfaces": [{"_name": "en1", "spairport_status_information": "spairport_status_off"}]}]}))
    assert out["ok"] is False and out["reason"] == ws.NO_RADIO


def test_hidden_names_mean_permission_denied_and_the_page_falls_back_to_typing():
    out = run(profiler([net("<redacted>", "6 (2GHz, 20MHz)", -50)], current={"_name": "<redacted>"}))
    assert out["ok"] is False and out["reason"] == ws.NO_PERMISSION and out["networks"] == []


def test_a_broken_tool_or_another_system_never_raises():
    assert ws.scan(lambda args: "not json", platform="darwin")["ok"] is False
    assert ws.scan(lambda args: (_ for _ in ()).throw(OSError("no tool")), platform="darwin")["reason"] == ws.NO_TOOL
    assert ws.scan(platform="linux")["reason"] == ws.NO_TOOL


def test_signal_bars():
    assert [ws.bars(x) for x in (-40, -60, -70, -80, -95)] == [4, 3, 2, 1, 0]


def test_the_ghz_line_is_the_one_the_page_shows():
    assert ws.ONLY_5GHZ == "This robot can only join 2.4 GHz networks."


def test_the_route_answers_with_the_scan_and_the_picker_is_in_the_sheet():
    from maipai_body import install_flash, settings_ui_p_installwiz, settings_ui_p_wifi

    service = install_flash.FlashService(source=lambda: None, scanner=lambda: {"ok": True, "networks": [], "current": "", "source": "computer"})
    status, body = service.handle("GET", "wifi", {})
    assert status == 200 and body["source"] == "computer"
    assert "wifiPicker(" in settings_ui_p_installwiz.JS  # the install wizard's Wi-Fi step uses the picker
    js = settings_ui_p_wifi.JS
    assert "Other network..." in js and "Refresh" in js and "This robot can only join 2.4 GHz networks." in js and "aria-checked" in js
    assert "disabled:!n.ok" in js  # a network the robot cannot join is not selectable
    assert "/api/stackchan/install/wifi" in js and "localStorage" not in js and "sessionStorage" not in js
