"""Language coach (docs/plan/language-coach-and-interpreter.md, part B): a lesson, flash cards and a five question quiz for Spanish, French, German, Portuguese and Italian.

Off by default; imported only when switched on in robot.toml (``[packages.language_coach]``). Everything works offline from the seed packs. Progress is one small file
per person and language in the coach folder. Your own model may add extra cards, each marked model-made; on the stock route nothing is ever sent, so only the seed shows.
The unit holds nothing of this: the dashboard drives it and the robot only shows captions it already shows. No Home code, no identity code."""

from __future__ import annotations

import random
from collections.abc import Callable
from pathlib import Path

from maipai_packages.language_coach import extra as extra_mod
from maipai_packages.language_coach.errors import CoachError
from maipai_packages.language_coach.seed import ENGLISH_NAMES, LANGUAGES, LESSON_TOPICS, NAMES, TOPICS, Card, card_id, check_language, check_topic, load_pack
from maipai_packages.language_coach.store import Store, person_key

LESSON_SIZE = 6  # phrases in one lesson step
QUESTIONS = 5
CHOICES = 3
REVIEW_LABEL = "Not yet reviewed by a native speaker"

Ask = Callable[[str], str]


def _dict(card: Card, **more) -> dict:
    return {"id": card.id, "text": card.text, "meaning": card.meaning, "made_by": card.made_by, **more}


def _norm(text: str) -> str:
    return " ".join(text.casefold().split())


