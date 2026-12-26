"""StackChan voice-turn regressions, with the independent simulator peer."""

from tests.two_way_driver import run_turn  # noqa: E402
import asyncio
from types import SimpleNamespace

from stackchan_sim import StackChanFirmware

from maipai_body.bodies.stackchan.turn import StackChanTurnBridge, _sentences
from maipai_bot_host.speech.stt_stream import SttStreamResult


class InlineExecutor:
    """Runs side effects at once so a test can assert them right after the call."""

    def submit(self, fn, *args, **kwargs):
        fn(*args, **kwargs)

    def shutdown(self, **kwargs):
        pass


class FakeServer:
    def __init__(self):
        self._loop = None
        self.sent = []
        self.stops = []
        self.idles = []

    async def send_audio(self, device_id, frames, *, sentence_start=False):
        self.sent.append((device_id, frames, sentence_start))

    async def stop_audio(self, device_id):
        self.stops.append(device_id)

    async def send_idle(self, device_id):
        self.idles.append(device_id)


class Link:
    def __init__(self, base="http://192.0.2.10", cookie="cookie"):
        self.hub_client = SimpleNamespace(session_cookie=cookie, active_base_url=base)
        self.pairing_store = SimpleNamespace(load=lambda: SimpleNamespace(base_url=base))


class Offline:
    speaker = None


class FakeCapture:
    def close(self):
        pass

    def abort(self):
        pass


class FakePlayback:
    def __init__(self, server, device):
        self.server = server
        self.device = device
        self.flushed = False

    def stop(self):
        pass

    def end(self):
        pass

    def flush(self):
        self.flushed = True
        asyncio.run_coroutine_threadsafe(self.server.stop_audio(self.device), self.server._loop)


class FakeStt:
    result = SttStreamResult(kind="final", text="hello")
    urls = []

    def __init__(self, base, cookie):
        self.urls.append((base, cookie))

    def run(self, capture, **_kwargs):
        return self.result


class FakeTurn:
    urls = []
    streams = []

    def __init__(self, base, cookie):
        self.urls.append((base, cookie))

    def stream(self, text, **kwargs):
        self.streams.append((text, kwargs))
        return iter([SimpleNamespace(reply_text="Hello there. How are you?")])


class FakeTts:
    sentences = []

    def __init__(self, base, cookie, playback):
        self.playback = playback

    def speak(self, text, *, stop_event=None):
        self.sentences.append(text)
        hook = getattr(self.playback, "on_first_audio", None)
        if hook is not None:  # the real playback calls it as the first frames go out
            hook()


def test_abort_emits_settle_state():
    states = []
    bridge = StackChanTurnBridge(
        FakeServer(),
        Link(),
        Offline(),
        side_executor=InlineExecutor(),
        expression_sink=lambda state, **kw: states.append(state),
    )
    bridge.abort("session")
    assert states == ["settle"]


def test_abort_clears_audio_and_simulator_fixture_is_available():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    server = FakeServer()
    server._loop = loop
    bridge = StackChanTurnBridge(server, Link(), Offline())
    playback = FakePlayback(server, "02:00:00:00:00:15")
    bridge._playbacks["s"] = playback
    bridge._captures["s"] = FakeCapture()
    bridge.abort("s")
    loop.run_until_complete(asyncio.sleep(0))
    loop.close()
    assert playback.flushed
    assert server.stops == ["02:00:00:00:00:15"]
    assert StackChanFirmware is not None


def test_reply_sentence_split_and_configured_hub_is_documentation_address():
    assert _sentences("A reply! Next sentence.") == ["A reply!", "Next sentence."]
    assert Link().hub_client.active_base_url == "http://192.0.2.10"


def test_opus_uplink_decodes_to_steady_float32_blocks():
    import av
    import numpy as np

    from maipai_body.bodies.stackchan.turn import StackChanAudioCapture

    encoder = av.CodecContext.create("opus", "w")
    encoder.sample_rate = 16000
    encoder.layout = "mono"
    encoder.format = "s16"
    encoder.open()
    frame = av.AudioFrame.from_ndarray(
        np.zeros((1, 960), dtype=np.int16), format="s16", layout="mono"
    )
    frame.sample_rate = 16000
    capture = StackChanAudioCapture()
    for packet in encoder.encode(frame):
        capture.feed_opus(bytes(packet))
    blocks = capture.poll_blocks()
    assert blocks
    assert all(block.shape == (512,) and block.dtype == np.float32 for block in blocks)


