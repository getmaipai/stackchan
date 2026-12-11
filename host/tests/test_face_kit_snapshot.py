"""The host's vendored snapshot of the face kit recipes (host/maipai_body/face_kit_recipes.json) must match
the golden recipes file (host/tests/golden/face-kit/recipes.json, owned by the playground track): the
gallery reads the snapshot, and this test fails when the two drift apart."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _module():
    spec = importlib.util.spec_from_file_location("face_kit_snapshot", ROOT / "scripts" / "face-kit-snapshot.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_snapshot_matches_the_golden_recipes() -> None:
    mod = _module()
    golden = json.loads((ROOT / "host" / "tests" / "golden" / "face-kit" / "recipes.json").read_text())
    want = mod.render(golden)
    got = (ROOT / "host" / "maipai_body" / "face_kit_recipes.json").read_text()
    assert got == want, "run python3 scripts/face-kit-snapshot.py and commit host/maipai_body/face_kit_recipes.json"


def test_the_recommended_default_is_a_calm_face() -> None:
    snap = json.loads((ROOT / "host" / "maipai_body" / "face_kit_recipes.json").read_text())
    names = [entry["name"] for entry in snap["calm"]]
    assert snap["recommended_default"] in names
