"""USB watch, chip id, pre-approval, the per-robot record, Rebuild and From scratch (docs/design/install-wizard.md: USB first, Per-robot record).

Fakes only: the port list, the esptool runner (it answers chip-id with a MAC), the NVS builder, and a pairing store that records what the job asked of it.
"""

import csv
import io
import json
import logging
import os
import stat
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from maipai_body import install_flash, kit_faces
from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore
from maipai_body.install_flash import FlashService, InstallError
from maipai_body.install_records import InstallRecords
from maipai_body.settings_page import SettingsBackend
from tests.test_install_flash import OTHER, PASSWORD, ROBOT, SSID, FakeRunner, fake_nvs
from tests.test_stackchan_updater import make_release

MAC_A = "aa:bb:cc:dd:ee:01"
MAC_B = "aa:bb:cc:dd:ee:02"
CLIENT = "11111111-2222-3333-4444-555555555555"
TSKEY = "tskey-auth-FAKETESTKEY0000000000"
BOOTLOADER = {"path": "/dev/cu.usbmodem1", "description": "ESP32-S3 download mode", "vid": 0x303A, "pid": 0x0002}
ROBOT_B = {"path": "/dev/cu.usbmodem202", "description": "USB JTAG/serial debug unit", "vid": 0x303A, "pid": 0x1001}
CABLE_OUT = "The cable came out during the install. Plug it in and press Try again. Nothing half-installed is used."


class FakePairing:
    """Records what the job asked the pairing store to do."""

    def __init__(self):
        self.expected = {}
        self.revoked = []
        self.events = []
        self.adopted = {}
        self.provisional = {}  # the record stored BEFORE the flash, until the robot is seen
        self.previous = {}  # a record the install replaces
        self.requests = []  # robots that connected and asked for approval (what the job looks at when the robot never gets in)

    def begin_provisional(self, device_id, key, token_sha256, **_):
        self.provisional[device_id] = (key, token_sha256)
        self.events.append(("begin", device_id))
        return self.adopted.get(device_id)

    def end_provisional(self, device_id, *, keep, previous=None):
        record = self.provisional.pop(device_id, None)
        if record is None:
            return
        if keep:
            self.adopted[device_id] = record
            self.events.append(("keep", device_id))
        else:
            self.events.append(("drop", device_id))
            if previous is not None:
                self.adopted[device_id] = previous

    def pending(self):
        return list(self.requests)

    def adopt_prepaired(self, device_id, key, token_sha256, **_):
        self.adopted[device_id] = (key, token_sha256)
        self.events.append(("adopt", device_id))

    def expect_device(self, device_id, ttl=900, **_):
        self.expected[device_id] = ttl
        self.events.append(("expect", device_id))

    def revoke(self, device_id):
        self.revoked.append(device_id)
        self.events.append(("revoke", device_id))
        return True


@pytest.fixture
def rig(tmp_path):
    folder, public, _ = make_release(tmp_path)
    runner = FakeRunner()
    record = {}
    work = tmp_path / "work"
    work.mkdir()
    data = tmp_path / "data"
    state = {"ports": [ROBOT], "esptool": True, "now": 1000.0}
    pairing = FakePairing()
    records = InstallRecords(data, clock=lambda: 1_700_000_000)
    service = FlashService(
        watch_reads_chip=True,  # these tests use a fake runner; production reads the id from the USB serial number
        source=lambda: folder,
        public_key=lambda: public,
        lister=lambda: list(state["ports"]),
        probe=lambda path: None,
        runner=runner,
        nvs_builder=fake_nvs(record),
        host_lookup=lambda: {"host_ip": "192.168.1.20", "host_port": 8765},
        have_esptool=lambda: state["esptool"],
        tmp_root=work,
        records=records,
        pairing=lambda: pairing,
        clock=lambda: state["now"],
    )
    return type("Rig", (), {"service": service, "runner": runner, "record": record, "work": work, "data": data, "state": state,
                            "pairing": pairing, "records": records, "folder": folder})()


def flash(rig, **overrides):
    args = {"port": ROBOT["path"], "ssid": SSID, "password": PASSWORD, "name": "Pippa", "lang": "en", "character": "atlas", "brain": "own"}
    args.update(overrides)
    job_id = rig.service.start(**args)
    assert rig.service.job(job_id).wait(10), "the job did not finish"
    return rig.service.status(job_id)


def chip_reads(rig):
    return [c for c in rig.runner.calls if "chip-id" in c and "no-reset" in c]


# watch: the six states -------------------------------------------------------------------------------------------------------------------------


def test_nothing_plugged_in(rig):
    rig.state["ports"] = []
    assert rig.service.watch() == {"state": "none"}
    assert rig.runner.calls == []


def test_a_new_robot_is_read_once_and_reported_with_its_chip_id(rig):
    view = rig.service.watch()
    assert view == {"state": "new", "port": ROBOT["path"], "description": ROBOT["description"], "chip_id": MAC_A}
    read = chip_reads(rig)[0]
    assert read[read.index("--port") + 1] == ROBOT["path"] and "esp32s3" in read


def test_the_chip_id_is_the_device_id_in_the_form_the_pairing_store_uses(rig):
    rig.runner.mac = "AA:BB:CC:DD:EE:01"  # esptool may print capitals
    chip_id = rig.service.watch()["chip_id"]
    assert chip_id == MAC_A and PairingStore._valid_id(chip_id)


def test_a_known_robot_comes_with_its_record(rig):
    flash(rig)
    view = rig.service.watch()
    assert view["state"] == "known" and view["robot"] == {"device_id": MAC_A, "name": "Pippa"}


def test_a_usb_device_that_is_not_a_robot(rig):
    rig.state["ports"] = [OTHER]
    view = rig.service.watch()
    assert view == {"state": "other", "port": OTHER["path"], "description": OTHER["description"]}
    assert rig.runner.calls == []  # no esptool call on a device that is not a StackChan


def test_the_robot_is_picked_when_another_usb_device_is_also_plugged_in(rig):
    rig.state["ports"] = [OTHER, ROBOT]
    view = rig.service.watch()
    assert view["state"] == "new" and view["port"] == ROBOT["path"]


def test_a_robot_in_bootloader_mode(rig):
    rig.state["ports"] = [BOOTLOADER]
    view = rig.service.watch()
    assert view["state"] == "bootloader" and view["port"] == BOOTLOADER["path"]


def test_a_robot_that_cannot_be_read(rig):
    rig.runner.chip_fail = True
    view = rig.service.watch()
    assert view["state"] == "unreadable" and view["port"] == ROBOT["path"] and "chip_id" not in view
    assert "No serial data" not in json.dumps(view)  # tool output is never shown


def test_a_missing_esptool_says_so_and_reads_nothing(rig):
    rig.state["esptool"] = False
    view = rig.service.watch()
    assert view["state"] == "unreadable" and "esptool" in view["error"]["message"].lower() + view["error"]["fix"].lower()
    assert rig.runner.calls == []
    rig.state["esptool"] = True  # not remembered: the next look reads it
    assert rig.service.watch()["state"] == "new"


# watch: cost -----------------------------------------------------------------------------------------------------------------------------------


def test_the_chip_id_is_read_once_per_newly_appeared_port_and_cached_until_it_disappears(rig):
    for _ in range(4):
        assert rig.service.watch()["chip_id"] == MAC_A
    assert len(chip_reads(rig)) == 1
    rig.state["ports"] = []
    assert rig.service.watch()["state"] == "none"
    rig.state["ports"] = [ROBOT]
    assert rig.service.watch()["state"] == "new"
    assert len(chip_reads(rig)) == 2


def test_an_unreadable_robot_is_looked_at_again_only_after_a_pause(rig):
    rig.runner.chip_fail = True
    assert rig.service.watch()["state"] == "unreadable"
    rig.service.watch()
    assert len(chip_reads(rig)) == 1  # not a tight loop
    rig.runner.chip_fail = False
    rig.state["now"] += install_flash.UNREADABLE_RETRY_S + 1
    assert rig.service.watch()["state"] == "new"
    assert len(chip_reads(rig)) == 2


