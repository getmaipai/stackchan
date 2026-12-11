"""The vendored maipai.systems/1 snapshot is whole: the fixture carries every top-level key the schema requires (full validation and the cross-field rules run in commons, scripts/check-systems.ts)."""
import json
from pathlib import Path

SPEC = Path(__file__).resolve().parents[1] / "spec-vendor" / "spec"


def test_the_vendored_systems_fixture_has_every_required_top_level_key():
    schema = json.loads((SPEC / "schemas" / "systems.schema.json").read_text())
    fixture = json.loads((SPEC / "fixtures" / "systems" / "valid-stackchan-example.json").read_text())
    assert schema.get("required"), "the schema names its required keys"
    assert set(schema["required"]) <= set(fixture)


def test_the_systems_extras_are_listed_for_the_drift_check():
    extras = (SPEC.parent / "EXTRAS.txt").read_text()
    assert "systems.schema.json" in extras and "valid-stackchan-example.json" in extras
