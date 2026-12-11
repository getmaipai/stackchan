"""The virtual unit's install-flow side: Improv serial frames and states, the draft provisioning record, the captive-portal probes.
Placement: host-side test. Upstream: none."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("prov", ROOT / "scripts" / "virtual-unit" / "provisioning.py")
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)


def run(dev, data):
    pk, rest = P.parse(dev.feed(data))
    assert rest == b""
    return pk


def test_checksum_and_a_known_frame():
    f = P.frame(P.T_STATE, bytes([P.S_AUTHORIZED]))
    assert f[:6] == b"IMPROV" and f[6:9] == bytes([1, 1, 1]) and f[9] == 2 and f[10] == sum(f[:10]) & 255
    assert P.parse(f) == ([(P.T_STATE, bytes([2]))], b"")


def test_a_bad_checksum_is_dropped_and_a_split_frame_is_kept():
    f = P.frame(P.T_STATE, b"\x02")
    assert P.parse(f[:-1] + bytes([(f[-1] + 1) & 255]))[0] == []
    a, rest = P.parse(f[:6])
    assert a == [] and P.parse(rest + f[6:])[0] == [(P.T_STATE, b"\x02")]


def test_happy_join_goes_through_provisioning_to_provisioned_with_a_redirect():
    d = P.ImprovDevice(join=lambda s, p: (s, p) == ("Home Wi-Fi", "correct horse"))
    pk = run(d, P.wifi_settings("Home Wi-Fi", "correct horse"))
    states = [b[0] for t, b in pk if t == P.T_STATE]
    assert states == [P.S_PROVISIONING, P.S_PROVISIONED]
    res = [b for t, b in pk if t == P.T_RESULT][0]
    assert P.result_strings(res) == ["http://stackchan-a1b2.local/"]
    assert P.record_ok(d.record) and d.record["ssid"] == "Home Wi-Fi" and d.record["via"] == "improv"


def test_wrong_password_reports_unable_to_connect_and_saves_nothing():
    d = P.ImprovDevice(join=lambda s, p: False)
    pk = run(d, P.wifi_settings("Home Wi-Fi", "nope"))
    assert (P.T_ERROR, bytes([P.E_UNABLE_TO_CONNECT])) in pk and d.record is None and d.state == P.S_AUTHORIZED


def test_a_unit_that_wants_a_tap_refuses_until_authorized():
    d = P.ImprovDevice(authorize=False)
    assert (P.T_ERROR, bytes([P.E_NOT_AUTHORIZED])) in run(d, P.wifi_settings("a", "b"))
    d.authorize()
    assert any(t == P.T_STATE and b == bytes([P.S_PROVISIONED]) for t, b in run(d, P.wifi_settings("a", "b")))


def test_bad_requests():
    d = P.ImprovDevice()
    assert (P.T_ERROR, bytes([P.E_UNKNOWN_RPC])) in run(d, P.rpc(0x7F, b""))
    assert (P.T_ERROR, bytes([P.E_INVALID_RPC])) in run(d, P.rpc(P.C_WIFI, b"\x05ab"))
    assert (P.T_ERROR, bytes([P.E_INVALID_RPC])) in run(d, P.wifi_settings("x" * 33, ""))
    assert (P.T_ERROR, bytes([P.E_INVALID_RPC])) in run(d, P.frame(P.T_STATE, b"\x01"))


def test_scan_info_and_identify():
    d = P.ImprovDevice(scan=["Home Wi-Fi", "Garage"])
    pk = run(d, P.rpc(P.C_SCAN, b""))
    names = [P.result_strings(b)[0] for t, b in pk if b[1]]
    assert names == ["Home Wi-Fi", "Garage"] and pk[-1][1] == bytes([P.C_SCAN, 0])
    info = P.result_strings(run(d, P.rpc(P.C_INFO, b""))[0][1])
    assert info[0] == "StackChan" and len(info) == 4
    run(d, P.rpc(P.C_IDENTIFY, b""))
    assert d.identified == 1


def test_every_captive_probe_gets_the_redirect():
    for probe in P.CAPTIVE_PROBES:
        assert P.portal_response(probe) == (302, "http://192.168.4.1/"), probe
    assert P.portal_response("/?lang=es")[0] == 200 and P.portal_response("/scan")[0] == 200


def test_probe_list_matches_the_portal_core_test():
    src = (ROOT / "host" / "tests" / "test_portal_core.py").read_text()
    for probe in P.CAPTIVE_PROBES:
        assert f'"{probe}"' in src, f"{probe} is not in test_portal_core.py CAPTIVE_PROBES"
