"""Stage 4 step 29: fw-serial.py, fw-coredump.py and stackchan_flash_nonvs.py accept rfc2217:// and socket:// ports. Tested against a loopback fake
(a local TCP server and a fake esptool); no robot and no real network. Bootloader and partition table writes are refused over the network."""

from __future__ import annotations

import importlib.util
import socket
import stat
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


serial_net = _load("serial_net", ROOT / "scripts" / "serial_net.py")
fw_serial = _load("fw_serial_net", ROOT / "scripts" / "fw-serial.py")
fw_coredump = _load("fw_coredump_net", ROOT / "scripts" / "fw-coredump.py")
flash = _load("flash_nonvs_net", ROOT / "host" / "scripts" / "stackchan_flash_nonvs.py")


def test_port_addresses():
    assert serial_net.is_network_port("rfc2217://192.0.2.10:2217") and serial_net.is_network_port("socket://192.0.2.10:2000")
    assert not serial_net.is_network_port("/dev/cu.usbmodem1101")
    assert serial_net.check_port("/dev/cu.usbmodem1101") == "/dev/cu.usbmodem1101"
    assert serial_net.check_port("rfc2217://robot-bench.local:2217?ign_set_control") .startswith("rfc2217://")
    for bad in ("rfc2217://nohostport", "socket://192.0.2.10", "socket://a b:1", "rfc2217://;rm:1"):
        with pytest.raises(ValueError, match="rfc2217://HOST:PORT"):
            serial_net.check_port(bad)


def test_fw_serial_opens_a_socket_port_on_a_loopback_fake():
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]
    got = {}

    def serve():
        conn, _ = srv.accept()
        conn.sendall(b"hello from the fake robot\n")
        conn.settimeout(3)
        got["data"] = conn.recv(100)
        conn.close()

    t = threading.Thread(target=serve, daemon=True)
    t.start()
    s = fw_serial.open_port(f"socket://127.0.0.1:{port}")
    line = b""
    for _ in range(50):  # the port has a short read timeout; on a busy computer the fake's line can arrive after it
        line += s.readline()
        if line.endswith(b"\n"):
            break
    s.write(b"ping\n")
    s.close()
    t.join(5)
    srv.close()
    assert line == b"hello from the fake robot\n" and got["data"] == b"ping\n"


def test_fw_serial_builds_an_rfc2217_port_without_connecting():
    import serial

    s = serial.serial_for_url("rfc2217://127.0.0.1:1", do_not_open=True)
    assert type(s).__module__ == "serial.rfc2217"
    with pytest.raises(ValueError):
        fw_serial.open_port("rfc2217://nonsense")


def _fake_esptool(tmp_path: Path) -> Path:
    log = tmp_path / "esptool.log"
    tool = tmp_path / "bin" / "esptool.py"
    tool.parent.mkdir()
    tool.write_text(
        f"#!{sys.executable}\nimport sys\nopen({str(log)!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n"
        "if 'read_flash' in sys.argv:\n    open(sys.argv[-1], 'wb').write(b'\\xff' * int(sys.argv[sys.argv.index('read_flash') + 2], 16))\n"
    )
    tool.chmod(tool.stat().st_mode | stat.S_IXUSR)
    return tool


def test_fw_coredump_reads_over_the_network_without_the_usb_lock(tmp_path, monkeypatch):
    tool = _fake_esptool(tmp_path)
    monkeypatch.setenv("PATH", f"{tool.parent}:/usr/bin:/bin")
    lock = tmp_path / "lock"
    lock.write_text("held")
    monkeypatch.setattr(fw_coredump, "LOCK", lock)
    # a held USB lock blocks the cable but not a network port
    with pytest.raises(fw_coredump.DumpError, match="exists"):
        fw_coredump.read_partition("/dev/cu.usbmodem1", False)
    blob = fw_coredump.read_partition("socket://127.0.0.1:2000", False)
    assert len(blob) == fw_coredump.PARTITION_SIZE
    assert "--port socket://127.0.0.1:2000 read_flash" in (tmp_path / "esptool.log").read_text()
    with pytest.raises(fw_coredump.DumpError, match="rfc2217://HOST:PORT"):
        fw_coredump.read_partition("rfc2217://broken", False)


def _image(tmp_path: Path) -> Path:
    image = tmp_path / "image"
    image.mkdir()
    for name, _off in flash.PARTS:
        (image / name).write_bytes(name.encode() * 10)
    return image


def test_flash_over_the_network_refuses_bootloader_and_partition_table_writes(tmp_path):
    parts = flash.parts_to_write(_image(tmp_path), None)  # no backup: both would be written
    with pytest.raises(flash.FlashPlanError, match="only written over the USB cable"):
        flash.refuse_cable_only(parts, "rfc2217://192.0.2.10:2217")
    flash.refuse_cable_only(parts, "/dev/cu.usbmodem1")  # the cable may write them


def test_flash_over_the_network_writes_the_app_when_those_two_are_unchanged(tmp_path):
    image = _image(tmp_path)
    backup = bytearray(b"\xff" * flash.FLASH_SIZE)
    for name, off in flash.PARTS[:2]:
        data = (image / name).read_bytes()
        backup[off : off + len(data)] = data
    parts = flash.parts_to_write(image, bytes(backup))
    assert [off for off, _ in parts] == [0xD000, 0x20000, 0xA00000]
    flash.refuse_cable_only(parts, "socket://192.0.2.10:2000")
    cmd = flash.write_command("socket://192.0.2.10:2000", parts)
    assert "socket://192.0.2.10:2000" in cmd and "0x0" not in cmd[cmd.index("write_flash") :]


def test_main_dry_run_over_the_network_with_a_matching_backup(tmp_path, capsys):
    image = _image(tmp_path)
    backup = tmp_path / "backup.bin"
    data = bytearray(b"\xff" * flash.FLASH_SIZE)
    for name, off in flash.PARTS[:2]:
        blob = (image / name).read_bytes()
        data[off : off + len(blob)] = blob
    backup.write_bytes(bytes(data))
    assert flash.main(["--port", "rfc2217://192.0.2.10:2217", "--image", str(image), "--backup", str(backup), "--dry-run"]) == 0
    assert "DRY RUN" in capsys.readouterr().out
    # change the bootloader: the same call is now refused
    (image / "bootloader.bin").write_bytes(b"new bootloader" * 10)
    with pytest.raises(flash.FlashPlanError, match="USB cable"):
        flash.main(["--port", "rfc2217://192.0.2.10:2217", "--image", str(image), "--backup", str(backup), "--dry-run"])
