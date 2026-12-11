"""The seed phrase packs (docs/plan/language-coach-and-interpreter.md, part B): original text written for this project, one JSON file per language in ``seed/``.

Each pack holds five topics of 20 phrases (greetings, numbers 1 to 20, food, directions, everyday), a phrase and its English meaning, 36 characters at most each.
The shape of a row is the pantry's text and answer pair with the topic as its extra; a card is read straight from the file, so the coach imports nothing else.
The packs are not yet reviewed by a native speaker, and every pack says so."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from maipai_packages.language_coach.errors import CoachError

SEED_DIR = Path(__file__).parent / "seed"
LANGUAGES = ("es", "fr", "de", "pt", "it")
NAMES = {"es": "Español", "fr": "Français", "de": "Deutsch", "pt": "Português", "it": "Italiano"}
ENGLISH_NAMES = {"es": "Spanish", "fr": "French", "de": "German", "pt": "Portuguese", "it": "Italian"}
TOPICS = ("greetings", "numbers", "food", "directions", "everyday")
LESSON_TOPICS = ("greetings", "numbers", "food", "directions")  # "walk me through basic phrases", in this order
MAX_CHARS = 36
REVIEW = "not yet reviewed by a native speaker"


@dataclass(frozen=True)
class Card:
    id: str
    language: str
    topic: str
    text: str  # the phrase in the language being learned
    meaning: str  # the English meaning
    made_by: str = "seed"  # "seed" for the packs, "model" for a card your own model added


@dataclass(frozen=True)
class Pack:
    language: str
    review: str
    topics: dict[str, list[Card]]


def card_id(language: str, topic: str, text: str) -> str:
    return hashlib.sha256("\x1f".join((language, topic, " ".join(text.casefold().split()))).encode("utf-8")).digest()[:8].hex()


def check_language(language: str) -> str:
    if language not in LANGUAGES:
        raise CoachError(f"The language {language!r} has no phrase pack. Pick one of {', '.join(LANGUAGES)}.")
    return language


def check_topic(topic: str) -> str:
    if topic not in TOPICS:
        raise CoachError(f"The topic {topic!r} is not one of {', '.join(TOPICS)}. Pick one of them.")
    return topic


@lru_cache(maxsize=len(LANGUAGES))
def load_pack(language: str) -> Pack:
    check_language(language)
    try:
        raw = json.loads((SEED_DIR / f"{language}.json").read_text(encoding="utf-8"))
        topics = {t: [Card(card_id(language, t, text), language, t, text, meaning) for text, meaning in rows] for t, rows in raw["topics"].items()}
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise CoachError(f"The {language} phrase pack could not be read ({error}). Reinstall the host to restore host/maipai_packages/language_coach/seed.") from error
    return Pack(language, str(raw.get("review", REVIEW)), topics)
