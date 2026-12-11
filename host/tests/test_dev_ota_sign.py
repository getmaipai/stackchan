"""The dev OTA sign script: it signs an app-only image out of process with the dev key (never the release key) and verifies
the signed folder the way the unit checks it (detached image signature plus the signed update header, docs/design/dev-ota.md)."""

import hashlib
import importlib.util
import json
import os
import subprocess
from pathlib import Path

import pytest

from maipai_body.bodies.stackchan.firmware import update_header as uh
from maipai_body.bodies.stackchan.firmware.flash_manifest import verify_detached
from maipai_body.bodies.stackchan.firmware.openssl_cli import openssl_cli

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "dev-ota-sign.py"


def load_script():
    spec = importlib.util.spec_from_file_location("dev_ota_sign", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def home(tmp_path):
    directory = (tmp_path / "dev-home").resolve()
    directory.mkdir()
    os.chmod(directory, 0o700)
    return directory


@pytest.fixture
def key(home):
    path = home / "dev-release-key.pem"
    subprocess.run([openssl_cli(), "genpkey", "-algorithm", "Ed25519", "-out", str(path)], check=True, capture_output=True)
    os.chmod(path, 0o600)
    return path


def test_the_folder_has_the_signed_files_with_private_modes(tmp_path, home, key, capsys):
    image = tmp_path / "app.bin"
    image.write_bytes(b"dev app image")
    assert load_script().main([str(image), "--home-dir", str(home)]) == 0
    out = home / "ota" / "build-1"
    assert out.is_dir() and out.stat().st_mode & 0o777 == 0o700
    assert (out / "app.bin").read_bytes() == b"dev app image"
    assert len((out / "app.bin.sig").read_bytes()) == 64
    assert len((out / "app.bin.hdr").read_bytes()) == uh.HEADER_LEN
    assert len((out / "app.bin.hdr.sig").read_bytes()) == 64
    assert (out / "dev-key.pub.pem").read_bytes().startswith(b"-----BEGIN PUBLIC KEY-----")
    for name in ("app.bin", "app.bin.sig", "app.bin.hdr", "app.bin.hdr.sig", "dev-key.pub.pem", "dev-ota.json"):
        assert (out / name).stat().st_mode & 0o777 == 0o600, name
    info = json.loads((out / "dev-ota.json").read_text())
    assert info["name"] == "app.bin"
    assert info["build"] == 1
    assert info["sha256"] == hashlib.sha256(b"dev app image").hexdigest()
    assert info["size"] == len(b"dev app image")
    assert info["board_id"] == "m5cores3"
    assert info["signed_with"] == "dev key"
    assert isinstance(info["created"], int)
    lines = capsys.readouterr().out.splitlines()
    assert f"dev-ota: build 1 ready in {out}" in lines
    assert any(info["sha256"] in line for line in lines)


def test_the_output_verifies_like_the_unit_checks_it(tmp_path, home, key):
    image = tmp_path / "app.bin"
    data = bytes(range(256)) * 16
    image.write_bytes(data)
    assert load_script().main([str(image), "--home-dir", str(home)]) == 0
    out = home / "ota" / "build-1"
    pub = out / "dev-key.pub.pem"
    assert verify_detached((out / "app.bin").read_bytes(), (out / "app.bin.sig").read_bytes(), pub)
    package = (out / "app.bin.hdr").read_bytes() + (out / "app.bin.hdr.sig").read_bytes()
    assert uh.verify_package(package, data, pub, installed_build=None, board_id=b"m5cores3").ok


def test_the_build_counter_increments_and_is_used(tmp_path, home, key):
    image = tmp_path / "app.bin"
    image.write_bytes(b"one")
    assert load_script().main([str(image), "--home-dir", str(home)]) == 0
    assert (home / "build-number.txt").read_text() == "1\n"
    assert (home / "ota" / "build-1" / "app.bin").is_file()
    image.write_bytes(b"two")
    assert load_script().main([str(image), "--home-dir", str(home)]) == 0
    assert (home / "build-number.txt").read_text() == "2\n"
    assert (home / "ota" / "build-2" / "app.bin").read_bytes() == b"two"


def test_a_key_outside_the_home_dir_is_refused(tmp_path, home, key, capsys):
    image = tmp_path / "app.bin"
    image.write_bytes(b"one")
    other = tmp_path / "elsewhere-key.pem"
    other.write_bytes(key.read_bytes())
    with pytest.raises(SystemExit) as exc:
        load_script().main([str(image), "--home-dir", str(home), "--key", str(other)])
    assert exc.value.code == 2
    expected = f"The dev OTA signs only with the dev key in {home}. Use that key, never the release key."
    assert expected in capsys.readouterr().err


def test_a_missing_key_is_refused_with_the_plain_sentence(tmp_path, home, capsys):
    image = tmp_path / "app.bin"
    image.write_bytes(b"one")
    with pytest.raises(SystemExit) as exc:
        load_script().main([str(image), "--home-dir", str(home)])
    assert exc.value.code == 2
    assert "There is no dev key yet. Run scripts/make-dev-release.sh once to make it." in capsys.readouterr().err


def test_an_image_over_16_mib_is_refused(tmp_path, home, key, capsys):
    image = tmp_path / "big.bin"
    with open(image, "wb") as handle:  # sparse: only the size matters
        handle.seek(16 * 1024 * 1024)
        handle.write(b"\0")
    with pytest.raises(SystemExit) as exc:
        load_script().main([str(image), "--home-dir", str(home)])
    assert exc.value.code == 2
    assert "16 MiB" in capsys.readouterr().err
    assert not (home / "ota").exists()


def test_a_second_run_with_a_higher_build_gives_a_new_folder(tmp_path, home, key):
    image = tmp_path / "app.bin"
    image.write_bytes(b"v3")
    assert load_script().main([str(image), "--home-dir", str(home), "--build", "3"]) == 0
    assert (home / "ota" / "build-3" / "app.bin").read_bytes() == b"v3"
    assert json.loads((home / "ota" / "build-3" / "dev-ota.json").read_text())["build"] == 3
    image.write_bytes(b"v5")
    assert load_script().main([str(image), "--home-dir", str(home), "--build", "5"]) == 0
    assert (home / "ota" / "build-5" / "app.bin").read_bytes() == b"v5"
    assert (home / "ota" / "build-3" / "app.bin").read_bytes() == b"v3"  # the first folder is untouched
