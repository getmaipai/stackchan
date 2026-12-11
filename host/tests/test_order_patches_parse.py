"""Every patch in firmware/patches/ORDER parses with the tool the build uses (scripts/fw-rebuild.sh: awk from the first "diff --git" or "--- " line, then git apply),
and starts its first hunk with "diff --git" so the tests that slice on that text work (the 2026-11-20 red test: five patches had no such line)."""
import shutil
import subprocess
from pathlib import Path

import pytest

PATCHES = Path(__file__).resolve().parents[2] / "firmware" / "patches"
NAMES = [l.strip() for l in (PATCHES / "ORDER").read_text().splitlines() if l.strip() and not l.startswith("#")]


def _diff_part(text: str) -> str:
    """The same cut as fw-rebuild.sh: awk '/^diff --git|^--- /{p=1} p'."""
    out, on = [], False
    for line in text.splitlines(True):
        if line.startswith("diff --git") or line.startswith("--- "):
            on = True
        if on:
            out.append(line)
    return "".join(out)


@pytest.mark.parametrize("name", NAMES)
def test_patch_is_git_format_and_parses(name: str, tmp_path: Path) -> None:
    text = (PATCHES / name).read_text()
    assert "diff --git" in text, f"{name} has no 'diff --git' line. Regenerate it in git format (diff --git a/X b/X before each --- line)."
    body = _diff_part(text)
    assert body.startswith("diff --git"), f"{name}: the first hunk must start with 'diff --git'."
    if shutil.which("git") is None:
        pytest.skip("git is not installed")
    (tmp_path / "p.diff").write_text(body)
    run = subprocess.run(["git", "apply", "--numstat", str(tmp_path / "p.diff")], capture_output=True, text=True)
    assert run.returncode == 0, f"{name}: git cannot read it: {run.stderr}"
