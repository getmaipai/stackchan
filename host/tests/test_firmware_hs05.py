"""Patch HS05: the brain icon, the green listening default and the amber battery."""

from __future__ import annotations

import json
from pathlib import Path

from maipai_body.unit_tools import PROBES  # the read-only probes the host asks every unit

ROOT = Path(__file__).resolve().parent.parent.parent
PATCHES = ROOT / "firmware" / "patches"
PATCH = PATCHES / "HS05-brain-icon-green-listening-amber-battery.patch"


def _added() -> str:
    return "\n".join(line[1:] for line in PATCH.read_text().splitlines() if line.startswith("+") and not line.startswith("+++"))


def test_the_patch_follows_hs04_and_says_where_it_runs() -> None:
    order = [line.strip() for line in (PATCHES / "ORDER").read_text().splitlines() if line.strip() and not line.startswith("#")]
    assert order.index(PATCH.name) > order.index("HS04-icon-colors-are-the-ring-colors.patch")  # after HS04; an unrelated patch (FP02) may sit between
    head = PATCH.read_text().split("diff --git", 1)[0]
    assert "# Placement: unit" in head and "# Check after a flash:" in head


def test_the_brain_tool_is_in_the_schema_and_the_host_probes_it() -> None:
    tools = json.loads((ROOT / "schema" / "tools.json").read_text())
    assert tools["tools"]["self.brain.state"] == PATCH.name
    assert tools["arguments"]["self.brain.state"] == {"state": "string", "check": "boolean"}
    assert PROBES["brain_state"] == ("self.brain.state", {"check": True})  # check true changes nothing, so asking is harmless


def test_a_report_expires_so_a_host_that_went_away_cannot_leave_the_icon_lit() -> None:
    added = _added()
    assert "define MHS_BRAIN_HOLD_MS 30000u" in added and "mhs_brain_live(s_brain.load(), s_brain_until.load(), now_ms())" in added
    assert "in->link_down || in->brain == MHS_BRAIN_DOWN" in added  # the unit's own link down also crosses it out


def test_listening_defaults_to_green_and_thinking_is_never_red() -> None:
    added = _added()
    assert "p->g     = 0xff;" in added and "0x00FF1A" in added
    assert "*tr = 0xff;" in added  # the old rotation of a green would have been red
