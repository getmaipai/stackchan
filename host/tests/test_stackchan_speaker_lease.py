"""One owner of each unit's speaker: safety lines, then Home's reply, then cues (gap report item 8, capability speaker_lease)."""

import numpy as np

from maipai_bot_host import seam_contracts
from maipai_bot_host.speech import speaker_lease as sl
from maipai_body.bodies.stackchan.unit_speaker import UnitSpeakers
from maipai_body.bodies.stackchan.turn import StackChanAudioPlayback


def test_the_unit_speaker_keeps_the_shared_priority_order(tmp_path):
    seam_contracts.check_speaker_lease(lambda path: UnitSpeakers(str(tmp_path)).speaker_at(path))


def test_each_unit_has_its_own_lease_file(tmp_path):
    speakers = UnitSpeakers(str(tmp_path))
    first = speakers.for_device("dev-1").claim(sl.HOME, 5, "reply")
    assert first is not None
    assert speakers.for_device("dev-2").claim(sl.HOME, 5, "reply") is not None  # another unit is not blocked
    assert speakers.for_device("dev-1").claim(sl.OTHER, 5, "cue") is None


def test_a_reply_being_sent_holds_the_speaker_as_home(tmp_path):
    speakers = UnitSpeakers(str(tmp_path))
    playback = StackChanAudioPlayback(object(), "dev-1", clock=lambda: 50.0)
    playback.speaker = speakers.for_device("dev-1")
    playback._frame_locked((np.random.default_rng(1).normal(size=24000) * 0.1).astype(np.float32))
    playback._note_sent(3)
    assert playback.speaker.holder_prio() == sl.HOME


def test_a_cue_line_is_dropped_while_the_reply_holds_the_speaker(tmp_path):
    speakers = UnitSpeakers(str(tmp_path))
    held = speakers.for_device("dev-1").claim(sl.HOME, 5, "reply")
    assert held is not None
    assert speakers.cue_allowed("dev-1") is False
    held.release()
    assert speakers.cue_allowed("dev-1") is True


def test_the_body_declares_the_speaker_lease_it_built():
    import maipai_body  # noqa: F401, PLC0415
    from maipai_bot_host import capabilities  # noqa: PLC0415

    assert capabilities.supports("speaker_lease")
