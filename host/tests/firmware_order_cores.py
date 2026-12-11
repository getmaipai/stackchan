# ruff: noqa: E501
"""The unit's pure C headers (``*_core.h``) as the whole of ``firmware/patches/ORDER`` leaves them.

Tests that compile a core must test the header the unit runs, not the one file a single patch added: later patches (K10 adds
a pack type, K11 changes the screen words) edit headers that earlier ones created. One shared copy per test session."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PATCHES = ROOT / "firmware" / "patches"
_CACHE: dict[str, Path] = {}


def build_cores(work: Path) -> Path:
    """Applies every patch on ORDER to an empty folder, keeping the ``hal/*_core.h`` files and the generated emotions table."""
    if shutil.which("git") is None:
        pytest.skip("git is not installed")
    names = [
        n.strip()
        for n in (PATCHES / "ORDER").read_text().splitlines()
        if n.strip() and not n.startswith("#")
    ]
    sf202 = "SF202-kit-privacy-frames.patch"
    if sf202 not in names and (PATCHES / sf202).exists():
        names.append(sf202)
    sf203 = "SF203-kit-error-source.patch"
    if sf203 not in names and (PATCHES / sf203).exists():
        names.append(sf203)
    sf204 = "SF204-record-kit-face.patch"
    if sf204 not in names and (PATCHES / sf204).exists():
        names.append(sf204)
    sf212 = "SF212-kit-status-look.patch"
    if sf212 not in names and (PATCHES / sf212).exists():
        names.append(sf212)
    sf214 = "SF214-kit-listening-muted-rows-v11.patch"
    if sf214 not in names and (PATCHES / sf214).exists():
        names.append(sf214)
    for name in names:
        text = (PATCHES / name).read_text()
        diff = work / "p.diff"
        start = min(i for i in (text.find("diff --git"), text.find("\n--- ")) if i >= 0)
        diff.write_text(text[start:].lstrip("\n"))
        run = subprocess.run(
            ["git", "apply", "--include=firmware/main/hal/*_core.h", "--include=firmware/main/hal/maipai_emotions_table.h", "--include=firmware/main/hal/maipai_kit_anim_const.h", "--include=firmware/portal/*", "--include=firmware/main/hal/maipai_beat.h", "--include=firmware/main/hal/maipai_diag_bundle.h", "--include=firmware/main/hal/maipai_music_judge.h", str(diff)],
            cwd=work,
            capture_output=True,
            text=True,
        )
        assert run.returncode == 0, f"{name}: {run.stderr}"
    hal = work / "firmware" / "main" / "hal"
    hal.mkdir(parents=True, exist_ok=True)
    for header in (work / "firmware" / "portal").glob("*_core.h"):  # the portal's cores (captive, provisioning, Improv) sit beside the portal
        shutil.copy(header, hal / header.name)
    emotion_table = hal / "maipai_emotions_table.h"
    if not emotion_table.exists():
        raise AssertionError("The ordered firmware patches did not add maipai_emotions_table.h")
    return hal


def cores_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    if "dir" not in _CACHE:
        _CACHE["dir"] = build_cores(tmp_path_factory.mktemp("ordercores"))
    return _CACHE["dir"]
