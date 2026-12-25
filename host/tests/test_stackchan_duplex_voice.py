"""StackChan talks to Home over the two-way voice socket: the real bridge, the real shared client, a stand-in Home.

Nothing here replaces the code under test: a real websocket server plays Home, the unit's Opus frames go in through
``on_audio`` and the encoded reply comes out of a stand-in xiaozhi server's ``send_audio``.
"""

import asyncio
import json
from types import SimpleNamespace

import av
import numpy as np
from websockets.asyncio.server import serve
from websockets.datastructures import Headers
from websockets.http11 import Response

from maipai_body.bodies.stackchan.turn import StackChanTurnBridge

SESSION, DEVICE = "session-1234", "unit-1"


def opus_frames(seconds=1.0):
    """What the unit sends: 60 ms Opus packets of speech-like noise at 16 kHz."""
    encoder = av.CodecContext.create("opus", "w")
    encoder.sample_rate, encoder.layout, encoder.format, encoder.bit_rate = 16000, "mono", "s16", 24000
    encoder.options = {"application": "voip", "frame_duration": "60"}
    encoder.open()
    rng = np.random.default_rng(1)
    packets = []
    for _ in range(int(seconds / 0.06)):
        pcm = (rng.standard_normal(960) * 4000).astype(np.int16).reshape(1, -1)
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
        self.mic_bytes, self.hello, self.cookies = 0, None, []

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
                elif json.loads(message)["type"] == "hello":
                    self.hello = json.loads(message)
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


def test_home_with_duplex_off_sends_the_turn_to_the_turn_by_turn_path():
    async def run(bridge, unit, home):
        ran = []

        async def turn_by_turn(session_id, device_id, capture):
            ran.append((session_id, device_id))

        bridge._run = turn_by_turn
        await bridge.listen(SESSION, DEVICE, "start", mode="realtime", aec=True)
        for _ in range(100):
            if ran:
                break
            await asyncio.sleep(0.02)
        assert ran == [(SESSION, DEVICE)]
        assert not bridge._duplex_wanted(DEVICE)  # not asked again for a while

    asyncio.run(scene([], status=404, run=run))


def test_the_default_is_the_turn_by_turn_path():
    bridge = StackChanTurnBridge(SimpleNamespace(), SimpleNamespace(), SimpleNamespace())
    assert bridge._duplex_wanted(DEVICE) is False


def test_two_way_voice_is_off_by_default_and_the_config_can_turn_it_on():
    """Off until local phrases (brightness, alarm, lock, head, coach, games, repeat) work on the two-way path."""
    from maipai_body.config import VoiceConfig

    assert VoiceConfig().duplex is False
    assert VoiceConfig(duplex=True).duplex is True


def test_an_unreachable_home_sends_the_turn_to_the_turn_by_turn_path():
    async def run(bridge, unit, home):
        ran = []

        async def turn_by_turn(session_id, device_id, capture):
            ran.append(session_id)

        bridge._run = turn_by_turn
        bridge.link.hub_client.active_base_url = "http://127.0.0.1:9"  # nothing listens here
        await bridge.listen(SESSION, DEVICE, "start", mode="realtime", aec=True)
        for _ in range(200):
            if ran:
                break
            await asyncio.sleep(0.02)
        assert ran == [SESSION]

    asyncio.run(scene([], run=run))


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
