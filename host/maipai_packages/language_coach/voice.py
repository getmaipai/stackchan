"""The spoken request for the language coach: "walk me through basic phrases", "teach me Spanish phrases", "quiz me".

The turn path asks ``parse(text)`` before the model, only while the package is switched on (the host sets the bridge's ``coach_voice`` then; off, the
words are an ordinary sentence). A lesson request reads the next phrase not yet read, with its meaning, in the language last chosen on the dashboard page
(or the language the person named). A quiz request reads one question with three possible meanings. Both come back as a reply of 36-character caption
rows that is also spoken. Nothing here asks a model, and nothing is scored by voice: the dashboard's quiz scores and keeps progress."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from maipai_packages.language_coach import ENGLISH_NAMES, Coach

ROW_CHARS = 36  # the coach's rows: one line of the unit's subtitle strip
MAX_WORDS = 10  # a request is short; a long sentence is chat

_NAMES = {"spanish": "es", "espanol": "es", "french": "fr", "frances": "fr", "german": "de", "deutsch": "de", "aleman": "de",
          "portuguese": "pt", "portugues": "pt", "italian": "it", "italiano": "it"}
_LANG = "(?:" + "|".join(_NAMES) + ")"
_LEAD = re.compile(r"^(?:(?:please|hey|hi|ok|okay|stackchan|so|now|can you|could you|will you|can we|could we|lets|let us|i want to|i wanna|id like to|i would like to|i want you to) )+")
_TRAIL = re.compile(r"(?: (?:please|for me|thanks|thank you|ok|okay))+$")
_SIMPLE = r"(?:(?:some|a few|the|my) )?(?:(?:basic|simple|easy|first|everyday) )?"
_LESSON = tuple(
    re.compile(rf"^(?:{p})$")
    for p in (
        rf"walk me through {_SIMPLE}(?:{_LANG} )?(?:phrases|words|lesson)",
        rf"teach me {_SIMPLE}(?:{_LANG} )?(?:phrases|words)",
        rf"teach me (?:some )?{_LANG}",
        rf"(?:(?:start|begin|do|have|give me) )?(?:a |the |my )?(?:{_LANG} |language |phrase )(?:lesson|class)",
    )
)
_QUIZ = tuple(
    re.compile(rf"^(?:{p})$")
    for p in (
        rf"quiz me(?: on {_SIMPLE}(?:{_LANG} )?(?:phrases|words))?",
        rf"(?:(?:start|begin|do|have|give me|play) )?(?:a |the |my )?(?:{_LANG} |language |phrase |vocabulary )(?:quiz|test)",
    )
)


@dataclass(frozen=True)
class VoiceCommand:
    kind: str  # "lesson" or "quiz"
    language: str | None = None  # the language the person named, else the page's last choice


class CoachVoice:
    """The coach's spoken side: ``parse`` finds a request, ``run`` answers it.

    The bot passes what the package cannot import: ``fold`` (its text fold: lower-case ASCII words, accents off) and ``captions``
    (its caption tools: the reply class ``Styled(text, row_chars=, speak=)`` that its turn path recognizes)."""

    def __init__(self, coach: Coach, *, fold: Callable[[str], str], captions: Any) -> None:
        self.coach = coach
        self._fold = fold
        self._captions = captions

    def parse(self, text: object) -> VoiceCommand | None:
        if not isinstance(text, str):
            return None
        said = _TRAIL.sub("", _LEAD.sub("", self._fold(text)).strip())
        words = said.split()
        if not words or len(words) > MAX_WORDS:
            return None
        kind = "lesson" if any(p.match(said) for p in _LESSON) else "quiz" if any(p.match(said) for p in _QUIZ) else ""
        if not kind:
            return None
        named = next((_NAMES[w] for w in words if w in _NAMES), None)
        return VoiceCommand(kind, named)

    def run(self, command: VoiceCommand):
        language = command.language or self.coach.last_language
        name = ENGLISH_NAMES[language]
        if command.kind == "quiz":
            question = self.coach.one_question(language)
            choices = ", ".join(question["choices"][:-1]) + f", or {question['choices'][-1]}"
            text = f"Quiz. What does {question['text']} mean in {name}? {choices}?"
        else:
            phrase = self.coach.next_phrase(language)
            text = f"{name} {phrase['topic']}. {phrase['text']}. It means {phrase['meaning']}."
        return self._captions.Styled(text, row_chars=ROW_CHARS, speak=True)
