"""The host flashes the robot over USB: ports, the signed-release check, the job, the password rules and the routes.

No serial device and no esptool is used: the port list, the port probe, the NVS builder and the esptool runner are fakes.
"""

import json
import logging
import os
import stat
import threading
from pathlib import Path

import pytest

from maipai_body import install_flash
from maipai_body.install_flash import FlashService, InstallError
from maipai_body.settings_page import SettingsBackend
from tests.test_stackchan_updater import make_release

PASSWORD = "hunter2-sPrInGfIeLd-4471"
SSID = "HomeNet"
ROBOT = {"path": "/dev/cu.usbmodem101", "description": "USB JTAG/serial debug unit", "vid": 0x303A, "pid": 0x1001}
OTHER = {"path": "/dev/cu.usbserial-1", "description": "USB Serial", "vid": 0x1A86, "pid": 0x7523}


class FakeRunner:
    """Stands in for esptool: records each call, feeds progress lines, fails or blocks on request."""

    def __init__(self):
        self.calls = []
        self.fail_on = None  # (word in the command, output line)
        self.block_on = None  # (word in the command, Event to wait on, Event set once running)
        self.seen_files = []  # what sat in the private folder at each call
        self.mac = "aa:bb:cc:dd:ee:01"  # what chip-id reports
        self.macs = {}  # port path -> mac, for a host with two robots
        self.chip_fail = False  # the chip-id read (no-reset) cannot reach the robot
        self.nvs_bytes = b""
        self.bad_readback = False
        self.hook = None  # called with the arguments before each call; a test unplugs the robot from it

    def __call__(self, args, on_line):
        self.calls.append(list(args))
        if self.hook:
            self.hook(args)
        for arg in args:
            if str(arg).endswith(".bin") and os.sep in str(arg):
                folder = os.path.dirname(str(arg))
                self.seen_files.append(sorted(os.listdir(folder)))
        if self.block_on and self.block_on[0] in args:
            self.block_on[2].set()
            self.block_on[1].wait(5)
        if self.fail_on and self.fail_on[0] in args:
            on_line(self.fail_on[1])
            return 2
        if "chip-id" in args and "no-reset" in args:
            if self.chip_fail:
                on_line("A fatal error occurred: Failed to connect to ESP32-S3: No serial data received.")
                return 2
            on_line("Chip type:          ESP32-S3 (QFN56) (revision v0.2)")
            on_line("MAC:                " + self.macs.get(args[args.index("--port") + 1], self.mac))
            return 0
        if "read-flash" in args:  # the read-back of the settings record: the fake returns what was last written at the NVS offset (or garbage on request)
            with open(args[-1], "wb") as out:
                out.write(b"garbage" if self.bad_readback else self.nvs_bytes)
            return 0
        if "write-flash" in args:
            rest = args[args.index("write-flash") + 1 :]
            if rest and rest[0] == "0x9000":
                with open(rest[1], "rb") as image:
                    self.nvs_bytes = image.read()
            for index in range(len(args[args.index("write-flash") + 1 :]) // 2):
                on_line(f"Compressed 1000 bytes to 500 for part {index}")
                for pct in (10, 50, 100):
                    on_line(f"Writing at 0x00020000 [=====>   ]  {pct}.0% 100/1000 bytes...")
        return 0

    def words(self):
        """The commands of the install itself: the id read before it (chip-id with no-reset) is not counted."""
        calls = [c for c in self.calls if not ("chip-id" in c and "no-reset" in c)]
        return [next(a for a in call if a in ("erase-region", "write-flash", "read-flash", "chip-id")) for call in calls]


def fake_nvs(record):
    """Writes a fixed-size image from the CSV and records the folder mode, like the real generator would leave things."""

    def build(csv_path, out_path, size):
        record["mode"] = stat.S_IMODE(os.stat(csv_path.parent).st_mode)
        record["csv_mode"] = stat.S_IMODE(os.stat(csv_path).st_mode)
        record["folder"] = csv_path.parent
        record["csv"] = csv_path.read_text()
        out_path.write_bytes(b"\x00" * size)

    return build


@pytest.fixture
def setup(tmp_path):
    folder, public, _ = make_release(tmp_path)
    runner = FakeRunner()
    record = {}
    work = tmp_path / "work"
    work.mkdir()
    state = {"ports": [ROBOT], "probe_error": None, "esptool": True}

    def probe(path):
        if state["probe_error"]:
            raise state["probe_error"]

    service = FlashService(
        source=lambda: state.get("source", folder),
        public_key=lambda: public,
        lister=lambda: list(state["ports"]),
        probe=probe,
        runner=runner,
        nvs_builder=fake_nvs(record),
        host_lookup=lambda: {"host_ip": "192.168.1.20", "host_port": 8765},
        have_esptool=lambda: state["esptool"],
        tmp_root=work,
    )
    return service, runner, record, state, folder, work


def run_job(service, **overrides):
    args = {"port": ROBOT["path"], "ssid": SSID, "password": PASSWORD, "name": "Pippa", "lang": "en"}
    args.update(overrides)
    job_id = service.start(**args)
    job = service.job(job_id)
    assert job.wait(10), "the job did not finish"
    return job_id, service.status(job_id)


# ports


def test_ports_list_marks_the_robot_by_usb_id(setup):
    service, _, _, state, _, _ = setup
    state["ports"] = [OTHER, ROBOT]
    ports = service.ports()["ports"]
    assert [p["path"] for p in ports] == [OTHER["path"], ROBOT["path"]]
    assert [p["likely_robot"] for p in ports] == [False, True]
    assert set(ports[0]) == {"path", "description", "vid", "pid", "likely_robot"}


def test_the_rom_bootloader_id_counts_as_the_robot_too(setup):
    service, _, _, state, _, _ = setup
    state["ports"] = [{"path": "/dev/cu.usbmodem1", "description": "x", "vid": 0x303A, "pid": 0x0002}]
    assert service.ports()["ports"][0]["likely_robot"] is True


def test_no_port_says_what_to_check(setup):
    service, _, _, state, _, _ = setup
    state["ports"] = []
    view = service.ports()
    assert view["ports"] == []
    assert "No robot port" in view["error"]["message"]
    assert "charge-only" in view["error"]["fix"]


def test_a_port_that_is_not_listed_is_refused(setup):
    service, runner, _, _, _, _ = setup
    with pytest.raises(InstallError, match="No robot port") as info:
        service.start(port="/dev/cu.other", ssid=SSID, password=PASSWORD)
    assert info.value.fix
    assert runner.calls == []


def test_an_argument_shaped_port_is_refused(setup):
    service, runner, _, state, _, _ = setup
    state["ports"] = [{"path": "--help", "description": "x", "vid": 1, "pid": 1}]
    with pytest.raises(InstallError):
        service.start(port="--help", ssid=SSID, password=PASSWORD)
    assert runner.calls == []


def test_busy_port_and_permission_denied_have_plain_messages(setup):
    service, runner, _, state, _, _ = setup
    state["probe_error"] = InstallError("port_busy", "Another program is using the robot's port.", "Close it, then try again.")
    with pytest.raises(InstallError, match="Another program"):
        service.start(port=ROBOT["path"], ssid=SSID, password=PASSWORD)
    state["probe_error"] = None
    assert runner.calls == []


def test_the_default_probe_maps_serial_errors(monkeypatch):
    monkeypatch.delenv("MAIPAI_NO_USB", raising=False)
    monkeypatch.setenv("MAIPAI_ALLOW_HARDWARE", "1")  # a fake serial module is injected: nothing real is opened
    import serial

    def busy(*_a, **_k):
        raise serial.SerialException("[Errno 16] could not open port /dev/x: Resource busy")

    def denied(*_a, **_k):
        raise serial.SerialException("[Errno 13] could not open port /dev/x: Permission denied")

    monkeypatch.setattr(serial, "Serial", busy)
    with pytest.raises(InstallError) as info:
        install_flash.probe_port("/dev/x")
    assert info.value.code == "port_busy"
    monkeypatch.setattr(serial, "Serial", denied)
    with pytest.raises(InstallError) as info:
        install_flash.probe_port("/dev/x")
    assert info.value.code == "permission_denied"


# release check


def test_release_status_reports_the_version(setup):
    service, _, _, _, _, _ = setup
    assert service.release() == {"version": "1.2.0", "ok": True}


def test_release_status_with_no_folder_says_what_to_set(setup):
    service, _, _, state, _, _ = setup
    state["source"] = None
    view = service.release()
    assert view["ok"] is False and view["version"] == ""
    assert "[update] source" in view["error"]["fix"]


@pytest.mark.parametrize("kind", ["changed_byte", "unknown_key", "unsigned"])
def test_a_bad_release_is_refused_and_esptool_is_never_called(setup, tmp_path, kind):
    service, runner, record, state, folder, work = setup
    if kind == "changed_byte":
        part = folder / "stack-chan-maipai.bin"
        data = bytearray(part.read_bytes())
        data[10] ^= 0xFF
        part.write_bytes(bytes(data))
    elif kind == "unknown_key":
        other = tmp_path / "other"
        other.mkdir()
        from tests.test_stackchan_updater import _keys

        _, other_public = _keys(other)
        service._public_key = lambda: other_public
    else:
        (tmp_path / "u").mkdir()
        state["source"] = make_release(tmp_path / "u", sign=False)[0]
    status = service.release()
    assert status["ok"] is False
    _, view = run_job(service)
    assert view["done"] is True and view["error"]["message"]
    assert "Nothing was written to your robot" in view["error"]["fix"]
    assert runner.calls == []
    assert record == {}  # no settings image was built either
    assert list(work.iterdir()) == []


def test_the_job_flashes_from_a_verified_copy(setup):
    service, runner, _, _, folder, _ = setup
    run_job(service)
    flashed = [a for a in runner.calls[2] if a.endswith(".bin")]
    assert flashed and all(not a.startswith(str(folder)) for a in flashed)


# the job


def test_the_job_runs_the_stages_in_order_and_finishes(setup):
    service, runner, _, _, _, work = setup
    job_id, view = run_job(service)
    assert view["done"] is True and view.get("error") is None
    assert view["percent"] == 100 and view["stage"] == "Restarting"
    assert runner.words() == ["erase-region", "write-flash", "write-flash", "read-flash", "write-flash", "write-flash", "chip-id"]
    assert list(service.job(job_id).stages_seen) == ["Preparing", "Erasing", "Writing settings", "Writing software", "Restarting"]
    assert list(work.iterdir()) == []


def test_the_software_write_uses_the_manifest_offsets_and_the_settings_go_to_the_nvs_offset(setup):
    service, runner, _, _, _, _ = setup
    run_job(service)
    read, erase, early, settings, readback, late, app, _ = runner.calls
    assert erase[erase.index("erase-region") + 1 :][:2] == ["0x9000", "0x4000"]
    assert "0x0" in early and "0x8000" in early
    assert "0xd000" in late and "0x20000" in app
    assert settings[settings.index("write-flash") + 1] == "0x9000"
    assert ROBOT["path"] in early and ROBOT["path"] in settings and ROBOT["path"] in app


def _write_offsets(runner):
    """The flash offsets of each write-flash call, in the order they ran."""
    out = []
    for call in runner.calls:
        if "write-flash" in call:
            rest = call[call.index("write-flash") + 1 :]
            out.append([a for a in rest if a.startswith("0x")])
    return out


def test_the_write_order_is_bootloader_and_table_then_the_record_then_the_rest_with_the_app_image_last(setup):
    service, runner, _, _, _, _ = setup
    run_job(service)
    order = _write_offsets(runner)
    assert order[0] == ["0x0", "0x8000"] and order[1] == ["0x9000"] and order[-1] == ["0x20000"]
    assert order.index(["0x9000"]) < order.index(["0x20000"])


@pytest.mark.parametrize("after", ["0x0", "0xd000"])
def test_an_interruption_before_the_app_leaves_the_record_but_no_app_and_no_host_record(setup, after):
    service, runner, _, _, _, work = setup
    runner.fail_on = (after, "A fatal error occurred: Failed to write compressed data to flash")
    _, view = run_job(service)
    assert view["done"] is True and view["error"]
    written = [o for group in _write_offsets(runner) for o in group]
    assert "0x20000" not in written  # the app image is never reached
    assert (after == "0x0") == ("0x9000" not in written)  # an interruption in the first write stops before the record; later ones come after it
    assert list(work.iterdir()) == []


def test_progress_events_rise_and_never_pass_100(setup):
    service, _, _, _, _, _ = setup
    job_id, _ = run_job(service)
    history = service.job(job_id).history
    percents = [p for _, p in history]
    assert percents == sorted(percents) and max(percents) == 100
    assert any(stage == "Writing software" and 25 < p < 95 for stage, p in history)


def test_a_failure_at_a_stage_names_the_stage_and_stops(setup):
    service, runner, _, _, _, work = setup
    runner.fail_on = ("write-flash", "A fatal error occurred: Failed to write compressed data to flash")
    _, view = run_job(service)
    assert view["done"] is True
    assert view["stage"] == "Writing settings"
    assert "did not finish" in view["error"]["message"] or "write" in view["error"]["message"].lower()
    assert "again" in view["error"]["fix"]
    assert runner.words() == ["erase-region", "write-flash"]  # nothing after the failed stage
    assert list(work.iterdir()) == []


@pytest.mark.parametrize(
    "line, word",
    [
        ("serial.serialutil.SerialException: [Errno 16] Resource busy", "Another program"),
        ("PermissionError: [Errno 13] Permission denied: '/dev/cu.usbmodem101'", "permission"),
        ("A fatal error occurred: Failed to connect to ESP32-S3: No serial data received.", "button"),
        ("A fatal error occurred: Failed to connect: Wrong boot mode detected (0x8)!", "button"),
        ("A fatal error occurred: Failed to write compressed data to flash after seq 12", "writing"),
    ],
)
def test_esptool_output_maps_to_a_plain_error_with_a_fix(setup, line, word):
    service, runner, _, _, _, _ = setup
    runner.fail_on = ("erase-region", line)
    _, view = run_job(service)
    error = view["error"]
    assert word.lower() in (error["message"] + " " + error["fix"]).lower()
    assert error["fix"]
    assert "Errno" not in error["message"] + error["fix"]  # the raw tool text is never shown


def test_a_failed_restart_is_a_warning_not_a_failure(setup):
    service, runner, _, _, _, _ = setup
    runner.fail_on = ("hard-reset", "A fatal error occurred: Failed to connect")
    _, view = run_job(service)
    assert view["done"] is True and view.get("error") is None
    assert "restart" in view["warning"].lower()


def test_cancel_stops_between_stages(setup):
    service, runner, _, _, _, work = setup
    release = threading.Event()
    running = threading.Event()
    runner.block_on = ("erase-region", release, running)
    job_id = service.start(port=ROBOT["path"], ssid=SSID, password=PASSWORD)
    assert running.wait(5)
    assert service.cancel(job_id)["canceled"] is True
    release.set()
    job = service.job(job_id)
    assert job.wait(10)
    view = service.status(job_id)
    assert view["done"] is True and view["canceled"] is True and view.get("error") is None
    assert runner.words() == ["erase-region"]  # the write stages never started
    assert list(work.iterdir()) == []


def test_a_second_job_while_one_runs_is_refused(setup):
    service, runner, _, _, _, _ = setup
    release, running = threading.Event(), threading.Event()
    runner.block_on = ("erase-region", release, running)
    first = service.start(port=ROBOT["path"], ssid=SSID, password=PASSWORD)
    assert running.wait(5)
    with pytest.raises(InstallError, match="Another install is running") as info:
        service.start(port=ROBOT["path"], ssid=SSID, password=PASSWORD)
    assert info.value.fix
    release.set()
    assert service.job(first).wait(10)
    run_job(service)  # a new job is fine once the first is done


def test_missing_esptool_says_how_to_install_it(setup):
    service, runner, _, state, _, _ = setup
    state["esptool"] = False
    with pytest.raises(InstallError, match="flashing tool") as info:
        service.start(port=ROBOT["path"], ssid=SSID, password=PASSWORD)
    assert "esptool" in info.value.fix and "package index" in info.value.fix
    assert runner.calls == []


def test_no_network_address_is_refused_before_anything_is_written(setup):
    service, runner, _, _, _, _ = setup
    service._host_lookup = lambda: {"host_ip": "", "host_port": 8765}
    with pytest.raises(InstallError, match="network address"):
        service.start(port=ROBOT["path"], ssid=SSID, password=PASSWORD)
    assert runner.calls == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"ssid": ""},
        {"ssid": "x" * 33},
        {"ssid": "bad\nname"},
        {"password": "short"},
        {"password": "p" * 64},
        {"lang": "fr"},
        {"name": "n" * 33},
    ],
)
def test_bad_input_is_refused_without_echoing_the_password(setup, overrides):
    service, runner, _, _, _, _ = setup
    args = {"port": ROBOT["path"], "ssid": SSID, "password": PASSWORD}
    args.update(overrides)
    with pytest.raises(InstallError) as info:
        service.start(**args)
    assert PASSWORD not in str(info.value) and info.value.fix
    assert PASSWORD not in info.value.message + info.value.fix
    assert runner.calls == []


