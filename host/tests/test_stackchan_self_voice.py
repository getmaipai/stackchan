"""The StackChan uplink never carries the robot's own voice on to speech recognition (gap report item 1)."""

import numpy as np

from maipai_body.bodies.stackchan.self_voice_unit import UnitSelfVoice
from maipai_body.bodies.stackchan.turn import StackChanAudioCapture, StackChanAudioPlayback

RATE_OUT = 24000
RATE_IN = 16000


def speechlike(seconds, rate, seed):
    """Noise whose band energies change every 20 ms, so two different clips do not look alike."""
    rng = np.random.default_rng(seed)
    frame = rate // 50
    out = []
    for _ in range(int(seconds * 50)):
        spec = rng.normal(size=frame // 2 + 1) * rng.uniform(0.05, 1.0, size=frame // 2 + 1) ** 3
        out.append(np.fft.irfft(spec, frame))
    wave = np.concatenate(out)
    return (wave / np.max(np.abs(wave)) * 0.4).astype(np.float32)


def downsample(wave):
    idx = np.arange(0, len(wave) * RATE_IN // RATE_OUT) * RATE_OUT / RATE_IN
    return np.interp(idx, np.arange(len(wave)), wave).astype(np.float32)


def play(guard, wave, start):
    for k in range(len(wave) // 1440):
        guard.played(wave[k * 1440 : (k + 1) * 1440], start + k * 0.06)


def hear(guard, wave, start):
    out = []
    for k in range(len(wave) // 320):
        out.append(guard.hear(wave[k * 320 : (k + 1) * 320], start + k * 0.02))
    return np.concatenate(out)


def test_an_echo_of_what_the_robot_played_is_silenced():
    guard = UnitSelfVoice()
    spoken = speechlike(3.0, RATE_OUT, 1)
    play(guard, spoken, 100.0)
    echo = downsample(spoken) * 0.5
    heard = hear(guard, echo, 100.3)  # 0.3 s later in the room
    assert np.max(np.abs(heard[RATE_IN:])) == 0.0  # after the first second the stretch is cut
    assert guard.silenced_blocks > 100


def test_a_person_who_speaks_is_not_silenced():
    guard = UnitSelfVoice()
    play(guard, speechlike(3.0, RATE_OUT, 1), 100.0)
    person = downsample(speechlike(3.0, RATE_OUT, 2)) * 0.5
    heard = hear(guard, person, 100.3)
    assert np.array_equal(heard, person)
    assert guard.silenced_blocks == 0


def test_with_nothing_played_the_uplink_is_untouched():
    guard = UnitSelfVoice()
    person = downsample(speechlike(2.0, RATE_OUT, 3)) * 0.5
    assert np.array_equal(hear(guard, person, 5.0), person)


def test_the_playback_hands_each_frame_to_the_guard_at_the_time_it_plays():
    guard = UnitSelfVoice()
    playback = StackChanAudioPlayback(object(), "dev-1", clock=lambda: 50.0)
    playback.self_voice = guard
    playback._frame_locked(speechlike(1.0, RATE_OUT, 4))
    playback._note_sent(5)
    assert len(guard.guard.out) >= 5 * 3 - 1  # five 60 ms frames are fifteen 20 ms slots
    slots = sorted(guard.guard.out)
    assert slots[0] == guard.guard.slot(50.0)


def test_the_capture_silences_a_decoded_echo():
    capture = StackChanAudioCapture()
    guard = UnitSelfVoice()
    capture.self_voice = guard
    spoken = speechlike(3.0, RATE_OUT, 5)
    play(guard, spoken, 200.0)
    echo = downsample(spoken) * 0.5
    capture._queue_blocks(hear_via_capture(capture, echo, 200.3))
    assert guard.silenced_blocks > 100


def hear_via_capture(capture, wave, start):
    """What the capture's own filter returns for the same blocks, using the guard's clock."""
    return capture._filter_self_voice(wave, start + len(wave) / RATE_IN)


def test_the_body_declares_the_guard_it_built():
    import maipai_body  # noqa: F401, PLC0415
    from maipai_bot_host import capabilities  # noqa: PLC0415

    assert capabilities.supports("self_voice_guard")


def test_the_body_declares_the_clips_and_the_child_gate_it_uses():
    import maipai_body  # noqa: F401, PLC0415
    from maipai_bot_host import capabilities  # noqa: PLC0415

    assert capabilities.supports("canned_clips")
    assert capabilities.supports("child_gate")
