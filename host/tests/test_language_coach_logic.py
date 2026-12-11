"""The language coach (docs/plan/language-coach-and-interpreter.md, part B): lesson, flash cards, quiz, progress files, model-made cards, routes, switch."""

from __future__ import annotations

import json
import random
import subprocess
import sys
from pathlib import Path

import pytest

from maipai_packages.language_coach import Coach, CoachError

LESSON_ORDER = ["greetings", "numbers", "food", "directions"]


def good_model(prompt: str) -> str:
    good_model.prompts.append(prompt)
    return json.dumps(
        [
            {"text": "El tren", "meaning": "The train"},
            {"text": "Una frase que es demasiado larga para la pantalla", "meaning": "Too long"},
            {"text": "Hola", "meaning": "Hello again"},  # already in the seed
            {"text": "El barco", "meaning": "The boat"},
            {"text": "Ten cuidado con el [arma]", "meaning": "Tags are not allowed"},
        ]
    )


good_model.prompts = []  # type: ignore[attr-defined]


@pytest.fixture
def coach(tmp_path: Path) -> Coach:
    good_model.prompts.clear()
    return Coach(tmp_path, good_model)


def test_the_view_lists_languages_topics_and_the_review_label(coach: Coach) -> None:
    view = coach.view()
    assert view["enabled"] is True and [x["code"] for x in view["languages"]] == ["es", "fr", "de", "pt", "it"]
    assert view["topics"] == ["greetings", "numbers", "food", "directions", "everyday"]
    assert view["lesson_topics"] == LESSON_ORDER
    assert view["review"] == "Not yet reviewed by a native speaker"
    assert view["extra_cards"] is True


def test_the_lesson_walks_greetings_numbers_food_directions_in_order(coach: Coach) -> None:
    lesson = coach.lesson("es", "sam")
    assert [s["topic"] for s in lesson["steps"]] == LESSON_ORDER
    first = lesson["steps"][0]["cards"]
    assert 4 <= len(first) <= 6 and first[0]["text"] == "Hola" and first[0]["meaning"] == "Hello"
    assert [c["meaning"] for c in lesson["steps"][1]["cards"]][:3] == ["one", "two", "three"]
    assert all(set(c) >= {"id", "text", "meaning", "made_by"} for s in lesson["steps"] for c in s["cards"])


def test_a_lesson_moves_on_to_cards_the_person_has_not_seen(coach: Coach) -> None:
    first = coach.lesson("es", "sam")["steps"][0]["cards"]
    coach.mark_seen("es", "sam", [c["id"] for c in first])
    second = coach.lesson("es", "sam")["steps"][0]["cards"]
    assert not {c["id"] for c in first} & {c["id"] for c in second}
    assert coach.lesson("es", "alex")["steps"][0]["cards"][0]["id"] == first[0]["id"], "another person starts at the beginning"


def test_flash_cards_show_the_phrase_and_keep_the_seen_flag(coach: Coach) -> None:
    deck = coach.cards("fr", "food", "sam")
    assert deck["topic"] == "food" and len(deck["cards"]) == 20
    assert deck["cards"][0] == {**deck["cards"][0], "text": "J'ai faim", "meaning": "I am hungry", "made_by": "seed", "seen": False}
    coach.mark_seen("fr", "sam", [deck["cards"][0]["id"]])
    assert coach.cards("fr", "food", "sam")["cards"][0]["seen"] is True
    assert coach.cards("fr", "food", "alex")["cards"][0]["seen"] is False


def test_a_quiz_is_five_questions_with_three_choices_and_no_answer_key(coach: Coach) -> None:
    quiz = coach.quiz("de", "sam", rng=random.Random(4))
    assert len(quiz["questions"]) == 5 and len({q["id"] for q in quiz["questions"]}) == 5
    for q in quiz["questions"]:
        assert set(q) == {"id", "text", "choices", "made_by"} and len(q["choices"]) == len(set(q["choices"])) == 3
    assert "answer" not in json.dumps(quiz)
    again = coach.quiz("de", "sam", rng=random.Random(4))
    assert again == quiz, "the same random start gives the same quiz"


def test_a_quiz_can_stay_on_one_topic(coach: Coach) -> None:
    quiz = coach.quiz("it", "sam", topic="numbers", rng=random.Random(1))
    meanings = {c["meaning"] for c in coach.cards("it", "numbers", "sam")["cards"]}
    assert all(set(q["choices"]) <= meanings for q in quiz["questions"])