def test_an_open_network_may_have_an_empty_password(setup):
    service, _, record, _, _, _ = setup
    _, view = run_job(service, password="")
    assert view["done"] and view.get("error") is None
    assert "pass0,data,string,\r\n" in record["csv"] or "pass0,data,string,\n" in record["csv"]  # firmware's writer always writes the key; empty means open


# the settings image

def test_the_image_carries_the_hosts_own_address_and_the_record_keys(setup):
    service, _, record, _, _, _ = setup
    run_job(service, name="Pippa", name_index=3, lang="es")
    csv_text = record["csv"]
    for row in ("mp_prov,namespace", "ver,data,u8,1", f"ssid0,data,string,{SSID}", "host,data,string,192.168.1.20:8765", "name,data,u8,3", "lang,data,string,es"):
        assert row in csv_text
    assert "Pippa" not in csv_text  # the typed name stays on the host; the robot gets the index of one of its seven names
    assert "done" not in csv_text


def test_the_private_folder_is_mode_700_and_the_csv_mode_600(setup):
    service, _, record, _, _, _ = setup
    run_job(service)
    assert record["mode"] == 0o700 and record["csv_mode"] == 0o600


def test_a_second_network_is_written_as_ssid1_and_pass1_and_never_leaks(setup, caplog):
    service, runner, record, _, _, work = setup
    caplog.set_level(logging.DEBUG)
    second = "second-Pass-99887"
    job_id, view = run_job(service, ssid2="Cabin", password2=second)
    assert view.get("error") is None
    assert "ssid1,data,string,Cabin" in record["csv"] and f"pass1,data,string,{second}" in record["csv"]
    assert second not in caplog.text + json.dumps(view) + repr(runner.calls) + repr(service.job(job_id).__dict__)
    assert list(work.iterdir()) == []