class Coach:
    """The package's one object: the seed, the progress files and the actions the dashboard calls."""

    def __init__(self, folder: Path, ask: Ask | None = None, *, stock: bool = False) -> None:
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.store = Store(self.folder)
        self.stock = stock
        self.ask = None if stock else ask  # the stock route sends nothing, so it never asks

    @property
    def last_language(self) -> str:
        """The language last chosen on the dashboard page (Spanish until a page call names another); a spoken lesson or quiz starts in it."""
        value = self.store.last_language(LANGUAGES[0])
        return value if value in LANGUAGES else LANGUAGES[0]

    def _chose(self, language: str) -> str:
        """Check a language the page named and remember it: every page call carries the language the person has picked."""
        check_language(language)
        self.store.set_last_language(language)
        return language

    # -- cards --------------------------------------------------------------------------------------------------------------
    def _cards(self, language: str, topic: str) -> list[Card]:
        check_language(language)
        out = list(load_pack(language).topics[topic])
        for row in self.store.extra(language):
            if row["topic"] == topic:
                out.append(Card(card_id(language, topic, row["text"]), language, topic, row["text"], row["meaning"], "model"))
        return out

    def _all(self, language: str) -> dict[str, Card]:
        return {c.id: c for topic in TOPICS for c in self._cards(language, topic)}

    def view(self) -> dict:
        return {
            "ok": True, "enabled": True, "languages": [{"code": c, "name": NAMES[c]} for c in LANGUAGES], "topics": list(TOPICS), "lesson_topics": list(LESSON_TOPICS),
            "review": REVIEW_LABEL, "extra_cards": self.ask is not None, "stock": self.stock,
        }

    def lesson(self, language: str, person: str = "") -> dict:
        """Greetings, numbers, food, directions in order, a few phrases each; a person who has seen some moves on to the ones not yet seen."""
        self._chose(language)
        seen = set(self.store.progress(person, language)["seen"])
        steps = []
        for topic in LESSON_TOPICS:
            cards = self._cards(language, topic)
            pick = [c for c in cards if c.id not in seen][:LESSON_SIZE]
            pick += [c for c in cards if c not in pick][: LESSON_SIZE - len(pick)]
            steps.append({"topic": topic, "cards": [_dict(c) for c in pick]})
        return {"ok": True, "language": language, "steps": steps}

    def next_phrase(self, language: str, person: str = "") -> dict:
        """The next phrase for a spoken lesson: the first one not yet seen (greetings, numbers, food, directions in order, then round again), marked seen.
        It does not change the language the page last chose."""
        check_language(language)
        seen = set(self.store.progress(person, language)["seen"])
        pool = [(topic, card) for topic in LESSON_TOPICS for card in self._cards(language, topic)]
        topic, card = next(((t, c) for t, c in pool if c.id not in seen), pool[0])
        self.store.mark_seen(person, language, [card.id])
        return {"language": language, "topic": topic, **_dict(card)}

    def one_question(self, language: str, person: str = "") -> dict:
        """One quiz question for a spoken quiz (a phrase and three meanings). Nothing is scored or kept, and the page's language is not changed."""
        return self._quiz(language, person)["questions"][0]

    def cards(self, language: str, topic: str, person: str = "") -> dict:
        self._chose(language)
        seen = set(self.store.progress(person, language)["seen"])
        return {"ok": True, "language": language, "topic": check_topic(topic), "cards": [_dict(c, seen=c.id in seen) for c in self._cards(language, topic)]}

    def mark_seen(self, language: str, person: str, ids: list[str]) -> int:
        known = self._all(language)
        if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
            raise CoachError("Send the card ids as a list of text. Open a card from the list and try again.")
        return self.store.mark_seen(person, language, [i for i in ids if i in known])

    # -- quiz ---------------------------------------------------------------------------------------------------------------
    def quiz(self, language: str, person: str = "", topic: str | None = None, rng: random.Random | None = None) -> dict:
        """Five questions, a phrase and three possible meanings (the right one among two others from the same topic). The answer key stays on the host."""
        self._chose(language)
        return self._quiz(language, person, topic, rng)

    def _quiz(self, language: str, person: str = "", topic: str | None = None, rng: random.Random | None = None) -> dict:
        check_language(language)
        person_key(person)
        rng = rng or random.Random()
        topics = [check_topic(topic)] if topic else list(TOPICS)
        pool = [c for t in topics for c in self._cards(language, t)]
        questions = []
        for card in rng.sample(pool, QUESTIONS):
            others = sorted({c.meaning for c in self._cards(language, card.topic) if c.meaning != card.meaning})
            choices = [card.meaning, *rng.sample(others, CHOICES - 1)]
            rng.shuffle(choices)
            questions.append({"id": card.id, "text": card.text, "choices": choices, "made_by": card.made_by})
        return {"ok": True, "language": language, "questions": questions}

    def grade(self, language: str, person: str, answers: list[dict]) -> dict:
        known = self._all(language)
        if not isinstance(answers, list) or not answers:
            raise CoachError("There are no answers to score. Answer the quiz questions, then check them.")
        if len(answers) > QUESTIONS:
            raise CoachError(f"A quiz has at most {QUESTIONS} answers and this one has {len(answers)}. Start a new quiz and try again.")
        results, seen_ids = [], []
        for item in answers:
            card = known.get(item.get("id")) if isinstance(item, dict) else None
            if card is None:
                raise CoachError("An answer names a question that is not in this language. Start a new quiz and pick one of the questions it shows.")
            if card.id in seen_ids:
                raise CoachError("A question was answered twice. Answer each question once.")
            seen_ids.append(card.id)
            results.append({"id": card.id, "text": card.text, "right": item.get("choice") == card.meaning, "answer": card.meaning})
        score = sum(r["right"] for r in results)
        self.store.add_quiz(person, language, score, len(results), seen_ids)
        return {"ok": True, "score": score, "of": len(results), "results": results}

    # -- progress -----------------------------------------------------------------------------------------------------------
    def progress(self, language: str, person: str = "") -> dict:
        self._chose(language)  # the front page asks for the progress each time it is drawn, so this is where a language choice arrives
        known = self._all(language)
        data = self.store.progress(person, language)
        quizzes = data["quizzes"]
        return {
            "ok": True, "language": language, "person": person_key(person), "seen": sum(1 for i in data["seen"] if i in known), "total": len(known),
            "quizzes": quizzes, "best": max((q["score"] for q in quizzes), default=0),
        }

    def forget(self, person: str, language: str) -> bool:
        check_language(language)
        return self.store.forget(person, language)

    # -- cards from the model ------------------------------------------------------------------------------------------------
    def more_cards(self, language: str, topic: str) -> dict:
        """Ask the owner's model for more cards on a topic. Returns {"added": n} and, when it stopped, a plain "stopped" sentence."""
        check_language(language)
        check_topic(topic)
        if self.stock:
            return {"added": 0, "stopped": "Extra cards need your own model or MaiPai Home. On the stock route only the built-in cards show. Nothing was sent."}
        if self.ask is None:
            return {"added": 0, "stopped": "No model is set. Choose your AI on the AI page, then press More cards again."}
        have = self._all(language)
        room = extra_mod.CAP - len(self.store.extra(language))
        if room <= 0:
            return {"added": 0, "stopped": f"This language already holds {extra_mod.CAP} model-made cards, the most it keeps. Nothing was added."}
        try:
            reply = self.ask(extra_mod.prompt_for(language, topic))
        except Exception as error:  # a model that is away stops the run and keeps nothing
            return {"added": 0, "stopped": f"The model could not be reached ({error}). Try again later, or check your model on the AI page."}
        pairs = extra_mod.parse(reply)
        if not pairs:
            return {"added": 0, "stopped": "The model's answer had no cards the coach can read. Try again."}
        texts = {_norm(c.text) for c in have.values()}
        meanings = {_norm(c.meaning) for c in have.values()}
        rows = []
        for text, meaning in pairs:
            if len(rows) >= min(room, extra_mod.BATCH):
                break
            if extra_mod.accept(language, text, meaning, texts, meanings):
                rows.append({"topic": topic, "text": text, "meaning": meaning, "made_by": "model"})
                texts.add(_norm(text))
                meanings.add(_norm(meaning))
        if not rows:
            return {"added": 0, "stopped": "No card passed the checks (36 characters, no tags, no blocked word, no copy). Try again."}
        self.store.add_extra(language, rows)
        return {"added": len(rows)}


__all__ = ["Coach", "CoachError", "ENGLISH_NAMES", "LANGUAGES", "TOPICS"]