def _answers(coach: Coach, lang: str, quiz: dict, wrong: int) -> list[dict]:
    key = {c["id"]: c["meaning"] for topic in coach.view()["topics"] for c in coach.cards(lang, topic, "sam")["cards"]}
    out = []
    for i, q in enumerate(quiz["questions"]):
        right = key[q["id"]]
        out.append({"id": q["id"], "choice": next(c for c in q["choices"] if c != right) if i < wrong else right})
    return out


def test_grading_scores_shows_the_answers_and_keeps_the_score(coach: Coach) -> None:
    quiz = coach.quiz("pt", "sam", rng=random.Random(2))
    result = coach.grade("pt", "sam", _answers(coach, "pt", quiz, wrong=2))
    assert result["score"] == 3 and result["of"] == 5
    assert [r["right"] for r in result["results"]] == [False, False, True, True, True]
    assert all(r["answer"] for r in result["results"])
    coach.grade("pt", "sam", _answers(coach, "pt", quiz, wrong=0))
    progress = coach.progress("pt", "sam")
    assert [q["score"] for q in progress["quizzes"]] == [3, 5] and progress["best"] == 5
    assert progress["seen"] >= 5 and progress["total"] == 100
    assert coach.progress("pt", "alex")["quizzes"] == [] and coach.progress("es", "sam")["quizzes"] == []


def test_a_bad_grade_request_says_what_to_do(coach: Coach) -> None:
    quiz = coach.quiz("es", "sam", rng=random.Random(3))
    good = _answers(coach, "es", quiz, wrong=0)
    for bad, words in (([], "no answers"), (good + good[:1], "at most 5"), ([{"id": "nope", "choice": "x"}], "pick one of the questions"), ([good[0], good[0]], "twice")):
        with pytest.raises(CoachError, match=words):
            coach.grade("es", "sam", bad)
    assert coach.progress("es", "sam")["quizzes"] == []


def test_progress_is_one_small_file_per_person_and_language(coach: Coach, tmp_path: Path) -> None:
    card = coach.cards("es", "greetings", "Sam")["cards"][0]
    coach.mark_seen("es", "Sam", [card["id"]])
    coach.mark_seen("fr", "Sam", [coach.cards("fr", "greetings", "Sam")["cards"][0]["id"]])
    coach.mark_seen("es", "alex", [card["id"]])
    files = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file())
    assert files == ["last-language.json", "progress/alex-es.json", "progress/sam-es.json", "progress/sam-fr.json"]  # and the language last chosen
    assert (tmp_path / "progress/sam-es.json").stat().st_size < 4096
    assert coach.forget("sam", "es") is True and not (tmp_path / "progress/sam-es.json").exists()
    assert coach.forget("sam", "es") is False and (tmp_path / "progress/sam-fr.json").exists()


def test_a_damaged_progress_file_starts_fresh(coach: Coach, tmp_path: Path) -> None:
    (tmp_path / "progress").mkdir()
    (tmp_path / "progress/sam-es.json").write_text("{not json", encoding="utf-8")
    assert coach.progress("es", "sam")["seen"] == 0
    coach.mark_seen("es", "sam", [coach.cards("es", "food", "sam")["cards"][0]["id"]])
    assert coach.progress("es", "sam")["seen"] == 1


@pytest.mark.parametrize("person", ["../x", "a/b", "sam smith!", "x" * 40])
def test_a_person_name_that_could_leave_the_folder_is_refused(coach: Coach, person: str) -> None:
    with pytest.raises(CoachError, match="letters, digits"):
        coach.progress("es", person)


def test_no_person_means_the_household_file(coach: Coach, tmp_path: Path) -> None:
    coach.mark_seen("es", "", [coach.cards("es", "food", "")["cards"][0]["id"]])
    assert (tmp_path / "progress/household-es.json").exists()


def test_an_unknown_language_or_topic_says_what_to_do(coach: Coach) -> None:
    with pytest.raises(CoachError, match="es, fr, de, pt, it"):
        coach.lesson("en", "sam")
    with pytest.raises(CoachError, match="greetings, numbers, food, directions, everyday"):
        coach.cards("es", "weather", "sam")


def test_everything_in_the_seed_works_with_no_model_and_no_network(tmp_path: Path) -> None:
    offline = Coach(tmp_path, None)
    assert offline.view()["extra_cards"] is False
    assert len(offline.lesson("it", "sam")["steps"]) == 4
    assert len(offline.quiz("it", "sam")["questions"]) == 5
    result = offline.more_cards("it", "food")
    assert result["added"] == 0 and result["stopped"].startswith("No model is set")


