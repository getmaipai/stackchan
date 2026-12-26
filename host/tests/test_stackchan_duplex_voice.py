"""StackChan talks to Home over the two-way voice socket: the real bridge, the real shared client, a stand-in Home.

Nothing here replaces the code under test: a real websocket server plays Home, the unit's Opus frames go in through
``on_audio`` and the encoded reply comes out of a stand-in xiaozhi server's ``send_audio``.
"""

import asyncio
import json
from types import SimpleNamespace

import av
import numpy as np
import pytest
from websockets.asyncio.server import serve
from websockets.datastructures import Headers
from websockets.http11 import Response

from maipai_body.bodies.stackchan.turn import StackChanTurnBridge

SESSION, DEVICE = "session-1234", "unit-1"


def opus_frames(seconds=1.0, level=4000):
    """What the unit sends: 60 ms Opus packets of speech-like noise at 16 kHz (``level`` 0 is silence)."""
    encoder = av.CodecContext.create("opus", "w")
    encoder.sample_rate, encoder.layout, encoder.format, encoder.bit_rate = 16000, "mono", "s16", 24000
    encoder.options = {"application": "voip", "frame_duration": "60"}
    encoder.open()
    rng = np.random.default_rng(1)
    packets = []
    for _ in range(int(seconds / 0.06)):
        pcm = (rng.standard_normal(960) * level).astype(np.int16).reshape(1, -1)
        frame = av.AudioFrame.from_ndarray(pcm, format="s16", layout="mono")
        frame.sample_rate = 16000
        packets += [bytes(p) for p in encoder.encode(frame)]
    return packets


def tone(seconds):
    t = np.arange(int(16000 * seconds)) / 16000
    return (np.sin(2 * np.pi * 440 * t) * 8000).astype("<i2").tobytes()


class Unit:
    """The xiaozhi server as the bridge sees it."""

    def __init__(self):
        self.sent, self.stops, self.idles = [], [], []
        self._loop = asyncio.get_running_loop()
        self._session_ids = {DEVICE: SESSION}

    async def send_audio(self, device, frames, **kwargs):
        self.sent.extend(frames)

    async def stop_audio(self, device):
        self.stops.append(device)

    async def send_idle(self, device):
        self.idles.append(device)


class Home:
    """Home's duplex route: waits for microphone audio, then says what its script says."""

    def __init__(self, script, status=None):
        self.script, self.status = script, status
        self.mic_bytes, self.hello, self.cookies, self.messages = 0, None, [], []

    def gate(self, connection, request):
        self.cookies.append(request.headers.get("Cookie"))
        if self.status:
            return Response(self.status, "x", Headers(), b"")
        return None

    async def handler(self, ws):
        async def talk():
            while self.mic_bytes < 3000:  # it has heard a little
                await asyncio.sleep(0.01)
            for item in self.script:
                if isinstance(item, float):
                    await asyncio.sleep(item)
                else:
                    await ws.send(item)

        task = asyncio.create_task(talk())
        try:
            async for message in ws:
                if isinstance(message, bytes):
                    self.mic_bytes += len(message)
                else:
                    parsed = json.loads(message)
                    self.messages.append(parsed)
                    if parsed["type"] == "hello":
                        self.hello = parsed
        finally:
            task.cancel()


async def scene(script, status=None, *, run):
    home = Home(script, status)
    server = await serve(home.handler, "127.0.0.1", 0, process_request=home.gate)
    port = server.sockets[0].getsockname()[1]
    unit = Unit()
    hub = SimpleNamespace(
        session_cookie="session=abc", active_base_url=f"http://127.0.0.1:{port}", refresh=lambda: None
    )
    link = SimpleNamespace(hub_client=hub, pairing_store=SimpleNamespace(load=lambda: None))
    bridge = StackChanTurnBridge(unit, link, SimpleNamespace())
    bridge.duplex_on = lambda _device: True
    try:
        await run(bridge, unit, home)
    finally:
        for task in list(bridge._tasks.values()):
            task.cancel()
        await asyncio.gather(*bridge._tasks.values(), return_exceptions=True)
        server.close()


async def speak_to_it(bridge, seconds=1.0, hold=0.3):
    await bridge.listen(SESSION, DEVICE, "start", mode="realtime", aec=True)
    await asyncio.sleep(hold)  # past the pop-up hold: what follows is the person
    for packet in opus_frames(seconds):
        await bridge.on_audio(SESSION, packet)
        await asyncio.sleep(0.005)


def say(kind, **fields):
    return json.dumps({"type": kind, **fields})


