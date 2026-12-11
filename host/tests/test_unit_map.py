"""`stackchan map` (maipai_body/unit_map.py): reads only, one call per tool, and the shipped manifest stays inside the read-only list."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from maipai_body import unit_map

ROOT = Path(__file__).resolve().parents[2]
AREAS = [
    {"id": "face", "title": "Face", "status": "partial", "patches": 3, "unproven": 1,
     "reads": [{"tool": "self.character.status", "fields": ["recipe", "layers_live", "gone"]}],
     "probes": [{"tool": "self.character.status", "field": "layers_live", "patch": "SF246"}, {"tool": "self.character.status", "field": "newer", "patch": "ZZ01"}]},
    {"id": "boot", "title": "Boot", "status": "shipped", "patches": 2, "unproven": 0, "reads": [{"tool": "self.version.get", "fields": ["reset_reason"]}]},
]


def test_each_tool_is_called_once_and_only_read_tools() -> None:
    seen: list[str] = []

    def call(tool: str) -> dict:
        seen.append(tool)
        return {"ok": True, "fw_build": 12524, "reset_reason": "software", "recipe": "bigeyes", "layers_live": True, "error": ""}  # the face status has its own error field, empty when fine

    answers = unit_map.collect(call, AREAS)
    assert seen == ["self.version.get", "self.character.status"]
    assert set(seen) <= unit_map.READ_ONLY
    lines = unit_map.render(AREAS, answers, "unit-1")
    assert lines[0].startswith("Robot unit-1: build 12524")
    assert "Face [partial] 3 patches, 1 unproven" in lines
    assert "  self.character.status: recipe=bigeyes layers_live=True gone=(not reported)" in lines
    assert "  patch SF246: in this image (field layers_live of self.character.status)" in lines
    assert "  patch ZZ01: NOT in this image (field newer of self.character.status)" in lines


def test_a_tool_that_changes_the_robot_is_refused_before_any_call() -> None:
    called: list[str] = []
    bad = [{"id": "x", "title": "X", "status": "shipped", "reads": [{"tool": "self.system.restart", "fields": []}]}]
    with pytest.raises(unit_map.MapError, match="not a read-only tool"):
        unit_map.collect(lambda tool: called.append(tool), bad)
    assert called == []


def test_a_failed_read_shows_as_a_plain_line_and_the_rest_still_prints() -> None:
    def call(tool: str) -> dict:
        if tool == "self.character.status":
            raise TimeoutError
        return {"fw_build": 1, "reset_reason": "power"}

    lines = unit_map.render(AREAS, unit_map.collect(call, AREAS), "u")
    assert any("self.character.status: The robot did not answer (TimeoutError)" in line for line in lines)
    assert "  patch SF246: unknown (the read failed) (field layers_live of self.character.status)" in lines
    assert "  self.version.get: reset_reason=power" in lines


def test_the_shipped_manifest_reads_only_read_tools_and_matches_the_source() -> None:
    areas = unit_map.load_areas()
    assert len(areas) >= 19
    assert set(unit_map.wanted_tools(areas)) <= unit_map.READ_ONLY
    source = json.loads((ROOT / "docs/design/foundation/systems.json").read_text())
    assert set(source["how_it_works"]["read_tools"]) == set(unit_map.READ_ONLY)
    assert [a["id"] for a in areas] == [a["id"] for a in source["areas"]]