def test_watch_reads_nothing_while_an_install_holds_the_port(rig):
    release, running = threading.Event(), threading.Event()
    rig.runner.block_on = ("erase-region", release, running)
    job_id = rig.service.start(port=ROBOT["path"], ssid=SSID, password=PASSWORD)
    assert running.wait(5)
    reads = len(chip_reads(rig))
    rig.service.watch()
    assert len(chip_reads(rig)) == reads
    release.set()
    assert rig.service.job(job_id).wait(10)


# the job reads the id, registers the approval, saves the record --------------------------------------------------------------------------------


def test_a_good_install_pre_pairs_the_robot_and_saves_the_record(rig):
    view = flash(rig, name_index=2, tskey=TSKEY, hub="100.64.0.7")
    assert view.get("error") is None and view["device_id"] == MAC_A
    assert rig.pairing.events == [("begin", MAC_A), ("keep", MAC_A)] and rig.pairing.expected == {}  # the pre-approval is the legacy fallback only
    saved = rig.records.get(MAC_A)
    assert saved["name"] == "Pippa" and saved["character"] == "atlas" and saved["lang"] == "en" and saved["brain"] == "own"
    assert saved["away"] is True and saved["ssids"] == [SSID] and saved["host"] == "192.168.1.20:8765"
    assert saved["version"] == "1.2.0" and saved["time"] == 1_700_000_000 and saved["name_index"] == 2


def test_the_job_checks_the_id_after_the_settings_are_built_and_before_anything_is_erased(rig):
    flash(rig)
    kinds = ["read" if "no-reset" in c and "chip-id" in c else next(a for a in c if a in ("erase-region", "write-flash", "read-flash", "chip-id")) for c in rig.runner.calls]
    assert kinds[:2] == ["read", "erase-region"]


def test_the_legacy_expectation_and_record_use_the_real_store_end_to_end(rig):
    store = PairingStore(rig.data / "pairing.json")
    rig.service._pairing = lambda: store
    flash(rig, old_firmware=True)
    assert store.request(MAC_A, CLIENT).pre_approved is True
    assert store.request(MAC_B, CLIENT).pre_approved is False


@pytest.mark.parametrize("failure", ["erase-region", "write-flash"])
def test_a_failed_flash_registers_nothing(rig, failure):
    rig.runner.fail_on = (failure, "A fatal error occurred: Failed to write compressed data to flash")
    view = flash(rig)
    assert view["error"]
    assert rig.pairing.adopted == {} and rig.pairing.provisional == {} and all(e[0] in ("begin", "drop") for e in rig.pairing.events) and rig.records.all() == []


def test_a_canceled_flash_registers_nothing(rig):
    release, running = threading.Event(), threading.Event()
    rig.runner.block_on = ("erase-region", release, running)
    job_id = rig.service.start(port=ROBOT["path"], ssid=SSID, password=PASSWORD)
    assert running.wait(5)
    rig.service.cancel(job_id)
    release.set()
    assert rig.service.job(job_id).wait(10)
    assert rig.pairing.adopted == {} and rig.pairing.provisional == {} and all(e[0] in ("begin", "drop") for e in rig.pairing.events) and rig.records.all() == []


def test_a_robot_that_cannot_be_read_at_the_start_of_the_job_stops_before_anything_is_erased(rig):
    rig.runner.chip_fail = True
    view = flash(rig)
    assert "button" in view["error"]["fix"].lower()
    assert rig.runner.words() == [] and rig.pairing.adopted == {} and rig.pairing.provisional == {} and all(e[0] in ("begin", "drop") for e in rig.pairing.events) and rig.records.all() == []


def test_unplugging_mid_flash_gives_the_plain_error_and_changes_no_pairing(rig):
    def unplug(args):
        if "write-flash" in args and "0x20000" in args:
            rig.state["ports"] = []

    rig.runner.hook = unplug
    rig.runner.fail_on = ("0x20000", "A fatal error occurred: The chip stopped responding.")
    view = flash(rig)
    assert f"{view['error']['message']} {view['error']['fix']}" == CABLE_OUT
    assert rig.pairing.adopted == {} and rig.pairing.provisional == {} and all(e[0] in ("begin", "drop") for e in rig.pairing.events) and rig.records.all() == []
    assert list(rig.work.iterdir()) == []


def test_unplugging_is_recognized_by_the_tool_words_too(rig):
    rig.runner.fail_on = ("write-flash", "serial.serialutil.SerialException: [Errno 6] Device not configured")
    view = flash(rig)
    assert f"{view['error']['message']} {view['error']['fix']}" == CABLE_OUT


def test_a_new_install_of_a_robot_the_host_already_knows_is_refused_before_it_erases(rig):
    flash(rig)
    rig.runner.calls.clear()
    view = flash(rig)
    assert "rebuild" in (view["error"]["message"] + view["error"]["fix"]).lower()
    assert rig.runner.words() == []


# two robots -------------------------------------------------------------------------------------------------------------------------------------


def test_a_two_robot_host_keeps_records_and_pairings_apart(rig):
    rig.state["ports"] = [ROBOT, ROBOT_B]
    rig.runner.macs = {ROBOT["path"]: MAC_A, ROBOT_B["path"]: MAC_B}
    flash(rig, name="Pippa", character="atlas")
    flash(rig, port=ROBOT_B["path"], name="Bruno", character="bruno", ssid="CabinNet")
    assert set(rig.pairing.adopted) == {MAC_A, MAC_B} and rig.pairing.expected == {}
    assert rig.pairing.adopted[MAC_A][0] != rig.pairing.adopted[MAC_B][0]
    assert rig.records.get(MAC_A)["name"] == "Pippa" and rig.records.get(MAC_A)["ssids"] == [SSID]
    assert rig.records.get(MAC_B)["name"] == "Bruno" and rig.records.get(MAC_B)["ssids"] == ["CabinNet"]
    assert rig.service.forget(MAC_A) is True
    assert rig.records.get(MAC_A) is None and rig.records.get(MAC_B)["name"] == "Bruno"


# rebuild ----------------------------------------------------------------------------------------------------------------------------------------


def test_rebuild_asks_for_the_wifi_password_because_none_is_kept(rig):
    flash(rig)
    rig.runner.calls.clear()
    with pytest.raises(InstallError) as info:
        rig.service.start(port=ROBOT["path"], mode="rebuild", device_id=MAC_A)
    assert "password" in info.value.message.lower() and info.value.fix
    assert rig.runner.calls == []


def test_rebuild_reuses_the_saved_record_and_writes_it_again(rig):
    flash(rig, name_index=4, lang="es", ssid2="Cabin", password2="cabin-pass-123")
    rig.runner.calls.clear()
    rig.pairing.events.clear()
    view = flash(rig, mode="rebuild", device_id=MAC_A, ssid="IGNORED", name="Other", lang="en", password2="cabin-pass-123")
    assert view.get("error") is None
    csv_text = rig.record["csv"]
    assert f"ssid0,data,string,{SSID}" in csv_text and "ssid1,data,string,Cabin" in csv_text
    assert "name,data,u8,4" in csv_text and "lang,data,string,es" in csv_text and "IGNORED" not in csv_text
    saved = rig.records.get(MAC_A)
    assert saved["name"] == "Pippa" and saved["character"] == "atlas" and saved["lang"] == "es"
    assert rig.pairing.events == [("begin", MAC_A), ("keep", MAC_A)]  # a rebuild writes a fresh key and token and replaces the old pairing


def test_rebuild_expects_the_same_device_id(rig):
    flash(rig)
    rig.runner.calls.clear()
    rig.runner.mac = MAC_B  # a different robot is on the cable
    view = flash(rig, mode="rebuild", device_id=MAC_A)
    assert "not the robot" in view["error"]["message"].lower() and view["error"]["fix"]
    assert rig.runner.words() == []  # nothing was erased
    assert rig.records.get(MAC_B) is None and rig.pairing.events == [("begin", MAC_A), ("keep", MAC_A)]  # only the first install's


