"""Check the committed base-kit first frames against the firmware's C renderer."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PATCHES = ROOT / "firmware" / "patches"
PACK = ROOT / "docs/design/base-kit.mpk2"
RECIPES = ROOT / "docs/design/base-kit-recipes.json"
HEADER = "firmware/main/hal/maipai_basekit_data.h"


def _tree_root() -> Path | None:
    value = os.environ.get("MAIPAI_FW_TREE_ROOT")
    if value:
        candidate = Path(value)
        return candidate if (candidate / "firmware/main/hal/maipai_kit_core.h").is_file() else None
    candidate = Path.home() / "esp/stackchan-rebuild/main-ref"
    return candidate if (candidate / "firmware/main/hal/maipai_kit_core.h").is_file() else None


def _module():
    spec = importlib.util.spec_from_file_location("embed_base_kit", ROOT / "scripts/embed-base-kit.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _committed_header() -> str:
    tree = os.environ.get("MAIPAI_FW_TREE_ROOT")
    if tree and (Path(tree) / HEADER).is_file():
        return (Path(tree) / HEADER).read_text()
    if shutil.which("git") is None:
        pytest.skip("git is required to reconstruct the committed header")
    names = [line.strip() for line in (PATCHES / "ORDER").read_text().splitlines() if line.strip() and not line.startswith("#")]
    touches = [PATCHES / name for name in names if f"b/{HEADER}" in (PATCHES / name).read_text(errors="replace")]
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["git", "init", "-q", tmp], check=True)
        for patch in touches:
            run = subprocess.run(["git", "-C", tmp, "apply", f"--include={HEADER}", str(patch)], capture_output=True, text=True)
            assert run.returncode == 0, run.stderr
        return (Path(tmp) / HEADER).read_text()


def test_base_first_frames_regenerate_exactly_from_firmware_renderer():
    tree = _tree_root()
    if tree is None:
        pytest.skip("no firmware replay tree available; set MAIPAI_FW_TREE_ROOT to run first-frame drift check")
    generated = _module().render(PACK.read_bytes(), json.loads(RECIPES.read_text()), tree / "firmware/main/hal")
    assert generated == _committed_header(), "base-kit first-frame data drifted; regenerate with scripts/embed-base-kit.py and rebuild SF208"
