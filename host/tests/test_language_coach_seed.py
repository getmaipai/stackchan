"""The language coach seed packs (docs/plan/language-coach-and-interpreter.md, part B): the planned size, the 36 character rule, original plain text, the review label."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from maipai_packages.language_coach import seed as seed_mod
from maipai_packages.pantry.record import Record, check

LANGS = ("es", "fr", "de", "pt", "it")
TOPICS = ("greetings", "numbers", "food", "directions", "everyday")
SEED_DIR = Path(seed_mod.__file__).parent / "seed"
NUMBER_WORDS = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
EM = chr(0x2014)  # written this way so the hygiene check never sees the character here


def _raw(lang: str) -> dict:
    return json.loads((SEED_DIR / f"{lang}.json").read_text(encoding="utf-8"))


def test_the_seed_folder_holds_exactly_the_five_planned_packs() -> None:
    assert sorted(p.name for p in SEED_DIR.glob("*")) == sorted(f"{lang}.json" for lang in LANGS)


def test_the_seed_is_the_planned_size() -> None:
    total = 0
    for lang in LANGS:
        pack = _raw(lang)
        assert tuple(pack["topics"]) == TOPICS, lang
        for topic in TOPICS:
            assert len(pack["topics"][topic]) == 20, (lang, topic)
            total += 20
    assert total == 500
    assert sum(p.stat().st_size for p in SEED_DIR.glob("*.json")) < 60_000, "the planned seed is about 30 KB of JSON; keep it small"


def test_every_seed_line_is_at_most_36_characters() -> None:
    for lang in LANGS:
        for topic, rows in _raw(lang)["topics"].items():
            for row in rows:
                assert len(row) == 2, (lang, topic, row)
                for part in row:
                    assert 1 <= len(part) <= 36, f"{lang}/{topic}: {part!r} is {len(part)} characters, at most 36. Shorten it in host/maipai_packages/language_coach/seed/{lang}.json"


def test_captions_stay_plain_and_drawable() -> None:
    for lang in LANGS:
        for rows in _raw(lang)["topics"].values():
            for row in rows:
                for part in row:
                    assert part == part.strip() and "  " not in part, part
                    assert not re.search(r"[\[\]<>{}|\x00-\x1f]", part), f"{part!r}: caption tags and control characters are stripped by the caption path"
                    assert EM not in part and "\u2019" not in part, part
                    part.encode("latin-1")  # the robot's screen font draws Latin-1 letters


def test_no_line_repeats_inside_a_pack() -> None:
    for lang in LANGS:
        texts, meanings = [], []
        for rows in _raw(lang)["topics"].values():
            for text, meaning in rows:
                texts.append(text.casefold())
                meanings.append(meaning.casefold())
        assert len(set(texts)) == len(texts), lang
        assert len(set(meanings)) == len(meanings), lang


def test_numbers_are_one_to_twenty_in_order() -> None:
    for lang in LANGS:
        assert [row[1] for row in _raw(lang)["topics"]["numbers"]] == NUMBER_WORDS


def test_every_meaning_is_the_same_english_across_the_five_packs() -> None:
    first = [[row[1] for row in rows] for rows in _raw("es")["topics"].values()]
    for lang in LANGS[1:]:
        assert [[row[1] for row in rows] for rows in _raw(lang)["topics"].values()] == first, lang


def test_each_pack_carries_the_review_label() -> None:
    for lang in LANGS:
        pack = _raw(lang)
        assert pack["language"] == lang and pack["review"] == "not yet reviewed by a native speaker"


def test_rows_are_valid_pantry_records() -> None:
    for lang in LANGS:
        pack = seed_mod.load_pack(lang)
        for topic, cards in pack.topics.items():
            for card in cards:
                check(Record("riddle", lang, "kid", card.text, card.meaning, topic))


def test_the_loader_gives_ids_that_stay_the_same_and_never_clash() -> None:
    ids = []
    for lang in LANGS:
        pack = seed_mod.load_pack(lang)
        assert pack.review == "not yet reviewed by a native speaker"
        ids += [c.id for cards in pack.topics.values() for c in cards]
        assert all(c.made_by == "seed" for cards in pack.topics.values() for c in cards)
    assert len(ids) == len(set(ids)) == 500
    assert seed_mod.load_pack("es").topics["greetings"][0].id == seed_mod.load_pack("es").topics["greetings"][0].id


def test_an_unknown_language_says_what_to_do() -> None:
    with pytest.raises(seed_mod.CoachError, match="es, fr, de, pt, it"):
        seed_mod.load_pack("xx")