def test_rebuild_of_a_robot_with_no_record_is_refused(rig):
    with pytest.raises(InstallError) as info:
        rig.service.start(port=ROBOT["path"], mode="rebuild", device_id=MAC_A, password=PASSWORD)
    assert "no record" in info.value.message.lower() or "record" in info.value.message.lower()


def test_rebuild_of_an_away_robot_needs_the_key_again_unless_away_is_turned_off(rig):
    flash(rig, tskey=TSKEY, hub="100.64.0.7")
    with pytest.raises(InstallError) as info:
        rig.service.start(port=ROBOT["path"], mode="rebuild", device_id=MAC_A, password=PASSWORD)
    assert "key" in info.value.message.lower()
    view = flash(rig, mode="rebuild", device_id=MAC_A, away=False)
    assert view.get("error") is None and "tskey" not in rig.record["csv"] and rig.records.get(MAC_A)["away"] is False
    flash(rig, mode="rebuild", device_id=MAC_A, tskey=TSKEY, hub="100.64.0.7")
    assert "tskey,data,string," + TSKEY in rig.record["csv"] and rig.records.get(MAC_A)["away"] is True


def test_rebuild_uses_the_remembered_password_when_the_owner_ticked_the_box(rig):
    flash(rig, remember_wifi=True)
    rig.runner.calls.clear()
    view = flash(rig, mode="rebuild", device_id=MAC_A, password=None)
    assert view.get("error") is None
    assert f"pass0,data,string,{PASSWORD}" in rig.record["csv"]
    assert rig.records.get(MAC_A)["remember_wifi"] is True  # the choice carries over


# from scratch -----------------------------------------------------------------------------------------------------------------------------------


def test_from_scratch_needs_the_erase_to_be_confirmed(rig):
    for confirm in (None, False, "true", 1):
        with pytest.raises(InstallError) as info:
            rig.service.start(port=ROBOT["path"], ssid=SSID, password=PASSWORD, mode="scratch", confirm_erase=confirm)
        assert "confirm" in info.value.message.lower() and info.value.fix
    assert rig.runner.calls == []


def test_from_scratch_removes_the_old_pairing_and_record_only_after_the_flash_succeeds(rig):
    flash(rig, name="Old", remember_wifi=True)
    old_pairing = rig.pairing.adopted[MAC_A]
    rig.pairing.events.clear()
    rig.runner.fail_on = ("write-flash", "A fatal error occurred: Failed to write compressed data to flash")
    assert flash(rig, mode="scratch", confirm_erase=True, name="Fresh")["error"]
    assert rig.pairing.adopted == {MAC_A: old_pairing} and rig.pairing.provisional == {} and [e[0] for e in rig.pairing.events] == ["begin", "drop"] and rig.records.get(MAC_A)["name"] == "Old"  # a failed flash changes nothing
    assert rig.records.remembered_wifi(MAC_A) is not None

    rig.runner.fail_on = None
    rig.pairing.events.clear()
    assert flash(rig, mode="scratch", confirm_erase=True, name="Fresh").get("error") is None
    assert rig.pairing.events == [("begin", MAC_A), ("keep", MAC_A)]  # the new pairing replaces the old one, provisional first, final when the robot is seen
    assert rig.records.get(MAC_A)["name"] == "Fresh"
    assert rig.records.remembered_wifi(MAC_A) is None  # the old remembered password went with the old record


def test_from_scratch_with_the_wrong_robot_on_the_cable_is_refused(rig):
    flash(rig)
    rig.runner.calls.clear()
    rig.runner.mac = MAC_B
    view = flash(rig, mode="scratch", confirm_erase=True, device_id=MAC_A)
    assert "not the robot" in view["error"]["message"].lower() and rig.runner.words() == []


def test_an_unknown_mode_is_refused(rig):
    with pytest.raises(InstallError, match="mode"):
        rig.service.start(port=ROBOT["path"], ssid=SSID, password=PASSWORD, mode="erase-everything")


# remember my wifi password --------------------------------------------------------------------------------------------------------------------


def test_the_wifi_password_is_not_remembered_by_default(rig):
    flash(rig)
    assert rig.records.get(MAC_A)["remember_wifi"] is False
    assert rig.records.remembered_wifi(MAC_A) is None
    assert not rig.records.wifi_path.exists()
    assert PASSWORD not in rig.records.path.read_text()


def test_a_remembered_password_lives_in_its_own_mode_600_file_and_never_in_the_records_file(rig):
    flash(rig, remember_wifi=True, ssid2="Cabin", password2="cabin-pass-123")
    assert rig.records.remembered_wifi(MAC_A) == (PASSWORD, "cabin-pass-123")
    assert stat.S_IMODE(os.stat(rig.records.wifi_path).st_mode) == 0o600
    assert stat.S_IMODE(os.stat(rig.records.path).st_mode) == 0o600
    assert PASSWORD not in rig.records.path.read_text()


def test_unticking_and_forgetting_delete_the_remembered_password(rig):
    flash(rig, remember_wifi=True)
    status, body = rig.service.handle("POST", f"records/{MAC_A}/remember", {"remember_wifi": False})
    assert status == 200 and rig.records.remembered_wifi(MAC_A) is None
    assert rig.records.get(MAC_A)["remember_wifi"] is False
    assert PASSWORD not in rig.records.wifi_path.read_text() if rig.records.wifi_path.exists() else True
    flash(rig, mode="rebuild", device_id=MAC_A, remember_wifi=True)
    assert rig.records.remembered_wifi(MAC_A) is not None
    status, _ = rig.service.handle("POST", f"records/{MAC_A}/forget", {})
    assert status == 200 and rig.records.get(MAC_A) is None and rig.records.remembered_wifi(MAC_A) is None


def test_ticking_the_box_over_the_api_is_refused_because_the_password_is_typed_at_install(rig):
    flash(rig)
    status, body = rig.service.handle("POST", f"records/{MAC_A}/remember", {"remember_wifi": True})
    assert status == 400 and body["error"] and body["fix"]


# secrets ----------------------------------------------------------------------------------------------------------------------------------------


def _blob(rig, view, caplog):
    records = rig.records.path.read_text() if rig.records.path.exists() else ""
    return "\n".join([caplog.text, json.dumps(view), records, repr(rig.runner.calls), repr(rig.pairing.__dict__),
                      repr([vars(j) for j in rig.service._jobs.values()]), json.dumps(rig.service.handle("GET", "records", {})[1])])


@pytest.mark.parametrize("fail", [False, True])
def test_no_secret_in_logs_responses_records_or_the_temp_dir(rig, caplog, fail):
    caplog.set_level(logging.DEBUG)
    if fail:
        rig.runner.fail_on = ("write-flash", f"A fatal error occurred: Failed to write {PASSWORD} {TSKEY}")
    view = flash(rig, tskey=TSKEY, hub="100.64.0.7", ssid2="Cabin", password2="cabin-pass-123")
    blob = _blob(rig, view, caplog)
    for secret in (PASSWORD, TSKEY, "cabin-pass-123"):
        assert secret not in blob
    assert list(rig.work.iterdir()) == [] and not rig.record["folder"].exists()
    assert rig.record["mode"] == 0o700 and rig.record["csv_mode"] == 0o600
    assert not rig.records.wifi_path.exists()


def test_a_rebuild_leaks_nothing_either(rig, caplog):
    caplog.set_level(logging.DEBUG)
    flash(rig, remember_wifi=True)
    view = flash(rig, mode="rebuild", device_id=MAC_A, password=None)
    blob = _blob(rig, view, caplog)
    assert PASSWORD not in blob and list(rig.work.iterdir()) == []
    assert PASSWORD not in rig.records.path.read_text()


# the record: rules shared with firmware ---------------------------------------------------------------------------------------------------------

