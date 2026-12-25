# ruff: noqa: E501
"""The release files MaiPai Home checks: the signed list in Home's envelope shape, and the bundle builder's refusals."""

from __future__ import annotations

import base64
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from maipai_body.bodies.stackchan.firmware.flash_manifest import verify_detached
from maipai_body.bodies.stackchan.firmware.openssl_cli import openssl_cli

ROOT = Path(__file__).resolve().parents[2]
SIGN = ROOT / "scripts" / "sign-release-sums.sh"
BUNDLE = ROOT / "scripts" / "build-hub-bundle.sh"

pytestmark = pytest.mark.skipif(shutil.which("minisign") is None, reason="minisign is not installed")


def _keys(tmp_path: Path) -> tuple[Path, Path]:
    key = tmp_path / "release.pem"
    subprocess.run([openssl_cli(), "genpkey", "-algorithm", "Ed25519", "-out", str(key)], check=True, capture_output=True)
    mini = tmp_path / "mini.key"
    subprocess.run(["minisign", "-G", "-W", "-f", "-p", str(tmp_path / "mini.pub"), "-s", str(mini)], check=True, capture_output=True)
    return key, mini


def _stage(tmp_path: Path) -> Path:
    stage = tmp_path / "stage"
    stage.mkdir()
    (stage / "bot-darwin-arm64.tar.gz").write_bytes(b"bundle")
    (stage / "maipai_bot-9.9.9-py3-none-any.whl").write_bytes(b"wheel")
    bundle = hashlib.sha256(b"bundle").hexdigest()
    wheel = hashlib.sha256(b"wheel").hexdigest()
    # Both line forms live in one list: `./name` as release.sh writes it, a plain name as Home matches it.
    (stage / "SHA256SUMS").write_text(f"{wheel}  ./maipai_bot-9.9.9-py3-none-any.whl\n{bundle}  bot-darwin-arm64.tar.gz\n")
    return stage


def _sign(stage: Path, key: Path, mini: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", str(SIGN), "--signing-key", str(key), "--minisign-key", str(mini), str(stage)], capture_output=True, text=True
    )


def test_the_signed_list_carries_the_envelope_home_verifies(tmp_path):
    key, mini = _keys(tmp_path)
    stage = _stage(tmp_path)
    shutil.copy(tmp_path / "mini.pub", stage / "minisign.pub")  # release.sh lists it, so the new signature is checked against it
    with (stage / "SHA256SUMS").open("a") as sums:
        sums.write(f"{hashlib.sha256((stage / 'minisign.pub').read_bytes()).hexdigest()}  ./minisign.pub\n")
    done = _sign(stage, key, mini)
    assert done.returncode == 0, done.stderr
    envelope = json.loads((stage / "SHA256SUMS.sig.json").read_text())
    sums = (stage / "SHA256SUMS").read_bytes()
    assert envelope["signed"] == {"sha256": hashlib.sha256(sums).hexdigest()}
    payload = json.dumps(envelope["signed"], sort_keys=True, separators=(",", ":")).encode()
    pub = tmp_path / "release.pub.pem"
    pub.write_bytes(subprocess.run([openssl_cli(), "pkey", "-in", str(key), "-pubout"], check=True, capture_output=True).stdout)
    assert verify_detached(payload, base64.b64decode(envelope["signatures"][0]["sig"]), pub)
    der = subprocess.run([openssl_cli(), "pkey", "-in", str(key), "-pubout", "-outform", "DER"], check=True, capture_output=True).stdout
    assert envelope["signatures"][0]["keyid"] == hashlib.sha256(der[-32:]).hexdigest()[:16]
    assert (stage / "SHA256SUMS.minisig").is_file()


def test_a_changed_file_is_not_signed(tmp_path):
    key, mini = _keys(tmp_path)
    stage = _stage(tmp_path)
    (stage / "bot-darwin-arm64.tar.gz").write_bytes(b"changed after the list was written")
    done = _sign(stage, key, mini)
    assert done.returncode == 1
    assert "does not match" in done.stderr
    assert not (stage / "SHA256SUMS.sig.json").exists()


def test_a_file_missing_from_the_list_is_not_signed(tmp_path):
    key, mini = _keys(tmp_path)
    stage = _stage(tmp_path)
    (stage / "stackchan-firmware-9.9.9.tar.gz").write_bytes(b"not listed")
    done = _sign(stage, key, mini)
    assert done.returncode != 0
    assert "stackchan-firmware-9.9.9.tar.gz" in done.stderr
    assert not (stage / "SHA256SUMS.sig.json").exists()