def test_a_spoken_question_is_sent_to_home_and_its_answer_is_played_on_the_unit():
    async def run(bridge, unit, home):
        await speak_to_it(bridge)
        for _ in range(300):
            if unit.sent and unit.stops:
                break
            await asyncio.sleep(0.02)
        assert home.hello["endpoint"] == "stackchan" and home.hello["device"] == DEVICE
        assert home.cookies == ["session=abc"]
        assert home.mic_bytes >= 3000
        assert len(unit.sent) >= 15  # one second of reply, in 60 ms unit packets
        assert unit.stops == [DEVICE]  # played out, then stopped: the unit goes back to listening
        assert bridge._duplex[SESSION].alive

    asyncio.run(
        scene(
            [
                say("state", value="thinking"),
                say("transcript", role="user", text="what time is it", final=True),
                say("audio", generation=1),
                say("state", value="speaking"),
                tone(1.0),
                say("state", value="listening"),
            ],
            run=run,
        )
    )


def test_a_stop_phrase_cuts_the_reply_at_the_unit_before_home_has_finished():
    async def run(bridge, unit, home):
        await speak_to_it(bridge)
        for _ in range(300):
            if unit.stops:
                break
            await asyncio.sleep(0.02)
        assert unit.stops, "the reply was not cut"
        sent = len(unit.sent)
        await asyncio.sleep(0.5)
        assert len(unit.sent) == sent, "audio kept flowing after the stop phrase"
        assert sent < 40  # the tail of the 3 s reply never went out
        assert SESSION not in bridge._duplex

    asyncio.run(
        scene(
            [
                say("audio", generation=1),
                say("state", value="speaking"),
                tone(1.0),
                say("transcript", role="user", text="stop", final=True),
                tone(2.0),
            ],
            run=run,
        )
    )


def test_a_person_talking_over_the_reply_flushes_it_and_the_conversation_goes_on():
    async def run(bridge, unit, home):
        await speak_to_it(bridge)
        for _ in range(300):
            if unit.stops:
                break
            await asyncio.sleep(0.02)
        assert unit.stops == [DEVICE]
        before = len(unit.sent)
        await asyncio.sleep(0.5)
        assert len(unit.sent) == before
        assert bridge._duplex[SESSION].alive  # Home decides what a talk-over means; the call stays open
        assert bridge._states[SESSION] == "listening"

    asyncio.run(
        scene(
            [say("audio", generation=1), say("state", value="speaking"), tone(1.0), say("flush", fade_ms=120), tone(1.0)],
            run=run,
        )
    )


def _never_turn_by_turn(bridge):
    """A Home-brain unit must never enter the old turn-by-turn path (ONE-WIRE: the two-way socket is the one robot path)."""
    entered = []

    async def forbidden(session_id, device_id, capture):
        entered.append(session_id)

    bridge._run = forbidden
    return entered


def _record_the_unreachable_line(bridge):
    said = []

    def offline_line(playback):
        said.append(playback)

    bridge._offline_line = offline_line
    return said


async def _until(condition, tries=200):
    for _ in range(tries):
        if condition():
            return
        await asyncio.sleep(0.02)


def test_a_home_without_the_two_way_route_gets_a_plain_message_and_never_the_turn_by_turn_path():
    async def run(bridge, unit, home):
        entered, said = _never_turn_by_turn(bridge), _record_the_unreachable_line(bridge)
        await bridge.listen(SESSION, DEVICE, "start", mode="realtime", aec=True)
        await _until(lambda: said)
        assert len(said) == 1
        assert entered == []

    asyncio.run(scene([], status=404, run=run))


@pytest.mark.parametrize("how", ["refused", "no route", "unreachable"])
def test_a_home_that_refuses_or_cannot_be_reached_gets_one_offline_line_and_never_the_own_model(how):
    """Moved from test_mini_home_routes (c24d0a451 removed the turn-by-turn route it drove): a paired Home that refuses the session,
    has no two-way route or cannot be reached gives the one canned unreachable line; the built-in model is the owner's choice in
    settings, never a silent fallback."""

    async def run(bridge, unit, home):
        entered, said = _never_turn_by_turn(bridge), _record_the_unreachable_line(bridge)
        if how == "unreachable":
            bridge.link.hub_client.active_base_url = "http://127.0.0.1:1"  # nothing listens there
        await bridge.listen(SESSION, DEVICE, "start", mode="realtime", aec=True)
        await _until(lambda: said)
        await asyncio.sleep(0.2)
        assert len(said) == 1
        assert entered == []
        assert bridge._own_brain is None  # the own-LLM brain was never built for this turn

    asyncio.run(scene([], status={"refused": 401, "no route": 404, "unreachable": None}[how], run=run))


