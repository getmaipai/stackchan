# ruff: noqa: E501
"""A character's local voice id: the engine seam says what it offers, an unknown id falls back to the default with no error,
and the edit page shows the field only when the engine offers voices."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import numpy as np

from maipai_body import settings_ui_p_characters
from maipai_bot_host.speech import engines
from maipai_bot_host.speech.engines import SpokenSegment
from maipai_bot_host.speech.sherpa_engines import PiperTts
from tests.test_character_store import UNIT, make

JS = settings_ui_p_characters.JS
NOTE = "Your speech engine has one voice. Voices appear here when it offers more."


class OneVoice:
    """The fake engine the speech process uses: one voice, no choice."""

    voice_id = "local"

    def synthesize(self, text: str) -> Iterator[SpokenSegment]:
        yield SpokenSegment(text=text, samples=np.zeros(4, dtype=np.float32), sample_rate=16000)


class ManyVoices(OneVoice):
    voice_ids = ("amy", "ryan")

    def __init__(self) -> None:
        self.used = "amy"

    def select_voice(self, voice_id: str) -> None:
        self.used = voice_id


def test_an_engine_with_one_voice_offers_no_choice() -> None:
    assert engines.offered_voices(OneVoice()) == ()
    assert engines.offered_voices(PiperTts.__new__(PiperTts)) == ()


def test_the_engine_uses_the_named_voice_when_it_offers_it() -> None:
    engine = ManyVoices()
    assert engines.apply_character_voice(engine, "ryan") == "ryan"
    assert engine.used == "ryan"


def test_an_unknown_voice_id_keeps_the_default_with_no_error() -> None:
    engine = ManyVoices()
    assert engines.apply_character_voice(engine, "nobody") is None
    assert engines.apply_character_voice(engine, "") is None
    assert engines.apply_character_voice(engine, None) is None
    assert engine.used == "amy"


def test_a_one_voice_engine_keeps_its_voice_with_no_error() -> None:
    assert engines.apply_character_voice(OneVoice(), "amy") is None


def test_the_view_says_which_local_voices_the_engine_offers(tmp_path: Path) -> None:
    service, *_ = make(tmp_path)
    assert service.view(UNIT)["voices"] == {"local": []}
    service.voices = lambda: ("amy", "ryan")
    assert service.view(UNIT)["voices"] == {"local": [{"id": "amy", "name": "Amy", "description": ""}, {"id": "ryan", "name": "Ryan", "description": ""}]}


def test_using_a_character_does_not_claim_a_voice_the_engine_cannot_switch_to(tmp_path: Path) -> None:
    service, *_ = make(tmp_path)
    service.copy("atlas", "mine")
    service.edit("mine", {"voice": {"ids": {"local": "amy"}}})
    assert "voice" not in service.use(UNIT, "mine")["sent"]
    service.voices = lambda: ("amy",)
    assert "voice" in service.use(UNIT, "mine")["sent"]
    service.edit("mine", {"voice": {"ids": {"local": "ghost"}}})
    assert "voice" not in service.use(UNIT, "mine")["sent"]


def test_the_edit_page_shows_a_note_instead_of_the_voice_field_when_there_is_one_voice() -> None:
    block = JS[JS.index("DETAIL['personalize/character-edit']=") :]
    assert NOTE in block
    assert "d.voices" in block
    own = block[block.index("d.voices.local.length") :]
    assert "txt(" not in own[: own.index("help:T(")]   # the own-model branch has no free text box for a voice the engine cannot pick