def test_the_real_generator_makes_a_full_size_image(tmp_path):
    pytest.importorskip("esp_idf_nvs_partition_gen")
    out = tmp_path / "nvs.bin"
    csv_path = tmp_path / "p.csv"
    csv_path.write_text("key,type,encoding,value\nmp_prov,namespace,,\nver,data,u8,1\nssid0,data,string,HomeNet\n")
    install_flash.build_nvs_image(csv_path, out, 0x4000)
    assert out.stat().st_size == 0x4000


# the password never leaks


def _everything(service, job_id, view, caplog, record, extra=""):
    parts = [caplog.text, json.dumps(view), json.dumps(service.status(job_id)), repr(service.job(job_id).__dict__), extra]
    return "\n".join(parts)


def test_the_password_is_nowhere_after_a_good_job(setup, caplog):
    service, runner, record, _, _, work = setup
    caplog.set_level(logging.DEBUG)
    job_id, view = run_job(service)
    blob = _everything(service, job_id, view, caplog, record, extra=repr(runner.calls))
    assert PASSWORD not in blob
    assert PASSWORD not in repr(vars(service).get("_jobs"))
    assert not record["folder"].exists() and list(work.iterdir()) == []
    assert all(PASSWORD not in "".join(files) for files in runner.seen_files)
    assert "mp_prov" in record["csv"]  # the fake builder saw it once, which is the point
    # the CSV that holds the password was gone before the first esptool call
    assert all("provision.csv" not in files for files in runner.seen_files)