def test_every_unit_wants_the_two_way_path_whatever_its_brain():
    bridge = StackChanTurnBridge(SimpleNamespace(), SimpleNamespace(), SimpleNamespace())
    assert bridge._duplex_wanted(DEVICE) is True
    bridge._local_speech = ("", "", 1.0, None)
    assert bridge._duplex_wanted(DEVICE) is True


def test_there_is_no_setting_that_turns_the_two_way_path_off():
    from maipai_body.config import VoiceConfig

    assert "duplex" not in VoiceConfig.model_fields


def test_an_unreachable_home_gets_a_plain_message_and_never_the_turn_by_turn_path():
    async def run(bridge, unit, home):
        entered, said = _never_turn_by_turn(bridge), _record_the_unreachable_line(bridge)
        bridge.link.hub_client.active_base_url = "http://127.0.0.1:9"  # nothing listens here
        await bridge.listen(SESSION, DEVICE, "start", mode="realtime", aec=True)
        await _until(lambda: said)
        assert len(said) == 1
        assert entered == []

    asyncio.run(scene([], run=run))


def test_a_unit_with_no_home_address_gets_the_same_plain_message():
    async def run(bridge, unit, home):
        entered, said = _never_turn_by_turn(bridge), _record_the_unreachable_line(bridge)
        bridge.link.hub_client.active_base_url = None
        await bridge.listen(SESSION, DEVICE, "start", mode="realtime", aec=True)
        await _until(lambda: said)
        assert len(said) == 1
        assert entered == []

    asyncio.run(scene([], run=run))


def test_an_own_ai_unit_talks_over_the_local_two_way_server_with_its_own_speech_and_model():
    """No Home: the unit's own speech-to-text, model and text-to-speech answer through the shared local server, and never the
    turn-by-turn path or Home's address."""

    async def run(bridge, unit, home):
        heard, said = [], []

        class Stt:
            def _transcribe(self, samples):
                heard.append(len(samples))
                return "what time is it"

        class Turn:
            def stream(self, text, **kwargs):
                heard.append(text)
                yield SimpleNamespace(delta_text="[mood:joy]It is noon. ", delta_whole=False, cue=None, body_cue=None, turn_id="t")
                yield SimpleNamespace(delta_text="Anything else?", delta_whole=False, cue=None, body_cue=None, turn_id="t")

            def cancel(self, turn_id):
                return True

        class Tts:
            def __init__(self, playback):
                self.playback = playback

            def speak(self, text, **kwargs):
                said.append(text)
                self.playback.push((np.sin(np.arange(8000) / 20.0) * 0.3).astype(np.float32), generation=0)

        moods = []
        bridge._emit_expression = lambda state, *, mood=None: moods.append((state, mood))
        warmed = []
        bridge._warm_own_model = lambda device: warmed.append(device)
        bridge._local_speech = ("", "", 1.0, None)
        bridge.backend = SimpleNamespace(
            stt_factory=lambda base, cookie: Stt(), turn=lambda base, cookie: Turn(), tts_factory=lambda base, cookie, playback: Tts(playback)
        )
        bridge.link.hub_client.active_base_url = "http://127.0.0.1:9"  # Home is not used
        entered = _never_turn_by_turn(bridge)
        try:
            await speak_to_it(bridge, seconds=1.2)
            for packet in opus_frames(1.5, level=0):  # then quiet: the local server ends the utterance after a short silence
                await bridge.on_audio(SESSION, packet)
                await asyncio.sleep(0.005)
            await _until(lambda: unit.sent and unit.stops, tries=400)
            assert ("reply_mood", "happiness") in moods or any(m[0] == "reply_mood" for m in moods)  # the tag drew a face, and was not spoken
            assert warmed.count(DEVICE) >= 2  # heated as the listen opened and again as the person started to talk
            assert said and not any("[" in line for line in said)  # no tag was spoken
            assert "what time is it" in heard  # the model got the unit's own transcription
            assert len(unit.sent) >= 5  # the unit's own voice reached the unit
            assert home.hello is None and entered == []
        finally:
            await bridge._own_brain.stop()

    asyncio.run(scene([], run=run))