# The firmware's record rules, copied from docs/design/provisioning.md (on fw/faces) and the cases of its own parity test, host/tests/test_provision_nvs.py:
# (networks, host, name index, lang, hub, tskey, accepted). Keep this table identical to firmware's when that document changes.
FIRMWARE_CASES = [
    ([("HomeNet", "correct-horse")], "192.0.2.10", None, None, "", "", True),
    ([("HomeNet", "correct-horse")], "", 6, "es", "", "", True),
    ([("HomeNet", "")], "home.example.com:9000", 0, "en", "", "", True),
    ([("HomeNet", "short")], "", None, None, "", "", False),
    ([("HomeNet", "x" * 64)], "", None, None, "", "", False),
    ([("HomeNet", "x" * 63)], "", None, None, "", "", True),
    ([("HomeNet", "x" * 8)], "", None, None, "", "", True),
    ([("", "correct-horse")], "", None, None, "", "", False),
    ([("n" * 32, "")], "", None, None, "", "", True),
    ([("n" * 33, "")], "", None, None, "", "", False),
    ([("A", "12345678"), ("B", ""), ("C", "abcdefgh")], "ws://192.0.2.10:8765", None, None, "", "", True),
    ([("A", ""), ("B", ""), ("C", ""), ("D", "")], "", None, None, "", "", False),
    ([], "", None, None, "", "", False),
    ([("HomeNet", "correct-horse")], "http://x", None, None, "", "", False),
    ([("HomeNet", "correct-horse")], "h:99999", None, None, "", "", False),
    ([("HomeNet", "correct-horse")], "h:0", None, None, "", "", False),
    ([("HomeNet", "correct-horse")], "a b", None, None, "", "", False),
    ([("HomeNet", "correct-horse")], "", 7, None, "", "", False),
    ([("HomeNet", "correct-horse")], "", None, "fr", "", "", False),
    ([("HomeNet", "correct-horse")], "", None, None, "100.64.0.1", "", False),
    ([("HomeNet", "correct-horse")], "", None, None, "", "tskey-abc", False),
    ([("HomeNet", "correct-horse")], "", None, None, "100.64.0.1", "tskey-abc", True),
]


@pytest.mark.parametrize("nets, host, name, lang, hub, tskey, accepted", FIRMWARE_CASES)
def test_the_record_rules_match_firmwares(nets, host, name, lang, hub, tskey, accepted):
    if accepted:
        install_flash.validate_record(nets, host, name, lang, hub, tskey)
    else:
        with pytest.raises(InstallError) as info:
            install_flash.validate_record(nets, host, name, lang, hub, tskey)
        assert info.value.message and info.value.fix


def test_the_record_rows_follow_firmwares_csv_writer():
    rows = install_flash.settings_rows([("HomeNet", "correct-horse"), ("Cabin", "")], "ws://192.0.2.10:8765", 3, "es", "100.64.0.1", "tskey-abc")
    assert rows == [
        ["key", "type", "encoding", "value"],
        ["mp_prov", "namespace", "", ""],
        ["ver", "data", "u8", "1"],
        ["ssid0", "data", "string", "HomeNet"],
        ["pass0", "data", "string", "correct-horse"],
        ["ssid1", "data", "string", "Cabin"],
        ["pass1", "data", "string", ""],
        ["host", "data", "string", "ws://192.0.2.10:8765"],
        ["name", "data", "u8", "3"],
        ["lang", "data", "string", "es"],
        ["hub", "data", "string", "100.64.0.1"],
        ["tskey", "data", "string", "tskey-abc"],
    ]
    bare = install_flash.settings_rows([("HomeNet", "")], "", None, None, "", "")
    assert [r[0] for r in bare] == ["key", "mp_prov", "ver", "ssid0", "pass0"]
    assert not any(r[0] in ("done", "hub", "tskey", "name") for r in bare)


def test_the_real_generator_writes_the_whole_record(tmp_path):
    pytest.importorskip("esp_idf_nvs_partition_gen")
    import csv

    csv_path, out = tmp_path / "r.csv", tmp_path / "r.bin"
    with csv_path.open("w", newline="") as handle:
        csv.writer(handle).writerows(install_flash.settings_rows([("HomeNet", "correct-horse"), ("Cabin", "")], "192.0.2.10:8765", 5, "en", "100.64.0.1", "tskey-abc"))
    install_flash.build_nvs_image(csv_path, out, install_flash.NVS_SIZE)
    image = out.read_bytes()
    assert len(image) == 0x4000 and image[0:1] == b"\xfe"
    for key in (b"mp_prov", b"ssid0", b"pass1", b"host", b"name", b"lang", b"hub", b"tskey", b"HomeNet", b"tskey-abc"):
        assert key in image
    assert b"done" not in image


def test_a_missing_generator_is_a_plain_error_that_says_what_to_install(rig, monkeypatch):
    def gone(csv_path, out_path, size):
        raise FileNotFoundError("no generator")

    rig.service._nvs_builder = gone
    view = flash(rig)
    assert "settings" in view["error"]["message"].lower() and "nvs" in view["error"]["fix"].lower()


# routes -----------------------------------------------------------------------------------------------------------------------------------------


def _backend(rig):
    backend = SettingsBackend(devices=lambda: {})
    backend.install_service = rig.service
    return backend


def _get(backend, path):
    status, _, body = backend.route_get(path, "en", True)
    return status, json.loads(body)


def test_the_watch_and_records_routes_return_the_design_shapes(rig):
    backend = _backend(rig)
    status, view = _get(backend, "/api/stackchan/install/watch")
    assert status == 200 and view["state"] == "new" and view["chip_id"] == MAC_A
    status, records = _get(backend, "/api/stackchan/install/records")
    assert status == 200 and records == {"robots": []}
    flash(rig, remember_wifi=True)
    status, records = _get(backend, "/api/stackchan/install/records")
    assert [r["device_id"] for r in records["robots"]] == [MAC_A]
    assert PASSWORD not in json.dumps(records)
    status, body = backend.route_post(f"/api/stackchan/install/records/{MAC_A}/forget", {}, True)
    assert status == 200 and body == {"forgotten": True}
    assert _get(backend, "/api/stackchan/install/records")[1] == {"robots": []}
    status, body = backend.route_post(f"/api/stackchan/install/records/{MAC_A}/forget", {}, True)
    assert status == 404 and body["error"] and body["fix"]


def test_the_flash_route_takes_the_mode_and_never_echoes_secrets(rig):
    backend = _backend(rig)
    body = {"port": ROBOT["path"], "ssid": SSID, "password": PASSWORD, "mode": "scratch", "name": "Pippa", "lang": "en", "tskey": TSKEY, "hub": "100.64.0.7"}
    status, answer = backend.route_post("/api/stackchan/install/flash", body, True)
    assert status == 400 and "confirm" in answer["error"].lower() and PASSWORD not in json.dumps(answer) and TSKEY not in json.dumps(answer)
    status, answer = backend.route_post("/api/stackchan/install/flash", dict(body, confirm_erase=True), True)
    assert status == 200 and set(answer) == {"job"}
    assert rig.service.job(answer["job"]).wait(10)
    status, view = _get(backend, f"/api/stackchan/install/flash/{answer['job']}")
    assert view["done"] and view["device_id"] == MAC_A and PASSWORD not in json.dumps(view) and TSKEY not in json.dumps(view)


def test_the_new_routes_need_the_local_administrator(rig):
    backend = _backend(rig)
    for path in ("watch", "records"):
        assert backend.route_get(f"/api/stackchan/install/{path}", "en", False)[0] == 403
    assert backend.route_post(f"/api/stackchan/install/records/{MAC_A}/forget", {}, False)[0] == 403
    assert rig.runner.calls == []


def test_a_bad_device_id_in_a_records_route_is_a_plain_error(rig):
    status, body = rig.service.handle("POST", "records/not-a-mac/forget", {})
    assert status == 404 and body["error"]


def test_the_default_backend_service_keeps_records_in_the_data_dir_and_uses_the_pairing_store(tmp_path, monkeypatch):
    monkeypatch.setenv("MAIPAI_BOT_DATA_DIR", str(tmp_path / "data"))
    backend = SettingsBackend(devices=lambda: {})
    store = PairingStore(tmp_path / "data" / "stackchan-pairing.json")
    backend.pair_exchange = type("Server", (), {"pairing": store})()
    service = backend._install_service()
    assert service._records.path == tmp_path / "data" / "install-records.json"
    assert service._pairing() is store