def test_the_password_is_nowhere_after_a_failed_job(setup, caplog):
    service, runner, record, _, _, work = setup
    caplog.set_level(logging.DEBUG)
    runner.fail_on = ("write-flash", f"A fatal error occurred: Failed to write {PASSWORD}")
    job_id, view = run_job(service)
    assert PASSWORD not in _everything(service, job_id, view, caplog, record)
    assert not record["folder"].exists() and list(work.iterdir()) == []


def test_the_password_is_nowhere_when_the_builder_fails(setup, caplog):
    service, runner, record, _, _, work = setup
    caplog.set_level(logging.DEBUG)

    def broken(csv_path, out_path, size):
        record["folder"] = csv_path.parent
        raise RuntimeError(f"generator said: {csv_path.read_text()}")

    service._nvs_builder = broken
    job_id, view = run_job(service)
    assert view["error"]["message"] and PASSWORD not in _everything(service, job_id, view, caplog, record)
    assert runner.calls == []
    assert not record["folder"].exists() and list(work.iterdir()) == []


def test_the_job_object_keeps_no_password_while_it_runs(setup):
    service, runner, _, _, _, _ = setup
    release, running = threading.Event(), threading.Event()
    runner.block_on = ("write-flash", release, running)
    job_id = service.start(port=ROBOT["path"], ssid=SSID, password=PASSWORD)
    assert running.wait(5)
    job = service.job(job_id)
    assert PASSWORD not in repr(job.__dict__) and PASSWORD not in json.dumps(service.status(job_id))
    release.set()
    assert job.wait(10)


