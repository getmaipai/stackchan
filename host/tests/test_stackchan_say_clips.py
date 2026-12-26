"""say_clips: the one public way to play hub bundle clips on a unit from outside the voice path (the safety alarm)."""

from __future__ import annotations

from types import SimpleNamespace


from maipai_body.bodies.stackchan import turn as turn_module
from maipai_body.bodies.stackchan.turn import StackChanTurnBridge
from maipai_body.bodies.stackchan.unit_speaker import HOME, OTHER, SAFETY, UnitSpeakers

DEVICE = "aa:bb:cc:dd:ee:01"


class _Loop:
    def call_soon_threadsafe(self, fn, *args):
        fn(*args)


class _Playback:
    made: list = []

    def __init__(self, *args, **kwargs):
        self.pushed, self.ended = [], False
        _Playback.made.append(self)

    def stop(self):
        pass

    def end(self):
        self.ended = True


def _bridge(monkeypatch, tmp_path, said):
    monkeypatch.setattr(turn_module, "StackChanAudioPlayback", _Playback)
    _Playback.made = []

    class Speaker:
        def __init__(self, bundle, playback):
            self.playback = playback

        def say(self, clip_ids, **kwargs):
            said.append((list(clip_ids), self.playback.speaker, self.playback.lease_prio, self.playback.self_voice is not None))
            return True

    monkeypatch.setattr("maipai_bot_host.speech.offline_clips.OfflineSpeaker", Speaker)
    monkeypatch.setattr("maipai_bot_host.speech.offline_clips.ensure_clip_bundle", lambda cache: object())
    server = SimpleNamespace(_sessions={DEVICE: object()}, _session_ids={DEVICE: "s"}, _loop=_Loop())
    bridge = StackChanTurnBridge(server, SimpleNamespace(), SimpleNamespace())
    bridge._speakers = UnitSpeakers(str(tmp_path))
    bridge.cache_dir = tmp_path
    return bridge


def test_clips_play_in_order_on_the_unit_through_the_self_voice_guard_and_free_the_speaker(monkeypatch, tmp_path):
    said = []
    bridge = _bridge(monkeypatch, tmp_path, said)
    assert bridge.say_clips(DEVICE, ["alarm.smoke", "alarm.leave"]) is True
    assert said == [(["alarm.smoke", "alarm.leave"], None, SAFETY, True)]
    assert not bridge._speakers.for_device(DEVICE).busy()  # released
    assert _Playback.made[-1].ended


def test_a_safety_line_cuts_a_reply_that_is_playing_and_plays_after_it_lets_go(monkeypatch, tmp_path):
    said, cut = [], []
    bridge = _bridge(monkeypatch, tmp_path, said)
    speaker = bridge._speakers.for_device(DEVICE)
    reply = speaker.claim(HOME, 30, "reply")

    class Conversation:
        def flush(self, fade_ms):
            cut.append(fade_ms)
            reply.release()  # the reply's player stops writing and lets go

    bridge._duplex["s"] = Conversation()
    assert bridge.say_clips(DEVICE, ["alarm.smoke"]) is True
    assert cut == [0] and said and said[0][2] == SAFETY


def test_a_lower_sound_never_cuts_a_reply_and_is_dropped(monkeypatch, tmp_path):
    said, cut = [], []
    bridge = _bridge(monkeypatch, tmp_path, said)
    bridge._speakers.for_device(DEVICE).claim(HOME, 30, "reply")
    bridge._duplex["s"] = SimpleNamespace(flush=lambda fade: cut.append(fade))
    assert bridge.say_clips(DEVICE, ["line.hello"], priority=OTHER) is False
    assert said == [] and cut == []


def test_an_unknown_unit_or_no_clips_plays_nothing(monkeypatch, tmp_path):
    said = []
    bridge = _bridge(monkeypatch, tmp_path, said)
    assert bridge.say_clips("someone-else", ["alarm.smoke"]) is False
    assert bridge.say_clips(DEVICE, []) is False
    assert said == []


def test_clips_the_bundle_cannot_say_return_false_and_free_the_speaker(monkeypatch, tmp_path):
    bridge = _bridge(monkeypatch, tmp_path, [])

    class Broken:
        def __init__(self, bundle, playback):
            pass

        def say(self, clip_ids, **kwargs):
            raise KeyError(clip_ids[0])

    monkeypatch.setattr("maipai_bot_host.speech.offline_clips.OfflineSpeaker", Broken)
    assert bridge.say_clips(DEVICE, ["alarm.missing"]) is False
    assert not bridge._speakers.for_device(DEVICE).busy()
