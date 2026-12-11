# ruff: noqa: E501
# Placement: host (turn path; the unit only receives the captions it already knows how to show)
"""A reply can be caption-only (shown, not spoken) and cut to 36-character rows; the language coach voice request starts a lesson or quiz.
Replies from every other path must not change: the same speech, the same 200-character captions."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from maipai_body.bodies.stackchan import captions
from maipai_body.bodies.stackchan import turn as turn_module
from maipai_body.bodies.stackchan.turn import StackChanTurnBridge
from maipai_bot_host.speech.stt_stream import SttStreamResult

DEVICE = "02:00:00:00:00:21"


class Server:
    def __init__(self):
        self._loop = None
        self.calls = []  # (frames, sentence_start, start, stop, caption)
        self.stops = []

    async def send_audio(self, device_id, frames, *, sentence_start=False, start=True, stop=True, prebuffer=3, caption=None, no_barge_ms=None):
        self.calls.append((len(frames), sentence_start, start, stop, caption))

    async def stop_audio(self, device_id):
        self.stops.append(device_id)

    async def send_idle(self, device_id):
        pass

    @property
    def rows(self):
        return [call[4] for call in self.calls if call[4]]


class Link:
    def __init__(self):
        self.hub_client = SimpleNamespace(session_cookie="cookie", active_base_url="http://192.0.2.10")
        self.pairing_store = SimpleNamespace(load=lambda: SimpleNamespace(base_url="http://192.0.2.10"))


class Offline:
    speaker = None


class Capture:
    def close(self):
        pass

    def abort(self):
        pass


class Playback:
    """Records the caption calls exactly as the real playback receives them."""

    made: list = []

    def __init__(self, server, device):
        self.captions = []
        self.ended = 0
        self.stopped = 0
        Playback.made.append(self)

    def caption(self, *args):
        self.captions.append(args)

    def stop(self):
        self.stopped += 1

    def end(self):
        self.ended += 1


class Tts:
    spoken = []

    def __init__(self, base, cookie, playback):
        self.playback = playback

    def speak(self, text, *, stop_event=None):
        self.spoken.append(text)


def make_stt(said):
    class Stt:
        def __init__(self, base, cookie):
            pass

        def run(self, capture, **kwargs):
            return SttStreamResult(kind="final", text=said)

    return Stt


def make_turn(reply_text, *, delta=None, asked=None):
    class Turn:
        def __init__(self, base, cookie):
            pass

        def stream(self, text, **kwargs):
            if asked is not None:
                asked.append(text)
            event = SimpleNamespace(reply_text=reply_text, delta_text=delta if delta is not None else None)
            return iter([event])

    return Turn


def run_turn(monkeypatch, said, turn, *, coach_voice=None, talk_games=None):
    monkeypatch.setattr(turn_module, "StackChanAudioPlayback", Playback)
    monkeypatch.setattr(captions, "read_seconds", lambda _row: 0.0)
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    server = Server()
    server._loop = loop
    Tts.spoken = []
    Playback.made = []
    bridge = StackChanTurnBridge(server, Link(), Offline(), stt_factory=make_stt(said), turn_factory=turn, tts_factory=Tts)
    bridge._offline_line = lambda playback: pytest.fail("offline line must not run")
    if coach_voice is not None:
        bridge.coach_voice = coach_voice
    if talk_games is not None:
        bridge.talk_games = talk_games
    try:
        loop.run_until_complete(bridge._run("session", DEVICE, Capture()))
    finally:
        loop.close()
    return server, bridge, Playback.made


LONG = "Where is the train station? " * 3


# ---- the style of a reply ----------------------------------------------------------------------------------

def test_a_styled_reply_is_still_the_same_text() -> None:
    reply = captions.Styled("Hola, como estas?", row_chars=36, speak=False)
    assert reply == "Hola, como estas?" and isinstance(reply, str)
    assert (reply.row_chars, reply.speak) == (36, False)
    plain = captions.Styled("Hello.")
    assert (plain.row_chars, plain.speak) == (captions.MAX_CAPTION_CHARS, True)


def test_rows_of_36_characters_never_run_over() -> None:
    parts = captions.pieces(LONG.strip(), 36)
    assert len(parts) >= 3 and all(0 < len(p) <= 36 for p in parts)
    assert captions.read_seconds("Hola") > 0 and captions.read_seconds("x" * 36) > captions.read_seconds("Hi")


# ---- regression: an ordinary reply does not change ---------------------------------------------------------

def test_an_ordinary_reply_is_spoken_and_captioned_exactly_as_before(monkeypatch) -> None:
    server, _bridge, playbacks = run_turn(monkeypatch, "hello", make_turn("Hello there. How are you?"))
    assert Tts.spoken == ["Hello there.", "How are you?"]
    assert [p.captions for p in playbacks] == [[("Hello there.",), ("How are you?",)]]  # one argument: the 200-character default
    assert server.rows == []  # nothing is sent by the caption-only path


def test_an_ordinary_long_reply_still_gets_200_character_captions() -> None:
    parts = captions.pieces("word " * 120)
    assert all(len(p) <= 200 for p in parts) and max(len(p) for p in parts) > 36


# ---- caption only ------------------------------------------------------------------------------------------

def test_a_caption_only_reply_is_shown_in_rows_and_never_spoken(monkeypatch) -> None:
    text = captions.Styled(LONG.strip(), row_chars=36, speak=False)
    server, _bridge, playbacks = run_turn(monkeypatch, "translate", make_turn(text, delta=text))
    assert Tts.spoken == []  # no speech at all
    assert server.rows == captions.pieces(LONG.strip(), 36)
    assert all(len(row) <= 36 for row in server.rows)
    first, last = server.calls[0], server.calls[-1]
    assert first[2] is True and all(call[2] is False for call in server.calls[1:])  # one tts start, then rows
    assert all(call[1] is True and call[0] == 0 for call in server.calls)  # every row is a caption with no audio
    assert last[3] is False and playbacks[0].ended == 1  # the reply is closed by the playback's end, which sends tts stop
    assert playbacks[0].stopped == 0  # nothing was queued to flush


def test_a_caption_only_reply_that_was_not_streamed_is_also_shown_not_spoken(monkeypatch) -> None:
    text = captions.Styled("Buenos dias. Como esta usted?", row_chars=36, speak=False)
    server, _bridge, _playbacks = run_turn(monkeypatch, "translate", make_turn(text))
    assert Tts.spoken == []
    assert server.rows == ["Buenos dias.", "Como esta usted?"]


def test_a_stop_ends_the_rows_early(monkeypatch) -> None:
    text = captions.Styled(LONG.strip(), row_chars=36, speak=False)
    original = StackChanTurnBridge._show_rows

    async def stop_after_first(self, device_id, rows, cancel_event):
        cancel_event.set()
        return await original(self, device_id, rows, cancel_event)

    monkeypatch.setattr(StackChanTurnBridge, "_show_rows", stop_after_first)
    server, _bridge, _playbacks = run_turn(monkeypatch, "translate", make_turn(text, delta=text))
    assert server.rows == []  # a canceled reply shows nothing more


# ---- spoken and captioned in 36 characters -----------------------------------------------------------------

def test_a_spoken_styled_reply_is_spoken_and_captioned_in_36_character_rows(monkeypatch) -> None:
    text = captions.Styled("Hola, como estas hoy?", row_chars=36, speak=True)
    server, _bridge, playbacks = run_turn(monkeypatch, "translate", make_turn(text, delta=text))
    assert Tts.spoken == ["Hola, como estas hoy?"]
    assert playbacks[0].captions == [("Hola, como estas hoy?", 36)]
    assert server.rows == []


# ---- the language coach voice request ------------------------------------------------------------------------

class FakeCoachVoice:
    def __init__(self):
        self.parsed, self.ran = [], []

    def parse(self, text):
        self.parsed.append(text)
        return SimpleNamespace(kind="lesson") if "phrases" in text else None

    def run(self, command):
        self.ran.append(command.kind)
        return captions.Styled("Spanish greetings. Hola. It means hello.", row_chars=36, speak=True)


def test_the_coach_request_is_answered_before_the_model_with_36_character_captions(monkeypatch) -> None:
    voice, asked = FakeCoachVoice(), []
    _server, _bridge, playbacks = run_turn(monkeypatch, "walk me through basic phrases", make_turn("The model would answer.", asked=asked), coach_voice=voice)
    assert asked == [] and voice.ran == ["lesson"]
    assert Tts.spoken == ["Spanish greetings. Hola. It means hello."]
    assert playbacks[0].captions == [("Spanish greetings. Hola. It means hello.", 36)]


def test_an_ordinary_sentence_goes_to_the_model_when_the_coach_does_not_answer(monkeypatch) -> None:
    voice = FakeCoachVoice()
    _server, _bridge, _playbacks = run_turn(monkeypatch, "what is the weather", make_turn("Sunny."), coach_voice=voice)
    assert voice.ran == [] and Tts.spoken == ["Sunny."]


def test_with_the_package_off_the_same_words_go_to_the_model(monkeypatch) -> None:
    assert StackChanTurnBridge.coach_voice is None
    _server, bridge, _playbacks = run_turn(monkeypatch, "walk me through basic phrases", make_turn("Sure, here is a phrase."))
    assert bridge.coach_voice is None and Tts.spoken == ["Sure, here is a phrase."]


def test_a_running_talk_game_keeps_quiz_me_for_the_game(monkeypatch) -> None:
    voice = FakeCoachVoice()
    games = SimpleNamespace(state=lambda device: SimpleNamespace(game="trivia"), parse=lambda text, device: None, begin_turn=lambda device: "")
    _server, _bridge, _playbacks = run_turn(monkeypatch, "phrases please", make_turn("Next question."), coach_voice=voice, talk_games=games)
    assert voice.parsed == [] and Tts.spoken == ["Next question."]