def test_the_bridge_counts_uplink_frames_and_wake_detects_without_keeping_audio(monkeypatch):
    import maipai_body.bodies.stackchan.turn as turn_module
    from maipai_body.bodies.stackchan.uplink_stats import UplinkStats

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    server = FakeServer()
    server._loop = loop
    monkeypatch.setattr(turn_module, "StackChanAudioPlayback", FakePlayback)
    stats = UplinkStats(sleep=lambda seconds: None)
    bridge = StackChanTurnBridge(
        server,
        Link(),
        Offline(),
        stt_factory=FakeStt,
        turn_factory=FakeTurn,
        tts_factory=FakeTts,
        uplink_stats=stats,
    )
    loop.run_until_complete(bridge.listen("session-abcdef012345", "device", "detect"))
    loop.run_until_complete(bridge.on_audio("session-abcdef012345", b"\x01\x02\x03\x04"))
    loop.run_until_complete(bridge.on_audio("session-abcdef012345", b"\x05\x06"))
    loop.run_until_complete(bridge._tasks["session-abcdef012345"])
    loop.close()
    assert stats.total_frames == 2
    assert stats.total_bytes == 6
    assert stats.total_detects == 1


def test_a_slow_face_or_light_never_holds_up_the_voice_turn():
    import threading
    import time

    release = threading.Event()
    ran: list[str] = []

    def slow_sink(state, **kwargs):
        release.wait(2.0)
        ran.append(state)

    bridge = StackChanTurnBridge(
        FakeServer(),
        Link(),
        Offline(),
        expression_sink=slow_sink,
        live_sink=lambda active: release.wait(2.0),
    )
    started = time.monotonic()
    bridge._emit_expression("listening")
    bridge._set_live(True)
    bridge._emit_expression("thinking")
    assert time.monotonic() - started < 0.2  # nothing waited for the slow device
    release.set()
    bridge.close()
    deadline = time.monotonic() + 2.0
    while len(ran) < 1 and time.monotonic() < deadline:
        time.sleep(0.01)
    assert ran[:1] == ["listening"]  # the first update still ran, in order


def test_the_first_audio_of_an_utterance_is_kept_when_no_reply_was_playing(monkeypatch):
    import maipai_body.bodies.stackchan.turn as turn_module

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    server = FakeServer()
    server._loop = loop
    monkeypatch.setattr(turn_module, "StackChanAudioPlayback", FakePlayback)
    now = [100.0]
    bridge = StackChanTurnBridge(
        server,
        Link(),
        Offline(),
        stt_factory=FakeStt,
        turn_factory=FakeTurn,
        tts_factory=FakeTts,
        side_executor=InlineExecutor(),
        clock=lambda: now[0],
    )
    loop.run_until_complete(bridge.listen("session-first-audio", "device", "start"))
    assert "session-first-audio" not in bridge._speech_ended  # nothing was playing: no echo tail
    now[0] += 0.31  # past the pop-up hold
    loop.run_until_complete(bridge.on_audio("session-first-audio", b"\x01\x02"))
    assert bridge._uplink_dropped == 0 and bridge._popup_dropped == 0
    loop.run_until_complete(bridge._tasks["session-first-audio"])
    loop.close()


def test_a_real_playback_still_leaves_an_echo_tail_to_ignore(monkeypatch):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    server = FakeServer()
    server._loop = loop
    bridge = StackChanTurnBridge(
        server, Link(), Offline(), stt_factory=FakeStt, side_executor=InlineExecutor()
    )
    bridge._playbacks["session-echo"] = FakePlayback(server, "device")
    bridge._cancel_turn("session-echo", send_stop=False)
    assert "session-echo" in bridge._speech_ended
    loop.close()