def test_the_canned_apology_prefers_a_line_home_recorded_in_the_companions_voice():
    bridge = StackChanTurnBridge(SimpleNamespace(), SimpleNamespace(), SimpleNamespace())
    spoken = []
    bridge.home_lines = SimpleNamespace(say=lambda playback, cls: spoken.append(cls) or "I can't reach home right now.")
    bridge.fallback_lines = SimpleNamespace(choose=lambda: pytest_fail())  # the built-in voice must not be touched
    playback = SimpleNamespace(stop=lambda: None, end=lambda: None, caption=lambda text: None)
    assert bridge._fallback_line(playback) is True
    assert spoken == ["unreachable"]


def pytest_fail():
    raise AssertionError("the built-in canned voice was used although Home recorded a line")


def test_the_units_wake_word_during_a_reply_cuts_it_and_keeps_the_conversation():
    async def run(bridge, unit, home):
        await speak_to_it(bridge)
        for _ in range(200):
            if unit.sent:
                break
            await asyncio.sleep(0.02)
        assert unit.sent and not unit.stops
        await bridge.listen(SESSION, DEVICE, "detect", mode="realtime", aec=True)
        for _ in range(100):
            if unit.stops:
                break
            await asyncio.sleep(0.02)
        assert unit.stops == [DEVICE]
        assert bridge._duplex[SESSION].alive

    asyncio.run(scene([say("audio", generation=1), say("state", value="speaking"), tone(1.0)] + [0.3, tone(2.0)], run=run))


def test_after_a_reply_the_two_way_path_keeps_the_long_echo_guard_even_when_the_unit_says_it_cancels_echo():
    """The unit's echo reference was empty while it spoke (build 13523), so its own voice must not reach Home as a question."""

    async def run(bridge, unit, home):
        await bridge.listen(SESSION, DEVICE, "start", mode="realtime", aec=True)
        await asyncio.sleep(0.4)
        before = home.mic_bytes
        bridge._speech_ended[SESSION] = bridge._clock()
        await asyncio.sleep(0.3)  # 0.3 s after the reply: past the 0.18 s guard, inside the 0.9 s one
        for packet in opus_frames(0.3):
            await bridge.on_audio(SESSION, packet)
        await asyncio.sleep(0.3)
        assert home.mic_bytes == before, "the unit's own echo was sent to Home"
        await asyncio.sleep(0.8)
        for packet in opus_frames(0.3):
            await bridge.on_audio(SESSION, packet)
        await asyncio.sleep(0.3)
        assert home.mic_bytes > before

    asyncio.run(scene([], run=run))


def _handled(home):
    return [m for m in home.messages if m["type"] == "handled"]


def test_a_brightness_phrase_is_done_by_the_unit_and_home_is_told_to_say_the_line():
    async def run(bridge, unit, home):
        applied = []
        bridge.brightness_control = SimpleNamespace(apply=lambda command: applied.append(command) or (40, 70))
        await speak_to_it(bridge)
        for _ in range(300):
            if _handled(home):
                break
            await asyncio.sleep(0.02)
        assert len(applied) == 1
        assert _handled(home)[0]["say"]  # a plain confirmation for Home to say in the companion's voice

    asyncio.run(scene([say("transcript", role="user", text="make the screen brighter", final=True)], run=run))


def test_a_question_the_host_does_not_answer_itself_is_left_to_home():
    async def run(bridge, unit, home):
        bridge.brightness_control = SimpleNamespace(apply=lambda command: (_ for _ in ()).throw(AssertionError("not a brightness phrase")))
        await speak_to_it(bridge)
        await asyncio.sleep(0.5)
        assert _handled(home) == []

    asyncio.run(scene([say("transcript", role="user", text="what time is it", final=True)], run=run))


def test_a_phrase_that_ends_the_turn_ends_the_conversation_once_home_has_said_its_line():
    async def run(bridge, unit, home):
        bridge.head_control = SimpleNamespace(run=lambda command: "Here I am.")
        await speak_to_it(bridge)
        for _ in range(300):
            if SESSION not in bridge._duplex:
                break
            await asyncio.sleep(0.02)
        assert _handled(home)[0]["say"] == "Here I am."
        assert SESSION not in bridge._duplex
        assert SESSION in bridge._quiet_idle or DEVICE in unit.idles

    asyncio.run(
        scene(
            [say("transcript", role="user", text="turn to me", final=True), 0.3, say("state", value="listening")],
            run=run,
        )
    )


def test_say_that_again_with_nothing_said_is_answered_by_the_unit_and_home_says_the_line():
    from maipai_body.bodies.stackchan.repeat import NOTHING_TO_REPEAT, RepeatControl

    async def run(bridge, unit, home):
        bridge.repeat_control = RepeatControl()
        await speak_to_it(bridge)
        for _ in range(300):
            if _handled(home):
                break
            await asyncio.sleep(0.02)
        assert _handled(home)[0]["say"] == NOTHING_TO_REPEAT

    asyncio.run(scene([say("transcript", role="user", text="say that again", final=True)], run=run))


