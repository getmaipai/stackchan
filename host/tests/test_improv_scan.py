"""The robot's own Wi-Fi scan over the cable (Improv serial): a fake Improv device with results, an empty list, error 0xFF, timeout and garbage; and the
rule that only the install flow opens the port, never the watch. Placement: host-side test."""
from __future__ import annotations

import types

from maipai_body import improv_scan as im
from maipai_body.install_flash import FlashService

ROBOT = {"path": "/dev/cu.usbmodem101", "description": "USB JTAG/serial debug unit", "vid": 0x303A, "pid": 0x1001, "serial": "02:00:5E:00:53:01"}


def result(command, *parts):
    data = b"".join(bytes([len(p.encode())]) + p.encode() for p in parts)
    return im.packet(im.T_RESULT, bytes([command, len(data)]) + data)


class FakeDevice:
    """Stands in for the serial port of an Improv device: answers a scan request with what the test queued."""

    def __init__(self, answers=None, noise=b""):
        self.written, self.closed, self.opened = [], False, 1
        self.answers = answers or {}
        self.out = noise

    def reset_input_buffer(self):
        pass

    def write(self, data):
        self.written.append(bytes(data))
        command = data[9]  # header 6, version 1, type 1, length 1, then the command id
        self.out += self.answers.get(command, b"")

    def read(self, size):
        chunk, self.out = self.out[:size], self.out[size:]
        return chunk

    def close(self):
        self.closed = True


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, seconds):
        self.t += seconds


def scan(device, **kw):
    clock = Clock()
    return im.scan_robot("/dev/x", open_port=lambda path: device, boot_wait=0, sleep=clock.sleep, clock=clock, **kw)


def test_the_request_is_a_valid_improv_packet():
    request = im.scan_request(im.CMD_SCAN_VENDOR)
    assert request[:6] == b"IMPROV" and request[6] == 1 and request[7] == im.T_COMMAND and request[8] == 2 and request[9:11] == bytes([0xF1, 0])
    assert request[-1] == sum(request[:-1]) & 0xFF


def test_networks_come_back_strongest_first_with_the_lock_and_bars():
    answer = result(0xF1, "Home", "-52", "wpa2", "6") + result(0xF1, "Cafe", "-70", "open", "1") + result(0xF1, "Garage", "-84", "wpa2_wpa3", "11") + result(0xF1)
    out = scan(FakeDevice({0xF1: answer}, noise=b"I (123) log line\r\n"))
    assert out["ok"] is True and out["source"] == "robot" and [n["ssid"] for n in out["networks"]] == ["Home", "Cafe", "Garage"]
    home, cafe, garage = out["networks"]
    assert home["secure"] is True and cafe["secure"] is False and home["bars"] == 4 and garage["bars"] == 1 and all(n["bands"] == ["2.4"] and n["ok"] for n in out["networks"])


def test_the_standard_request_is_the_fallback_when_the_vendor_one_is_refused():
    refused = im.packet(im.T_ERROR, bytes([2]))  # unknown RPC
    standard = result(0x04, "Home", "-60", "YES") + result(0x04, "Cafe", "-71", "NO") + result(0x04)
    device = FakeDevice({0xF1: refused, 0x04: standard})
    out = scan(device)
    assert out["ok"] is True and [(n["ssid"], n["secure"]) for n in out["networks"]] == [("Home", True), ("Cafe", False)]
    assert [w[9] for w in device.written] == [0xF1, 0x04]


def test_an_empty_list_says_so():
    out = scan(FakeDevice({0xF1: result(0xF1)}))
    assert out["ok"] is False and out["reason"] == im.NONE_FOUND


def test_an_error_packet_or_an_error_result_says_busy_and_never_raises():
    assert scan(FakeDevice({0xF1: im.packet(im.T_ERROR, bytes([0xFF]))}))["reason"] == im.BUSY
    assert scan(FakeDevice({0xF1: result(0xF1, "error", "The radio is busy.")}))["reason"] == im.BUSY


def test_no_answer_times_out_and_garbage_is_ignored():
    assert scan(FakeDevice({}), timeout=1)["reason"] == im.TIMED_OUT
    assert scan(FakeDevice({0xF1: b"\x00\x01garbage IMPROV\xff\xff"}), timeout=1)["reason"] == im.TIMED_OUT
    bad_sum = bytearray(result(0xF1, "Home", "-50", "wpa2", "6"))
    bad_sum[-1] ^= 0xFF
    assert scan(FakeDevice({0xF1: bytes(bad_sum)}), timeout=1)["reason"] == im.TIMED_OUT  # a packet with a wrong checksum is not believed


def test_the_port_is_closed_after_every_outcome_and_an_open_failure_is_plain():
    device = FakeDevice({0xF1: result(0xF1)})
    scan(device)
    assert device.closed is True
    failed = FakeDevice({})
    scan(failed, timeout=1)
    assert failed.closed is True
    out = im.scan_robot("/dev/x", open_port=lambda path: (_ for _ in ()).throw(OSError("busy")), boot_wait=0)
    assert out["ok"] is False and out["reason"] == im.OPEN_FAILED


