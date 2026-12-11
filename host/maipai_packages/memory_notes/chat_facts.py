# Placement: host brain half, built-in tiny model only (docs/design/mini-personality.md)
"""Plain rules that pick a few personal facts out of what a person said, and that choose which stored notes fit a new sentence.

English only, no model call. A fact is stored as a short sentence about "they" or "their" so the notes file reads on its own and the
prompt line can use it unchanged. Nothing here reads or writes a file; `chat_memory.py` does that.
"""

from __future__ import annotations

import re
from datetime import date

MAX_FACTS_PER_TURN = 3
MAX_FACT_WORDS = 9

_RELATIONS = (
    "wife husband spouse partner girlfriend boyfriend fiance fiancee mom mother dad father son daughter kid kids child children "
    "brother sister grandma grandmother grandpa grandfather aunt uncle cousin friend roommate boss coworker neighbor baby"
).split()
_PETS = "dog cat puppy kitten bird fish rabbit hamster horse parrot turtle".split()
_REL = "|".join(_RELATIONS)
_PET = "|".join(_PETS)
_COUNT = r"(?:a|an|one|two|three|four|five)"

_NOT_ABOUT_THEM = r"(?!you\b|your\b|it\b|that\b|this\b|them\b|him\b|her\b|when\b|how\b|the way\b|to be\b)"
_PLAN_OPENERS = r"(?:going to|gonna|planning to|plan to|hope to|about to)"
_NOT_PLANS = ("ask", "tell", "say", "know", "check", "see", "hear", "find out", "try", "show", "give", "need", "have you")

_LIKE = re.compile(rf"\bi\s+(?:really\s+|absolutely\s+|just\s+|totally\s+|so\s+)?(love|like|enjoy|adore)\s+{_NOT_ABOUT_THEM}(?P<x>[^,;.!?]{{2,60}})", re.I)
_DISLIKE = re.compile(rf"\bi\s+(?:(?:really\s+)?(?P<hate>hate|dislike)|(?:do\s+not|don'?t|can'?t)\s+(?:really\s+)?(?P<dont>like|enjoy|stand))\s+{_NOT_ABOUT_THEM}(?P<x>[^,;.!?]{{2,60}})", re.I)
_FAVORITE = re.compile(r"\bmy\s+favou?rite\s+(?P<k>[a-z]+(?:\s[a-z]+)?)\s+(?:is|are)\s+(?P<x>[^,;.!?]{2,50})", re.I)
_ACTIVITY = re.compile(
    r"\bi(?:'m|\s+am)\s+(?:currently\s+|just\s+|now\s+)?(?P<v>making|cooking|baking|building|learning|reading|watching|playing|painting|growing|writing|fixing|brewing|knitting|sewing|decorating|working on|training for)\s+(?P<x>[^,;.!?]{2,60})",
    re.I,
)
_PLAN = re.compile(rf"\b(?:i(?:'m|\s+am)|we(?:'re|\s+are))\s+{_PLAN_OPENERS}\s+(?P<x>[^,;.!?]{{3,60}})", re.I)
_EVENT = re.compile(r"\bmy\s+(?P<k>birthday|anniversary|wedding|exam|interview|trip|vacation|party|recital)\s+is\s+(?P<x>[^,;.!?]{2,40})", re.I)
_NAMED_RELATION = re.compile(rf"(?i:\bmy\s+(?P<rel>{_REL}|{_PET})(?:'s\s+name\s+is|\s+name\s+is|\s+is\s+(?:called|named)|\s+is))\s+(?P<name>[A-Z][a-z]{{1,20}})\b")
_HAVE = re.compile(rf"(?i:\bi(?:'ve|\s+have|\s+got)\s+(?P<n>{_COUNT})\s+(?P<rel>(?:(?:little|new|big|older|younger)\s+)?(?:{_REL}|{_PET})))(?:(?i:\s+(?:named|called))\s+(?P<name>[A-Z][a-z]{{1,20}}))?\b")
_RELATION_DETAIL = re.compile(rf"\bmy\s+(?P<rel>{_REL})\s+(?P<v>loves|likes|hates|enjoys|works|plays|collects|is\s+(?:a|an))\s*(?P<x>[^,;.!?]{{2,50}})", re.I)
_MY_NAME = re.compile(r"(?i:\bmy\s+name\s+is|\bcall\s+me)\s+(?P<name>[A-Z][a-z]{1,20})\b")

_QUESTION_START = re.compile(r"^\s*(?:what|who|when|where|why|how|which|do|does|did|can|could|would|will|is|are|should)\b", re.I)
_SENTENCE = re.compile(r"[^.!?]+[.!?]?")
_CLAUSE = re.compile(r"(?:\s*,|\s+and|\s+but)\s+(?=(?:i|i'm|my|we)\b)", re.I)