def test_the_bundle_builder_refuses_a_wheel_of_another_version(tmp_path):
    wheel = tmp_path / "maipai_bot-0.0.1-py3-none-any.whl"
    wheel.write_bytes(b"x")
    done = subprocess.run(["bash", str(BUNDLE), "v9.9.9", "darwin-arm64", str(wheel), str(tmp_path / "out")], capture_output=True, text=True)
    assert done.returncode == 2
    assert "is not version 9.9.9" in done.stderr
    assert not (tmp_path / "out").exists()


def test_the_bundle_builder_names_the_one_platform_it_builds(tmp_path):
    done = subprocess.run(["bash", str(BUNDLE), "v9.9.9", "linux-x64", str(tmp_path / "w.whl"), str(tmp_path / "out")], capture_output=True, text=True)
    assert done.returncode == 2
    assert "darwin-arm64" in done.stderr


RUNS = ROOT / "scripts" / "check-hub-bundle-runs.py"


def _fake_bundle(tmp_path, launcher: str):
    bot = tmp_path / "bot" / "bin"
    bot.mkdir(parents=True)
    script = bot / "maipai-bot-host"
    script.write_text(launcher)
    script.chmod(0o755)
    bundle = tmp_path / "bot-darwin-arm64.tar.gz"
    subprocess.run(["tar", "-czf", str(bundle), "-C", str(tmp_path), "bot"], check=True)
    return bundle


def test_a_bundle_that_stops_at_start_fails_the_run_check(tmp_path):
    # Release 0.3.1 answered --help, then stopped when Home started it: the bundled Python lacked the call the encrypted link needs.
    bundle = _fake_bundle(tmp_path, "#!/bin/sh\necho \"AttributeError: 'SSLContext' object has no attribute 'set_psk_server_callback'\" >&2\nexit 1\n")
    done = subprocess.run([sys.executable, str(RUNS), str(bundle), "--seconds", "2", "--start-timeout", "10"], capture_output=True, text=True)
    assert done.returncode == 1
    assert "stopped with code 1 before its voice port opened" in done.stderr
    assert "set_psk_server_callback" in done.stderr


def test_a_bundle_that_opens_its_voice_port_then_stops_fails_the_run_check(tmp_path):
    launcher = f"""#!/bin/sh
while [ "$1" != "--voice-port" ]; do shift; done
exec {sys.executable} -c 'import socket,sys,time; s=socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(("127.0.0.1", int(sys.argv[1]))); s.listen(); s.accept(); time.sleep(1); sys.exit(1)' "$2"
"""
    bundle = _fake_bundle(tmp_path, launcher)
    done = subprocess.run([sys.executable, str(RUNS), str(bundle), "--seconds", "5", "--start-timeout", "10"], capture_output=True, text=True)
    assert done.returncode == 1
    assert "Nothing was released" in done.stderr


def test_a_bundle_that_keeps_its_voice_port_open_passes_the_run_check(tmp_path):
    launcher = f"""#!/bin/sh
while [ "$1" != "--voice-port" ]; do shift; done
exec {sys.executable} -c 'import socket,sys; s=socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(("127.0.0.1", int(sys.argv[1]))); s.listen()
while True: s.accept()[0].close()' "$2"
"""
    bundle = _fake_bundle(tmp_path, launcher)
    done = subprocess.run([sys.executable, str(RUNS), str(bundle), "--seconds", "2", "--start-timeout", "10"], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert "bundle runs" in done.stdout


def test_the_bundle_builder_pins_a_python_the_encrypted_link_can_use():
    text = BUNDLE.read_text()
    assert "cpython-3.13." in text and "cpython-3.12." not in text
    assert "--python-version 3.12" not in text
    assert "check-hub-bundle-runs.py" in text


def test_the_start_check_never_takes_the_encrypted_links_fixed_ports():
    """A check that binds 18775, 18776 and 8777 keeps a real robot program on the same computer off its encrypted link."""
    source = (ROOT / "scripts" / "check-hub-bundle-runs.py").read_text()
    for name in ("MAIPAI_LINK_VOICE_PORT", "MAIPAI_LINK_AVATAR_PORT", "MAIPAI_LINK_HTTP_PORT"):
        assert name in source