def test_names_are_never_logged(caplog):
    caplog.set_level(0)
    scan(FakeDevice({0xF1: result(0xF1, "SecretHomeNet", "-50", "wpa2", "6") + result(0xF1)}))
    assert "SecretHomeNet" not in caplog.text


def service(**kw):
    return FlashService(source=lambda: None, lister=lambda: [ROBOT], **kw)


def test_the_route_asks_the_robot_only_when_the_flag_is_on_and_picks_the_robot_port():
    seen = []
    fake = lambda port: seen.append(port) or {"ok": True, "source": "robot", "networks": [], "current": ""}  # noqa: E731
    status, body = service(robot_scanner=fake, robot_scan=True).handle("POST", "wifi-robot", {})
    assert status == 200 and body["source"] == "robot" and seen == [ROBOT["path"]]
    seen.clear()
    status, body = service(robot_scanner=fake, robot_scan=False).handle("POST", "wifi-robot", {})
    assert body["ok"] is False and seen == []  # switched off: nothing is opened
    other = FlashService(source=lambda: None, lister=lambda: [], robot_scanner=fake, robot_scan=True)
    assert other.handle("POST", "wifi-robot", {})[1]["reason"].startswith("No robot is on the cable") and seen == []


def test_the_real_scanner_is_refused_while_tests_run():
    out = FlashService(source=lambda: None, lister=lambda: [ROBOT], robot_scan=True).handle("POST", "wifi-robot", {})[1]
    assert out["ok"] is False  # hardware_allowed() is False under pytest: the real port is never opened


def test_the_watch_still_never_opens_the_port(monkeypatch):
    opens = []
    monkeypatch.setitem(__import__("sys").modules, "serial", types.SimpleNamespace(Serial=lambda *a, **k: opens.append(a), SerialException=OSError))
    svc = service(robot_scanner=lambda port: opens.append(port) or {}, robot_scan=True)
    for _ in range(10):
        svc.watch()
    svc.handle("GET", "ports", {})
    svc.handle("GET", "wifi", {})
    assert opens == []  # only the explicit install-flow call (POST wifi-robot) can open the port


def test_the_picker_asks_the_robot_only_in_the_install_wizard_after_the_computers_own_scan_failed():
    from maipai_body import settings_ui_p_installwiz, settings_ui_p_wifi

    js = settings_ui_p_wifi.JS
    assert js.index("/api/stackchan/install/wifi'") < js.index("/api/stackchan/install/wifi-robot")  # the computer's scan comes first
    assert "if(!data.ok&&opt.robot)" in js and "Asking your robot to look for Wi-Fi networks (about 10 seconds)" in js
    assert "wifiPicker(ssidF.inp,{robot:true})" in settings_ui_p_installwiz.JS


def test_the_answer_says_how_long_the_robot_took():
    clock = Clock()
    out = im.scan_robot("/dev/x", open_port=lambda path: FakeDevice({0xF1: result(0xF1, "Home", "-50", "wpa2", "6") + result(0xF1)}), boot_wait=2.5, sleep=clock.sleep, clock=clock)
    assert out["ok"] is True and 2.5 <= out["seconds"] < 4  # the boot wait plus the read; the page says "about 10 seconds" to be safe


# ---- the adoption announcement: vendor request 0xF2 before the flash (firmware SF164, build b159) ----


def announce(device, **kw):
    clock = Clock()
    return im.announce_adopting("/dev/x", open_port=lambda path: device, boot_wait=0, sleep=clock.sleep, clock=clock, **kw)


def test_the_announcement_is_the_vendor_request_0xf2_and_the_robot_answering_means_adopting():
    device = FakeDevice({0xF2: result(0xF2, "adopting")})
    assert announce(device) == "adopting"
    assert device.written == [im.scan_request(im.CMD_ADOPTING)] and device.written[0][9:11] == bytes([0xF2, 0]) and device.closed


def test_an_old_robot_that_does_not_know_the_request_is_ignored():
    device = FakeDevice({0xF2: im.packet(im.T_ERROR, bytes([2]))})
    assert announce(device) == "old_firmware" and device.closed


def test_another_error_a_silent_robot_and_a_port_that_will_not_open_never_raise():
    assert announce(FakeDevice({0xF2: im.packet(im.T_ERROR, bytes([3]))})) == "refused"
    assert announce(FakeDevice()) == "no_answer"
    assert announce(FakeDevice(noise=b"boot log line\r\nE (123) wifi: nope\r\n")) == "no_answer"

    def broken(path):
        raise OSError("busy")

    assert im.announce_adopting("/dev/x", open_port=broken, boot_wait=0) == "open_failed"