def test_say_that_again_replays_what_home_said_from_the_unit_and_home_stays_silent():
    from maipai_body.bodies.stackchan.repeat import RepeatControl

    async def run(bridge, unit, home):
        bridge.repeat_control = control = RepeatControl()
        await speak_to_it(bridge)
        for _ in range(300):
            if unit.stops and control.store.last(SESSION) is not None:
                break
            await asyncio.sleep(0.02)
        assert control.store.last(SESSION) is not None, "the reply was not kept for repeat"
        before = len(unit.sent)
        for _ in range(500):
            if _handled(home) and len(unit.sent) > before + 5:
                break
            await asyncio.sleep(0.02)
        assert _handled(home)[-1]["say"] == ""  # the unit replays its own recording; Home says nothing
        assert len(unit.sent) > before

    asyncio.run(
        scene(
            [
                say("audio", generation=1),
                say("state", value="speaking"),
                say("transcript", role="assistant", text="It is noon."),
                tone(1.0),
                say("state", value="listening"),
                1.2,
                say("transcript", role="user", text="say that again", final=True),
            ],
            run=run,
        )
    )


def test_a_light_question_is_answered_by_the_unit_and_home_says_the_line():
    async def run(bridge, unit, home):
        bridge.sight_control = SimpleNamespace(kind=lambda text: "light", answer=lambda text: "It is fairly bright in here.")
        await speak_to_it(bridge)
        for _ in range(300):
            if _handled(home):
                break
            await asyncio.sleep(0.02)
        assert _handled(home)[0]["say"] == "It is fairly bright in here."

    asyncio.run(scene([say("transcript", role="user", text="is it bright in here", final=True)], run=run))


def test_a_picture_question_gets_the_quick_look_from_the_unit():
    async def run(bridge, unit, home):
        bridge.sight_control = SimpleNamespace(kind=lambda text: "picture", quick_look=lambda: "I see a person and a laptop.", answer=lambda text: None)
        await speak_to_it(bridge)
        for _ in range(300):
            if _handled(home):
                break
            await asyncio.sleep(0.02)
        assert _handled(home)[0]["say"] == "I see a person and a laptop."

    asyncio.run(scene([say("transcript", role="user", text="what do you see", final=True)], run=run))


def test_a_picture_question_without_a_quick_look_asks_home_for_one_picture_and_has_it_answer_again():
    async def run(bridge, unit, home):
        asked = []
        bridge.vision_ask = lambda kind: asked.append(kind) or True
        bridge.sight_control = SimpleNamespace(kind=lambda text: "picture", quick_look=lambda: None, answer=lambda text: None)
        await speak_to_it(bridge)
        for _ in range(300):
            if asked:
                break
            await asyncio.sleep(0.02)
        assert asked == ["picture"]
        for _ in range(200):
            if _handled(home):
                break
            await asyncio.sleep(0.02)
        assert _handled(home)[0] == {"type": "handled", "say": "", "retry": True}  # Home answers again, now with the picture

    asyncio.run(scene([say("transcript", role="user", text="what do you see", final=True)], run=run))


def test_each_sentence_home_says_is_the_caption_of_its_audio_on_the_unit():
    async def run(bridge, unit, home):
        captioned = []
        original = bridge._new_playback

        def new_playback(device, cancel_event):
            playback = original(device, cancel_event)
            playback.caption = lambda text, limit=None: captioned.append(text)
            return playback

        bridge._new_playback = new_playback
        await speak_to_it(bridge)
        for _ in range(300):
            if captioned:
                break
            await asyncio.sleep(0.02)
        assert captioned == ["It is noon."]

    asyncio.run(
        scene(
            [
                say("audio", generation=1),
                say("transcript", role="assistant", text="It is noon.", final=True),
                tone(1.0),
                say("state", value="listening"),
            ],
            run=run,
        )
    )


def test_a_thinking_state_right_after_audio_does_not_end_the_reply_that_is_about_to_play():
    """Home and the local server send `audio`, then `thinking`, then the first frames."""

    async def run(bridge, unit, home):
        await speak_to_it(bridge)
        await _until(lambda: unit.sent and unit.stops)
        assert len(unit.sent) >= 15

    asyncio.run(
        scene(
            [say("audio", generation=1), say("state", value="thinking"), tone(1.0), say("state", value="listening")],
            run=run,
        )
    )


