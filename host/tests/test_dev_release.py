"""The DEV TEST release path: scripts/make-dev-release.sh and release.sh --dev-key. A dev key never reaches the real release gate. Placement: host-side test."""
from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_the_scripts_parse():
    for name in ("release.sh", "make-dev-release.sh", "run-host-lab.sh"):
        assert subprocess.run(["bash", "-n", str(ROOT / "scripts" / name)]).returncode == 0, name


def test_a_missing_dev_key_is_refused_with_the_fix(tmp_path):
    (tmp_path / "flasher_args.json").write_text("{}")
    done = subprocess.run(["bash", str(ROOT / "scripts" / "release.sh"), "--build-dir", str(tmp_path), "--version", "1.0.0", "--date", "2026-11-20", "--build-number", "1",
                           "--dev-key", str(tmp_path / "nope.pem")], capture_output=True, text=True)
    assert done.returncode == 2 and "make-dev-release.sh" in done.stderr


def test_a_real_release_still_needs_the_owners_key(tmp_path):
    (tmp_path / "flasher_args.json").write_text("{}")
    done = subprocess.run(["bash", str(ROOT / "scripts" / "release.sh"), "--build-dir", str(tmp_path), "--version", "1.0.0", "--date", "2026-11-20", "--build-number", "1"],
                          capture_output=True, text=True)
    assert done.returncode == 2 and "signing-key" in done.stderr


def test_the_dev_key_is_never_in_the_repo_or_the_trusted_list():
    assert "dev-release" not in (ROOT / "flasher" / "trusted-keys.json").read_text()
    text = (ROOT / "scripts" / "make-dev-release.sh").read_text()
    assert "$HOME/.config/maipai/dev-release" in text and "chmod 600" in text and "chmod 700" in text


def test_the_lab_gets_its_own_robot_toml_and_never_edits_the_live_one():
    text = (ROOT / "scripts" / "run-host-lab.sh").read_text()
    assert 'LAB_TOML="$LAB_DATA/robot.toml"' in text and "MAIPAI_ROBOT_TOML" in text and ">> \"$HOME/.config/maipai/robot.toml\"" not in text
