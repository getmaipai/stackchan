"""No-speech gate, local speech client and idle head movement (owner reports, 2026-11-16)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
from maipai_body.bodies.stackchan.head_gate import HeadMotionGate
from maipai_body.bodies.stackchan.power_idle import PowerIdle
from maipai_body.bodies.stackchan.turn import StackChanTurnBridge
from maipai_body.unit_settings import SettingsError, UnitSettingsStore
from maipai_bot_host.speech import noise_gate as gate
from maipai_bot_host.speech.local_speech import LocalSttClient
from maipai_bot_host.speech.stt_stream import SttStreamResult

RATE = 16000
SECONDS = 3


def _rng():
    return np.random.default_rng(7)


def fan_white():
    return _rng().normal(0, 0.05, RATE * SECONDS).astype(np.float32)


def fan_rumble():
    walk = np.cumsum(_rng().normal(0, 0.01, RATE * SECONDS))
    return (walk - np.convolve(walk, np.ones(800) / 800, "same")).astype(np.float32)


def voice():
    t = np.arange(RATE * SECONDS) / RATE
    phase = np.cumsum(120 + 20 * np.sin(2 * np.pi * 3 * t)) / RATE * 2 * np.pi
    tone = sum(np.sin(k * phase) / k for k in range(1, 12))
    envelope = np.clip(np.sin(2 * np.pi * 2.5 * t), 0, 1) ** 0.7
    return (0.12 * tone * envelope + _rng().normal(0, 0.004, t.size)).astype(np.float32)


@pytest.mark.parametrize(
    ("noise", "level"),
    [(fan_white, lv) for lv in gate.LEVELS] + [(fan_rumble, "medium"), (fan_rumble, "high")],
)
def test_steady_fan_noise_is_dropped(noise, level):
    # "low" lets a rumbling fan through on purpose: it only drops hiss and flat noise.
    verdict = gate.check_audio(noise(), level)
    assert not verdict.keep
    assert "steady" in verdict.reason or "voiced" in verdict.reason


@pytest.mark.parametrize("level", gate.LEVELS)
def test_speech_is_kept_and_a_blip_is_not(level):
    assert gate.check_audio(voice(), level).keep
    assert not gate.check_audio(voice()[:3000], level).keep


def test_a_short_command_at_medium_noise_passes_the_gate():
    clip = voice()
    # Find a clip with about 0.32 s of voiced sound.
    n = 512 * 10
    while gate.check_audio(clip[:n], "low").voiced_s < 0.32 and n < len(clip):
        n += 512
    short = clip[:n]
    verdict = gate.check_audio(short, "medium")
    assert 0.25 <= verdict.voiced_s < 0.4 + 0.2 and verdict.keep, verdict


def test_speech_over_a_fan_is_kept():
    assert gate.check_audio(voice() + fan_white() * 0.5, "medium").keep


@pytest.mark.parametrize(
    "text",
    ["Thank you.", "you", "Bye!", "...", "  ", "okay okay okay", "Thanks for watching"],
)
def test_noise_phrases_are_dropped(text):
    assert not gate.check_text(text).keep


def test_real_sentences_and_spanish_list():
    assert gate.check_text("what is the weather today").keep
    assert not gate.check_text("Gracias.", "es").keep
    assert gate.check_text("gracias por la ayuda con la cena", "es").keep


class _Capture:
    """Hands out 32 ms blocks of a prepared signal, then reports closed."""

    def __init__(self, samples):
        self.blocks = [samples[i : i + 512] for i in range(0, len(samples) - 511, 512)]
        self.closed = False

    def poll_blocks(self):
        if not self.blocks:
            self.closed = True
            return [np.zeros(512, dtype=np.float32)]
        out, self.blocks = self.blocks[:8], self.blocks[8:]
        return out


def test_local_stt_never_sends_fan_noise(monkeypatch):
    posts = []
    session = SimpleNamespace(post=lambda *a, **k: posts.append(k))
    client = LocalSttClient("http://127.0.0.1:1", session=session)
    result = client.run(_Capture(fan_white()), patience_s=0.05)
    assert result.kind == "no_speech" and posts == []


def test_local_stt_hears_soft_speech_over_a_room_floor_of_0_012():
    # Measured 2026-12-04: with the start level at 3 x floor, speech at rms 0.02 over a 0.012 floor was missed 6 of 6 times (3 x floor).
    rng = np.random.default_rng(3)
    soft = voice()
    soft = soft / np.sqrt((soft**2).mean()) * 0.02
    floor = lambda n: rng.normal(0, 0.012, n).astype(np.float32)
    audio = np.concatenate([floor(RATE // 2), soft + floor(soft.size), floor(RATE * 2)])
    post = lambda *a, **k: SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"text": "turn on the light."})
    client = LocalSttClient("http://127.0.0.1:1", session=SimpleNamespace(post=post))
    assert client.run(_Capture(audio), patience_s=30).kind == "final"


def test_local_stt_sends_speech_once_and_returns_text():
    seen = []

    def post(url, **kwargs):
        seen.append(url)
        return SimpleNamespace(
            raise_for_status=lambda: None, json=lambda: {"text": "turn on the light"}
        )

    client = LocalSttClient("http://127.0.0.1:1/v1", session=SimpleNamespace(post=post))
    quiet = np.zeros(RATE // 2, dtype=np.float32)
    result = client.run(
        _Capture(np.concatenate([quiet, voice(), quiet, quiet, quiet])), patience_s=30
    )
    assert result.kind == "final" and result.text == "turn on the light"
    assert seen == ["http://127.0.0.1:1/v1/audio/transcriptions"]


def _bridge(level="medium"):
    store = SimpleNamespace(get=lambda _d: {"ignore_noise": level})
    return SimpleNamespace(
        units=SimpleNamespace(store=store),
        language="en",
        dropped_utterances=0,
        audio_noise_gate=True,
        _route_of=lambda text, outcome, device_id="": (
            ("local command", "test") if text.strip().lower().rstrip(".") == "dance" else ("chat", "test")
        ),
        _noise_level=lambda d: StackChanTurnBridge._noise_level(
            SimpleNamespace(units=SimpleNamespace(store=store)), d
        ),
    )


def test_bridge_drops_and_counts_a_noise_utterance(caplog):
    bridge = _bridge()
    caplog.set_level("INFO")
    dropped = StackChanTurnBridge._gate_result(
        bridge, SttStreamResult(kind="final", text="Thank you.", audio=voice()), "aa:bb:cc:dd:ee:01"
    )
    assert dropped.kind == "no_speech" and bridge.dropped_utterances == 1
    assert "dropped an utterance" in caplog.text
    kept = StackChanTurnBridge._gate_result(
        bridge,
        SttStreamResult(kind="final", text="what time is it", audio=voice()),
        "aa:bb:cc:dd:ee:01",
    )
    assert kept.kind == "final"
    steady = StackChanTurnBridge._gate_result(
        bridge,
        SttStreamResult(kind="final", text="what time is it", audio=fan_white()),
        "aa:bb:cc:dd:ee:01",
    )
    assert steady.kind == "no_speech"


def test_a_short_local_command_is_kept_when_the_audio_test_would_drop_it(caplog):
    bridge = _bridge()
    caplog.set_level("INFO")
    short = voice()[: RATE // 5]
    kept = StackChanTurnBridge._gate_result(
        bridge, SttStreamResult(kind="final", text="Dance.", audio=short), "aa:bb:cc:dd:ee:01"
    )
    assert kept.kind == "final" and bridge.dropped_utterances == 0
    assert "kept a short local command" in caplog.text
    chat = StackChanTurnBridge._gate_result(
        bridge, SttStreamResult(kind="final", text="what time is it", audio=short), "aa:bb:cc:dd:ee:01"
    )
    assert chat.kind == "no_speech"


def test_noise_and_idle_settings_are_checked(tmp_path):
    store = UnitSettingsStore(tmp_path / "units.json")
    unit = "aa:bb:cc:dd:ee:01"
    store.update(unit, {"ignore_noise": "high", "idle_movement": "lively"})
    assert store.get(unit)["ignore_noise"] == "high"
    with pytest.raises(SettingsError):
        store.update(unit, {"idle_movement": "wild"})
    with pytest.raises(SettingsError):
        store.update(unit, {"ignore_noise": "max"})


def _idle_run(level, busy=""):
    now = [0.0]
    clock = lambda: now[0]  # noqa: E731
    writes = []
    state = {"level": level}
    power = PowerIdle(writes.append, configured_level=lambda: state["level"], clock=clock)
    head_gate = HeadMotionGate(
        must_be_still=lambda: power.still, busy=lambda: busy, clock=clock, log_every_s=1e9
    )
    power.on_battery_status(charging=False)
    moves = 0
    for second in range(600):  # ten simulated minutes
        now[0] = float(second)
        if second % 60 == 0:
            power.on_battery_status(charging=False)
        power.tick()
        if head_gate.allow("ambient:wander"):  # the idle looks ask every second
            moves += 1
    return moves, writes


def test_ten_idle_minutes_off_sends_no_head_command():
    moves, writes = _idle_run("still")
    assert moves == 0
    assert True not in writes  # the unit's own idle motion is never switched on


def test_lively_moves_when_free_but_never_while_busy():
    moves, writes = _idle_run("lively")
    assert moves > 0 and True in writes
    busy_moves, _ = _idle_run("lively", busy="a turn is listening or speaking")
    assert busy_moves == 0


def test_a_turn_still_gets_its_answering_moves():
    gate_ = HeadMotionGate(must_be_still=lambda: True, busy=lambda: "a turn")
    assert gate_.allow("turn:listening", response=True)


TIRED = ["I'm tired", "I am so tired", "I need rest", "I'm retired", "are you tired"]


@pytest.mark.parametrize("sentence", TIRED)
def test_tired_sentences_fire_no_local_command(sentence):
    from maipai_body.bodies.stackchan import brightness, head_commands, stop_phrases, volume
    from maipai_bot_host.link.commands import route_phrase

    assert route_phrase(sentence) is None
    assert volume.parse_volume_command(sentence) is None
    assert brightness.parse_brightness_command(sentence) is None
    assert head_commands.parse_head_command(sentence) is None
    assert not stop_phrases.is_stop_phrase(sentence)


def test_a_command_phrase_needs_high_confidence():
    from maipai_bot_host.link.commands import LocalCommand, route_phrase

    assert route_phrase("What time is it?", 0.95) is LocalCommand.TIME
    assert route_phrase("what time is it", 0.4) is None
    assert route_phrase("what time is it going to be") is None
    assert route_phrase("I'm tired, what time is it") is None


def test_the_route_of_a_tired_sentence_is_chat():
    bridge = SimpleNamespace(
        volume_control=object(), brightness_control=object(), head_control=object(), alarm_control=None,
        _coach_command=lambda _text, _device: None,
    )
    route, _why = StackChanTurnBridge._route_of(bridge, "I am so tired", "speech")
    assert route == "chat"


@pytest.mark.parametrize(
    ("text", "open_"),
    [
        ("turn the light on and", True),
        ("I want it because", True),
        ("so,", True),
        ("play some music but", True),
        ("what time is it?", False),
        ("turn the light on.", False),
        ("", False),
    ],
)
def test_unfinished_clause_guard(text, open_):
    from maipai_bot_host.speech.local_speech import unfinished

    assert unfinished(text) is open_


def test_the_wait_after_talking_is_normal_by_default_and_holds_once_mid_clause():
    from maipai_bot_host.speech.local_speech import EXTRA_HOLD_S, WAIT_S

    assert WAIT_S["quick"] < WAIT_S["normal"] < WAIT_S["patient"] and WAIT_S["quick"] <= 0.7
    replies = iter(["turn the light on and", "turn the light on and make it blue"])
    posts = []

    def post(url, **kwargs):
        posts.append(url)
        text = next(replies)
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"text": text})

    quiet = np.zeros(RATE // 2, dtype=np.float32)
    client = LocalSttClient("http://127.0.0.1:1", session=SimpleNamespace(post=post))
    # speech, a 1.1 s pause (longer than normal 0.9 s, shorter than normal + hold 1.3 s: held open)
    pause = np.zeros(int(RATE * 1.1), dtype=np.float32)
    more = voice()
    result = client.run(
        _Capture(np.concatenate([quiet, voice(), pause, more, quiet, quiet, quiet])), patience_s=30
    )
    assert result.kind == "final" and result.text.endswith("make it blue")
    assert len(posts) == 2 and EXTRA_HOLD_S == 0.4


def test_steady_noise_louder_than_the_pre_speech_floor_still_ends_the_turn():
    from maipai_bot_host.speech.local_speech import WAIT_S

    post = lambda url, **kw: SimpleNamespace(  # noqa: E731
        raise_for_status=lambda: None, json=lambda: {"text": "hello there"}
    )
    client = LocalSttClient("http://127.0.0.1:1", session=SimpleNamespace(post=post))
    block = 512

    def level(rms, seconds):
        return np.full(int(seconds * RATE) // block * block, rms, dtype=np.float32)

    signal = np.concatenate([level(0.005, 0.5), level(0.2, 1.0), level(0.05, 15.0)])
    result = client.run(_Capture(signal), patience_s=30)
    assert result.kind == "final"
    assert result.speech_s <= 1.0 + WAIT_S["quick"] + 0.5


def test_look_settings_default_off_and_are_validated(tmp_path):
    store = UnitSettingsStore(tmp_path / "u.json")
    unit = "aa:bb:cc:dd:ee:01"
    assert "look_speaker" not in store.get(unit)  # absent means off
    store.update(unit, {"look_speaker": True, "look_faces": False, "wait_after_talking": "patient"})
    assert store.get(unit)["look_speaker"] is True
    with pytest.raises(SettingsError):
        store.update(unit, {"look_faces": "yes"})
    with pytest.raises(SettingsError):
        store.update(unit, {"wait_after_talking": "instant"})


def test_uneven_noise_after_the_wake_does_not_hold_the_turn_open():
    """Regression: turns ran to the robot's own cap when uneven noise stayed above the room floor."""
    def post(url, **kwargs):
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"text": "what time is it"})

    rng = np.random.default_rng(3)
    quiet = (0.002 * rng.standard_normal(RATE)).astype(np.float32)
    level = np.repeat(np.where(rng.random(RATE * 6 // 512 + 1) < 0.5, 0.02, 0.006), 512)[: RATE * 6]
    noise = (level * rng.standard_normal(RATE * 6)).astype(np.float32)
    client = LocalSttClient("http://127.0.0.1:1", session=SimpleNamespace(post=post))
    capture = _Capture(np.concatenate([quiet, voice(), noise]))
    result = client.run(capture, patience_s=30)
    assert result.kind == "final" and result.speech_s < 5.0


def test_a_finished_sentence_ends_the_normal_wait_early_and_other_text_waits_the_full_wait():
    from maipai_bot_host.speech.local_speech import EARLY_QUIET_S, WAIT_S, finished_sentence

    assert EARLY_QUIET_S < WAIT_S["normal"]
    assert finished_sentence("What time is it?") and finished_sentence("Tell me a joke.")
    assert not finished_sentence("Tell me") and not finished_sentence("What time is it") and not finished_sentence("Turn it on and.")

    def run(text):
        post = lambda url, **kw: SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"text": text})  # noqa: E731
        client = LocalSttClient("http://127.0.0.1:1", session=SimpleNamespace(post=post))
        quiet = np.zeros(RATE // 2, dtype=np.float32)
        tail = np.zeros(int(RATE * 3), dtype=np.float32)
        return client.run(_Capture(np.concatenate([quiet, voice(), tail])), patience_s=30)

    early, full = run("What time is it?"), run("What time is it")
    assert early.kind == full.kind == "final"
    assert early.speech_s < full.speech_s - 0.2  # the early turn heard less trailing quiet