def test_an_own_ai_unit_whose_model_fails_says_one_plain_line_and_a_pantry_game_goes_on():
    from maipai_body.bodies.stackchan.own_brain import MODEL_DOWN_LINE, OwnBrain

    bridge = StackChanTurnBridge(SimpleNamespace(), SimpleNamespace(), SimpleNamespace())

    class Broken:
        def stream(self, text, **kwargs):
            raise RuntimeError("the model is down")
            yield  # pragma: no cover

    bridge._turn_for = lambda device, base, cookie: Broken()
    brain = OwnBrain(bridge)
    cancel = __import__("threading").Event()
    assert list(brain._sentences("hello there", DEVICE, cancel)) == [MODEL_DOWN_LINE]
    bridge._pantry_game_line = lambda device, text: "What has keys but opens no doors?"
    assert list(brain._sentences("hello there", DEVICE, cancel)) == ["What has keys but opens no doors?"]


def test_a_package_reply_shown_and_not_spoken_goes_to_the_strip_and_never_to_the_voice():
    from maipai_body.bodies.stackchan import captions
    from maipai_body.bodies.stackchan.own_brain import OwnBrain

    bridge = StackChanTurnBridge(SimpleNamespace(), SimpleNamespace(), SimpleNamespace())

    class Interpreter:
        def stream(self, text, **kwargs):
            yield SimpleNamespace(delta_text=captions.Styled("Where is the station?", row_chars=36, speak=False), delta_whole=True)

    shown = []

    async def show_rows(device, rows, cancel):
        shown.append(rows)

    bridge._turn_for = lambda device, base, cookie: Interpreter()
    bridge._show_rows = show_rows

    async def go():
        loop = asyncio.get_running_loop()
        brain = OwnBrain(bridge)
        return await loop.run_in_executor(None, lambda: list(brain._sentences("translate", DEVICE, __import__("threading").Event(), loop)))

    assert asyncio.run(go()) == []  # nothing for the voice
    assert shown == [["Where is the station?"]]  # one row on the strip


def test_a_spoken_package_reply_keeps_its_caption_row_length_on_the_unit():
    from maipai_body.bodies.stackchan import captions
    from maipai_body.bodies.stackchan.own_brain import OwnBrain

    bridge = StackChanTurnBridge(SimpleNamespace(), SimpleNamespace(), SimpleNamespace())

    class Interpreter:
        def stream(self, text, **kwargs):
            yield SimpleNamespace(delta_text=captions.Styled("Where is the station?", row_chars=36, speak=True), delta_whole=True)

    bridge._turn_for = lambda device, base, cookie: Interpreter()
    brain = OwnBrain(bridge)
    assert list(brain._sentences("translate", DEVICE, __import__("threading").Event())) == ["Where is the station?"]
    assert bridge._caption_rows[DEVICE] == 36


def test_an_own_ai_unit_has_no_speaker_evidence_to_pass_so_none_is_what_it_always_sent():
    """Evidence for the old own-AI turn came from `result.speaker_evidence`; no local speech client ever sets it (only Home's hub STT does)."""
    import inspect

    from maipai_bot_host.speech import local_speech

    assert "speaker_evidence" not in inspect.getsource(local_speech)


def test_the_error_apology_is_said_once_in_a_row_and_a_real_phrase_resets_it():
    from maipai_body.bodies.stackchan.own_brain import PLAIN_ERROR_LINE, OwnBrain

    now = [0.0]
    bridge = StackChanTurnBridge(SimpleNamespace(), SimpleNamespace(), SimpleNamespace(), clock=lambda: now[0])
    brain = OwnBrain(bridge)
    lines = []
    for _ in range(4):
        lines.append(brain._error_line())
        now[0] += 5
    assert lines.count(PLAIN_ERROR_LINE) == 1  # four failures, one spoken line
    bridge._breaker.note_real_final()
    now[0] += 70
    assert brain._error_line() == PLAIN_ERROR_LINE  # a real phrase reset the breaker and the cooldown passed


def _conversation_with_body_cue(body_cue):
    from maipai_body.bodies.stackchan.duplex_voice import StackChanDuplex

    bridge = StackChanTurnBridge(SimpleNamespace(), SimpleNamespace(), SimpleNamespace())
    bridge.body_cue = body_cue
    return StackChanDuplex(
        bridge, SESSION, DEVICE, None, SimpleNamespace(), make_playback=lambda: None, is_stop_phrase=lambda text: False
    )


