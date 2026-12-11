"""Patch SF134: the one alias header the unit reads saved scores through matches schema/game-names.json (old ids are hidden aliases)."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _rows() -> list[tuple[str, str]]:
    text = (ROOT / "firmware" / "patches" / "SF134-game-score-aliases.patch").read_text()
    return re.findall(r'^\+\s*\{"(\w+)", "(\w+)"\},', text, re.M)


def test_every_alias_row_is_a_schema_old_id_and_every_unit_score_alias_is_present() -> None:
    games = {g["id"]: g["old_ids"] for g in json.loads((ROOT / "schema" / "game-names.json").read_text())["games"]}
    rows = _rows()
    assert len(rows) == 6, "the six renamed games with a saved score each have one alias row"
    for new_id, old_id in rows:
        assert old_id in games[new_id], f"{new_id}: {old_id} is not an old id in schema/game-names.json"
    assert {n for n, _ in rows} == {"fleethunt", "paddleball", "askorb", "molepop", "fourrow", "doit"}


def test_scores_are_read_by_alias_but_written_only_under_the_new_id() -> None:
    text = (ROOT / "firmware" / "patches" / "SF134-game-score-aliases.patch").read_text()
    assert "mga_old_id" in text and "read_scores" in text
    assert "nvs_set_blob(h, key" not in text and "nvs_set_i32" not in text.replace("nvs_get_i32", "")