_PRONOUNS = (
    (re.compile(r"\bmyself\b", re.I), "themselves"),
    (re.compile(r"\bmy\b", re.I), "their"),
    (re.compile(r"\bme\b", re.I), "them"),
    (re.compile(r"\bmine\b", re.I), "theirs"),
    (re.compile(r"\bi'm\b", re.I), "they are"),
    (re.compile(r"\bi\b", re.I), "they"),
)

DONT_REMEMBER = re.compile(
    r"(?:\b(?:please\s+)?(?:don'?t|do\s+not|never)\s+(?:remember|keep|save|store|write\s+down)\b|\boff\s+the\s+record\b|\bdon'?t\s+tell\s+anyone\b)",
    re.I,
)
# A request that is only the instruction (nothing else to say): the robot answers it and skips the next thing said.
DONT_REMEMBER_ALONE = re.compile(
    r"^\s*(?:please\s+)?(?:(?:don'?t|do\s+not|never)\s+(?:remember|keep|save|store|write\s+down)(?:\s+(?:this|that|it|anything|what\s+i\s+(?:say|said)|what\s+i'?m\s+about\s+to\s+say))?(?:\s+(?:please|for\s+me))?|off\s+the\s+record)\s*[.!]?\s*$",
    re.I,
)
FORGET_EVERYTHING = re.compile(r"^\s*(?:please\s+)?forget\s+everything(?:\s+(?:about\s+me|i\s+(?:told|said)\b.*|you\s+(?:know|learned|remember)\b.*))?\s*[.!]?\s*$", re.I)

_FILLER = frozenset(
    "the a an and or but of to for in on at with is are was be been am it its this that these those they them their there here i me my you your we our "
    "he she his her what who when where why how which do does did can could would will should have has had not no yes so very just really "
    "like love enjoy likes loves enjoys making cooking baking building learning reading watching playing painting growing writing fixing brewing "
    "name named favorite plan plans going gonna about some any all more most one two three get got go goes tell me ask please okay ok hello hi hey "
    "tonight today tomorrow now later soon come coming home".split()
)
_FOOD = frozenset(
    "hungry hunger eat eating ate dinner lunch breakfast snack snacks drink drinks thirsty dessert treat treats cook recipe meal supper brunch sweet sweets".split()
)
_SHAREABLE = re.compile(r"^(?:they\s+(?:like|love|enjoy|are\s+(?:making|cooking|baking|brewing|growing|painting|building))\b|their\s+favou?rite\b)", re.I)
_REFUSED_ANSWERS = frozenset(
    "yes no yeah yep yup nope nah maybe sure ok okay nothing none thanks thank you please stop cancel never mind nevermind idk hello hi hey".split()
)


def _stem(word: str) -> str:
    word = word.lower().strip("'")
    if word.endswith("'s"):
        word = word[:-2]
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _tokens(text: str) -> list[str]:
    return [_stem(w) for w in re.findall(r"[A-Za-z][A-Za-z'-]*", text)]


def content_words(text: str) -> set[str]:
    """The words of ``text`` that can say what it is about (no filler, plural endings folded)."""
    return {w for w in _tokens(text) if len(w) > 2 and w not in _FILLER and w not in _STEMMED_FILLER and not w.startswith("favo")}


_STEMMED_FILLER = frozenset(_stem(w) for w in _FILLER)
_RELATION_STEMS = frozenset(_stem(w) for w in _RELATIONS + _PETS)
_PERSON_STEMS = frozenset(_stem(w) for w in _RELATIONS)  # people only: something to share with them, never with a pet
_FOOD_STEMS = frozenset(_stem(w) for w in _FOOD)


def _third(text: str) -> str:
    out = text.strip()
    for pattern, replacement in _PRONOUNS:
        out = pattern.sub(replacement, out)
    return " ".join(out.split()).rstrip(" ,")


def _clip(text: str) -> str | None:
    cleaned = " ".join(text.split()).strip(" ,;:-")
    if not cleaned or len(cleaned.split()) > MAX_FACT_WORDS:
        return None
    return cleaned


def _article(word: str) -> str:
    return "an" if word[:1].lower() in "aeiou" else "a"


