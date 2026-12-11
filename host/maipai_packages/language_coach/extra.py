"""Extra cards from your own model (docs/plan/language-coach-and-interpreter.md, part B).

The seed packs do not need this. When a model is set, a person can ask for more cards on a topic; each card is checked (36 characters at most, no caption tags,
no blocked word, not a copy) and kept marked ``model``. The model is a plain function ``ask(prompt) -> text``. Nothing unchecked is kept."""

from __future__ import annotations

import json
import re

from maipai_packages.language_coach.seed import ENGLISH_NAMES, MAX_CHARS

BATCH = 20
CAP = 100  # extra cards per language
_BAD = re.compile(r"[\[\]<>{}|\x00-\x1f]")


def prompt_for(language: str, topic: str, n: int = BATCH) -> str:
    return (
        f"Write {n} short phrases in {ENGLISH_NAMES[language]} about {topic} for a child or adult learning the language, with the English meaning of each. "
        f"Reply with only a JSON array; each object: {{\"text\": \"the phrase in {ENGLISH_NAMES[language]}\", \"meaning\": \"the English meaning\"}}. "
        f"Keep every text and every meaning at most {MAX_CHARS} characters. Plain words, suitable for children, no numbering, no commentary."
    )


def parse(reply: str) -> list[tuple[str, str]]:
    """The (phrase, meaning) pairs in a model reply; anything that is not a clean JSON array gives nothing."""
    match = re.search(r"\[.*\]", reply or "", re.S)
    if not match:
        return []
    try:
        items = json.loads(match.group(0))
    except ValueError:
        return []
    return [(i["text"].strip(), i["meaning"].strip()) for i in items if isinstance(i, dict) and isinstance(i.get("text"), str) and isinstance(i.get("meaning"), str)] if isinstance(items, list) else []


def accept(language: str, text: str, meaning: str, texts: set[str], meanings: set[str]) -> bool:
    """One card passes when both lines fit, carry no tags or control characters, hold no kid-blocked word and repeat nothing already held."""
    if not text or not meaning or len(text) > MAX_CHARS or len(meaning) > MAX_CHARS or _BAD.search(text + meaning):
        return False
    try:
        (text + meaning).encode("latin-1")  # the robot's screen font draws Latin-1 letters
    except UnicodeEncodeError:
        return False
    from maipai_packages.pantry.filter import KID_BLOCK  # one word list for every kid-facing store
    from maipai_packages.pantry.record import normalize

    for lang, line in ((language, text), ("en", meaning)):
        if set(normalize(line).split()) & set(KID_BLOCK[lang].split()):
            return False
    return " ".join(text.casefold().split()) not in texts and " ".join(meaning.casefold().split()) not in meanings
