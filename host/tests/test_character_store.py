# ruff: noqa: E501
"""Characters on the host: the shipped six, bad files skipped with a plain line, copy then edit, the route filter, applying through the face
settings, the persona reaching the model's system prompt, and the kit recipe a character wears."""

from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import json
import sys
import threading
from pathlib import Path

import pytest

from maipai_body import characters_store as cs
from maipai_body import faces as face_settings
from maipai_bot_host.brain.interface import TurnRequest
from maipai_body.config import LlmConfig, RobotConfig
from maipai_body.unit_settings import UnitSettingsStore
from maipai_body.units import UnitRegistry

ROOT = Path(__file__).resolve().parents[2]
UNIT = "aa:bb:cc:00:10:01"
SIX = ["atlas", "bruno", "clover", "cosmo", "daisy", "ember"]
DRIFT_LINES = ("is not a kit face",)   # the checker also reads the kit recipe names; the host reads the schema pattern alone


def _checker():
    spec = importlib.util.spec_from_file_location("character_check_for_test", ROOT / "scripts" / "character-check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Unit:
    """A stand-in unit: every face tool call is kept and answered."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.recipes: list[tuple[str, str]] = []

    def __call__(self, name: str, arguments: dict, *, device_id: str | None = None, timeout: float = 5.0) -> object:
        self.calls.append((name, arguments))
        return {"ok": True, "features": []}


def make(tmp_path: Path, route: str = "own"):
    unit = Unit()
    faces = face_settings.FaceService(unit, face_settings.FaceStore(tmp_path / "faces.json"))

    def set_recipe(unit_id: str, recipe: str) -> dict:
        unit.recipes.append((unit_id, recipe))
        return {"ok": True}

    faces.set_recipe = set_recipe
    units = UnitSettingsStore(tmp_path / "units.json")
    service = cs.CharacterService(
        cs.CharacterStore(tmp_path / "characters"), cs.ActiveStore(tmp_path / "character.json"), faces, units,
        route=lambda: route,
    )
    return service, unit, faces, units


def _own_file(tmp_path: Path, name: str, data: object) -> Path:
    folder = tmp_path / "characters"
    folder.mkdir(exist_ok=True)
    path = folder / name
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    return path


def _good(**over) -> dict:
    data = {"schema": "maipai.character/1", "id": "mine", "name": "Mine", "lang": "en", "face": {"recipe": "atlas"}}
    data.update(over)
    return data


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---- the files ----


def test_the_shipped_six_load_and_are_signed(tmp_path: Path) -> None:
    store = cs.CharacterStore(tmp_path / "none")
    found, problems = store.scan()
    assert sorted(found) == SIX and problems == []
    assert all(c.source == "signed" and not c.editable for c in found.values())
    assert all(found[name].data["face"] == {"recipe": name} for name in SIX)
    kit = {r["name"] for r in json.loads((ROOT / "host" / "maipai_body" / "face_kit_recipes.json").read_text(encoding="utf-8"))["recipes"]}
    assert all(found[name].data["face"]["recipe"] in kit for name in SIX)


def test_the_host_check_says_what_the_script_check_says() -> None:
    checker = _checker()
    bad = [
        {},
        [],
        _good(persona="x" * 481),
        _good(lock="off"),
        _good(face={"recipe": "Not A Face"}),
        _good(voice={"speed": 9, "pitch": 30}),
        _good(id="Bad Id", based_on="Bad Id"),
        _good(about="a " + chr(0x2014) + " b"),
        _good(persona="y" * 480, about="z" * 80, name="n" * 24, wake="w" * 24),
    ]
    for path in sorted((ROOT / "host" / "maipai_body" / "characters").glob("*.json")):
        bad.append(json.loads(path.read_text(encoding="utf-8")))
    for data in bad:
        expected = [p for p in checker.validate(data) if not any(d in p for d in DRIFT_LINES)]
        assert cs.validate(data) == expected, data


def test_a_character_has_no_field_for_the_lock_the_gate_or_the_cues() -> None:
    for key in ("lock", "child_gate", "limiter", "privacy", "cues"):
        problems = cs.validate(_good(**{key: True}))
        assert any(f"unknown key {key!r}" in p and "Remove it" in p for p in problems), key


def test_a_bad_file_is_skipped_with_its_one_line_problem(tmp_path: Path) -> None:
    _own_file(tmp_path, "toolong.json", _good(id="toolong", persona="x" * 600))
    _own_file(tmp_path, "broken.json", "{not json")
    _own_file(tmp_path, "wrongname.json", _good(id="other"))
    _own_file(tmp_path, "atlas.json", _good(id="atlas"))
    _own_file(tmp_path, "fine.json", _good(id="fine", name="Fine"))
    store = cs.CharacterStore(tmp_path / "characters")
    found, problems = store.scan()
    assert "fine" in found and found["fine"].source == "owner" and found["fine"].editable
    assert sorted(found) == sorted([*SIX, "fine"])
    text = "\n".join(problems)
    assert "toolong.json: persona is 600 characters, over the limit of 480. Shorten it to 480 or fewer." in text
    assert "broken.json: the file is not valid JSON" in text and "Fix the syntax" in text
    assert "wrongname.json: the file name 'wrongname' does not match id 'other'" in text
    assert "atlas.json: the id 'atlas' is already used by a character that ships with the host" in text
    assert found["atlas"].source == "signed"
    assert len(problems) == 4


def test_the_characters_folder_ships_in_the_package() -> None:
    assert sorted(p.stem for p in cs.SHIPPED_DIR.glob("*.json")) == SIX
    text = (ROOT / "host" / "pyproject.toml").read_text(encoding="utf-8")
    assert "maipai_body/schema/character.json" in text and "../schema/character.json" in text
    assert "characters" not in text.split("exclude = [", 1)[1].split("]", 1)[0]


# ---- copy, then edit ----


def test_copy_writes_an_owner_file_and_never_changes_the_original(tmp_path: Path) -> None:
    service, *_ = make(tmp_path)
    original = service.store.get("atlas")
    before = _sha(original.path)
    copy = service.copy("atlas", "myatlas")
    assert copy.id == "myatlas" and copy.source == "owner" and copy.data["based_on"] == "atlas"
    assert copy.path == tmp_path / "characters" / "myatlas.json" and copy.path.is_file()
    edited = service.edit("myatlas", {"persona": "Be silly.", "face": {"recipe": "bruno"}, "voice": {"speed": 1.3}})
    assert edited.data["persona"] == "Be silly." and edited.data["face"] == {"recipe": "bruno"}
    assert service.store.get("myatlas").data["voice"]["speed"] == 1.3
    assert _sha(original.path) == before
    assert service.store.get("atlas").data["persona"] == original.data["persona"]
    assert service.store.get("atlas").data["face"] == {"recipe": "atlas"}


def test_the_copy_offers_a_name_derived_id_that_is_free(tmp_path: Path) -> None:
    service, *_ = make(tmp_path)
    assert cs.suggest_id("Atlas") == "atlas" and cs.suggest_id("Ben Jerry") == "ben_jerry"
    assert cs.suggest_id("42") == "mine" and cs.suggest_id("A") == "ax"
    row = next(c for c in service.view(UNIT)["characters"] if c["id"] == "atlas")
    assert row["copy_id"] == "atlas2"
    first = service.copy("atlas")
    assert first.id == "atlas2" and first.data["name"] == "Atlas copy"
    assert service.copy("atlas").id == "atlas3"


def test_bad_copy_ids_are_refused_in_plain_words(tmp_path: Path) -> None:
    service, *_ = make(tmp_path)
    with pytest.raises(cs.CharacterError, match="is not allowed. Use 2 to 12 lower-case letters"):
        service.copy("atlas", "Not Ok!")
    with pytest.raises(cs.CharacterError, match="is already used. Choose a different one"):
        service.copy("atlas", "bruno")
    with pytest.raises(cs.CharacterError, match="There is no character with the id 'ghost'. Pick one from the list"):
        service.copy("ghost")
    assert not (tmp_path / "characters").exists() or not list((tmp_path / "characters").glob("*.json"))


def test_a_copy_of_a_copy_names_the_copy_as_its_original(tmp_path: Path) -> None:
    service, *_ = make(tmp_path)
    service.copy("atlas", "first")
    assert service.copy("first", "second").data["based_on"] == "first"


def test_an_edit_is_checked_with_the_schema_and_a_bad_one_changes_nothing(tmp_path: Path) -> None:
    service, *_ = make(tmp_path)
    copy = service.copy("atlas", "mine")
    before = _sha(copy.path)
    with pytest.raises(cs.CharacterError, match=r"voice\.speed is 9, above the maximum of 1.5. Lower it to 1.5 or less."):
        service.edit("mine", {"voice": {"speed": 9}})
    with pytest.raises(cs.CharacterError, match=r"persona is 481 characters, over the limit of 480. Shorten it to 480 or fewer."):
        service.edit("mine", {"persona": "x" * 481})
    with pytest.raises(cs.CharacterError, match="face.recipe is 'Not A Face', which does not match"):
        service.edit("mine", {"face": {"recipe": "Not A Face"}})
    with pytest.raises(cs.CharacterError, match="cannot be changed here"):
        service.edit("mine", {"id": "other"})
    assert _sha(copy.path) == before


def test_an_empty_text_removes_an_optional_field(tmp_path: Path) -> None:
    service, *_ = make(tmp_path)
    service.copy("atlas", "mine")
    service.edit("mine", {"persona": "", "about": "", "voice": {"ids": {"local": "amy"}}})
    data = service.store.get("mine").data
    assert "persona" not in data and "about" not in data and data["voice"]["ids"] == {"local": "amy"}
    service.edit("mine", {"voice": {"ids": {"local": ""}}})
    assert "ids" not in service.store.get("mine").data["voice"]


def test_signed_characters_are_read_only_and_only_copies_are_deleted(tmp_path: Path) -> None:
    service, *_ = make(tmp_path)
    with pytest.raises(cs.CharacterError, match="Atlas is signed and read-only, so it cannot be edited. Copy it first, then edit the copy."):
        service.edit("atlas", {"persona": "x"})
    with pytest.raises(cs.CharacterError, match="Atlas is signed and read-only, so it cannot be deleted. Copy it first, then delete the copy."):
        service.delete("atlas")
    assert service.store.get("atlas").path.is_file()
    service.copy("atlas", "mine")
    service.delete("mine")
    assert "mine" not in service.store.scan()[0]
    assert not (tmp_path / "characters" / "mine.json").exists()


# ---- the route filter ----


def test_the_view_for_the_stock_route_has_no_persona_voice_or_wake(tmp_path: Path) -> None:
    service, *_ = make(tmp_path, "stock")
    service.copy("atlas", "mine")
    view = service.view(UNIT)
    assert view["route"] == "stock"
    assert view["editable_paths"] == ["face.recipe", "name"]
    for row in view["characters"]:
        assert not {"persona", "voice", "wake", "lang"} & set(row), row["id"]
        assert row["face"]["recipe"]
    with pytest.raises(cs.CharacterError, match="persona is not used with this brain"):
        service.edit("mine", {"persona": "x"})
    assert service.edit("mine", {"name": "Mine", "face": {"recipe": "cosmo"}}).data["face"]["recipe"] == "cosmo"


def test_the_view_for_own_model_and_home_shows_the_voice_id_of_that_route(tmp_path: Path) -> None:
    _own_file(tmp_path, "mine.json", _good(voice={"speed": 1.0, "ids": {"local": "amy", "home": "cloned_1"}}))
    own, *_ = make(tmp_path, "own")
    home, *_ = make(tmp_path, "home")
    assert next(c for c in own.view(UNIT)["characters"] if c["id"] == "mine")["voice"]["ids"] == {"local": "amy"}
    assert next(c for c in home.view(UNIT)["characters"] if c["id"] == "mine")["voice"]["ids"] == {"home": "cloned_1"}
    assert "voice.ids.local" in own.view(UNIT)["editable_paths"] and "voice.ids.home" in home.view(UNIT)["editable_paths"]
    assert "persona" in own.view(UNIT)["editable_paths"] and "persona" in home.view(UNIT)["editable_paths"]


def test_the_stock_route_gets_the_face_and_the_screen_language_and_nothing_else(tmp_path: Path) -> None:
    _own_file(tmp_path, "mine.json", _good(lang="fr", persona="Be kind.", voice={"speed": 1.4, "pitch": 5, "ids": {"local": "amy"}}, wake="hey mine"))
    service, unit, faces, units = make(tmp_path, "stock")
    result = service.use(UNIT, "mine")
    assert sorted(result["sent"]) == ["lang", "recipe"] and result["route"] == "stock"
    assert unit.recipes == [(UNIT, "atlas")] and faces.config(UNIT).lang == "fr"
    assert units.get(UNIT) == {}   # no persona, speed or pitch saved
    assert service.active.get(UNIT) == "mine" and service.active.voice_local(UNIT) == ""


def test_home_gets_the_face_and_the_language_and_keeps_the_rest(tmp_path: Path) -> None:
    _own_file(tmp_path, "mine.json", _good(lang="de", persona="Be kind.", voice={"speed": 1.4, "pitch": 5, "ids": {"home": "cloned_1"}}))
    service, _unit, faces, units = make(tmp_path, "home")
    result = service.use(UNIT, "mine")
    assert sorted(result["sent"]) == ["lang", "recipe"]
    assert faces.config(UNIT).lang == "de" and units.get(UNIT) == {}


def test_the_route_is_read_from_robot_toml(tmp_path: Path) -> None:
    toml = tmp_path / "robot.toml"
    assert cs.route_from_config(toml) == "own" and cs.route_from_config(None) == "own"
    toml.write_text('brain = "home"\n', encoding="utf-8")
    assert cs.route_from_config(toml) == "home"
    toml.write_text('brain = "llm"\n', encoding="utf-8")
    assert cs.route_from_config(toml) == "own"
    toml.write_text('brain = "home"\nbrain_route = "stock"\n', encoding="utf-8")
    assert cs.route_from_config(toml) == "stock"
    toml.write_text("not = toml = at all", encoding="utf-8")
    assert cs.route_from_config(toml) == "own"


# ---- applying (own model) ----


def test_using_a_character_sets_the_face_through_the_face_settings(tmp_path: Path) -> None:
    service, unit, faces, units = make(tmp_path)
    service.copy("atlas", "mine")
    service.edit("mine", {"lang": "es", "persona": "Habla poco.", "face": {"recipe": "clover"}, "voice": {"speed": 1.2, "pitch": 3, "ids": {"local": "amy"}}})
    result = service.use(UNIT, "mine")
    assert result["ok"] and result["active"] == "mine" and result["messages"] == []
    assert sorted(result["sent"]) == ["lang", "persona", "pitch", "recipe", "speed"]   # the engine offers one voice, so "voice" is not claimed
    assert faces.config(UNIT).lang == "es" and unit.recipes == [(UNIT, "clover")]
    assert faces.looks.get(UNIT, "x")["recipe"] == "clover"
    saved = units.get(UNIT)
    assert saved["persona"] == "Habla poco." and saved["speech_speed"] == 1.2 and saved["speech_pitch"] == 3
    assert service.active.get(UNIT) == "mine" and service.active.voice_local(UNIT) == "amy"
    assert service.view(UNIT)["active"] == "mine"
    assert next(c for c in service.view(UNIT)["characters"] if c["id"] == "mine")["active"] is True


def test_a_recipe_the_kit_refuses_keeps_the_face_and_says_so_in_one_sentence(tmp_path: Path) -> None:
    service, unit, faces, units = make(tmp_path)

    def refuse(unit_id: str, recipe: str) -> dict:
        raise face_settings.FaceError("This robot's face kit is full. Remove a face, then try again.")

    faces.set_recipe = refuse
    result = service.use(UNIT, "atlas")
    assert result["messages"] == ["This robot's face kit is full. Remove a face, then try again. Until then the robot keeps its current face."]
    assert "recipe" not in result["sent"] and service.active.get(UNIT) == "atlas"
    assert units.get(UNIT)["persona"].startswith("You are Atlas")


def test_using_a_character_asks_the_face_service_for_its_recipe(tmp_path: Path) -> None:
    service, unit, _faces, _units = make(tmp_path)
    for name in SIX:
        service.use(UNIT, name)
    assert unit.recipes == [(UNIT, name) for name in SIX]


def test_a_stored_character_with_the_old_face_block_loads_with_the_default_recipe(tmp_path: Path) -> None:
    _own_file(tmp_path, "old.json", _good(id="old", face={"style": "cat", "color": "rose", "background": "none"}))
    store = cs.CharacterStore(tmp_path / "characters")
    found, problems = store.scan()
    assert problems == [] and found["old"].data["face"] == {"recipe": "bigeyes"}
    assert "style" not in json.dumps(found["old"].data)


def test_a_character_without_a_persona_puts_the_base_persona_back(tmp_path: Path) -> None:
    service, _unit, _faces, units = make(tmp_path)
    service.copy("atlas", "mine")
    service.use(UNIT, "atlas")
    assert units.get(UNIT)["persona"] == service.store.get("atlas").data["persona"]
    service.edit("mine", {"persona": ""})
    service.use(UNIT, "mine")
    assert units.get(UNIT)["persona"] == cs.DEFAULT_PERSONA


def test_reset_goes_back_to_the_plain_robot(tmp_path: Path) -> None:
    service, _unit, faces, units = make(tmp_path)
    service.copy("atlas", "mine")
    service.edit("mine", {"voice": {"speed": 1.4, "pitch": 4}})
    service.use(UNIT, "mine")
    out = service.reset(UNIT)
    assert out["active"] is None and service.active.get(UNIT) is None and service.view(UNIT)["active"] is None
    assert faces.config(UNIT) == face_settings.FaceConfig()
    assert units.get(UNIT)["speech_speed"] == 1.0 and units.get(UNIT)["speech_pitch"] == 0.0 and units.get(UNIT)["persona"] == cs.DEFAULT_PERSONA


def test_using_without_a_unit_or_with_a_wrong_id_says_what_to_do(tmp_path: Path) -> None:
    service, *_ = make(tmp_path)
    with pytest.raises(cs.CharacterError, match="No unit is selected. Choose a unit, then try again."):
        service.use("", "atlas")
    with pytest.raises(cs.CharacterError, match="There is no character with the id 'ghost'"):
        service.use(UNIT, "ghost")


# ---- the persona reaches the model ----


def test_the_own_model_persona_is_the_system_prompt_of_the_chat_request(tmp_path: Path) -> None:
    sys.path.insert(0, str(ROOT / "host" / "tests"))
    spec = importlib.util.spec_from_file_location("vunit_e2e_models", ROOT / "scripts" / "virtual-unit" / "e2e.py")
    e2e = importlib.util.module_from_spec(spec)
    try:
        sys.modules["vunit_e2e_models"] = e2e
        spec.loader.exec_module(e2e)
    except ImportError as exc:
        pytest.skip(f"the virtual unit tools are not importable here: {exc}")
    models = e2e.FakeModels()
    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=loop.run_forever, daemon=True)
    thread.start()
    asyncio.run_coroutine_threadsafe(models.start(), loop).result(10)
    try:
        service, _unit, _faces, units = make(tmp_path)
        service.copy("atlas", "mine")
        service.edit("mine", {"persona": "You are Mine, a very short talker."})
        service.use(UNIT, "mine")
        base = RobotConfig(llm=LlmConfig(url=f"http://127.0.0.1:{models.port}", model="scripted", persona="The robot.toml persona."))
        registry = UnitRegistry(base, units)
        events = list(registry.brain_for(UNIT).stream_turn(TurnRequest("hello there", conversation_id=UNIT)))
        assert events and models.llm_requests
        system = models.llm_requests[-1]["messages"][0]
        assert system["role"] == "system" and "You are Mine, a very short talker." in system["content"]
        assert "The robot.toml persona." not in system["content"]
        service.reset(UNIT)
        list(registry.brain_for(UNIT).stream_turn(TurnRequest("again", conversation_id=UNIT)))
        assert "You are Mine" not in models.llm_requests[-1]["messages"][0]["content"]
    finally:
        asyncio.run_coroutine_threadsafe(models.stop(), loop).result(10)
        loop.call_soon_threadsafe(loop.stop)
        thread.join(5)


def test_the_active_choice_survives_a_new_service(tmp_path: Path) -> None:
    service, *_ = make(tmp_path)
    service.use(UNIT, "atlas")
    again, *_ = make(tmp_path)
    assert again.view(UNIT)["active"] == "atlas"
    assert again.view("aa:bb:cc:00:10:02")["active"] is None