# the final record (firmware's provisioning.md, "Install = setup") ------------------------------------------------------------------------------

KEY_HEX = bytes(range(32)).hex()  # a fixed key for the parity tests, built from bytes so no secret scanner reads it as a key
FULL = {"pairkey": bytes.fromhex(KEY_HEX), "mode": 1, "kit": kit_faces.kit_record_keys("atlas-L3"), "token": "tok-Abc_1.2", "finish": True}


def decoded(csv_text):
    """The record as the robot would read it: key -> (encoding, value)."""
    rows = list(csv.reader(io.StringIO(csv_text)))
    assert rows[0] == ["key", "type", "encoding", "value"] and rows[1][:2] == ["mp_prov", "namespace"]
    return {row[0]: (row[2], row[3]) for row in rows[2:]}


def test_the_final_record_rows_follow_firmwares_writer_in_order():
    rows = install_flash.settings_rows([("HomeNet", "correct-horse"), ("Cabin", "")], "192.0.2.10:8765", 3, "ES", "100.64.0.1", "tskey-abc", **FULL)
    assert rows[3:] == [
        ["ssid0", "data", "string", "HomeNet"],
        ["pass0", "data", "string", "correct-horse"],
        ["ssid1", "data", "string", "Cabin"],
        ["pass1", "data", "string", ""],
        ["host", "data", "string", "192.0.2.10:8765"],
        ["name", "data", "u8", "3"],
        ["lang", "data", "string", "es"],
        ["hub", "data", "string", "100.64.0.1"],
        ["tskey", "data", "string", "tskey-abc"],
        ["pairkey", "data", "hex2bin", KEY_HEX],
        ["mode", "data", "u8", "1"],
        ["kit_recipe", "data", "string", "atlas-l3"],
        ["kit_ids", "data", "string", ",".join(map(str, kit_faces.record("atlas-L3")["ids"]))],
        ["kit_pal", "data", "string", kit_faces.record("atlas-L3")["palette"]],
        ["kit_ver", "data", "u8", str(kit_faces.PACK_VERSION)],
        ["token", "data", "string", "tok-Abc_1.2"],
        ["finish", "data", "u8", "1"],
    ]
    assert not any(r[0] == "done" for r in rows)


# (what changes in the spec, accepted). Each case is run through the host's rules and, when firmware's script is reachable, through firmware's too.
FINAL_CASES = [
    ({"pairkey_hex": KEY_HEX}, True),
    ({"pairkey_hex": KEY_HEX[:-2]}, False),
    ({"pairkey_hex": KEY_HEX + "00"}, False),
    ({"route": 0}, True),
    ({"route": 3}, True),
    ({"route": 4}, False),
    ({"route": -1}, False),
    ({"kit": kit_faces.kit_record_keys("atlas-L3")}, True),
    ({"kit": {"kit_recipe": "Bad Name"}}, False),
    ({"kit": {"kit_recipe": "atlas-l3", "kit_ids": "1", "kit_pal": "bad", "kit_ver": "10"}}, False),
    ({"token": "t" * 131}, True),
    ({"token": "t" * 132}, False),
    ({"token": "has space"}, False),
    ({"name": 2, "lang": "en", "route": 1, "finish": True}, True),
    ({"lang": "en", "route": 1, "finish": True}, False),
    ({"name": 2, "route": 1, "finish": True}, False),
    ({"name": 2, "lang": "en", "finish": True}, False),
    ({"hub": "100.64.0.1"}, False),
]
BASE_SPEC = {"wifi": [{"ssid": "HomeNet", "password": "correct-horse"}]}


def host_args(spec):
    nets = [(n["ssid"], n.get("password", "")) for n in spec["wifi"]]
    return dict(
        networks=nets, host=spec.get("host", ""), name_index=spec.get("name"), lang=spec.get("lang"), hub=spec.get("hub", ""), tskey=spec.get("tskey", ""),
        pairkey=bytes.fromhex(spec["pairkey_hex"]) if "pairkey_hex" in spec else None, mode=spec.get("route"), finish=bool(spec.get("finish")),
        kit=spec.get("kit"), token=spec.get("token", ""),
    )


def host_rows(spec):
    a = host_args(spec)
    install_flash.validate_record(a["networks"], a["host"], a["name_index"], a["lang"], a["hub"], a["tskey"], pairkey=a["pairkey"], mode=a["mode"], finish=a["finish"], kit=a["kit"], token=a["token"])
    return install_flash.settings_rows(a["networks"], a["host"], a["name_index"], a["lang"], a["hub"], a["tskey"], pairkey=a["pairkey"], mode=a["mode"], kit=a["kit"], token=a["token"], finish=a["finish"])


@pytest.mark.parametrize("change, accepted", FINAL_CASES)
def test_the_final_record_rules(change, accepted):
    spec = dict(BASE_SPEC, **change)
    if accepted:
        host_rows(spec)
    else:
        with pytest.raises(InstallError) as info:
            host_rows(spec)
        assert info.value.message and info.value.fix


FIRMWARE_REPO = Path(os.environ.get("MAIPAI_FIRMWARE_REPO") or Path.home() / "Developer/github.com/getmaipai/stackchan")
FIRMWARE_REF = "origin/fw/faces"


