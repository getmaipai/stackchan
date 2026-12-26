"""How long the host itself takes on a StackChan turn, on a stand-in Home with no delay of its own.

Every number is host-added time: Home's recognition, model and voice are instant here, so what is measured is the lead the host
waits for, polling steps and fixed waits. Run `python -m pytest host/tests/test_stackchan_latency.py -s` to print the table.
Budgets are generous for a busy computer; the point is that a fix that brings back a fixed wait of half a second fails.
"""

from tests.two_way_driver import run_turn  # noqa: E402
import asyncio
import time

from tests.test_stackchan_duplex_voice import (
    DEVICE,
    SESSION,
    Home,
    opus_frames,
    say,
    scene,
    tone,
)

CHUNK_S = 0.06
CHUNK = tone(CHUNK_S)
RESULTS: dict[str, float] = {}


class Pacing(Home):
    """Home that streams a reply as text-to-speech makes it, one 60 ms chunk per 60 ms, and notes when the first chunk left."""

    first_chunk_at = 0.0

    async def handler(self, ws):
        async def talk():
            while self.mic_bytes < 3000:
                await asyncio.sleep(0.005)
            await ws.send(say("audio", generation=1))
            await ws.send(say("state", value="speaking"))
            for index in range(25):
                if index == 0:
                    self.first_chunk_at = time.monotonic()
                await ws.send(CHUNK)
                await asyncio.sleep(CHUNK_S)
            await ws.send(say("state", value="listening"))

        task = asyncio.create_task(talk())
        try:
            async for message in ws:
                if isinstance(message, bytes):
                    self.mic_bytes += len(message)
        finally:
            task.cancel()


def test_first_sound_on_the_unit_follows_the_first_reply_chunk_closely():
    async def run(bridge, unit, home):
        await bridge.listen(SESSION, DEVICE, "start", mode="realtime", aec=True)
        await asyncio.sleep(0.4)
        for packet in opus_frames(0.6):
            await bridge.on_audio(SESSION, packet)
            await asyncio.sleep(0.005)
        for _ in range(400):
            if unit.sent:
                break
            await asyncio.sleep(0.005)
        assert unit.sent, "no reply reached the unit"
        RESULTS["duplex: first reply chunk to first packet at the unit"] = (unit.first_sent_at - home.first_chunk_at) * 1000

    from tests import test_stackchan_duplex_voice as base

    original = base.Unit.send_audio

    async def stamped(self, device, frames, **kwargs):
        if not hasattr(self, "first_sent_at"):
            self.first_sent_at = time.monotonic()
        await original(self, device, frames, **kwargs)

    base.Unit.send_audio = stamped
    try:
        asyncio.run(scene_with(Pacing, run))
    finally:
        base.Unit.send_audio = original
    ms = RESULTS["duplex: first reply chunk to first packet at the unit"]
    assert ms < 450, f"first sound came {ms:.0f} ms after Home's first chunk"


def test_the_unit_uplink_reaches_home_within_a_frame_or_two():
    async def run(bridge, unit, home):
        await bridge.listen(SESSION, DEVICE, "start", mode="realtime", aec=True)
        await asyncio.sleep(0.4)
        seen = home.mic_bytes
        began = time.monotonic()
        frames = opus_frames(0.3)
        for packet in frames:
            await bridge.on_audio(SESSION, packet)
            if home.mic_bytes > seen:
                break
        for _ in range(200):
            if home.mic_bytes > seen:
                break
            await asyncio.sleep(0.002)
        assert home.mic_bytes > seen
        RESULTS["duplex: unit frame to Home's socket"] = (time.monotonic() - began) * 1000

    asyncio.run(scene_with(Home, run))
    assert RESULTS["duplex: unit frame to Home's socket"] < 150


async def scene_with(home_class, run):
    import tests.test_stackchan_duplex_voice as base

    original = base.Home
    base.Home = home_class
    try:
        await scene([], run=run)
    finally:
        base.Home = original




def test_turn_by_turn_host_time_from_the_final_transcript_to_the_first_packet():
    """The old path with instant services: recognition returns at once, the model answers at once, the voice makes a sentence at once."""
    from types import SimpleNamespace

    import numpy as np
    from maipai_bot_host.speech.stt_stream import SttStreamResult

    from maipai_body.bodies.stackchan.turn import StackChanTurnBridge
    from tests.test_stackchan_duplex_voice import Unit
    from tests.test_stackchan_turn import FakeCapture, Link, Offline

    class Stt:
        def __init__(self, base, cookie):
            pass

        def run(self, capture, **_kwargs):
            return SttStreamResult(kind="final", text="what is the weather like")

    class Turn:
        def __init__(self, base, cookie):
            pass

        def stream(self, text, **kwargs):
            yield SimpleNamespace(delta_text="It is sunny today. ", turn_id="t1", reply_text=None)
            yield SimpleNamespace(reply_text="It is sunny today.", turn_id="t1", delta_text=None)

        def cancel(self, turn_id):
            return True

    class Tts:
        def __init__(self, base, cookie, playback):
            self.playback = playback

        def speak(self, text, *, stop_event=None):
            hook = getattr(self.playback, "on_first_audio", None)
            if hook is not None:
                hook()
            self.playback.push_audio_sample(np.zeros(24000, dtype=np.float32) + 0.1)  # one second, made at once
            self.playback.end_sentence()

    async def go():
        unit = Unit()
        bridge = StackChanTurnBridge(unit, Link(), Offline(), stt_factory=Stt, turn_factory=Turn, tts_factory=Tts)
        stamp = {}
        original = unit.send_audio

        async def first(device, frames, **kwargs):
            stamp.setdefault("at", time.monotonic())
            await original(device, frames, **kwargs)

        unit.send_audio = first
        began = time.monotonic()
        await asyncio.wait_for(run_turn(bridge, SESSION, DEVICE, FakeCapture()), 20)
        return (stamp["at"] - began) * 1000

    ms = asyncio.run(go())
    RESULTS["turn by turn: final transcript to first packet at the unit (instant services)"] = ms
    assert ms < 600, f"the old path spends {ms:.0f} ms of its own before the first packet"


def test_zz_print_the_table(capsys):
    with capsys.disabled():
        print()
        for name, ms in sorted(RESULTS.items()):
            print(f"  {ms:7.0f} ms  {name}")