def test_a_cue_from_home_moves_the_head_with_the_bearing_and_a_failing_cue_costs_nothing():
    played = []
    _conversation_with_body_cue(lambda cue, bearing: played.append((cue, bearing))).cue({"type": "cue", "cue": "notice", "bearing_rad": 0.4})
    assert played == [("notice", 0.4)]
    _conversation_with_body_cue(lambda cue, bearing: 1 / 0).cue({"type": "cue", "cue": "offer"})  # no exception reaches the conversation


def test_the_words_a_person_says_go_to_the_kind_words_hook_and_a_stop_phrase_does_not():
    heard = []

    async def go():
        conversation = _conversation_with_body_cue(None)
        conversation.bridge.on_user_words = heard.append
        conversation.is_stop_phrase = lambda text: text == "stop"
        conversation.transcript("user", "you're so helpful")
        assert heard == ["you're so helpful"]
        with pytest.raises(Exception):
            conversation.transcript("user", "stop")

    asyncio.run(go())
    assert heard == ["you're so helpful"]  # a stop is not "kind words"



def _cue_hold_scene(cue_ms, early_frames):
    """A listen with the unit's own cue tone, then speech: how many packets did the host drop as the tone itself?"""
    dropped = {}

    async def run(bridge, unit, home):
        await bridge.listen(SESSION, DEVICE, "detect", mode="realtime", aec=True, cue_ms=cue_ms)
        for packet in opus_frames(0.06 * early_frames):  # right away: inside the tone
            await bridge.on_audio(SESSION, packet)
        await asyncio.sleep((cue_ms or 0) / 1000 + 0.05)
        for packet in opus_frames(0.5):
            await bridge.on_audio(SESSION, packet)
            await asyncio.sleep(0.005)
        dropped["n"] = bridge._popup_dropped
        dropped["heard"] = home.mic_bytes

    asyncio.run(scene([], run=run))
    return dropped


def test_a_listen_with_a_short_cue_drops_only_the_frames_inside_the_tone_and_the_rest_reach_home():
    got = _cue_hold_scene(200, 2)
    assert got["n"] >= 1 and got["heard"] > 0


def test_a_listen_with_no_cue_drops_nothing():
    assert _cue_hold_scene(0, 6)["n"] == 0


def test_a_face_renderer_that_fails_never_stops_the_conversation():
    bridge = StackChanTurnBridge(SimpleNamespace(), SimpleNamespace(), SimpleNamespace())
    seen = []

    def sink(state, *, mood=None):
        seen.append(state)
        raise RuntimeError("renderer unavailable")

    bridge.expression_sink = sink
    bridge._run_expression_sink("speaking", None)  # logged, never raised
    assert seen == ["speaking"]


def test_the_live_cue_is_up_while_the_microphone_streams_to_the_conversation_and_down_after():
    events = []

    async def run(bridge, unit, home):
        bridge.live_sink = events.append
        bridge._light_side = SimpleNamespace(submit=lambda fn, *args: fn(*args))
        await speak_to_it(bridge)
        for _ in range(100):
            if True in events:
                break
            await asyncio.sleep(0.02)
        assert events[:1] == [True]
        await bridge.listen(SESSION, DEVICE, "abort")
        for _ in range(100):
            if False in events:
                break
            await asyncio.sleep(0.02)

    asyncio.run(scene([tone(0.5)], run=run))
    assert events[:1] == [True] and events[-1] is False


def test_a_pause_inside_what_a_person_says_nods_once_per_pause_and_never_after_the_end():
    from maipai_body.bodies.stackchan.own_brain import PAUSE_BLOCKS, OwnBrain

    nods = []
    bridge = StackChanTurnBridge(SimpleNamespace(), SimpleNamespace(), SimpleNamespace())
    bridge.nod = lambda: nods.append(1)
    bridge._warm_own_model = lambda device: None
    transcriber = OwnBrain(bridge)._seams().transcriber()
    loud = (np.ones(320, dtype=np.int16) * 3000).tobytes()
    quiet = bytes(640)

    async def go():
        for _ in range(10):
            await transcriber.push(loud)
        for _ in range(PAUSE_BLOCKS - 1):
            await transcriber.push(quiet)
        await asyncio.sleep(0)
        assert nods == []  # not yet a pause
        await transcriber.push(quiet)
        await asyncio.sleep(0)
        assert nods == [1]  # the pause
        for _ in range(60):  # the rest of the quiet ends the utterance and nods no more
            await transcriber.push(quiet)
        await asyncio.sleep(0)

    asyncio.run(go())
    assert nods == [1]


