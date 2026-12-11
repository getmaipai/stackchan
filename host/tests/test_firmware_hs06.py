"""Patch HS06: the healthy green dot has its own opacity, brighter than the idle icons."""

from __future__ import annotations

from pathlib import Path

PATCHES = Path(__file__).resolve().parent.parent.parent / "firmware" / "patches"
PATCH = PATCHES / "HS06-green-dot-more-noticeable.patch"


def test_the_patch_follows_hs05_and_the_dot_has_its_own_constant() -> None:
    order = [line.strip() for line in (PATCHES / "ORDER").read_text().splitlines() if line.strip() and not line.startswith("#")]
    assert order.index(PATCH.name) > order.index("HS05-brain-icon-green-listening-amber-battery.patch")  # later patches may sit between
    text = PATCH.read_text()
    assert "# Placement: unit" in text.split("diff --git", 1)[0]
    assert "define MHS_DOT_OK_OPA 148" in text and "s == MHS_DOT_GREEN ? MHS_DOT_OK_OPA : 255" in text  # orange and red stay at full opacity
    assert "MHS_IDLE_OPA : 255" not in text.split("+static inline int mhs_dot_opa", 1)[-1]