def extract(text: str) -> list[str]:
    """Up to MAX_FACTS_PER_TURN short facts about the speaker, as sentences about "they" and "their". Questions yield none."""
    facts: list[str] = []

    def add(fact: str | None) -> None:
        if fact and fact not in facts and len(facts) < MAX_FACTS_PER_TURN:
            facts.append(fact)

    for match in _SENTENCE.finditer(text):
        sentence = match.group(0).strip()
        if not sentence or sentence.endswith("?") or _QUESTION_START.match(sentence):
            continue
        for clause in _CLAUSE.split(sentence):
            _from_clause(clause, add)
    return facts


def _from_clause(sentence: str, add) -> None:
    for found in _DISLIKE.finditer(sentence):
        x = _clip(_third(found.group("x")))
        verb = "hate" if found.group("hate") and found.group("hate").lower() == "hate" else "do not like"
        add(x and f"They {verb} {x}")
    for found in _LIKE.finditer(sentence):
        x = _clip(_third(found.group("x")))
        verb = found.group(1).lower()
        add(x and f"They {verb} {x}")
    for found in _FAVORITE.finditer(sentence):
        kind, x = _clip(found.group("k").lower()), _clip(_third(found.group("x")))
        add(kind and x and f"Their favorite {kind} is {x}")
    for found in _ACTIVITY.finditer(sentence):
        verb, x = found.group("v").lower(), _clip(_third(found.group("x")))
        add(x and f"They are {verb} {x}")
    for found in _PLAN.finditer(sentence):
        x = _clip(_third(found.group("x")))
        if x and not x.lower().startswith(_NOT_PLANS):
            add(f"They plan to {x}" if not x.lower().startswith("to ") else f"They plan {x}")
    for found in _EVENT.finditer(sentence):
        kind, x = found.group("k").lower(), _clip(_third(found.group("x")))
        add(x and f"Their {kind} is {x}")
    for found in _NAMED_RELATION.finditer(sentence):
        rel, name = found.group("rel").lower(), found.group("name")
        add(f"Their {rel} is named {name}")
    for found in _HAVE.finditer(sentence):
        count, rel, name = found.group("n").lower(), found.group("rel").lower(), found.group("name")
        article = _article(rel) if count in ("a", "an") else count
        add(f"They have {article} {rel}" + (f" named {name}" if name else ""))
    for found in _RELATION_DETAIL.finditer(sentence):
        rel, verb, x = found.group("rel").lower(), re.sub(r"\s+", " ", found.group("v").lower()), _clip(_third(found.group("x")))
        if x and x.lower() not in ("them", "it", "that", "this", "him", "her", "you", "too", "also"):
            add(f"Their {rel} {verb} {x}")
    for found in _MY_NAME.finditer(sentence):
        add(f"Their name is {found.group('name')}")


def short_answer(text: str) -> str | None:
    """The text when it is a very short, plain answer such as "cherry" (one to three words, not a question, not yes or no), else None."""
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", text)
    if not 1 <= len(words) <= 3 or "?" in text or len(text.strip()) > 30:
        return None
    if _QUESTION_START.match(text) or all(w.lower() in _REFUSED_ANSWERS for w in words) or any(w.lower() in _REFUSED_ANSWERS for w in words[:1]):
        return None
    return " ".join(words).lower()


def is_shareable(note: str) -> bool:
    """A note about something the person likes or is doing: the kind a kind word to someone close to them might mention."""
    return bool(_SHAREABLE.match(note.strip()))


def score(utterance: str, note: str) -> int:
    """How well ``note`` fits ``utterance``: shared content words, the same person or pet, or a food moment and a liked thing. 0 means leave it out."""
    said, kept = content_words(utterance), content_words(note)
    points = 3 * len((said & kept) - _RELATION_STEMS)
    relations_said = said & _RELATION_STEMS
    if relations_said and relations_said & kept:
        points += 3
    elif said & _PERSON_STEMS and is_shareable(note):
        points += 1  # someone close came up: what the person likes or is making may be a thing to share
    if said & _FOOD_STEMS and is_shareable(note):
        points += 1
    return points


def choose(utterance: str, notes: list[tuple[str, str]], limit: int = 2) -> list[tuple[str, str]]:
    """The up to ``limit`` (day, text) notes that fit ``utterance``, best first, the newest first among equals."""
    scored = [(score(utterance, text), index, row) for index, row in enumerate(notes) for text in (row[1],)]
    ranked = sorted((item for item in scored if item[0] > 0), key=lambda item: (-item[0], -item[1]))
    return [item[2] for item in ranked[:limit]]


def age_words(day: str, today: date) -> str:
    """"" for today, "yesterday", or "N days ago" (the notes file stores only the day)."""
    try:
        age = (today - date.fromisoformat(day)).days
    except ValueError:
        return ""
    if age <= 0:
        return ""
    return "yesterday" if age == 1 else f"{age} days ago"
