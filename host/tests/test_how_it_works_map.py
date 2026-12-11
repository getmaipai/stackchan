"""The how-it-works map (scripts/gen-how-it-works.py): the real manifest is clean, and each drift gate fires on the drift it guards."""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("gen_how_it_works", ROOT / "scripts" / "gen-how-it-works.py")
gen = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gen)
DATA = json.loads(gen.MANIFEST.read_text())
FACTS = gen.read_facts()


def found(data: dict, facts: dict | None = None) -> str:
    return "\n".join(gen.problems(data, facts or FACTS, None))


def area(data: dict, area_id: str) -> dict:
    return next(a for a in data["areas"] if a["id"] == area_id)


def test_the_real_manifest_has_no_drift_and_the_pages_are_a_fresh_run() -> None:
    assert found(DATA) == ""
    for path, text in gen.build(DATA, FACTS, []).items():
        assert path.read_text() == text, f"{path.name} is stale: run bash scripts/repo-map.sh"


def test_a_new_patch_with_no_area_fails() -> None:
    facts = copy.deepcopy(FACTS)
    facts["patches"].append({"id": "ZZ99", "stem": "ZZ99-new-thing", "files": [], "switches_added": [], "switches_removed": [], "checks_added": [], "checks_removed": [], "live_ids": {}})
    assert "have no owning area: ZZ99" in found(DATA, facts)
    assert "- ZZ99-new-thing" in gen.index_page(DATA, facts, [])  # the index still lists it, so the map never hides a patch


def test_a_patch_in_two_areas_or_not_in_order_fails() -> None:
    data = copy.deepcopy(DATA)
    area(data, "dance")["patches"] += ["SF246", "QQ01"]
    text = found(data)
    assert "patch SF246 is listed by" in text
    assert "lists patch QQ01, which is not in firmware/patches/ORDER" in text


def test_a_tool_or_a_settings_key_with_no_area_fails() -> None:
    facts = copy.deepcopy(FACTS)
    facts["tools"]["self.new.tool"] = "ZZ99"
    facts["settings"].append("robot.brand_new.key")
    text = found(DATA, facts)
    assert "tool self.new.tool (ZZ99) has 0 owning areas" in text
    assert "settings key robot.brand_new.key" in text


def test_a_file_a_component_or_a_read_that_is_gone_fails() -> None:
    data = copy.deepcopy(DATA)
    face = area(data, "face-and-animation")
    face["pieces"][0]["files"] += ", `host/maipai_body/no_such_file.py`, `fw:main/hal/no_such_file.cc:3`"
    face["pieces"][0]["owner"] = "`anim.no_such_component`"
    face["reads"].append({"tool": "self.system.restart", "fields": []})
    text = found(data)
    assert "host/maipai_body/no_such_file.py does not exist any more" in text
    assert "fw:main/hal/no_such_file.cc is touched by no patch" in text
    assert "piece owner anim.no_such_component is not a component" in text
    assert "reads self.system.restart, which is not in `how_it_works.read_tools`" in text


def test_a_guess_word_fails() -> None:
    data = copy.deepcopy(DATA)
    area(data, "dance")["notes"] += " It is probably fine."
    assert 'area dance says "probably"' in found(data)


def test_the_facts_come_from_the_code() -> None:
    assert ("boot", "reset", "RR01") in FACTS["diag_checks"]
    assert FACTS["live_ids"] == {"MKF_LIVE_EYES_ID": "17", "MKF_LIVE_MOUTH_ID": "13"}
    assert FACTS["tools"]["self.character.status"] in set(area(DATA, "face-and-animation")["patches"])
    assert "nofont" in FACTS["kinds"] and len(FACTS["recipes"]) >= 56