# routes


def _backend(setup):
    service = setup[0]
    backend = SettingsBackend(devices=lambda: {})
    backend.install_service = service
    return backend


def _get(backend, path):
    status, _, body = backend.route_get(path, "en", True)
    return status, json.loads(body)


def test_routes_return_the_design_shapes(setup):
    backend = _backend(setup)
    status, ports = _get(backend, "/api/stackchan/install/ports")
    assert status == 200 and ports["ports"][0]["likely_robot"] is True
    status, release = _get(backend, "/api/stackchan/install/release")
    assert status == 200 and release == {"version": "1.2.0", "ok": True}
    status, started = backend.route_post(
        "/api/stackchan/install/flash",
        {"port": ROBOT["path"], "ssid": SSID, "password": PASSWORD, "name": "Pippa", "lang": "en"},
        True,
    )
    assert status == 200 and set(started) == {"job"}
    assert PASSWORD not in json.dumps(started)
    assert backend.install_service.job(started["job"]).wait(10)
    status, view = _get(backend, f"/api/stackchan/install/flash/{started['job']}")
    assert status == 200 and {"stage", "percent", "done"} <= set(view) and view["done"] is True
    assert PASSWORD not in json.dumps(view)


def test_a_development_release_says_so(setup):
    backend = _backend(setup)
    _get(backend, "/api/stackchan/install/ports")  # builds the service
    folder = backend.install_service._source()
    (Path(folder) / "DEV-TEST-RELEASE.txt").write_text("DEV TEST release\n")
    status, release = _get(backend, "/api/stackchan/install/release")
    assert status == 200 and release["ok"] is True and release["dev"] is True and release["note"] == "Development build, signed with a test key"


