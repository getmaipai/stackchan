"""scripts/no-vendored-downloads.sh fails when a downloaded third-party file is tracked (org rule: download, don't vendor)."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "no-vendored-downloads.sh"


def _repo(tmp_path):
    (tmp_path / "scripts").mkdir()
    shutil.copy(SCRIPT, tmp_path / "scripts" / SCRIPT.name)

    def git(*args):
        return subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-q")
    return tmp_path, git


def _run(path):
    return subprocess.run(["bash", str(path / "scripts" / SCRIPT.name)], capture_output=True, text=True)


def test_a_clean_tree_passes(tmp_path):
    repo, git = _repo(tmp_path)
    (repo / "flasher" / "vendor").mkdir(parents=True)
    (repo / "flasher" / "vendor" / "esptool-js-0.7.0.js").write_text("x")  # the older copy is not this check's concern
    (repo / "flasher" / "esp-web-tools.PIN").write_text("package=esp-web-tools\n")
    git("add", "-A")
    assert _run(repo).returncode == 0


@pytest.mark.parametrize(
    "path",
    [
        "flasher/vendor/esp-web-tools-10.5.2/install-button.js",
        "flasher/vendor/esp-web-tools-LICENSE.txt",
        "host/maipai_body/_download/esp-web-tools/install-button.js",
        "host/maipai_body/_download/anything.bin",
    ],
)
def test_a_tracked_copy_fails_and_the_message_says_what_to_do(tmp_path, path):
    repo, git = _repo(tmp_path)
    (repo / path).parent.mkdir(parents=True)
    (repo / path).write_text("x")
    git("add", "-f", "-A")
    result = _run(repo)
    assert result.returncode == 1 and path in result.stderr
    assert "git rm" in result.stderr and "fetch-esp-web-tools.sh" in result.stderr


def test_an_untracked_download_does_not_fail(tmp_path):
    repo, _ = _repo(tmp_path)
    folder = repo / "host" / "maipai_body" / "_download" / "esp-web-tools"
    folder.mkdir(parents=True)
    (folder / "install-button.js").write_text("x")  # downloaded and left untracked (git-ignored in the real repo)
    assert _run(repo).returncode == 0


def test_the_real_repository_passes_and_check_sh_calls_it():
    assert _run(ROOT).returncode == 0
    assert "scripts/no-vendored-downloads.sh" in (ROOT / "scripts" / "check.sh").read_text()
    assert "host/maipai_body/_download/" in (ROOT / ".gitignore").read_text()