def test_uplink_right_after_the_listening_tone_is_held_back_from_recognition(monkeypatch):
    import maipai_body.bodies.stackchan.turn as turn_module

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    server = FakeServer()
    server._loop = loop
    monkeypatch.setattr(turn_module, "StackChanAudioPlayback", FakePlayback)
    now = [10.0]
    bridge = StackChanTurnBridge(
        server,
        Link(),
        Offline(),
        stt_factory=FakeStt,
        turn_factory=FakeTurn,
        tts_factory=FakeTts,
        side_executor=InlineExecutor(),
        clock=lambda: now[0],
    )
    loop.run_until_complete(bridge.listen("session-tone", "device", "detect"))
    now[0] += 0.1
    loop.run_until_complete(bridge.on_audio("session-tone", b"\x01\x02"))  # the tone
    now[0] += 0.3
    loop.run_until_complete(bridge.on_audio("session-tone", b"\x03\x04"))  # the person
    assert bridge._popup_dropped == 1
    loop.run_until_complete(bridge._tasks["session-tone"])
    loop.close()


class _SequencedStt:
    """Answers each stream with the next result; records the patience each was given."""

    results: list = []
    patiences: list = []
    hook = None

    def __init__(self, base, cookie):
        pass

    def run(self, capture, *, patience_s=None, **_kwargs):
        type(self).patiences.append(patience_s)
        if type(self).hook is not None:
            type(self).hook()
        return type(self).results.pop(0)


def _bridge_for_no_speech(monkeypatch, results, *, closed=False, clock=None):
    import maipai_body.bodies.stackchan.turn as turn_module

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    server = FakeServer()
    server._loop = loop
    _SequencedStt.results = list(results)
    _SequencedStt.patiences = []
    _SequencedStt.hook = None
    FakeTurn.streams = []
    FakeTts.sentences = []
    monkeypatch.setattr(turn_module, "StackChanAudioPlayback", FakePlayback)
    bridge = StackChanTurnBridge(
        server,
        Link(),
        Offline(),
        stt_factory=_SequencedStt,
        turn_factory=FakeTurn,
        tts_factory=FakeTts,
        side_executor=InlineExecutor(),
        clock=clock or (lambda: 0.0),
    )
    capture = FakeCapture()
    capture.closed = closed
    errors: list[str] = []
    bridge._speak_plain_error = lambda playback, base, cookie: errors.append("error line")
    return loop, bridge, capture, errors


def test_no_speech_after_the_patience_is_over_ends_the_turn_quietly(monkeypatch):
    now = [0.0]
    results = [SttStreamResult(kind="no_speech")]
    loop, bridge, capture, errors = _bridge_for_no_speech(
        monkeypatch, results, clock=lambda: now[0]
    )
    _SequencedStt.hook = lambda: now.__setitem__(0, 6.0)  # the patience runs out while listening
    loop.run_until_complete(run_turn(bridge, "session", "device", capture))
    loop.close()
    assert errors == [] and len(_SequencedStt.patiences) == 1  # silence is not an error


def test_no_speech_once_the_device_has_stopped_listening_is_not_retried_and_stays_quiet(
    monkeypatch,
):
    results = [SttStreamResult(kind="no_speech")]
    loop, bridge, capture, errors = _bridge_for_no_speech(monkeypatch, results, closed=True)
    loop.run_until_complete(run_turn(bridge, "session", "device", capture))
    loop.close()
    assert errors == [] and len(_SequencedStt.patiences) == 1


def test_a_follow_up_listen_holds_nothing_back_because_no_tone_plays(monkeypatch):
    import maipai_body.bodies.stackchan.turn as turn_module

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    server = FakeServer()
    server._loop = loop
    monkeypatch.setattr(turn_module, "StackChanAudioPlayback", FakePlayback)
    now = [10.0]
    import threading

    release = threading.Event()

    class WaitingStt(FakeStt):
        def run(self, capture, patience_s=None):
            release.wait(5)
            return self.result

    bridge = StackChanTurnBridge(
        server,
        Link(),
        Offline(),
        stt_factory=WaitingStt,
        turn_factory=FakeTurn,
        tts_factory=FakeTts,
        side_executor=InlineExecutor(),
        clock=lambda: now[0],
    )
    bridge._last_turn_end["session-follow"] = now[0] - 0.5  # a reply just ended
    loop.run_until_complete(bridge.listen("session-follow", "device", "start"))
    assert bridge._followup["session-follow"] is True
    now[0] += 0.05
    loop.run_until_complete(bridge.on_audio("session-follow", b"\x01\x02"))  # "yes"
    assert bridge._popup_dropped == 0
    assert bridge._captures["session-follow"] is not None  # the audio was not held back
    release.set()
    loop.run_until_complete(bridge._tasks["session-follow"])
    loop.close()


