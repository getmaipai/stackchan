"""The clean reference firmware tree (the one the repo's own scripts build: scripts/ref-tree.py), for host tests that read firmware sources.

Tests never name a numbered build folder or an old rebase tree: those are deleted when they are done with. When the reference tree is missing a test that needs it
skips with a plain reason. Placement: host-side test helper."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

REF = Path(os.environ.get("MAIPAI_FW_REF_TREE", str(Path.home() / "esp" / "stackchan-rebuild" / "main-ref")))
FIRMWARE = REF / "firmware"
HAL = FIRMWARE / "main" / "hal"


def need(path: Path) -> Path:
    """The file, or a skip that says how to get the tree back."""
    if not path.is_file():
        pytest.skip(f"the reference firmware tree has no {path.name} (run bash scripts/fw-ref-tree.sh, or set MAIPAI_FW_REF_TREE)")
    return path