def test_a_mood_cue_from_home_puts_that_mood_on_the_face_and_tells_the_reply_hook():
    faces, hooked = [], []
    conversation = _conversation_with_body_cue(None)
    conversation.bridge._emit_expression = lambda state, *, mood=None: faces.append((state, mood))
    conversation.bridge.on_reply_mood = hooked.append
    conversation.mood("happy")
    conversation.mood("not-a-mood")  # unknown: nothing
    assert faces == [("reply_mood", "happiness")] and hooked == ["happiness"]


def test_a_mood_is_never_held_past_the_reply_the_face_goes_back_when_listening_resumes():
    faces = []

    async def go():
        conversation = _conversation_with_body_cue(None)
        conversation.bridge._emit_expression = lambda state, *, mood=None: faces.append((state, mood))
        conversation.mood("sad")
        conversation.state("listening")

    asyncio.run(go())
    assert faces == [("reply_mood", "sadness"), ("listening", None)]  # no cue at all leaves the neutral face untouched


def test_a_mood_cue_sent_by_home_over_the_socket_reaches_the_face_and_the_unit_declares_it_can_show_it():
    from maipai_body import DECLARED_CAPABILITIES

    assert "reply_mood" in DECLARED_CAPABILITIES
    faces = []

    async def run(bridge, unit, home):
        bridge._emit_expression = lambda state, *, mood=None: faces.append((state, mood))
        await speak_to_it(bridge)
        for _ in range(200):
            if ("reply_mood", "happiness") in faces:
                break
            await asyncio.sleep(0.02)

    asyncio.run(scene([say("cue", cue="mood", mood="happy"), say("cue", cue="mood", mood="furious"), tone(0.3)], run=run))
    assert ("reply_mood", "happiness") in faces
    assert not [f for f in faces if f[1] == "furious"]


def test_a_phrase_the_unit_answers_itself_never_asks_the_own_model():
    """The server starts the reply as soon as the words are final: the own brain waits for the local phrases first (a timer by voice must not wake the model)."""
    from maipai_body.bodies.stackchan.own_brain import OwnBrain

    async def scenario(answered: bool) -> list[str]:
        bridge = StackChanTurnBridge(SimpleNamespace(), SimpleNamespace(), SimpleNamespace())
        asked: list[str] = []

        def sentences(text, device, cancel, loop=None):
            asked.append(text)
            yield "A model line."

        brain = OwnBrain(bridge)
        brain._sentences = sentences  # type: ignore[method-assign]

        async def local():
            await asyncio.sleep(0.05)
            conversation.local_answered = answered

        conversation = SimpleNamespace(device_id=DEVICE, local_text="set a timer for four seconds", local_answered=False)
        conversation._local_task = asyncio.get_running_loop().create_task(local())
        bridge._duplex[SESSION] = conversation
        reply = brain._reply("set a timer for four seconds", [], {"device": DEVICE})
        try:
            await asyncio.wait_for(reply.__anext__(), 0.5)
        except (asyncio.TimeoutError, StopAsyncIteration):
            pass
        finally:
            await reply.aclose()
        return asked

    assert asyncio.run(scenario(True)) == []
    assert asyncio.run(scenario(False)) == ["set a timer for four seconds"]


def test_the_own_brains_voice_server_takes_a_fleet_not_the_shared_default_of_two_units():
    from maipai_body.bodies.stackchan.own_brain import MAX_UNITS, OwnBrain

    async def scenario():
        brain = OwnBrain(StackChanTurnBridge(SimpleNamespace(), SimpleNamespace(), SimpleNamespace()))
        try:
            await brain.endpoint()
            return brain.server.max_sessions
        finally:
            await brain.stop()

    assert asyncio.run(scenario()) == MAX_UNITS >= 25


def test_a_finished_capture_frees_its_decoder_and_resampler_threads_at_once():
    """libav starts about 15 worker threads per resampler on first use; they stay until the object is freed, and a reference cycle left that to a
    garbage collection pass that may be many turns away (the end to end hostile checks saw 30 threads more after every turn)."""
    psutil = pytest.importorskip("psutil")
    from maipai_body.bodies.stackchan.turn import StackChanAudioCapture

    me = psutil.Process()
    before = me.num_threads()
    capture = StackChanAudioCapture()
    for packet in opus_frames(0.5):
        capture.feed_opus(packet)
    assert me.num_threads() > before + 5  # the resampler's workers are running
    capture.release()
    assert me.num_threads() <= before + 1
    capture.feed_opus(opus_frames(0.1)[0])  # a late packet after the end is ignored