def test_a_refused_start_is_a_plain_error_body_and_never_echoes_the_password(setup):
    backend = _backend(setup)
    status, body = backend.route_post(
        "/api/stackchan/install/flash", {"port": "/dev/cu.nope", "ssid": SSID, "password": PASSWORD}, True
    )
    assert status in (400, 409)
    assert body["error"] and body["fix"] and PASSWORD not in json.dumps(body)


def test_a_second_start_over_the_route_says_another_install_is_running(setup):
    backend = _backend(setup)
    service, runner = setup[0], setup[1]
    release, running = threading.Event(), threading.Event()
    runner.block_on = ("erase-region", release, running)
    body = {"port": ROBOT["path"], "ssid": SSID, "password": PASSWORD}
    status, first = backend.route_post("/api/stackchan/install/flash", dict(body), True)
    assert status == 200 and running.wait(5)
    status, again = backend.route_post("/api/stackchan/install/flash", dict(body), True)
    assert status == 409 and "Another install is running" in again["error"]
    release.set()
    assert service.job(first["job"]).wait(10)


def test_cancel_route(setup):
    backend = _backend(setup)
    runner = setup[1]
    release, running = threading.Event(), threading.Event()
    runner.block_on = ("erase-region", release, running)
    _, started = backend.route_post("/api/stackchan/install/flash", {"port": ROBOT["path"], "ssid": SSID, "password": PASSWORD}, True)
    assert running.wait(5)
    status, body = backend.route_post(f"/api/stackchan/install/flash/{started['job']}/cancel", {}, True)
    assert status == 200 and body["canceled"] is True
    release.set()
    assert setup[0].job(started["job"]).wait(10)