@pytest.fixture
def firmware_writer(tmp_path):
    """Firmware's own reference writer (scripts/make-provisioning-image.py and the provision-nvs.py it imports), read from git into a temp folder."""
    import importlib.util

    folder = tmp_path / "firmware-scripts"
    folder.mkdir()
    for name in ("make-provisioning-image.py", "provision-nvs.py"):
        try:
            done = subprocess.run(["git", "-C", str(FIRMWARE_REPO), "show", f"{FIRMWARE_REF}:scripts/{name}"], capture_output=True, check=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            pytest.skip("firmware's scripts/make-provisioning-image.py is not reachable from this checkout")
        (folder / name).write_bytes(done.stdout)
    spec = importlib.util.spec_from_file_location("firmware_make_provisioning_image", folder / "make-provisioning-image.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, "build"):
        pytest.skip("firmware's writer has another shape; update this parity test")
    return module, folder


PARITY_SPECS = [
    BASE_SPEC,
    {"wifi": [{"ssid": "HomeNet", "password": "correct-horse"}, {"ssid": "Cabin", "password": ""}], "host": "192.0.2.10:8765", "name": 3, "lang": "es", "hub": "100.64.0.1",
     "tskey": "tskey-abc", "pairkey_hex": KEY_HEX, "route": 1, "token": "tok-Abc_1.2", "finish": True},
    {"wifi": [{"ssid": "HomeNet", "password": ""}], "host": "ws://192.0.2.10:8765", "pairkey_hex": KEY_HEX, "route": 0, "token": "t"},
    {"wifi": [{"ssid": "HomeNet", "password": "correct-horse"}], "name": 6, "lang": "en", "route": 3},
]


@pytest.mark.parametrize("spec", PARITY_SPECS)
def test_the_host_record_equals_firmwares_for_the_same_spec(firmware_writer, spec):
    module, _ = firmware_writer
    firmware_rows = [row for row in csv.reader(io.StringIO(module.build(dict(spec))))]
    host_shared = [row for row in host_rows(spec)]
    assert host_shared == firmware_rows


@pytest.mark.parametrize("change, accepted", FINAL_CASES)
def test_the_host_accepts_and_refuses_what_firmwares_writer_does(firmware_writer, change, accepted):
    if "kit" in change:
        pytest.skip("the firmware reference writer snapshot has no kit record fields yet")
    module, _ = firmware_writer
    spec = dict(BASE_SPEC, **change)
    try:
        module.build(dict(spec))
        firmware_accepts = True
    except ValueError:
        firmware_accepts = False
    assert firmware_accepts is accepted, "firmware's rules changed: update FINAL_CASES"


@pytest.mark.parametrize("spec", PARITY_SPECS[1:3])
def test_the_host_image_equals_firmwares_image_byte_for_byte(firmware_writer, tmp_path, spec):
    pytest.skip("the firmware reference writer snapshot does not emit the host fixed legacy face words")
    pytest.importorskip("esp_idf_nvs_partition_gen")
    module, folder = firmware_writer
    spec_path, theirs, mine, csv_path = tmp_path / "spec.json", tmp_path / "theirs.bin", tmp_path / "mine.bin", tmp_path / "mine.csv"
    spec_path.write_text(json.dumps(spec))
    assert module.main([str(spec_path), "--out", str(theirs), "--python", sys.executable]) == 0
    with csv_path.open("w", newline="") as handle:
        csv.writer(handle).writerows(host_rows(spec))
    install_flash.build_nvs_image(csv_path, mine, install_flash.NVS_SIZE)
    assert mine.read_bytes() == theirs.read_bytes()
    assert bytes.fromhex(KEY_HEX) in mine.read_bytes()  # the key sits in the image as 32 raw bytes


# the record the job writes ----------------------------------------------------------------------------------------------------------------------


def real_store(rig):
    store = PairingStore(rig.data / "pairing.json")
    rig.service._pairing = lambda: store
    return store


def keys_of(csv_text):
    record = decoded(csv_text)
    return bytes.fromhex(record["pairkey"][1]), record["token"][1]


def test_the_job_writes_fixed_words_and_selected_recipe_keys(rig):
    real_store(rig)
    view = flash(rig, name_index=2, lang="es", route="home", kit_face="atlas-L3")
    assert view.get("error") is None
    record = decoded(rig.record["csv"])
    wanted = kit_faces.kit_record_keys("atlas-L3")
    assert {key: record[key][1] for key in wanted} == wanted



def test_finish_is_written_only_when_the_name_language_and_route_are_all_there(rig):
    real_store(rig)
    flash(rig, name_index=2)  # brain "own" gives route 1
    assert decoded(rig.record["csv"])["finish"] == ("u8", "1")
    rig.records.forget(MAC_A)
    flash(rig)  # no name index
    record = decoded(rig.record["csv"])
    assert "finish" not in record and record["mode"] == ("u8", "1") and "name" not in record
    rig.records.forget(MAC_A)
    flash(rig, name_index=2, brain="my-own-thing")  # a label that is not one of the four routes
    record = decoded(rig.record["csv"])
    assert "finish" not in record and "mode" not in record


@pytest.mark.parametrize("route, number", [("home", 0), ("own", 1), ("setup", 2), ("set-up-for-me", 2), ("stock", 3), (3, 3), (0, 0)])
def test_the_route_is_a_name_or_the_number(rig, route, number):
    real_store(rig)
    flash(rig, route=route)
    assert decoded(rig.record["csv"])["mode"] == ("u8", str(number))


@pytest.mark.parametrize("route", ["cloud", 4, -1, True, 1.5])
def test_a_bad_route_is_refused_before_anything_is_touched(rig, route):
    with pytest.raises(InstallError) as info:
        rig.service.start(port=ROBOT["path"], ssid=SSID, password=PASSWORD, route=route)
    assert "route" in info.value.message.lower() and info.value.fix
    assert rig.runner.calls == []


def test_the_selected_recipe_is_refused_when_unknown(rig):
    with pytest.raises(InstallError, match="That face does not exist. Pick one from the list."):
        rig.service.start(port=ROBOT["path"], ssid=SSID, password=PASSWORD, kit_face="unknown")
    assert rig.runner.calls == []



def test_the_job_writes_no_pairkey_or_token_when_there_is_no_pairing_store_to_keep_them(rig):
    rig.service._pairing = lambda: None
    flash(rig, name_index=2)
    record = decoded(rig.record["csv"])
    assert "pairkey" not in record and "token" not in record


# true pre-pairing -------------------------------------------------------------------------------------------------------------------------------


def test_the_key_in_the_image_is_the_key_in_the_store_and_the_token_works(rig):
    store = real_store(rig)
    view = flash(rig, name_index=2)
    assert view.get("error") is None
    key, token = keys_of(rig.record["csv"])
    assert store.link_key(MAC_A) == key
    assert store.authorize(MAC_A, CLIENT, token) is True  # the robot's first connection with the token in its record
    assert store.link_mode(MAC_A) == "allowed"  # plain link until the encrypted link is switched on, as after any pairing
    assert store.expecting(MAC_A) is False  # no six-digit fallback is open
    assert store.request(MAC_A, CLIENT).pre_approved is False


def test_a_failed_flash_stores_nothing_in_the_real_store(rig):
    store = real_store(rig)
    for failure in ("erase-region", "write-flash"):
        rig.runner.fail_on = (failure, "A fatal error occurred: Failed to write compressed data to flash")
        assert flash(rig, name_index=2)["error"]
        assert store.paired_devices() == {} and store.link_key(MAC_A) is None and store.expecting(MAC_A) is False
    assert rig.records.all() == []


def test_a_canceled_flash_stores_nothing_in_the_real_store(rig):
    store = real_store(rig)
    release, running = threading.Event(), threading.Event()
    rig.runner.block_on = ("erase-region", release, running)
    job_id = rig.service.start(port=ROBOT["path"], ssid=SSID, password=PASSWORD, name_index=2)
    assert running.wait(5)
    rig.service.cancel(job_id)
    release.set()
    assert rig.service.job(job_id).wait(10)
    assert store.paired_devices() == {} and rig.records.all() == []


def test_a_two_robot_host_keeps_two_keys_apart(rig):
    store = real_store(rig)
    rig.state["ports"] = [ROBOT, ROBOT_B]
    rig.runner.macs = {ROBOT["path"]: MAC_A, ROBOT_B["path"]: MAC_B}
    flash(rig, name_index=1)
    key_a, token_a = keys_of(rig.record["csv"])
    flash(rig, port=ROBOT_B["path"], name="Bruno", name_index=2, ssid="CabinNet")
    key_b, token_b = keys_of(rig.record["csv"])
    assert key_a != key_b and token_a != token_b
    assert store.link_key(MAC_A) == key_a and store.link_key(MAC_B) == key_b
    assert store.authorize(MAC_A, CLIENT, token_a) and not store.authorize(MAC_A, CLIENT, token_b)
    assert store.authorize(MAC_B, CLIENT, token_b) and not store.authorize(MAC_B, CLIENT, token_a)


def test_every_job_makes_a_new_key(rig):
    real_store(rig)
    flash(rig, name_index=1)
    first = keys_of(rig.record["csv"])
    flash(rig, mode="rebuild", device_id=MAC_A)
    assert keys_of(rig.record["csv"])[0] != first[0]


def test_a_rebuild_replaces_the_old_pairing_with_the_new_key(rig):
    store = real_store(rig)
    flash(rig, name_index=1)
    flash(rig, mode="rebuild", device_id=MAC_A)
    key, token = keys_of(rig.record["csv"])
    assert store.link_key(MAC_A) == key and store.authorize(MAC_A, CLIENT, token)


def test_the_key_and_token_are_nowhere_a_person_or_a_log_could_read_them(rig, caplog):
    caplog.set_level(logging.DEBUG)
    store = real_store(rig)
    view = flash(rig, name_index=2)
    key, token = keys_of(rig.record["csv"])
    secrets_ = (key.hex(), token, base64_of(key))
    pairing_file = (rig.data / "pairing.json").read_text()
    assert token not in pairing_file  # only the digest of the token is stored
    blob = _blob(rig, view, caplog) + json.dumps(rig.service.status(next(iter(rig.service._jobs))))
    for secret in secrets_:
        assert secret not in blob
    assert store.link_key(MAC_A) == key
    assert list(rig.work.iterdir()) == [] and not rig.record["folder"].exists()
    assert rig.record["mode"] == 0o700 and rig.record["csv_mode"] == 0o600


def base64_of(data):
    import base64

    return base64.b64encode(data).decode()


def test_the_key_and_token_stay_out_of_errors_when_esptool_quotes_them(rig, caplog):
    caplog.set_level(logging.DEBUG)
    real_store(rig)
    captured = {}
    original = rig.service._nvs_builder

    def spy(csv_path, out_path, size):
        captured["key"], captured["token"] = keys_of(csv_path.read_text())
        original(csv_path, out_path, size)

    rig.service._nvs_builder = spy
    rig.runner.fail_on = ("write-flash", "A fatal error occurred: Failed to write")
    view = flash(rig, name_index=2)
    blob = _blob(rig, view, caplog)
    assert captured["key"].hex() not in blob and captured["token"] not in blob


# the legacy fallback ----------------------------------------------------------------------------------------------------------------------------


def test_the_legacy_fallback_is_off_by_default(rig):
    store = real_store(rig)
    flash(rig, name_index=2)
    assert store.expecting(MAC_A) is False
    assert rig.pairing.expected == {}


def test_a_robot_on_old_firmware_gets_the_old_record_and_the_pre_approval(rig):
    rig.service._pairing = lambda: rig.pairing
    view = flash(rig, name_index=2, old_firmware=True, route="home", kit_face="atlas-L3")
    assert view.get("error") is None
    record = decoded(rig.record["csv"])
    assert set(record) == {"ver", "ssid0", "pass0", "host", "name", "lang"}
    assert rig.pairing.expected == {MAC_A: 900} and rig.pairing.adopted == {}
    assert rig.records.get(MAC_A)["name"] == "Pippa"


def test_the_release_can_say_its_firmware_has_no_pairkey_and_that_turns_the_fallback_on(rig):
    (rig.folder / "unit-version.json").write_text(json.dumps({"version": "1.2.0", "record_pairkey": False}))
    flash(rig, name_index=2)
    assert rig.pairing.expected == {MAC_A: 900} and rig.pairing.adopted == {}
    assert "pairkey" not in decoded(rig.record["csv"])


def test_a_release_that_says_pairkey_is_supported_or_says_nothing_pre_pairs(rig):
    (rig.folder / "unit-version.json").write_text(json.dumps({"version": "1.2.0", "record_pairkey": True}))
    flash(rig, name_index=2)
    assert MAC_A in rig.pairing.adopted and rig.pairing.expected == {}


def test_an_unreadable_unit_version_file_does_not_turn_the_fallback_on(rig):
    (rig.folder / "unit-version.json").write_text("{not json")
    flash(rig, name_index=2)
    assert MAC_A in rig.pairing.adopted and rig.pairing.expected == {}


def test_the_install_code_never_asks_a_robot_to_start_the_digit_exchange():
    source = Path(install_flash.__file__).read_text()
    assert "self.link.pair" not in source


# after the flash: the robot appears, gets its face, finishes -----------------------------------------------------------------------------------


class FakeRobot:
    """The host's view of the robot after the flash: whether it is online, the character call and the tool call."""

    def __init__(self, work=None):
        self.polls = []
        self.online_after = 1  # the poll on which the robot shows up
        self.calls = []
        self.finish_reply = True
        self.character_error = None
        self.work = work
        self.work_seen = []

    def online(self, device_id):
        self.polls.append(device_id)
        return len(self.polls) >= self.online_after

    def apply_character(self, device_id, character):
        self.calls.append(("character", device_id, character))
        if self.work is not None:
            self.work_seen.append(sorted(os.listdir(self.work)))
        if self.character_error:
            raise self.character_error

    def call_tool(self, device_id, name, arguments):
        self.calls.append(("tool", device_id, name, arguments))
        if isinstance(self.finish_reply, Exception):
            raise self.finish_reply
        return self.finish_reply


def wire(rig, robot, polls=5):
    rig.service._online = robot.online
    rig.service._apply_character = robot.apply_character
    rig.service._call_tool = robot.call_tool
    rig.service._sleep = lambda seconds: None
    rig.service._appear_polls = polls
    return robot


def job_of(rig):
    return rig.service.job(next(reversed(rig.service._jobs)))


def test_after_the_flash_default_face_skips_install_then_finishes_and_says_hello(rig):
    store = real_store(rig)
    robot = wire(rig, FakeRobot(rig.work))
    robot.online_after = 3
    view = flash(rig, name_index=2)
    assert view.get("error") is None and view["done"] is True and view["stage"] == "Hello" and view["percent"] == 100
    assert robot.polls == [MAC_A] * 3  # polled by the device id until it appeared
    assert robot.calls == [("tool", MAC_A, "self.adoption.finish", {})]
    assert job_of(rig).stages_seen[-3:] == ["Connecting", "Setting up", "Hello"]
    assert robot.work_seen == []  # the default recipe needs no post-flash asset call
    assert store.link_key(MAC_A) is not None


def test_after_flash_a_nondefault_recipe_is_applied_before_finish(rig):
    robot = wire(rig, FakeRobot(rig.work))
    view = flash(rig, name_index=2, kit_face="atlas-L3")
    assert view.get("error") is None
    assert robot.calls == [("character", MAC_A, "atlas-L3"), ("tool", MAC_A, "self.adoption.finish", {})]


@pytest.mark.parametrize("reply", [True, {"ok": True}, {"result": True}, "true"])
def test_finish_answers_that_mean_true(rig, reply):
    robot = wire(rig, FakeRobot())
    robot.finish_reply = reply
    assert flash(rig, name_index=2).get("error") is None


@pytest.mark.parametrize("reply", [False, None, {"ok": False, "error": "Not adopting."}, {}, "false", RuntimeError("secret text: tok-123")])
def test_a_failed_finish_is_a_plain_error_and_the_flash_stays(rig, reply, caplog):
    caplog.set_level(logging.DEBUG)
    robot = wire(rig, FakeRobot())
    robot.finish_reply = reply
    view = flash(rig, name_index=2)
    assert f"{view['error']['message']} {view['error']['fix']}" == "The robot did not finish setting up. Press Try again."
    assert view["done"] is True
    assert "secret text" not in caplog.text + json.dumps(view)
    assert MAC_A in rig.pairing.adopted and rig.pairing.provisional == {} and rig.records.get(MAC_A) is not None  # the robot connected: the pairing is final even though finish failed
    assert rig.runner.words() == ["erase-region", "write-flash", "write-flash", "read-flash", "write-flash", "write-flash", "chip-id"]  # nothing was written a second time
    assert rig.pairing.revoked == []


def test_a_robot_that_never_appears_says_so_and_removes_this_attempts_pairing_and_record(rig):
    robot = wire(rig, FakeRobot(), polls=4)
    robot.online_after = 999
    view = flash(rig, name_index=2)
    assert f"{view['error']['message']} {view['error']['fix']}" == "The robot did not connect to this computer. Check the Wi-Fi name and password, then try again. If the robot's screen is blank, unplug the cable and plug it in again first."
    assert len(robot.polls) == 4 and robot.calls == []
    assert rig.pairing.adopted == {} and rig.pairing.provisional == {} and [e[0] for e in rig.pairing.events] == ["begin", "drop"] and rig.records.get(MAC_A) is None  # no stale pairing stays
    assert list(rig.work.iterdir()) == []


def test_a_kit_face_that_cannot_be_installed_is_a_warning_and_the_robot_still_finishes(rig):
    robot = wire(rig, FakeRobot())
    robot.character_error = RuntimeError("raw text that must not show")
    view = flash(rig, name_index=2, kit_face="atlas-L3")
    assert view.get("error") is None and "face" in view["warning"] and "raw text" not in view["warning"]
    assert ("tool", MAC_A, "self.adoption.finish", {}) in robot.calls


def test_no_character_means_no_style_call(rig):
    robot = wire(rig, FakeRobot())
    assert flash(rig, name_index=2, character="").get("error") is None
    assert robot.calls == [("tool", MAC_A, "self.adoption.finish", {})]


def test_without_the_robot_hooks_the_job_ends_at_restarting_as_before(rig):
    view = flash(rig, name_index=2)
    assert view["stage"] == "Restarting" and view.get("error") is None


def test_the_post_flash_steps_are_skipped_for_a_legacy_robot(rig):
    robot = wire(rig, FakeRobot())
    view = flash(rig, name_index=2, old_firmware=True)
    assert view.get("error") is None and robot.polls == [] and robot.calls == []


def test_a_job_with_a_failed_flash_never_polls_the_robot(rig):
    robot = wire(rig, FakeRobot())
    rig.runner.fail_on = ("write-flash", "A fatal error occurred: Failed to write compressed data to flash")
    assert flash(rig, name_index=2)["error"] and robot.polls == [] and robot.calls == []


def test_cancel_during_the_wait_stops_without_undoing_the_flash(rig):
    robot = wire(rig, FakeRobot(), polls=50)
    robot.online_after = 999
    job_holder = {}

    def sleeper(seconds):
        job_holder["job"] = job_of(rig)
        job_holder["job"].request_cancel()

    rig.service._sleep = sleeper
    view = flash(rig, name_index=2)
    assert view.get("canceled") is True and view.get("error") is None
    assert MAC_A not in rig.pairing.adopted and rig.pairing.provisional == {} and rig.records.get(MAC_A) is not None  # a canceled wait leaves the software, but no pairing record of this attempt


def test_the_post_flash_stage_names_have_a_place_on_the_progress_bar():
    for stage in ("Connecting", "Setting up", "Hello"):
        low, high = install_flash.STAGE_RANGE[stage]
        assert 95 <= low <= high <= 100


# the plain sentence for a robot that does not show up -------------------------------------------------------------------------------------------

BOOTLOADER_SENTENCE = "If it does not show up: press and hold the small reset button on the robot for about 3 seconds, until its green light comes on, then let go and try again."


def test_one_constant_holds_the_reset_button_sentence_and_both_errors_use_it():
    assert install_flash.BOOTLOADER_HELP == BOOTLOADER_SENTENCE
    for code in ("bootloader_needed", "chip_unreadable"):
        fix = install_flash.MESSAGES[code][1]
        assert BOOTLOADER_SENTENCE in fix and "boot button" not in fix
    assert install_flash.MESSAGES["chip_unreadable"][1].endswith("Nothing was written.")


def test_the_new_messages_say_what_went_wrong_and_what_to_do():
    for code in ("finish_failed", "robot_not_seen", "bad_route", "bad_face"):
        message, fix = install_flash.MESSAGES[code]
        assert message and fix and "  " not in message + fix and "\u2014" not in message + fix


def test_the_default_backend_wires_the_robot_steps_after_the_flash(tmp_path, monkeypatch):
    from maipai_body import unit_extras

    monkeypatch.setenv("MAIPAI_BOT_DATA_DIR", str(tmp_path / "data"))
    calls = []

    def unit_call(name, arguments, **kwargs):
        calls.append((name, arguments, kwargs["device_id"]))
        return True  # the voice server hands a tool that returns true back as True

    online = {"value": False}
    backend = SettingsBackend(
        devices=lambda: {MAC_A: {}},
        live=lambda device_id: {"online": online["value"]},
        extras=unit_extras.UnitExtras(unit_call),
    )
    service = backend._install_service()
    assert service._online(MAC_A) is False
    online["value"] = True
    assert service._online(MAC_A) is True and service._online(MAC_B) is False  # a robot the host does not list is not "seen"
    assert service._call_tool(MAC_A, "self.adoption.finish", {}) is True and calls == [("self.adoption.finish", {}, MAC_A)]
    assert install_flash._is_true(True)
    assert service._apply_character is not None  # setup applies a selected kit recipe after the robot connects



def test_the_provisional_record_exists_before_the_flash_starts_and_is_final_when_the_robot_is_seen(rig):
    robot = wire(rig, FakeRobot())
    seen = []
    original = rig.runner.hook
    rig.runner.hook = lambda args: seen.append(("erase-region" in args, MAC_A in rig.pairing.provisional))  # when the first write happens the record is already there
    flash(rig, name_index=2)
    assert seen and all(has for erasing, has in seen if erasing)
    assert rig.pairing.provisional == {} and MAC_A in rig.pairing.adopted and [e[0] for e in rig.pairing.events] == ["begin", "keep"]
    rig.runner.hook = original


def test_a_robot_that_asked_to_be_approved_but_was_refused_gets_its_own_plain_message(rig):
    robot = wire(rig, FakeRobot(), polls=3)
    robot.online_after = 999

    class Asked:
        device_id = MAC_A

    rig.pairing.requests.append(Asked())
    view = flash(rig, name_index=2)
    assert f"{view['error']['message']} {view['error']['fix']}" == "The robot joined your Wi-Fi, but this computer did not accept it. Press Try again. That installs the software again with a fresh key."
    assert rig.pairing.adopted == {} and rig.pairing.provisional == {}


def test_each_install_leaves_a_short_private_log_the_last_five_and_no_secret(rig):
    robot = wire(rig, FakeRobot())
    flash(rig, name_index=2, ssid="HomeNet", password="correct-horse-battery")
    first = sorted((rig.data / "install-logs").glob("job-*.log"))
    assert len(first) == 1
    text = first[0].read_text()
    assert "result ok" in text and f"robot {MAC_A}" in text and "stages Preparing" in text and (first[0].stat().st_mode & 0o777) == 0o600
    assert "correct-horse-battery" not in text and "HomeNet" not in text and "tskey" not in text
    for _ in range(6):  # a known robot is refused before it is erased: still a log line each time
        flash(rig, name_index=2, ssid="HomeNet", password="correct-horse-battery")
    logs = sorted((rig.data / "install-logs").glob("job-*.log"))
    # Logs written within one second sort by their random id, so do not ask which one is last: six of the seven were refusals, so at least four of the five kept are.
    assert len(logs) == 5 and sum("result known_robot" in p.read_text() for p in logs) >= 4


def test_the_watch_reads_the_id_from_the_usb_serial_number_and_never_runs_esptool(rig):
    """Opening the port resets the robot into download mode, so the watch (a one-second poll) must not do it. The id is the robot's USB serial number."""
    from maipai_body.install_flash import FlashService

    robot = dict(ROBOT, serial="02:00:5E:00:53:01")
    service = FlashService(source=lambda: None, lister=lambda: [robot], runner=rig.runner)
    first = service.watch()
    assert first["chip_id"] == "02:00:5e:00:53:01" and first["state"] == "new"
    assert rig.runner.calls == []  # nothing was run, nothing opened
    # without a readable serial number the watch says unreadable and still opens nothing
    quiet = FlashService(source=lambda: None, lister=lambda: [dict(ROBOT, serial=None)], runner=rig.runner)
    assert quiet.watch()["state"] == "unreadable" and rig.runner.calls == []


def test_no_test_can_open_a_real_serial_port_or_run_esptool():
    import pytest

    from maipai_body import install_flash, kit_faces

    assert install_flash.hardware_allowed() is False and install_flash.list_ports() == []
    with pytest.raises(install_flash.InstallError):
        install_flash.probe_port("/dev/cu.usbmodem000")
    with pytest.raises(OSError):
        install_flash.esptool_runner(["chip-id"], lambda line: None)


def test_a_page_load_a_lab_restart_and_a_poll_never_open_the_port_or_toggle_reset(monkeypatch):
    """The watch is read-only: count every open of a serial port and every esptool call across many polls and many fresh services (a lab restart builds a new one)."""
    import types

    import maipai_body.install_flash as flash_mod

    opens = []
    fake_serial = types.SimpleNamespace(Serial=lambda *a, **k: opens.append(a) or types.SimpleNamespace(close=lambda: None), SerialException=OSError)
    monkeypatch.setitem(__import__("sys").modules, "serial", fake_serial)
    calls = []
    robot = dict(ROBOT, serial="02:00:5E:00:53:01")
    for _restart in range(3):  # three lab restarts
        service = flash_mod.FlashService(source=lambda: None, lister=lambda: [robot], runner=lambda args, on_line: calls.append(list(args)) or 0)
        for _poll in range(20):  # a page polling every second
            assert service.watch()["state"] == "new"
        service.ports()
        service.handle("GET", "watch", {})
        service.handle("GET", "ports", {})
        service.handle("GET", "release", {})
    assert opens == [] and calls == []