def test_audio_with_no_listen_start_after_a_turn_starts_the_listen():
    from maipai_body.bodies.stackchan import turn as turn_module

    started = []
    bridge = object.__new__(turn_module.StackChanTurnBridge)
    bridge._stray = {}
    bridge._quiet_idle = set()
    bridge._last_turn_end = {"s1": 100.0}
    bridge._clock = lambda: 101.0
    bridge.server = SimpleNamespace(_session_ids={"dev-1": "s1"})

    async def listen(session_id, device_id, state, *, mode="auto", aec=None):
        started.append((session_id, device_id, state, mode))

    bridge.listen = listen
    loop = asyncio.new_event_loop()
    results = [
        loop.run_until_complete(bridge._listen_from_stray_audio("s1", 101.0 + i * 0.06))
        for i in range(turn_module.STRAY_FRAMES_TO_LISTEN)
    ]
    loop.close()
    assert results == [False] * (turn_module.STRAY_FRAMES_TO_LISTEN - 1) + [True]
    assert started == [("s1", "dev-1", "start", "auto")]


def test_stray_audio_long_after_the_last_turn_is_ignored():
    from maipai_body.bodies.stackchan import turn as turn_module

    bridge = object.__new__(turn_module.StackChanTurnBridge)
    bridge._stray = {}
    bridge._quiet_idle = set()
    bridge._last_turn_end = {"s1": 0.0}
    bridge.server = SimpleNamespace(_session_ids={"dev-1": "s1"})
    loop = asyncio.new_event_loop()
    results = [
        loop.run_until_complete(bridge._listen_from_stray_audio("s1", 500.0 + i * 0.06))
        for i in range(10)
    ]
    loop.close()
    assert results == [False] * 10


def test_stray_audio_does_not_restart_a_turn_the_host_just_ended_quietly():
    from maipai_body.bodies.stackchan import turn as turn_module

    started = []
    bridge = object.__new__(turn_module.StackChanTurnBridge)
    bridge._stray = {}
    bridge._quiet_idle = {"s1"}
    bridge._last_turn_end = {"s1": 100.0}
    bridge.server = SimpleNamespace(_session_ids={"dev-1": "s1"})

    async def listen(session_id, device_id, state, *, mode="auto", aec=None):
        started.append(state)

    bridge.listen = listen
    loop = asyncio.new_event_loop()
    results = [
        loop.run_until_complete(bridge._listen_from_stray_audio("s1", 101.0 + i * 0.01))
        for i in range(20)
    ]
    loop.close()
    assert results == [False] * 20 and started == []


def test_the_face_talks_when_the_first_frames_reach_the_unit():
    calls = []

    class Server:
        async def send_audio(self, device_id, frames, **kwargs):
            calls.append(("audio", len(frames)))

    from maipai_body.bodies.stackchan.turn import StackChanAudioPlayback

    playback = StackChanAudioPlayback(Server(), "dev-1")
    playback.on_first_audio = lambda: calls.append(("face", 0))
    loop = asyncio.new_event_loop()
    playback._frames = [b"x"] * 6
    playback._finished = True
    try:
        loop.run_until_complete(asyncio.wait_for(playback._sender(), timeout=5))
    finally:
        loop.close()
    assert calls[0] == ("face", 0) and calls[1][0] == "audio"


def test_a_finished_run_does_not_remove_a_newer_turns_capture(monkeypatch):
    import maipai_body.bodies.stackchan.turn as turn_module

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    server = FakeServer()
    server._loop = loop
    monkeypatch.setattr(turn_module, "StackChanAudioPlayback", FakePlayback)
    bridge = StackChanTurnBridge(
        server, Link(), Offline(), stt_factory=FakeStt, turn_factory=FakeTurn, tts_factory=FakeTts
    )
    newer = FakeCapture()

    class ReplacingStt(FakeStt):
        def run(self, capture, **_kwargs):
            # A second "listen start" lands while the first run is still ending.
            bridge._captures["session"] = newer
            return super().run(capture)

    bridge.stt_factory = ReplacingStt
    loop.run_until_complete(run_turn(bridge, "session", "02:00:00:00:00:15", FakeCapture()))
    loop.close()
    assert bridge._captures.get("session") is newer