def test_unknown_job_is_404(setup):
    backend = _backend(setup)
    assert _get(backend, "/api/stackchan/install/flash/nope")[0] == 404
    assert backend.route_post("/api/stackchan/install/flash/nope/cancel", {}, True)[0] == 404


def test_every_install_route_needs_the_local_administrator(setup):
    backend = _backend(setup)
    for path in ("ports", "release", "flash/abc"):
        status, _, _ = backend.route_get(f"/api/stackchan/install/{path}", "en", False)
        assert status == 403
    status, body = backend.route_post("/api/stackchan/install/flash", {"port": "x", "ssid": "a", "password": PASSWORD}, False)
    assert status == 403 and PASSWORD not in json.dumps(body)
    assert setup[1].calls == []


def test_the_default_service_uses_the_backends_release_folder_and_key(tmp_path):
    folder, public, _ = make_release(tmp_path)
    backend = SettingsBackend(devices=lambda: {}, update_source=folder, public_key=public)
    status, view = _get(backend, "/api/stackchan/install/release")
    assert status == 200 and view == {"version": "1.2.0", "ok": True}


# the real runner, with a stand-in esptool package on the path (no robot, no network)


def test_the_real_runner_splits_esptool_progress_and_returns_the_exit_code(tmp_path, monkeypatch):
    monkeypatch.delenv("MAIPAI_NO_USB", raising=False)
    monkeypatch.setenv("MAIPAI_ALLOW_HARDWARE", "1")  # subprocess is faked in this test
    package = tmp_path / "fake" / "esptool"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("")
    (package / "__main__.py").write_text(
        "import sys\n"
        "sys.stdout.write('Compressed 1000 bytes to 500...\\n')\n"
        "sys.stdout.write('Writing at 0x00020000 [==>   ]  25.0% 1/4 bytes...\\rWriting at 0x00020000 [====>  ]  50.0% 2/4 bytes...\\r')\n"
        "sys.stdout.write('Hash of data verified.\\n')\n"
        "sys.exit(3)\n"
    )
    monkeypatch.setenv("PYTHONPATH", str(tmp_path / "fake"))
    lines = []
    assert install_flash.esptool_runner(["chip-id"], lines.append) == 3
    assert lines[0].startswith("Compressed") and any("25.0%" in x for x in lines) and any("50.0%" in x for x in lines)
    assert lines[-1].startswith("Hash")


