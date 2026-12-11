"""The lab's dev over-the-air update: folder checks, the build-number gate, the preconditions, the push with the header package, the status words and the routes
(maipai_body/dev_ota.py, docs/design/dev-ota.md). No robot, no network."""

from __future__ import annotations

import os
import subprocess
import sys
import types
from pathlib import Path

import pytest

from maipai_body import dev_ota, settings_page
from maipai_body.bodies.stackchan import updater
from maipai_body.bodies.stackchan.firmware.openssl_cli import openssl_cli
from maipai_body.live_units import LiveUnits

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "dev-ota-sign.py"
UNIT = "aa:bb:cc:dd:ee:01"


@pytest.fixture
def home(tmp_path: Path) -> Path:
    directory = (tmp_path / "dev-home").resolve()
    directory.mkdir()
    os.chmod(directory, 0o700)
    subprocess.run([openssl_cli(), "genpkey", "-algorithm", "Ed25519", "-out", str(directory / "dev-release-key.pem")], check=True, capture_output=True)
    return directory


def sign(home: Path, tmp_path: Path, build: int, size: int = 4096, content: bytes | None = None) -> Path:
    image = tmp_path / f"app{build}.bin"
    image.write_bytes(content if content is not None else bytes(range(256)) * (size // 256))
    done = subprocess.run([sys.executable, str(SCRIPT), str(image), "--build", str(build), "--home-dir", str(home)], capture_output=True, text=True, cwd=ROOT / "host", env={**os.environ, "PYTHONPATH": str(ROOT / "host")})
    assert done.returncode == 0, done.stderr
    return home / "ota" / f"build-{build}"


@pytest.fixture
def ota(home: Path, tmp_path: Path) -> dev_ota.DevOta:
    return dev_ota.DevOta(home, tmp_path / "state.json")


class Push:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __call__(self, unit, path, sha, size, version, signature=None):
        self.calls.append((unit, Path(path).name, sha, size, version, signature))


def test_a_folder_outside_the_dev_ota_home_is_refused(ota, tmp_path):
    with pytest.raises(updater.UpdateRefused, match="Dev OTA only serves images signed by scripts/dev-ota-sign.py"):
        ota.check_folder(tmp_path)


def test_a_tampered_image_is_refused(ota, home, tmp_path):
    folder = sign(home, tmp_path, 10080)
    image = folder / "app10080.bin"
    image.write_bytes(image.read_bytes() + b"x")
    with pytest.raises(updater.UpdateRefused, match="does not match its dev-ota.json"):
        ota.check_folder(folder)


def test_an_image_over_eighty_percent_of_the_slot_is_refused(ota, home, tmp_path):
    folder = sign(home, tmp_path, 10081, size=dev_ota.MAX_IMAGE_BYTES + 256 - (dev_ota.MAX_IMAGE_BYTES % 256))
    with pytest.raises(updater.UpdateRefused, match="80 percent"):
        ota.check_folder(folder)


def test_the_real_release_key_is_refused(ota, home, tmp_path, monkeypatch):
    folder = sign(home, tmp_path, 10082)
    monkeypatch.setattr(dev_ota, "RELEASE_KEY_PATH", folder / "dev-key.pub.pem")
    with pytest.raises(updater.UpdateRefused, match="real release key"):
        ota.check_folder(folder)


def test_start_pushes_the_header_package_with_a_dev_version_and_gates_the_build(ota, home, tmp_path):
    push = Push()
    folder = sign(home, tmp_path, 10080)
    result = ota.start(UNIT, folder, push)
    assert result["ok"] is True and result["build"] == 10080
    unit, name, sha, size, version, signature = push.calls[0]
    assert (unit, name, version) == (UNIT, "app10080.bin", "dev-10080") and len(signature) == 120 and size == 4096
    with pytest.raises(updater.UpdateRefused, match="already sent build 10080"):
        ota.start(UNIT, folder, push)
    with pytest.raises(updater.UpdateRefused, match="already sent build 10080"):
        ota.start(UNIT, sign(home, tmp_path, 10070), push)
    ota.start(UNIT, sign(home, tmp_path, 10081), push)
    assert len(push.calls) == 2


def test_a_push_that_fails_is_a_plain_sentence(ota, home, tmp_path):
    def broken(*args, **kwargs):
        raise OSError("link down")

    with pytest.raises(updater.UpdateRefused, match="did not start the update"):
        ota.start(UNIT, sign(home, tmp_path, 10083), broken)


def test_the_battery_precondition(ota):
    ota.preflight(lambda name: {"ok": True, "percent": 80})
    ota.preflight(lambda name: {"ok": True, "percent": 20, "charging": True})
    ota.preflight(lambda name: {"ok": True})  # unknown does not block
    with pytest.raises(updater.UpdateRefused, match="Plug in its USB power cable"):
        ota.preflight(lambda name: {"ok": True, "percent": 20, "charging": False})


@pytest.mark.parametrize(
    ("kind", "extra", "expect"),
    [
        ("firmware_update_started", {}, "Download started"),
        ("firmware_update_progress", {"percent": 70}, "downloading 70 percent"),
        ("firmware_update_done", {}, "has not confirmed it yet"),
        ("firmware_update_validated", {}, "Validated, but not confirmed"),
        ("firmware_update_failed", {"reason": "hash mismatch"}, "Failed: hash mismatch"),
        ("firmware_update_rolled_back", {}, "Rolled back"),
    ],
)
def test_the_status_words_follow_the_events(ota, home, tmp_path, kind, extra, expect):
    ota.start(UNIT, sign(home, tmp_path, 10090), Push())
    dev_ota.note_event(kind, extra)
    assert expect.lower() in ota.status(UNIT, {"tag": "x"}, None)["verdict"].lower()


def test_a_crash_after_the_update_is_said(ota, home, tmp_path):
    ota.start(UNIT, sign(home, tmp_path, 10091), Push())
    dev_ota.note_event("firmware_update_done", {})
    verdict = ota.status(UNIT, {"tag": "x"}, {"reason": "PANIC", "task": "main"})["verdict"]
    assert "It crashed after the update: PANIC in main." in verdict


def test_the_live_push_serves_the_header_package_when_one_is_given():
    seen = {}
    voice = types.SimpleNamespace(
        serve_firmware_once=lambda path, device_id, signature=None: seen.update(signature=signature) or "http://host/x",
        call_device_tool=lambda *a, **k: {"started": True},
    )
    units = LiveUnits.__new__(LiveUnits)
    units.voice = voice
    units.push(UNIT, Path(__file__), "00" * 32, 1, "dev-1", signature=b"s" * 120)
    assert seen["signature"] == b"s" * 120


def _backend(tmp_path, pushed):
    backend = settings_page.SettingsBackend(devices=lambda: {UNIT: {}}, push=lambda *a, **k: pushed.append((a, k)))
    backend.store.path = tmp_path / "units.json"
    backend._extras = types.SimpleNamespace(_tool=types.SimpleNamespace(_call=lambda name, args, device_id="", timeout=0.0: {"ok": True, "percent": 90} if name == "self.battery.get_status" else {"ok": True, "tag": "v1"}))
    return backend


def test_the_routes_are_off_without_the_switch_and_need_local_admin_and_a_paired_robot(tmp_path, monkeypatch):
    backend = _backend(tmp_path, [])
    monkeypatch.setenv("MAIPAI_DEV_UNIT_TOOLS", "1")
    assert backend.route_post(f"/api/stackchan/unit/{UNIT}/dev/ota", {"folder": "x"}, False)[0] == 403
    assert backend.route_post("/api/stackchan/unit/11:22:33:44:55:66/dev/ota", {"folder": "x"}, True)[0] == 404
    status, _type, body = backend.route_get(f"/api/stackchan/unit/{UNIT}/dev/ota/status", "en", True)
    assert status == 200 and b"verdict" in body
    assert backend.route_get(f"/api/stackchan/unit/{UNIT}/dev/ota/status", "en", False)[0] == 403


def test_the_start_route_refuses_a_folder_outside_the_dev_home_and_pushes_a_signed_one(tmp_path, monkeypatch, home):
    pushed: list = []
    backend = _backend(tmp_path, pushed)
    monkeypatch.setenv("MAIPAI_DEV_UNIT_TOOLS", "1")
    monkeypatch.setenv("MAIPAI_DEV_RELEASE_DIR", str(home))
    monkeypatch.setenv("MAIPAI_BOT_DATA_DIR", str(tmp_path))
    status, answer = backend.route_post(f"/api/stackchan/unit/{UNIT}/dev/ota", {"folder": str(tmp_path)}, True)
    assert status == 400 and "Dev OTA only serves images" in answer["error"] and not pushed
    status, answer = backend.route_post(f"/api/stackchan/unit/{UNIT}/dev/ota", {"folder": str(sign(home, tmp_path, 10100))}, True)
    assert status == 200 and answer["build"] == 10100 and len(pushed) == 1


def test_the_done_and_validated_verdicts_say_what_the_robot_reports(ota, home, tmp_path):
    ota.start(UNIT, sign(home, tmp_path, 10095), Push())
    version = {"slot": "ota_1", "image": "installed by a signed update", "fw_build": 12081, "version": "1.6.2", "reset_reason": "software", "uptime_s": 40}
    dev_ota.note_event("firmware_update_done", {})
    done = ota.status(UNIT, version, None)["verdict"]
    assert "slot ota_1" in done and "build 12081" in done and "restart reason software" in done and "does not prove which image runs" in done
    dev_ota.note_event("firmware_update_validated", {})
    assert ota.status(UNIT, version, None)["verdict"].startswith("Validated, but not confirmed: the robot reports build 12081, not the build 10095")
    assert ota.status(UNIT, {**version, "fw_build": 10095}, None)["verdict"].startswith("Confirmed: the robot booted the update, reported it validated, and its build matches")
    assert "not answering" in ota.status(UNIT, None, None)["verdict"]