def test_the_stock_route_is_seed_only_and_never_asks(tmp_path: Path) -> None:
    good_model.prompts.clear()
    hosted = Coach(tmp_path, good_model, stock=True)
    assert hosted.view()["extra_cards"] is False
    result = hosted.more_cards("es", "food")
    assert result["added"] == 0 and "own model or MaiPai Home" in result["stopped"] and "Nothing was sent" in result["stopped"]
    assert good_model.prompts == []
    assert len(hosted.lesson("es", "sam")["steps"]) == 4


def test_model_cards_are_checked_marked_model_made_and_kept(coach: Coach, tmp_path: Path) -> None:
    result = coach.more_cards("es", "directions")
    assert result["added"] == 2, "the long line, the repeat and the one with tags are dropped"
    assert "Spanish" in good_model.prompts[0] and "directions" in good_model.prompts[0] and "36" in good_model.prompts[0]
    deck = coach.cards("es", "directions", "sam")["cards"]
    made = [c for c in deck if c["made_by"] == "model"]
    assert [c["text"] for c in made] == ["El tren", "El barco"] and len(deck) == 22
    assert all(c["made_by"] == "seed" for c in deck[:20])
    assert (tmp_path / "extra/es.json").exists()
    again = Coach(tmp_path, None)
    assert len([c for c in again.cards("es", "directions", "sam")["cards"] if c["made_by"] == "model"]) == 2, "kept for the next run, offline"
    assert coach.more_cards("es", "directions")["added"] == 0, "the same cards are not added twice"


def test_a_model_that_fails_or_answers_badly_changes_nothing(tmp_path: Path) -> None:
    def down(prompt: str) -> str:
        raise ConnectionError("refused")

    assert "Try again" in Coach(tmp_path, down).more_cards("fr", "food")["stopped"]
    junk = Coach(tmp_path, lambda p: "I cannot do that").more_cards("fr", "food")
    assert junk["added"] == 0 and "stopped" in junk
    assert not (tmp_path / "extra").exists() or not list((tmp_path / "extra").glob("*.json"))


def test_the_model_never_adds_past_the_cap(tmp_path: Path) -> None:
    n = {"i": 0}

    def many(prompt: str) -> str:
        rows = [{"text": f"Frase {n['i'] + k}", "meaning": f"Sentence {n['i'] + k}"} for k in range(20)]
        n["i"] += 20
        return json.dumps(rows)

    coach = Coach(tmp_path, many)
    for _ in range(8):
        coach.more_cards("es", "everyday")
    assert len([c for c in coach.cards("es", "everyday", "sam")["cards"] if c["made_by"] == "model"]) == 100
    assert "100" in coach.more_cards("es", "everyday")["stopped"]


def test_blocked_words_are_dropped(tmp_path: Path) -> None:
    reply = json.dumps([{"text": "La muerte", "meaning": "Death"}, {"text": "El pan", "meaning": "The bread"}])
    result = Coach(tmp_path, lambda p: reply).more_cards("es", "food")
    assert result["added"] == 1


# ---- the routes and the switch -----------------------------------------------------------------------------------------------------------


def _backend(coach):
    from maipai_body.settings_page import SettingsBackend

    backend = SettingsBackend.__new__(SettingsBackend)
    backend.language = "en"
    backend.language_coach = coach
    return backend


def test_the_dashboard_routes_work_and_stay_local(coach: Coach) -> None:
    from maipai_body.settings_page import LANGUAGE_COACH

    backend = _backend(coach)
    status, _, raw = backend.route_get(LANGUAGE_COACH, "en", True)
    assert status == 200 and json.loads(raw)["enabled"] is True
    status, lesson = backend.route_post(LANGUAGE_COACH + "/lesson", {"language": "es", "person": "sam"}, True)
    assert status == 200 and len(lesson["steps"]) == 4
    status, deck = backend.route_post(LANGUAGE_COACH + "/cards", {"language": "es", "topic": "food", "person": "sam"}, True)
    assert status == 200 and len(deck["cards"]) == 20
    status, seen = backend.route_post(LANGUAGE_COACH + "/seen", {"language": "es", "person": "sam", "ids": [deck["cards"][0]["id"]]}, True)
    assert status == 200 and seen["seen"] == 1
    status, quiz = backend.route_post(LANGUAGE_COACH + "/quiz", {"language": "es", "person": "sam"}, True)
    assert status == 200 and len(quiz["questions"]) == 5
    answers = [{"id": q["id"], "choice": q["choices"][0]} for q in quiz["questions"]]
    status, graded = backend.route_post(LANGUAGE_COACH + "/grade", {"language": "es", "person": "sam", "answers": answers}, True)
    assert status == 200 and graded["of"] == 5
    status, progress = backend.route_post(LANGUAGE_COACH + "/progress", {"language": "es", "person": "sam"}, True)
    assert status == 200 and len(progress["quizzes"]) == 1
    assert backend.route_post(LANGUAGE_COACH + "/more-cards", {"language": "es", "topic": "food"}, True)[0] == 200
    assert backend.route_post(LANGUAGE_COACH + "/forget", {"language": "es", "person": "sam"}, True)[1]["removed"] is True
    assert backend.route_post(LANGUAGE_COACH + "/lesson", {"person": "sam"}, True)[0] == 400
    status, error = backend.route_post(LANGUAGE_COACH + "/lesson", {"language": "xx"}, True)
    assert status == 400 and "es, fr, de, pt, it" in error["error"]
    assert backend.route_post(LANGUAGE_COACH + "/lesson", {"language": "es"}, False)[0] == 403, "only the host computer opens the coach"
    assert backend.route_get(LANGUAGE_COACH, "en", False)[0] == 403
    assert backend.route_post(LANGUAGE_COACH + "/nothing", {"language": "es"}, True)[0] == 404