def test_failure_words_come_from_the_tool_output_but_the_output_is_never_shown():
    assert install_flash.classify_failure(["[Errno 2] could not open port: No such file or directory"]) == "no_port"
    assert install_flash.classify_failure(["something new"]) == "write_failed"


def test_the_record_is_read_back_after_it_is_written_and_a_mismatch_stops_before_the_app(setup):
    service, runner, _, _, _, work = setup
    run_job(service)
    words = runner.words()
    assert words.index("read-flash") == words.index("write-flash", 2) + 1  # right after the settings write, before the rest of the software
    service2, runner2, _, _, _, work2 = setup
    runner2.calls.clear()
    runner2.bad_readback = True
    _, view = run_job(service2)
    assert view["done"] is True and view["error"]
    written = [o for group in _write_offsets(runner2) for o in group]
    assert "0x20000" not in written and "0xd000" not in written  # nothing after the record is written when the record did not land
    assert list(work2.iterdir()) == []


# the adoption announcement (firmware SF164): sent over the cable before the first esptool call, and never able to stop an install


def test_the_robot_is_told_an_adoption_starts_before_anything_is_flashed(setup):
    service, runner, _, _, _, _ = setup
    order: list[str] = []
    service._announce_default = False
    service._announcer = lambda port: (order.append(f"announce:{port}"), f"seen before {len(runner.calls)} esptool calls")[1]
    run_job(service)
    assert order == [f"announce:{ROBOT['path']}"]
    assert runner.words()[0] == "erase-region"


def test_an_old_robot_a_failing_announcement_or_the_switch_off_never_stops_the_install(setup):
    service, runner, _, _, _, _ = setup
    service._announce_default = False
    for mode_of_robot in ("old_firmware", "boom"):
        calls: list[str] = []

        def announcer(port: str, mode_of_robot=mode_of_robot) -> str:
            calls.append(mode_of_robot)
            if mode_of_robot == "boom":
                raise OSError("port busy")
            return mode_of_robot

        service._announcer = announcer
        runner.calls.clear()
        _, view = run_job(service, port=ROBOT["path"])
        assert calls == [mode_of_robot] and view["done"] is True and view.get("error") is None and runner.words()[0] == "erase-region"
        service._records.forget(next(iter(service._records.all()), "")) if hasattr(service._records, "all") else None
    service._announce = False
    calls = []
    service._announcer = lambda port: calls.append(port) or "adopting"
    run_job(service)
    assert calls == []


def test_the_real_announcer_is_not_used_while_the_tests_run(setup):
    service, _, _, _, _, _ = setup
    assert service._announce_default is True
    run_job(service)  # nothing opened a serial port: the hardware guard refused it (a real open would raise inside the fake-free path)


def test_the_job_view_says_what_the_announcement_got_back_so_the_page_can_show_one_line(setup):
    service, _runner, _, _, _, _ = setup
    service._announce_default = False
    service._announcer = lambda port: "adopting"
    _, view = run_job(service)
    assert view["told"] == "adopting"
    service._announcer = lambda port: "old_firmware"
    _, view = run_job(service, port=ROBOT["path"])
    assert view["told"] == "old_firmware"
    service._announce = False
    _, view = run_job(service, port=ROBOT["path"])
    assert "told" not in view


def test_the_wizard_shows_one_plain_line_for_the_announcement():
    from maipai_body import settings_ui_p_installwiz as wiz

    assert "function iwTold()" in wiz.JS and "v.told" in wiz.JS and "iwTold()," in wiz.JS