def test_a_listen_right_after_a_line_it_said_on_its_own_is_closed_not_a_follow_up():
    """Live log 2026-11-13 09:53 and 09:42: the unit re-opens listening when any playback ends,
    so an orientation joke was followed by a listen nobody asked for."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    server = FakeServer()
    server._loop = loop
    now = [100.0]
    bridge = StackChanTurnBridge(
        server,
        Link(),
        Offline(),
        stt_factory=FakeStt,
        turn_factory=FakeTurn,
        tts_factory=FakeTts,
        clock=lambda: now[0],
    )
    bridge._reaction_ended_at = 98.0  # a line it said on its own ended two seconds ago
    loop.run_until_complete(bridge.listen("session-reaction", "device", "start"))
    assert "session-reaction" not in bridge._tasks and server.idles == ["device"]
    now[0] = 110.0  # a person speaking later is a normal listen
    loop.run_until_complete(bridge.listen("session-reaction", "device", "start"))
    assert "session-reaction" in bridge._tasks
    bridge._tasks["session-reaction"].cancel()
    loop.run_until_complete(asyncio.sleep(0))
    loop.close()


def test_a_duplicate_listen_start_with_the_same_turn_id_makes_one_turn() -> None:
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    server = FakeServer()
    server._loop = loop
    bridge = StackChanTurnBridge(server, Link(), Offline(), stt_factory=FakeStt, turn_factory=FakeTurn, tts_factory=FakeTts)
    starts: list[str] = []

    async def conversation(session_id, device_id, capture):
        starts.append(session_id)

    bridge._run_duplex = conversation  # type: ignore[method-assign]
    loop.run_until_complete(bridge.listen("s", "device", "start", turn_id=7))
    loop.run_until_complete(asyncio.sleep(0))
    loop.run_until_complete(bridge.listen("s", "device", "start", turn_id=7))
    loop.run_until_complete(bridge.listen("s", "device", "start", turn_id=8))
    loop.run_until_complete(asyncio.sleep(0))
    loop.close()
    assert len(starts) == 2  # turn 7 once, the duplicate ignored, turn 8


def test_the_unit_ending_a_listen_with_no_audio_ends_the_turn_at_once() -> None:
    server = FakeServer()
    server._session_ids = {"device": "s"}
    bridge = StackChanTurnBridge(server, Link(), Offline(), stt_factory=FakeStt, turn_factory=FakeTurn, tts_factory=FakeTts)
    ended: list[str] = []
    bridge._cancel_turn = lambda session_id, *, send_stop: ended.append(session_id)  # type: ignore[method-assign]
    assert bridge.on_unit_listen_ended("device", "no_audio", "input=on") is False  # no turn is open
    bridge._captures["s"] = FakeCapture()
    assert bridge.on_unit_listen_ended("device", "silence") is False  # the normal end is the host's own
    assert bridge.on_unit_listen_ended("device", "no_audio", "input=on") is True
    assert ended == ["s"]


def test_the_head_hint_runs_before_anything_else_when_a_listen_opens() -> None:
    """ML02 on the host: the listen hint (it holds the head) is called before the turn exists, for both a wake and a tap start."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    server = FakeServer()
    server._loop = loop
    bridge = StackChanTurnBridge(server, Link(), Offline(), stt_factory=FakeStt, turn_factory=FakeTurn, tts_factory=FakeTts)
    seen: list[bool] = []
    bridge._run = lambda *args, **kwargs: asyncio.sleep(0)  # type: ignore[method-assign]
    bridge.listen_hint = lambda: seen.append("s" in bridge._captures)
    for state in ("detect", "start"):
        loop.run_until_complete(bridge.listen("s", "device", state))
        bridge._captures.pop("s", None)  # the next listen starts from no turn
    loop.run_until_complete(bridge.listen("s", "device", "stop"))  # a stop is no new listen: no hint
    loop.close()
    assert seen == [False, False]