def test_the_routes_report_off_when_the_package_is_off() -> None:
    from maipai_body.settings_page import LANGUAGE_COACH

    off = _backend(None)
    assert json.loads(off.route_get(LANGUAGE_COACH, "en", True)[2]) == {"enabled": False}
    assert not off.route_post(LANGUAGE_COACH + "/lesson", {"language": "es"}, True)


def test_the_package_is_off_by_default_and_costs_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    code = "import sys, maipai_body.config as c; cfg = c.RobotConfig(); assert cfg.packages.language_coach.enabled is False; assert not any(m.startswith('maipai_packages.language_coach') for m in sys.modules)"
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=Path(__file__).resolve().parents[1])
    assert result.returncode == 0, result.stderr


def test_the_host_starts_the_coach_only_when_switched_on(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from maipai_body import app, config

    class Backend:
        language_coach = None

    off = Backend()
    monkeypatch.setattr(config, "load_config", lambda *a, **k: config.RobotConfig())
    app._start_language_coach(off)
    assert off.language_coach is None

    on_cfg = config.RobotConfig(packages={"language_coach": {"enabled": True, "folder": str(tmp_path / "coach")}})
    monkeypatch.setattr(config, "load_config", lambda *a, **k: on_cfg)
    on = Backend()
    app._start_language_coach(on)
    assert isinstance(on.language_coach, Coach) and (tmp_path / "coach").is_dir()


# ---- the language last chosen on the dashboard, and the spoken request ---------------------------------------------------

def voice_for(coach: Coach):
    from maipai_packages.language_coach.voice import CoachVoice

    from maipai_body.bodies.stackchan import captions
    from maipai_body.unit_extras import fold

    return CoachVoice(coach, fold=fold, captions=captions)


def test_the_language_last_chosen_on_the_page_is_remembered_across_restarts(tmp_path: Path) -> None:
    coach = Coach(tmp_path)
    assert coach.last_language == "es"
    for action, language in ((lambda c, x: c.lesson(x), "fr"), (lambda c, x: c.cards(x, "food"), "de"), (lambda c, x: c.quiz(x), "it"), (lambda c, x: c.progress(x), "pt")):
        action(coach, language)
        assert coach.last_language == language
    assert Coach(tmp_path).last_language == "pt"  # kept in the coach folder, nothing else
    with pytest.raises(CoachError):
        coach.lesson("xx")
    assert coach.last_language == "pt"  # a refused language changes nothing


SAY_LESSON = ["walk me through basic phrases", "Walk me through the basic phrases.", "teach me Spanish phrases", "teach me some phrases", "teach me some basic phrases please", "can you teach me French phrases", "start a language lesson", "language lesson"]
SAY_QUIZ = ["quiz me", "Quiz me!", "quiz me on phrases", "give me a language quiz", "start a phrase quiz", "language quiz please"]
SAY_CHAT = ["what is a phrase", "teach me about volcanoes", "teach me to cook", "I quiz my kids on math", "tell me about the walk through the park", "what does hola mean", "", "   ", "quiz me about the moon rocks and the sun and stars today"]


@pytest.mark.parametrize("words", SAY_LESSON)
def test_lesson_requests_are_found(tmp_path: Path, words: str) -> None:
    command = voice_for(Coach(tmp_path)).parse(words)
    assert command is not None and command.kind == "lesson", words


@pytest.mark.parametrize("words", SAY_QUIZ)
def test_quiz_requests_are_found(tmp_path: Path, words: str) -> None:
    command = voice_for(Coach(tmp_path)).parse(words)
    assert command is not None and command.kind == "quiz", words


@pytest.mark.parametrize("words", SAY_CHAT)
def test_ordinary_sentences_are_left_alone(tmp_path: Path, words: str) -> None:
    assert voice_for(Coach(tmp_path)).parse(words) is None, words


def test_a_spoken_language_name_wins_over_the_page_choice(tmp_path: Path) -> None:
    voice = voice_for(Coach(tmp_path))
    assert voice.parse("teach me Spanish phrases").language == "es"
    assert voice.parse("can you teach me French phrases").language == "fr"
    assert voice.parse("walk me through basic phrases").language is None


def test_a_lesson_request_reads_the_first_phrase_in_the_language_chosen_on_the_page(tmp_path: Path) -> None:
    from maipai_body.bodies.stackchan import captions

    coach = Coach(tmp_path)
    coach.progress("fr")  # the person chose French on the dashboard
    voice = voice_for(coach)
    first = coach.lesson("fr")["steps"][0]["cards"][0]  # the first phrase a new person has not seen
    reply = voice.run(voice.parse("walk me through basic phrases"))
    assert isinstance(reply, captions.Styled) and reply.speak is True and reply.row_chars == 36
    assert first["text"] in reply and first["meaning"] in reply and "French" in reply
    assert all(len(row) <= 36 for row in captions.pieces(str(reply), 36))


def test_the_next_lesson_request_moves_on_to_a_phrase_not_yet_read(tmp_path: Path) -> None:
    coach = Coach(tmp_path)
    voice = voice_for(coach)
    said = []
    for _ in range(3):
        reply = voice.run(voice.parse("walk me through basic phrases"))
        said.append(str(reply))
    assert len(set(said)) == 3  # a new phrase each time
    assert coach.progress("es")["seen"] == 3


def test_a_named_language_is_used_for_that_request_only(tmp_path: Path) -> None:
    coach = Coach(tmp_path)
    coach.progress("es")
    voice = voice_for(coach)
    reply = voice.run(voice.parse("teach me German phrases"))
    assert "German" in reply and coach.last_language == "es"


def test_a_quiz_request_reads_one_phrase_and_three_meanings_and_keeps_nothing(tmp_path: Path) -> None:
    coach = Coach(tmp_path)
    coach.progress("it")
    voice = voice_for(coach)
    reply = str(voice.run(voice.parse("quiz me")))
    asked = [c for c in coach._all("it").values() if c.text in reply]
    assert asked and any(c.meaning in reply for c in asked)  # the phrase, and its right meaning among the choices
    assert reply.startswith("Quiz") and reply.count("?") >= 1
    assert coach.progress("it")["quizzes"] == [] and coach.progress("it")["seen"] == 0


def test_the_voice_works_on_the_stock_route_from_the_seed_alone(tmp_path: Path) -> None:
    voice = voice_for(Coach(tmp_path, stock=True))
    assert voice.run(voice.parse("walk me through basic phrases"))


def test_the_turn_path_imports_no_coach_code_while_the_package_is_off() -> None:
    code = (
        "import sys\n"
        "import maipai_body.bodies.stackchan.turn\n"
        "assert not [m for m in sys.modules if m.startswith('maipai_packages.language_coach')], 'imported while off'\n"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=str(Path(__file__).resolve().parents[1]))
    assert result.returncode == 0, result.stderr


def test_the_host_gives_the_turn_path_the_spoken_request_only_while_the_package_is_on(tmp_path: Path, monkeypatch) -> None:
    from types import SimpleNamespace

    from maipai_body import app, config
    from maipai_body.bodies.stackchan.turn import StackChanTurnBridge

    def start(enabled: bool):
        cfg = config.RobotConfig()
        cfg.packages.language_coach.enabled = enabled
        cfg.packages.language_coach.folder = str(tmp_path / "coach")
        monkeypatch.setattr(config, "load_config", lambda *a, **k: cfg)
        bridge = StackChanTurnBridge.__new__(StackChanTurnBridge)
        bridge.coach_voice = None
        app._start_language_coach(SimpleNamespace(), SimpleNamespace(gate_bridge=bridge))
        return bridge

    assert start(False).coach_voice is None
    on = start(True)
    assert on.coach_voice is not None and on.coach_voice.parse("quiz me").kind == "quiz"
