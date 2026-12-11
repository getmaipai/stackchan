"""The release gate (decision 23): a failed check, scan, exposure step or test stops the release before anything is built; a scan step that did not run stops it too."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# A stand-in for `uv build --wheel --offline --out-dir DIR SRC`: it writes an empty wheel named for the version in SRC/pyproject.toml, or fails when told to.
FAKE_UV = """#!/usr/bin/env bash
[ -z "${FAKE_UV_FAIL:-}" ] || { echo "no matching package in the offline cache" >&2; exit 1; }
[ "$1" = build ] || exit 2
out=""; src=""
while (($#)); do case "$1" in --out-dir) out="$2"; shift 2 ;; --*) shift ;; *) src="$1"; shift ;; esac; done
ver=$(sed -n 's/^version = "\\(.*\\)"$/\\1/p' "$src/pyproject.toml" | head -1)
mkdir -p "$out"; printf 'wheel' > "$out/maipai_bot-$ver-py3-none-any.whl"
"""


def _tree(tmp: Path, host_version: str = "1.0.0", **stubs: str) -> tuple[Path, list[str]]:
    scripts = tmp / "scripts"
    scripts.mkdir()
    shutil.copy(ROOT / "scripts" / "release.sh", scripts / "release.sh")
    defaults = {"build-clean-host-env.sh": "exit 0", "check.sh": "exit 0", "test-all.sh": "exit 0", "security-scan.py": "print('[PASS] x: ok')", "exposure-test.py": "print('[PASS] y: ok')"}
    defaults.update(stubs)
    for name, body in defaults.items():
        text = f"#!/usr/bin/env bash\n{body}\n" if name.endswith(".sh") else f"{body}\n"
        (scripts / name).write_text(text)
    build = tmp / "build"
    build.mkdir()
    (build / "flasher_args.json").write_text("{}")
    key = tmp / "key.pem"
    key.write_text("not a real key")
    out = tmp / "out"
    (tmp / "host").mkdir()
    (tmp / "host" / "pyproject.toml").write_text(f'[project]\nname = "maipai-bot"\nversion = "{host_version}"\n')
    bin_dir = tmp / "bin"
    bin_dir.mkdir()
    (bin_dir / "uv").write_text(FAKE_UV)
    (bin_dir / "uv").chmod(0o755)
    return out, ["env", f"PATH={bin_dir}:{os.environ['PATH']}", "bash", str(scripts / "release.sh"), "--build-dir", str(build), "--version", "1.0.0", "--date", "2026-11-18", "--build-number", "5", "--signing-key", str(key), "--minisign-key", str(key), "--last-build-file", str(tmp / "last"), "--output", str(out)]


def test_a_failing_check_stops_the_release_before_anything_is_built(tmp_path):
    out, cmd = _tree(tmp_path, **{"check.sh": "echo broken; exit 1"})
    run = subprocess.run(cmd, capture_output=True, text=True)
    assert run.returncode == 1 and "check FAILED" in run.stderr and "Nothing was built" in run.stderr
    assert not out.exists() or not any(out.iterdir())


def test_a_failing_test_run_stops_the_release(tmp_path):
    out, cmd = _tree(tmp_path, **{"test-all.sh": "exit 3"})
    run = subprocess.run(cmd, capture_output=True, text=True)
    assert run.returncode == 1 and "tests FAILED" in run.stderr


def test_a_scan_step_that_did_not_run_stops_the_release(tmp_path):
    out, cmd = _tree(tmp_path, **{"security-scan.py": "print('[NOT RUN] Secrets scan: gitleaks is not installed')"})
    run = subprocess.run(cmd, capture_output=True, text=True)
    assert run.returncode == 1 and "did not run or failed" in run.stderr and "NOT RUN" in run.stderr


def test_a_real_release_cannot_skip_the_gate(tmp_path):
    out, cmd = _tree(tmp_path)
    run = subprocess.run(cmd + ["--skip-gate"], capture_output=True, text=True)
    assert run.returncode != 0  # the flag does not exist any more


# ---- review fix: the web flasher's pinned key list ------------------------------------------------------------------

def _pinned_tree(tmp: Path, keys: list[str]) -> tuple[Path, list[str]]:
    import json

    out, cmd = _tree(tmp)
    shutil.rmtree(tmp / "host")
    shutil.copy(ROOT / "scripts" / "pinned-key-check.py", tmp / "scripts" / "pinned-key-check.py")
    (tmp / "flasher").mkdir()
    (tmp / "flasher" / "trusted-keys.json").write_text(json.dumps({"keys": keys}))
    (tmp / "host").symlink_to(ROOT / "host", target_is_directory=True)
    return out, cmd


def _ed25519_pair(tmp: Path, name: str) -> tuple[Path, str]:
    from maipai_body.bodies.stackchan.firmware.openssl_cli import openssl_cli

    key = tmp / f"{name}.pem"
    subprocess.run([openssl_cli(), "genpkey", "-algorithm", "Ed25519", "-out", str(key)], check=True, capture_output=True)
    pub = subprocess.run([openssl_cli(), "pkey", "-in", str(key), "-pubout"], check=True, capture_output=True).stdout.decode()
    return key, pub


def test_review_fix_a_real_release_is_refused_while_the_pinned_key_list_is_empty(tmp_path):
    out, cmd = _pinned_tree(tmp_path, [])
    run = subprocess.run(cmd, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(ROOT / "host")})
    assert run.returncode == 1 and "pinned-key FAILED" in run.stderr and "Nothing was built" in run.stderr
    assert not out.exists() or not any(out.iterdir())


def test_review_fix_the_pinned_key_check_wants_the_signing_key_in_the_list(tmp_path):
    import sys

    key, pub = _ed25519_pair(tmp_path, "real")
    _, other_pub = _ed25519_pair(tmp_path, "other")
    keys = tmp_path / "trusted-keys.json"

    def check(listed: list[str]):
        import json

        keys.write_text(json.dumps({"keys": listed}))
        return subprocess.run([sys.executable, str(ROOT / "scripts" / "pinned-key-check.py"), str(keys), str(key)], capture_output=True, text=True,
                              env={**os.environ, "PYTHONPATH": str(ROOT / "host")})

    assert check([pub]).returncode == 0
    assert check([other_pub, pub]).returncode == 0
    empty = check([])
    assert empty.returncode == 1 and "empty" in empty.stderr
    wrong = check([other_pub])
    assert wrong.returncode == 1 and "not the key" in wrong.stderr
    junk = check(["not a pem"])
    assert junk.returncode == 1 and "damaged" in junk.stderr


def test_a_test_release_does_not_need_a_pinned_key(tmp_path):
    """A --test-key release is flashed with the test box, so the empty pinned list does not stop its gate."""
    out, cmd = _pinned_tree(tmp_path, [])
    i = cmd.index("--signing-key")
    cmd = cmd[:i] + ["--test-key", "--with-gate"] + cmd[i + 2 :]
    run = subprocess.run(cmd, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(ROOT / "host")})
    assert "pinned-key" not in run.stderr
    assert "release gate: passed" in run.stdout + run.stderr


# ---- the host wheel goes into the release folder before the signed list is made --------------------------------------------

def _host_version() -> str:
    import tomllib

    return tomllib.loads((ROOT / "host" / "pyproject.toml").read_text())["project"]["version"]


def _test_release(tmp: Path, version: str, host_version: str = "1.0.0", extra_env: dict[str, str] | None = None) -> tuple[Path, subprocess.CompletedProcess]:
    out, cmd = _tree(tmp, host_version)
    i = cmd.index("--signing-key")
    cmd = cmd[:i] + ["--test-key"] + cmd[i + 4 :]  # drop --signing-key KEY --minisign-key KEY
    cmd[cmd.index("--version") + 1] = version
    return out, subprocess.run(cmd, capture_output=True, text=True, env={**os.environ, **(extra_env or {})})


def test_a_wheel_of_another_version_stops_the_release_before_the_folder_is_made(tmp_path):
    out, run = _test_release(tmp_path, "1.0.0", host_version="9.9.9")
    assert run.returncode == 2 and "9.9.9" in run.stderr and "1.0.0" in run.stderr and "Nothing was released" in run.stderr
    assert not out.exists()


def test_a_failed_wheel_build_says_what_to_do_and_makes_no_folder(tmp_path):
    out, run = _test_release(tmp_path, "1.0.0", extra_env={"FAKE_UV_FAIL": "1"})
    assert run.returncode == 1 and "uv build --wheel" in run.stderr and "Nothing was released" in run.stderr
    assert not out.exists()


def test_a_missing_build_tool_says_what_to_install(tmp_path):
    out, cmd = _tree(tmp_path)
    (tmp_path / "bin" / "uv").unlink()
    i = cmd.index("--signing-key")
    cmd = cmd[:i] + ["--test-key"] + cmd[i + 4 :]
    cmd[1] = f"PATH={tmp_path / 'bin'}:/usr/bin:/bin"  # no uv anywhere on the path
    run = subprocess.run(cmd, capture_output=True, text=True)
    assert run.returncode == 1 and "uv" in run.stderr and "brew install uv" in run.stderr
    assert not out.exists()


def test_the_signed_list_names_exactly_one_wheel_and_it_has_the_release_version(tmp_path):
    import json

    if shutil.which("minisign") is None:
        import pytest

        pytest.skip("the signed list needs minisign (brew install minisign)")
    version = _host_version()
    out, cmd = _tree(tmp_path, version)
    for name in ("check-no-keys.py",):
        shutil.copy(ROOT / "scripts" / name, tmp_path / "scripts" / name)
    shutil.rmtree(tmp_path / "host")
    (tmp_path / "host").symlink_to(ROOT / "host", target_is_directory=True)
    build = tmp_path / "build"
    (build / "bootloader").mkdir()
    (build / "partition_table").mkdir()
    (build / "bootloader" / "bootloader.bin").write_bytes(b"B" * 64)
    (build / "partition_table" / "partition-table.bin").write_bytes(b"P" * 32)
    (build / "xiaozhi.bin").write_bytes(b"APP" * 100)
    (build / "flasher_args.json").write_text(json.dumps({
        "flash_settings": {"flash_mode": "dio", "flash_size": "16MB", "flash_freq": "80m"},
        "flash_files": {"0x0": "bootloader/bootloader.bin", "0x8000": "partition_table/partition-table.bin", "0x20000": "xiaozhi.bin"},
        "extra_esptool_args": {"chip": "esp32s3"},
    }))
    i = cmd.index("--signing-key")
    cmd = cmd[:i] + ["--test-key"] + cmd[i + 4 :]
    cmd[cmd.index("--version") + 1] = version
    run = subprocess.run(cmd, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(ROOT / "host")})
    assert run.returncode == 0, run.stderr + run.stdout
    wheels = [n for n in os.listdir(out) if n.endswith(".whl")]
    assert wheels == [f"maipai_bot-{version}-py3-none-any.whl"]
    listed = [line for line in (out / "SHA256SUMS").read_text().splitlines() if line.endswith(".whl")]
    assert len(listed) == 1 and listed[0].endswith(f"./{wheels[0]}")


# ---- the unit firmware version of the release (lane brief fwexpect) -------------------------------------------------
# The pinned flash-manifest schema refuses extra fields, so the version rides in `unit-version.json`, signed with the release key and listed in SHA256SUMS.

def _unit_release(tmp: Path, *extra: str, description: dict | None = None) -> tuple[subprocess.CompletedProcess, Path]:
    import json
    import sys

    sys.path.insert(0, str(Path(__file__).parent))
    from test_release_and_update_vectors import _fake_build

    build = _fake_build(tmp / "build")
    if description is not None:
        (build / "project_description.json").write_text(json.dumps(description))
    out = tmp / "rel"
    env = {**os.environ, "MAIPAI_RELEASE_NO_HOST_WHEEL": "1"}
    run = subprocess.run(["bash", str(ROOT / "scripts" / "release.sh"), "--build-dir", str(build), "--version", "2.0.0", "--date", "2026-11-18", "--build-number", "3", "--test-key", "--output", str(out), *extra], capture_output=True, text=True, env=env)
    return run, out


def test_the_release_carries_the_unit_firmware_version_signed_with_the_release_key(tmp_path):
    import json

    from maipai_body.bodies.stackchan.firmware.flash_manifest import verify_manifest

    run, out = _unit_release(tmp_path, description={"project_version": "1.6.2-maipai.1"})
    assert run.returncode == 0, run.stderr + run.stdout
    info = json.loads((out / "unit-version.json").read_text())
    assert info["unit_version"] == "1.6.2-maipai.1" and info["release_version"] == "2.0.0"
    assert verify_manifest(info, out / "release-key.pub.pem")
    info["unit_version"] = "9.9.9"
    assert not verify_manifest(info, out / "release-key.pub.pem")   # a changed version no longer verifies
    sums = out / "SHA256SUMS"
    if sums.is_file():
        assert "./unit-version.json" in sums.read_text()
    assert "unit_version" not in json.loads((out / "flash-manifest.json").read_text())   # the pinned manifest schema refuses extra fields


def test_the_unit_version_can_be_named_when_the_build_has_no_description(tmp_path):
    import json

    run, out = _unit_release(tmp_path, "--unit-version", "1.7.0-maipai.2")
    assert run.returncode == 0, run.stderr + run.stdout
    assert json.loads((out / "unit-version.json").read_text())["unit_version"] == "1.7.0-maipai.2"


def test_a_release_without_a_unit_version_says_so_and_writes_no_file(tmp_path):
    run, out = _unit_release(tmp_path)
    assert run.returncode == 0, run.stderr + run.stdout
    assert not (out / "unit-version.json").exists()
    assert "no unit firmware version" in run.stderr and "--unit-version" in run.stderr


def test_a_malformed_unit_version_stops_the_release(tmp_path):
    run, out = _unit_release(tmp_path, "--unit-version", "latest")
    assert run.returncode == 2 and "unit firmware version" in run.stderr and "1.6.2-maipai.1" in run.stderr
    assert not out.exists()
