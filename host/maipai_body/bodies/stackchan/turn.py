"""StackChan audio turn bridge to the existing hub speech clients."""

from __future__ import annotations

import asyncio
import concurrent.futures
import inspect
import json
import logging
import os
import queue
import re
import threading
import time
import wave
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import av
import numpy as np
import numpy.typing as npt

from maipai_bot_host import reply_tags, reply_variants
from maipai_body.bodies.stackchan import barge, captions
from maipai_body.bodies.stackchan.error_line import ErrorLineBreaker
from maipai_body.mouth_cues import UNIT_MAX_MS, fit_to_unit
from maipai_body.mouth_cues import mouth_cues as mouth_cues_for
from maipai_bot_host.brain.own_llm import _local_datetime
from maipai_bot_host.speaker_evidence import SpeakerEvidenceError, speaker_evidence
from maipai_bot_host.speech.capture import BLOCK_SAMPLES
from maipai_bot_host.speech.loudness import louder_speech
from maipai_bot_host.speech.offline_clips import UNREACHABLE
from maipai_bot_host.speech.playback import AudioPlayback
from maipai_body.bodies.stackchan.self_voice_unit import UnitSelfVoice
from maipai_body.bodies.stackchan.unit_speaker import HOME as HOME_PRIORITY
from maipai_body.bodies.stackchan.unit_speaker import OTHER as OTHER_PRIORITY
from maipai_body.bodies.stackchan.unit_speaker import SAFETY as SAFETY_PRIORITY
from maipai_body.bodies.stackchan.unit_speaker import UnitSpeakers
from maipai_bot_host.speech.stt_stream import SttStreamClient
from maipai_bot_host.speech.tts_playback import TtsPlaybackClient
from maipai_bot_host.speech.turn_client import TurnClient

LOG = logging.getLogger(__name__)
# Frames sent ahead of playback. The firmware's decode queue holds 40 frames (2.4 s) and silently
# drops any packet that arrives when it is full, and a burst that catches up after a late frame
# lands on top of what is queued. A short lead (14 frames, 0.84 s, sent in about 0.2 s) keeps the
# queue near 10 of 40 so even a catch-up cannot overflow it. UNMEASURED on the unit.
LEAD_FRAMES = 14
# More than this many frames behind the schedule: catch up by sending the overdue frames at the
# prebuffer cadence (not back to back) so the unit's cushion is refilled, not permanently lost.
MAX_BEHIND_FRAMES = 2
# At most this many overdue frames are caught up; a longer stall has already drained the cushion,
# so the rest of the lost time is dropped from the schedule. 14 + 10 stays under the unit's 40.
CATCH_UP_MAX_FRAMES = 10
CATCH_UP_GAP_S = 0.015
# After the unit's cushion ran dry mid-reply, hold the next frames until this many exist (0.36 s)
# and send them as a burst, so playback does not restart on an empty buffer.
REFILL_FRAMES = 6
# Frames in flight (sent minus played at real time) above this are counted as over the soft cap.
IN_FLIGHT_SOFT_CAP = 30
STREAM_POLL_S = 0.01
ACK_AFTER_S = 0.6
SPOKEN_ACK = False  # owner, 2026-12-07: "we don't need fillers": a slow turn shows the thinking cue and stays silent until the reply
# The listening pop-up tone plays right after a wake word or a tap and the microphone hears it;
# uplink frames this soon after a listen start are not sent on, so the tone never reaches speech
# recognition (the hub answers one short voiced burst with no_speech). UNMEASURED default.
POPUP_HOLD_S = 0.3
# A listen the device re-opens by itself right after a reply is a follow-up: the person has this
# long to speak before the turn ends quietly (default 5; a quiet room must not keep it listening).
FOLLOW_UP_S = 6.0  # a follow-up with no wake word ends quietly after this long without a voice (3.5 s missed every reply spoken 3 s after the listening opened: 0 of 12, measured 2026-12-05)
FOLLOW_UP_MAX_S = 12.0
# After the unit stops speaking its own speaker echo is still in the room: without echo canceling
# the microphone is ignored this long, so it never answers itself.
ECHO_COOLDOWN_S = 0.9
FOLLOW_UP_AFTER_S = 2.0
# The unit re-opens listening by itself when any playback ends. After a line the robot said on its
# own (an orientation joke, a reaction) nobody was asked anything, so a listen that starts this
# soon after the line is not a follow-up: it is closed at once (live log 2026-11-13 09:53 and
# 09:42: "it said something and listened when I didn't say anything").
REACTION_LISTEN_S = 4.0
# The unit can end up listening without having told the host (no "listen start" arrives after a
# reply, host log 2026-10-22: audio frames flow, nothing answers, until the unit's own guard resets
# it). This many frames in a row, right after a turn, start the listen from the audio itself.
STRAY_FRAMES_TO_LISTEN = 6
# A frame whose loudest sample is above this counts as speech-level sound, to time how long the
# speech-to-text took to answer after the person stopped (a level, never audio).
LOUD_PEAK = 0.1
STRAY_GAP_S = 0.5
STRAY_WINDOW_S = 120.0
# The microphone queue holds at most this many 32 ms blocks (about 2 s); older ones are dropped.
CAPTURE_QUEUE_BLOCKS = 64
# The level line covers the first two seconds heard (16 kHz).
LEVEL_WINDOW_SAMPLES = 32000
# Opt-in debug recording of the uplink, to a folder on this Mac (up to 30 s per turn).
DEBUG_WAV_ENV = "MAIPAI_STACKCHAN_DEBUG_WAV_DIR"
DEBUG_WAV_MAX = 16000 * 30
# Voiced audio the hub must have called speech before a failure is worth an apology.
MIN_SPEECH_S = 0.5
FILLER_AFTER_S = 1.2  # no first sentence by now: show the thinking cue again, once
# Fresh speech-to-text streams opened after a dropped socket before the turn gives up.
STT_RECONNECTS = 2
HOLD_NODS = 3          # HUM-35: nods per utterance on thinking pauses
HOLD_NOD_GAP_S = 4.0
FRAME_S = 0.06
MOUTH_CUE_HOLD_S = 0.25  # the most the first audio waits for its sentence to finish, so the mouth can follow host cues
# Decode and speaker delay after the last frame's play time, before the stop.
STOP_TAIL_S = 0.12
# After Home answers that two-way voice is off, it is not asked again for this long.


@dataclass(frozen=True)
class LocalPhrase:
    """What a phrase the host answers itself did: the line to say (if any), and how the turn ends."""

    line: str | None = None
    row_chars: int | None = None
    go_idle: bool = False
    reaction_ended: bool = False
    retry: bool = False  # Home answers the same words again (a picture was taken meanwhile)


class StackChanAudioCapture:
    """AudioCapture protocol fed by decoded xiaozhi Opus frames."""

    def __init__(self) -> None:
        # Bounded: the capture keeps filling during the chat and the reply otherwise. The oldest
        # block is dropped when it is full; recognition has long since read anything that old.
        self._queue: queue.Queue[npt.NDArray[np.float32] | None] = queue.Queue(
            maxsize=CAPTURE_QUEUE_BLOCKS
        )
        self._closed = threading.Event()
        self._aborted = threading.Event()
        self._decoder = av.CodecContext.create("opus", "r")
        self._resampler = av.AudioResampler(format="flt", layout="mono", rate=16000)
        self._feed_lock = threading.Lock()  # release() waits for a packet that is being decoded
        self._leftover = np.zeros(0, dtype=np.float32)
        self.peak = 0.0  # loudest sample seen (0..1); a level, never audio
        self.last_loud_at: float | None = None  # when a frame last had speech-level sound
        self._square_sum = 0.0
        self._level_samples = 0
        # Opt-in debug recording (MAIPAI_STACKCHAN_DEBUG_WAV_DIR): the decoded uplink, kept in
        # memory for one turn and written to that folder on this Mac only. Off by default.
        self._debug_samples: list[npt.NDArray[np.float32]] | None = (
            [] if os.environ.get(DEBUG_WAV_ENV) else None
        )
        self._debug_total = 0
        self._follow_up_opened: float | None = None
        self._follow_up_speech_started = False
        self._follow_up_floor: float | None = None
        self._follow_up_recent: list[float] | None = None
        self._follow_up_loud_run = 0
        # The robot's own voice (self_voice_unit.py): set by the bridge; None leaves the uplink as it arrives.
        self.self_voice = None

    def _filter_self_voice(self, samples, now: float):
        """The decoded 16 kHz samples that ended at ``now``, with the robot's own voice replaced by silence."""
        if self.self_voice is None:
            return samples
        try:
            return self.self_voice.hear(samples, now)
        except Exception:
            LOG.debug("StackChan self-voice check skipped", exc_info=True)
            return samples

    def follow_up_window(self, opened_at: float | None = None) -> None:
        """Track the follow-up onset so recognizers can extend patience only for speech."""
        self._follow_up_opened = time.monotonic() if opened_at is None else opened_at
        self._follow_up_recent = []

    def follow_up_deadline(self, now: float) -> float | None:
        """Return the silence deadline, extended to the hard cap after sustained speech starts."""
        if self._follow_up_opened is None:
            return None
        return self._follow_up_opened + (FOLLOW_UP_MAX_S if self._follow_up_speech_started else FOLLOW_UP_S)

    def follow_up_cap_reached(self, now: float) -> bool:
        return self._follow_up_opened is not None and now >= self._follow_up_opened + FOLLOW_UP_MAX_S

    @property
    def closed(self) -> bool:
        return self._closed.is_set()

    def release(self) -> None:
        """The conversation is over for good: free the decoder and resampler now. Their worker threads (about 15 each) otherwise stay until a
        garbage collection pass finds the capture, which on a quiet host can be many turns away."""
        self._closed.set()
        with self._feed_lock:
            self._decoder = None
            self._resampler = None

    def feed_opus(self, data: bytes) -> None:
        with self._feed_lock:
            if self._closed.is_set() or self._decoder is None:
                return
            self._feed_opus_locked(data)

    def _feed_opus_locked(self, data: bytes) -> None:
        packet = av.Packet(data)
        for frame in self._decoder.decode(packet):
            for converted in self._resampler.resample(frame):
                samples = converted.to_ndarray().reshape(-1).astype(np.float32)
                samples = self._filter_self_voice(samples, time.monotonic())
                if samples.size:
                    frame_peak = min(1.0, float(np.max(np.abs(samples))))
                    self.peak = max(self.peak, frame_peak)
                    if frame_peak > LOUD_PEAK:
                        self.last_loud_at = time.monotonic()
                    if self._level_samples < LEVEL_WINDOW_SAMPLES:
                        self._square_sum += float(np.sum(np.square(samples, dtype=np.float64)))
                        self._level_samples += samples.size
                    if self._debug_samples is not None and self._debug_total < DEBUG_WAV_MAX:
                        self._debug_samples.append(samples)
                        self._debug_total += samples.size
                self._queue_blocks(samples)

    def _queue_blocks(self, samples: npt.NDArray[np.float32]) -> None:
        data = np.concatenate((self._leftover, samples))
        while len(data) >= BLOCK_SAMPLES:
            block = data[:BLOCK_SAMPLES].copy()
            self._track_follow_up_speech(block)
            while True:
                try:
                    self._queue.put_nowait(block)
                    break
                except queue.Full:
                    try:
                        self._queue.get_nowait()  # drop the oldest
                    except queue.Empty:
                        pass
            data = data[BLOCK_SAMPLES:]
        self._leftover = data


    def _track_follow_up_speech(self, block: npt.NDArray[np.float32]) -> None:
        if self._follow_up_opened is None or self._follow_up_speech_started:
            return
        from maipai_bot_host.speech.local_speech import (
            _STEADY_BLOCKS, _STEADY_MIN_BLOCKS, _is_steady, _next_floor, _start_threshold,
        )

        rms = float(np.sqrt(np.mean(np.square(block, dtype=np.float64))))
        recent = self._follow_up_recent
        if recent is None:
            return
        recent.append(rms)
        del recent[:-_STEADY_BLOCKS]
        self._follow_up_floor = _next_floor(self._follow_up_floor, rms)
        self._follow_up_loud_run = (
            self._follow_up_loud_run + 1
            if rms > _start_threshold(self._follow_up_floor)
            and len(recent) >= _STEADY_MIN_BLOCKS
            and not _is_steady(recent)
            else 0
        )
        if self._follow_up_loud_run >= 3:
            self._follow_up_speech_started = True

    @property
    def rms(self) -> float:
        """Loudness of the first two seconds heard (0..1); a level, never audio."""
        if not self._level_samples:
            return 0.0
        return float(np.sqrt(self._square_sum / self._level_samples))

    def save_debug_wav(self, folder: str, name: str) -> Path | None:
        """Write the opt-in debug recording; returns the file, or None when it is off."""
        if not self._debug_samples:
            return None
        directory = Path(folder).expanduser()
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{name}.wav"
        pcm = np.clip(np.concatenate(self._debug_samples) * 32767, -32768, 32767).astype("<i2")
        with wave.open(str(path), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(16000)
            out.writeframes(pcm.tobytes())
        return path

    def take_pcm(self) -> bytes:
        """Everything decoded so far as 16 kHz s16le, for the two-way voice socket (duplex_voice.py); never blocks."""
        parts = []
        while True:
            try:
                block = self._queue.get_nowait()
            except queue.Empty:
                break
            if block is None:
                self._closed.set()
                break
            parts.append(block)
        if not parts:
            return b""
        return np.clip(np.concatenate(parts) * 32767, -32768, 32767).astype("<i2").tobytes()

    def start(self) -> None:
        pass

    def stop(self) -> None:
        self.close()

    def close(self) -> None:
        self._closed.set()
        self._queue.put(None)

    def abort(self) -> None:
        self._aborted.set()
        self.close()

    def poll_blocks(self) -> list[npt.NDArray[np.float32]]:
        if self._aborted.is_set():
            raise RuntimeError("StackChan listening was aborted")
        if self._closed.is_set() and self._queue.empty():
            return [np.zeros(BLOCK_SAMPLES, dtype=np.float32)]
        try:
            first = self._queue.get(timeout=0.05)
        except queue.Empty:
            return []
        if first is None:
            self._closed.set()
            return [np.zeros(BLOCK_SAMPLES, dtype=np.float32)]
        blocks = [first]
        while len(blocks) < 8:
            try:
                item = self._queue.get_nowait()
            except queue.Empty:
                break
            if item is None:
                self._closed.set()
                break
            blocks.append(item)
        return blocks


STOP_DEBUG_ENV = "MAIPAI_STOP_DEBUG_DIR"
STOP_DEBUG_KEEP = 5  # the last N speaking-time clips kept in that folder
_STOP_DEBUG_MAX_S = 120.0  # a clip longer than this stops growing (memory bound while the folder is set)


class StopReplyStats:
    """Counts for one spoken reply's stop-word listening: packets, loudness, near misses, the hit.

    Only numbers and the matched phrase: no words, and no audio unless ``record`` is on
    (``MAIPAI_STOP_DEBUG_DIR``, local debugging only).
    """

    def __init__(self, *, reused: bool, started: float, record: bool = False) -> None:
        self.reused = reused
        self.started = started
        self.packets = 0  # speaking-time uplink packets that arrived
        self.spotted = 0  # of those, fed to the spotter
        self.hit: str | None = None
        self.hypotheses: list[str] = []
        self.unavailable = False
        self._rms: list[float] = []
        self._peak = 0.0
        self._clips: list[np.ndarray] | None = [] if record else None
        self._clip_samples = 0

    def add_samples(self, samples: np.ndarray) -> None:
        if not samples.size:
            return
        if len(self._rms) < 20000:
            self._rms.append(float(np.sqrt(np.mean(np.square(samples)))))
        self._peak = max(self._peak, float(np.max(np.abs(samples))))
        if self._clips is not None and self._clip_samples < _STOP_DEBUG_MAX_S * 16000:
            self._clips.append(samples.copy())
            self._clip_samples += samples.size

    @property
    def rms_median(self) -> float:
        return float(np.median(self._rms)) if self._rms else 0.0

    @property
    def peak(self) -> float:
        return self._peak

    def line(self, speaking_s: float) -> str:
        seen = ", ".join(self.hypotheses) if self.hypotheses else "none"
        return (
            f"stop-word summary: packets {self.packets} (spotted {self.spotted}), "
            f"uplink rms median {self.rms_median:.4f} peak {self.peak:.3f}, "
            f"spotter hypotheses seen: [{seen}], hit: {self.hit or 'none'}, "
            f"detector reused {'yes' if self.reused else 'no'}, speaking seconds {speaking_s:.1f}"
        )

    def save_clip(self, folder: Path, summary: str, speaking_s: float) -> Path | None:
        """Debug only: the decoded 16 kHz uplink of this reply as a wav, the summary as a json sidecar."""
        if not self._clips:
            return None
        folder.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        path = folder / f"stop-{stamp}-{int(time.time() * 1_000_000) % 1_000_000:06d}.wav"
        pcm = (np.clip(np.concatenate(self._clips), -1.0, 1.0) * 32767.0).astype("<i2")
        with wave.open(str(path), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(16000)
            out.writeframes(pcm.tobytes())
        path.with_suffix(".json").write_text(
            json.dumps(
                {
                    "summary": summary,
                    "packets": self.packets,
                    "spotted": self.spotted,
                    "rms_median": round(self.rms_median, 5),
                    "peak": round(self.peak, 4),
                    "hypotheses": self.hypotheses,
                    "hit": self.hit,
                    "detector_reused": self.reused,
                    "speaking_seconds": round(speaking_s, 2),
                    "samples": int(pcm.size),
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        keep = sorted(folder.glob("stop-*.wav"))
        for old in keep[:-STOP_DEBUG_KEEP]:
            old.unlink(missing_ok=True)
            old.with_suffix(".json").unlink(missing_ok=True)
        return path


class PlaybackStopAudio:
    """Decode the AEC-cleaned uplink for stop-word spotting only, without retaining audio."""

    def __init__(self, stats: StopReplyStats | None = None) -> None:
        self._decoder = av.CodecContext.create("opus", "r")
        self._resampler = av.AudioResampler(format="flt", layout="mono", rate=16000)
        self._leftover = np.zeros(0, dtype=np.float32)
        self._dead_samples = int(0.05 * 16000)
        self._stats = stats

    def feed(self, data: bytes, detector) -> str | None:
        for frame in self._decoder.decode(av.Packet(data)):
            for converted in self._resampler.resample(frame):
                samples = converted.to_ndarray().reshape(-1).astype(np.float32)
                if self._stats is not None:
                    self._stats.add_samples(samples)
                if samples.size and self._dead_samples:
                    skipped = min(self._dead_samples, samples.size)
                    samples = samples[skipped:]
                    self._dead_samples -= skipped
                if samples.size:
                    joined = np.concatenate((self._leftover, samples))
                    while len(joined) >= BLOCK_SAMPLES:
                        phrase = detector.accept(joined[:BLOCK_SAMPLES])
                        if phrase:
                            return phrase
                        joined = joined[BLOCK_SAMPLES:]
                    self._leftover = joined
        return None

    def sentence_start(self) -> None:
        self._leftover = np.zeros(0, dtype=np.float32)
        self._dead_samples = int(0.05 * 16000)


class StackChanAudioPlayback(AudioPlayback):
    """AudioPlayback protocol encoder to authenticated XiaozhiServer.send_audio."""

    def __init__(
        self,
        server,
        device_id: str,
        *,
        clock=time.monotonic,
        sleeper=time.sleep,
        async_sleep=asyncio.sleep,
        pitch_semitones=lambda: 0.0,
        speech_speed=lambda: 1.0,
    ) -> None:
        self._server = server
        self._device_id = device_id
        # The selected voice's pitch offset in semitones (0 leaves the audio untouched).
        self._pitch_semitones = pitch_semitones
        # The unit's speaking speed (1 leaves the audio untouched).
        self._speech_speed = speech_speed
        self._pitch_buffer: list[npt.NDArray[np.float32]] = []
        # Streaming sender state (one sentence at a time).
        self._sender_future: concurrent.futures.Future | None = None
        self._finished = False
        self._sent_frames = 0
        self._lateness: list[float] = []
        self._behind_events = 0
        self._max_in_flight = 0.0
        self._over_cap = 0
        self._was_starved = False
        self._refills = 0
        self._encoder = self._new_encoder()
        self._samples = np.zeros(0, dtype=np.float32)
        self._frames: list[bytes] = []
        # Every packet of this reply as encoded (the last replies are kept in memory for
        # "say that again"; see repeat.py). Empty for a replay.
        self._recorded: list[bytes] = []
        self._lock = threading.RLock()
        self._sentence_start = True
        # Caption markers (patches N01/N04): frames ever queued and sent (not reset per sentence), the sentence being
        # spoken now as (first frame, pieces), and the (frame, text) markers waiting for the sender.
        self._added = 0
        self._popped = 0
        self._cap_open: tuple[int, list[str]] | None = None
        self._cap_marks: list[tuple[int, str]] = []
        self._clock, self._sleep, self._async_sleep = clock, sleeper, async_sleep
        self._cancel_event: threading.Event | None = None
        # Packets that must be queued before the first one is sent; a body that streams a reply as it arrives (two-way voice) sets fewer.
        self.lead_frames = LEAD_FRAMES
        self._hold_gate = threading.Event()
        self._hold_gate.set()
        self._held = False
        self._caption_clear_pending = False
        self._aborted = threading.Event()
        # When the robot finishes playing what was sent; the stop waits for it.
        self._play_until = 0.0
        # Called once, just before the first reply frames go to the unit (the face starts talking
        # then, not a second earlier at synthesis time).
        self.on_first_audio: Callable[[], object] | None = None
        self._announced = False
        # Host-computed mouth cues (self.face.mouth_cues, patch SF10): the unit takes one list per reply, played from the
        # first audio frame, so they are sent only for a reply that is one sentence, once that sentence is synthesized.
        self.mouth_cues_on = False
        # Sentences that say the wake phrase are marked no_barge for the unit (patch SF29); None turns it off.
        self.wake_phrases: Callable[[], list[str]] | None = barge.wake_phrases
        self._no_barge: dict[str, int] = {}  # caption piece -> milliseconds
        self._cue_samples: list[npt.NDArray[np.float32]] = []
        self._cue_collecting = True
        self._cue_decided = threading.Event()
        self._cue_single = False
        # With a unit that can append to the list it is playing (hello feature "mouth_cues_append"), every sentence sends its own
        # cues, their times continuing from the audio already queued; sentences wait here, in order, until they can be sent.
        self._cue_pending: list[npt.NDArray[np.float32]] = []
        self._cue_sent = 0
        self._cue_offset_ms = 0
        self._cue_last_ms = 0
        self._cue_first_ok = False
        self._cue_off = False
        self._cue_lock = threading.Lock()
        # The robot's own voice (self_voice_unit.py): the bridge sets it; each 60 ms frame is handed to it when it is sent.
        self.self_voice = None
        self._pcm_frames: list[npt.NDArray[np.float32]] = []
        # The unit's speaker lease (unit_speaker.py): set by the bridge; the reply holds it as Home's turn, a cue line as OTHER.
        self.speaker = None
        self.lease_prio = HOME_PRIORITY
        self._lease = None
        super().__init__(self)

    def get_output_audio_samplerate(self) -> int:
        return 24000

    @staticmethod
    def _new_encoder():
        encoder = av.CodecContext.create("opus", "w")
        encoder.sample_rate = 24000
        encoder.layout = "mono"
        encoder.format = "s16"
        # Speech-mode SILK wideband: one 60 ms frame per packet at 24 kbps. The default
        # music mode sent 64 kbps packets of three CELT frames, which the ESP32-S3
        # decoded slower than real time (choppy speech on the 2026-10-19 unit bench).
        encoder.bit_rate = 24000
        encoder.options = {"application": "voip", "frame_duration": "60", "cutoff": "8000"}
        encoder.open()
        return encoder

    def get_input_audio_samplerate(self) -> int:
        return 16000

    def get_doa(self):
        return None

    def start_recording(self):
        pass

    def stop_recording(self):
        pass

    def get_audio_sample(self):
        return None

    def start_playing(self):
        pass

    def push_audio_sample(self, data: npt.NDArray[np.float32]) -> None:
        with self._lock:
            if self._pitch_semitones() != 0.0 or self._speech_speed() != 1.0:
                # A pitch or speed change needs the whole sentence (nothing is sent before stop() anyway).
                self._pitch_buffer.append(data.astype(np.float32))
                return
            self._frame_locked(data)

    def decide_cues(self, single_sentence: bool) -> None:
        """The first sentence is fully synthesized: say whether it is the whole reply (then its cues are sent)."""
        with self._lock:
            self._cue_single = bool(single_sentence)  # takes effect at end_sentence, once the audio is all queued

    def _cue_append_ok(self) -> bool:
        check = getattr(self._server, "device_supports", None)
        try:
            return bool(check and check("mouth_cues_append", self._device_id))
        except Exception:
            return False

    def _flush_cues(self) -> None:
        """Send the sentences waiting for cues, in order: the first as a new list, the rest appended to it."""
        with self._cue_lock:
            while self._cue_pending and not self._cue_off and not self._canceled():
                if self._cue_sent == 0 and not self._cue_first_ok:
                    return
                audio = self._cue_pending.pop(0)
                span_ms = int(len(audio) * 1000 / 24000)
                if self._cue_offset_ms + span_ms > UNIT_MAX_MS:
                    self._cue_off = True  # past the unit's 60 s span: the mouth follows the loudness from here
                    return
                cues = fit_to_unit(mouth_cues_for(audio, 24000))
                shifted: list[list[int]] = []
                for t, level in cues:
                    at = max(t + self._cue_offset_ms, self._cue_last_ms)  # a closing cue may run a window past its audio
                    if shifted and shifted[-1][0] == at:
                        shifted[-1][1] = level
                    else:
                        shifted.append([at, level])
                arguments: dict[str, object] = {"cues": json.dumps(shifted)}
                if self._cue_sent:
                    arguments["append"] = True
                try:
                    self._server.call_device_tool(
                        "self.face.mouth_cues", arguments, timeout=2.0, device_id=self._device_id
                    )
                except Exception as exc:  # old firmware, muted, locked or a slow unit: the mouth follows the loudness
                    LOG.debug("StackChan mouth cues not sent: %s", type(exc).__name__)
                    if not isinstance(exc, TimeoutError):
                        self.mouth_cues_on = False
                        self._cue_off = True
                    return
                self._cue_sent += 1
                self._cue_last_ms = shifted[-1][0]
                self._cue_offset_ms += span_ms

    async def _send_mouth_cues(self) -> None:
        """The reply's first mouth list, before its first audio frame (the unit starts it with that frame)."""
        deadline = self._clock() + MOUTH_CUE_HOLD_S
        while not self._cue_decided.is_set() and self._clock() < deadline and not self._canceled():
            await self._async_sleep(0.02)
        if not self._cue_decided.is_set() or self._canceled():
            return
        if self._cue_pending:  # a unit that appends: every sentence sends its own list
            self._cue_first_ok = True
            await asyncio.to_thread(self._flush_cues)
            return
        if not self._cue_single:
            return
        with self._lock:
            samples = np.concatenate(self._cue_samples) if self._cue_samples else np.zeros(0, dtype=np.float32)
        cues = fit_to_unit(mouth_cues_for(samples, 24000))
        try:
            await asyncio.to_thread(
                self._server.call_device_tool,
                "self.face.mouth_cues",
                {"cues": json.dumps([list(c) for c in cues])},
                timeout=2.0,
                device_id=self._device_id,
            )
        except Exception as exc:  # old firmware, muted, locked or a slow unit: the mouth follows the loudness
            LOG.debug("StackChan mouth cues not sent: %s", type(exc).__name__)
            if not isinstance(exc, TimeoutError):
                self.mouth_cues_on = False

    def _frame_locked(self, data: npt.NDArray[np.float32]) -> None:
        data = louder_speech(data)  # the one loudness step for every voice (speech/loudness.py)
        if self.mouth_cues_on and self._cue_collecting:
            self._cue_samples.append(data.astype(np.float32))
        self._samples = np.concatenate((self._samples, data.astype(np.float32)))
        while len(self._samples) >= 1440:
            block, self._samples = self._samples[:1440], self._samples[1440:]
            frame = av.AudioFrame.from_ndarray(
                np.clip(block * 32767, -32768, 32767).astype(np.int16).reshape(1, -1),
                format="s16",
                layout="mono",
            )
            frame.sample_rate = 24000
            if self.self_voice is not None:
                self._pcm_frames.append(block.copy())
            self._add_packets_locked(self._encoder.encode(frame))
        self._kick_locked()

    def _hold_speaker(self, count: int) -> None:
        """Hold the unit's speaker until the audio sent so far has played. A refused claim is only logged: the audio is already on its way."""
        if self.speaker is None:
            return
        ttl = max(self._play_until - self._clock(), 0.0) + count * FRAME_S + 0.5
        try:
            if self._lease is None or not self._lease.valid():
                self._lease = self.speaker.claim(self.lease_prio, ttl, "reply")
                if self._lease is None:
                    LOG.debug("StackChan speaker is held by a sound of higher priority")
            else:
                self._lease.renew(ttl)
        except Exception:
            LOG.debug("StackChan speaker lease skipped", exc_info=True)

    def _note_sent(self, count: int) -> None:
        """``count`` frames are being sent now: tell the self-voice guard when each plays (the end of what is already queued on the unit)."""
        if count <= 0:
            return
        self._hold_speaker(count)
        if self.self_voice is None:
            return
        with self._lock:
            blocks, self._pcm_frames = self._pcm_frames[:count], self._pcm_frames[count:]
        start = max(self._clock(), self._play_until)
        try:
            for k, block in enumerate(blocks):
                self.self_voice.played(block, start + k * FRAME_S)
        except Exception:
            LOG.debug("StackChan self-voice reference skipped", exc_info=True)

    def _add_packets_locked(self, packets) -> None:
        made = [bytes(packet) for packet in packets]
        self._frames.extend(made)
        self._added += len(made)
        self._recorded.extend(made)

    def caption(self, text: str, limit: int | None = None) -> None:
        """The sentence whose audio is queued next; the unit shows its exact words when that audio starts. ``limit`` is the row length
        a package asked for (36 for the interpreter); without it a long sentence is cut at 200 characters as always."""
        parts = captions.pieces(text) if limit is None else captions.pieces(text, limit)
        if self.wake_phrases is not None and text:
            try:
                if barge.says_wake_phrase(text, self.wake_phrases()):
                    for part in parts:
                        self._no_barge[part] = barge.no_barge_ms(text)
            except Exception:
                LOG.debug("StackChan wake-phrase check skipped", exc_info=True)
        with self._lock:
            if not text:
                self._cap_open = None
                self._cap_marks.clear()
                self._no_barge.clear()
                self._caption_clear_pending = True
                return
            self._close_caption_locked()
            if parts:
                self._cap_open = (self._added, parts)
                self._cap_marks.append((self._added, parts[0]))
                self._caption_clear_pending = False

    def _close_caption_locked(self) -> None:
        """The open sentence is fully queued: place its later pieces by their share of its characters."""
        if self._cap_open is None:
            return
        start, parts = self._cap_open
        self._cap_open = None
        total = self._added - start
        chars = sum(len(p) for p in parts) or 1
        spent = len(parts[0])
        for part in parts[1:]:
            self._cap_marks.append((start + int(total * spent / chars), part))
            spent += len(part)

    def _caption_args(self, caption: str | None) -> dict[str, object]:
        """The caption of a sentence_start, and no_barge with its length when the sentence says the wake phrase."""
        if not caption:
            return {}
        args: dict[str, object] = {"caption": caption}
        if caption in self._no_barge:
            args["no_barge_ms"] = self._no_barge[caption]
        return args

    def _take_caption_locked(self, frame_index: int) -> str | None:
        """The next caption due at or before this frame (one per send; a late piece goes out on the next frame)."""
        if self._cap_marks and self._cap_marks[0][0] <= frame_index:
            return self._cap_marks.pop(0)[1]
        return None

    def recorded_frames(self) -> list[bytes]:
        """The Opus packets of everything encoded for this reply, as sent to the unit."""
        with self._lock:
            return list(self._recorded)

    def _canceled(self) -> bool:
        return self._aborted.is_set() or (
            self._cancel_event is not None and self._cancel_event.is_set()
        )

    def hold(self) -> None:
        self._held = True
        self._hold_gate.clear()

    def release(self) -> None:
        self._held = False
        self._hold_gate.set()
        with self._lock:
            self._kick_locked()

    def drop(self) -> None:
        self._aborted.set()
        with self._lock:
            self._frames.clear()
            self._samples = np.zeros(0, dtype=np.float32)
            self._pitch_buffer.clear()
            self._cap_open, self._cap_marks = None, []

    def cancel_hub(self) -> None:
        callback = self._spec_cancel_hub
        if callback is not None:
            callback()

    def _kick_locked(self) -> None:
        """Start sending as soon as the lead exists, while the sentence is still synthesizing."""
        if (
            self._sender_future is None
            and len(self._frames) >= self.lead_frames
            and getattr(self._server, "_loop", None) is not None
            and not self._canceled()
        ):
            if self._held:
                return
            self._sender_future = asyncio.run_coroutine_threadsafe(
                self._sender(), self._server._loop
            )

    async def _sender(self) -> None:
        """Send the lead at once, then the rest at real time; catch up a stall in bounded steps.

        One stream carries the whole reply: sentence N+1 is synthesized while N plays, so a
        sentence boundary costs nothing unless synthesis is slower than playback. If the unit's
        cushion ran dry (the producer fell behind), the next frames are held until a small lead
        exists and sent as a burst, instead of trickling to an empty buffer."""
        await self._async_sleep(0)  # allow cancellation before touching queued packets
        while not self._hold_gate.is_set() and not self._canceled():
            await self._async_sleep(STREAM_POLL_S)
        if self._canceled():
            return
        with self._lock:
            lead = self._frames[: self.lead_frames]
            del self._frames[: self.lead_frames]
            lead_caption = self._take_caption_locked(self._popped + len(lead) - 1)
            self._popped += len(lead)
        if not lead or self._canceled():
            return
        first_sentence = self._sentence_start
        self._sentence_start = False
        if first_sentence and self.mouth_cues_on:
            if self._hold_gate.is_set():
                await self._send_mouth_cues()
            if self._canceled():
                return
        if not self._hold_gate.is_set():
            # Keep the encoded packets and caption indices intact while the final words are checked.
            with self._lock:
                self._frames[:0] = lead
                self._popped -= len(lead)
            while not self._hold_gate.is_set() and not self._canceled():
                await self._async_sleep(STREAM_POLL_S)
            if self._canceled():
                return
            return await self._sender()
        began = self._clock()
        self._note_sent(len(lead))
        self._play_until = max(self._clock(), self._play_until) + len(lead) * FRAME_S
        if not self._announced:
            self._announced = True
            if self.on_first_audio is not None:
                try:
                    self.on_first_audio()
                except Exception:
                    LOG.debug("StackChan first-audio hook failed", exc_info=True)
        if self._caption_clear_pending:
            await self._server.send_audio(
                self._device_id, [], sentence_start=True, start=False, stop=False, caption="\u200b"
            )
            self._caption_clear_pending = False
        if first_sentence or lead_caption:
            self._note_sentence_start()
        await self._server.send_audio(
            self._device_id,
            lead,
            sentence_start=True,
            start=first_sentence,
            stop=False,
            prebuffer=len(lead),
            **self._caption_args(lead_caption),
        )
        total = len(lead)
        sent = len(lead)  # since `began`, the last time the schedule was based
        self._note_flight(sent, began)
        deadline = self._clock()
        catching_up = False
        while not self._canceled():
            with self._lock:
                finished = self._finished
                waiting = len(self._frames)
                # Starved: nothing queued and the unit has (almost) nothing left to play. Hold the
                # next frames until REFILL_FRAMES exist (or the reply is complete).
                starved = waiting == 0 and sent - (self._clock() - began) / FRAME_S < 1.0
            if waiting == 0:
                if finished:
                    break
                self._was_starved = self._was_starved or starved
                await self._async_sleep(STREAM_POLL_S)
                deadline = max(deadline, self._clock())  # a stalled producer: no burst after it
                continue
            if self._was_starved and waiting < REFILL_FRAMES and not finished:
                await self._async_sleep(STREAM_POLL_S)
                continue
            if self._was_starved:
                with self._lock:
                    batch = self._frames[:REFILL_FRAMES]
                    del self._frames[:REFILL_FRAMES]
                    batch_caption = self._take_caption_locked(self._popped + len(batch) - 1)
                    self._popped += len(batch)
                self._was_starved = False
                self._refills += 1
                began = self._clock()
                self._note_sent(len(batch))
                self._play_until = max(self._clock(), self._play_until) + len(batch) * FRAME_S
                if batch_caption:
                    self._note_sentence_start()
                await self._server.send_audio(
                    self._device_id,
                    batch,
                    sentence_start=batch_caption is not None,
                    start=False,
                    stop=False,
                    prebuffer=len(batch),
                    **self._caption_args(batch_caption),
                )
                total += len(batch)
                sent = len(batch)
                deadline = self._clock()
                continue
            frame_caption = None
            with self._lock:
                frame = self._frames.pop(0) if self._frames else None
                if frame is not None:
                    frame_caption = self._take_caption_locked(self._popped)
                    self._popped += 1
            if frame is None:
                continue
            deadline += FRAME_S
            now = self._clock()
            behind = (now - deadline) / FRAME_S
            if behind > MAX_BEHIND_FRAMES:
                if not catching_up:
                    catching_up = True
                    self._behind_events += 1
                    LOG.warning(
                        "StackChan playback behind by %d frames (%.0f ms); catching up",
                        int(behind),
                        behind * FRAME_S * 1000,
                    )
                if behind > CATCH_UP_MAX_FRAMES:
                    deadline = now - CATCH_UP_MAX_FRAMES * FRAME_S
                await self._async_sleep(CATCH_UP_GAP_S)
            else:
                catching_up = False
                await self._async_sleep(max(0.0, deadline - now))
            if self._canceled():
                break
            self._lateness.append(max(0.0, self._clock() - deadline))
            if frame_caption:
                self._note_sentence_start()
                await self._server.send_audio(
                    self._device_id,
                    [frame],
                    sentence_start=True,
                    start=False,
                    stop=False,
                    **self._caption_args(frame_caption),
                )
            else:
                await self._server.send_audio(
                    self._device_id, [frame], sentence_start=False, start=False, stop=False
                )
            total += 1
            sent += 1
            self._note_sent(1)
            self._play_until = max(self._play_until, self._clock()) + FRAME_S
            self._note_flight(sent, began)
        self._sent_frames += total

    def _note_sentence_start(self) -> None:
        callback = getattr(self, "on_sentence_start", None)
        if callback is not None:
            try:
                callback()
            except Exception:
                LOG.debug("StackChan sentence-start hook failed", exc_info=True)

    def _note_flight(self, sent: int, began: float) -> None:
        in_flight = sent - (self._clock() - began) / FRAME_S
        self._max_in_flight = max(self._max_in_flight, in_flight)
        if in_flight > IN_FLIGHT_SOFT_CAP:
            self._over_cap += 1

    def _log_sentence_stats(self) -> None:
        late = sorted(self._lateness)
        p95 = late[int(0.95 * (len(late) - 1))] if late else 0.0
        LOG.info(
            "StackChan playback: %d frames, lateness p95 %.0f ms max %.0f ms, behind %d times, "
            "max in flight %.0f, over %d in flight %d times, refilled %d times",
            self._sent_frames,
            p95 * 1000,
            (late[-1] if late else 0.0) * 1000,
            self._behind_events,
            self._max_in_flight,
            IN_FLIGHT_SOFT_CAP,
            self._over_cap,
            self._refills,
        )

    def _reset_sentence(self) -> None:
        self._sender_future = None
        self._finished = False
        self._sent_frames = 0
        self._lateness = []
        self._behind_events = 0
        self._max_in_flight = 0.0
        self._over_cap = 0
        self._was_starved = False
        self._refills = 0

    def _flush_sentence_locked(self) -> None:
        if self._pitch_buffer:
            from maipai_bot_host.speech.pitch import shape_voice

            whole = np.concatenate(self._pitch_buffer)
            self._pitch_buffer = []
            self._frame_locked(shape_voice(whole, 24000, self._pitch_semitones(), self._speech_speed()))
        if len(self._samples):
            padded = np.pad(self._samples, (0, 1440 - len(self._samples)))
            frame = av.AudioFrame.from_ndarray(
                np.clip(padded * 32767, -32768, 32767).astype(np.int16).reshape(1, -1),
                format="s16",
                layout="mono",
            )
            frame.sample_rate = 24000
            self._add_packets_locked(self._encoder.encode(frame))
        self._add_packets_locked(self._encoder.encode(None))
        self._samples = np.zeros(0, dtype=np.float32)
        self._encoder = self._new_encoder()
        self._close_caption_locked()

    def end_sentence(self) -> None:
        """One sentence is fully synthesized. The reply stays one paced stream: flush this
        sentence's encoder tail and let the sender carry on into the next sentence."""
        with self._lock:
            self._flush_sentence_locked()
            if self.mouth_cues_on and self._cue_append_ok():
                self._cue_pending.append(
                    np.concatenate(self._cue_samples) if self._cue_samples else np.zeros(0, dtype=np.float32)
                )
                self._cue_samples = []
            else:
                self._cue_collecting = False
            self._cue_decided.set()
            if self._sender_future is None and self._frames and not self._canceled():
                # A short first sentence: fewer frames than the lead, so nothing has been sent yet.
                self._sender_future = asyncio.run_coroutine_threadsafe(
                    self._sender(), self._server._loop
                )
        if self._cue_pending and not self._held:
            self._flush_cues()

    def stop_playing(self) -> None:
        with self._lock:
            self._flush_sentence_locked()
        self._finish_and_wait()

    def replay_frames(self, frames) -> None:
        """Send already encoded packets again, paced like a reply (nothing is recorded again)."""
        with self._lock:
            self._frames.extend(frames)
            self._added += len(frames)
        self._finish_and_wait()

    def _finish_and_wait(self) -> None:
        with self._lock:
            self._finished = True
            if self._sender_future is None and self._frames and not self._canceled():
                # A short sentence: fewer frames than the lead, so nothing has been sent yet.
                self._sender_future = asyncio.run_coroutine_threadsafe(
                    self._sender(), self._server._loop
                )
            future = self._sender_future
            remaining = len(self._frames)
        try:
            if future is not None:
                try:
                    future.result(timeout=remaining * FRAME_S + 10.0)
                except concurrent.futures.TimeoutError:
                    future.cancel()  # the coroutine must not keep sending in the background
                    raise
            if future is not None:
                self._log_sentence_stats()
        finally:
            with self._lock:
                self._reset_sentence()

    def end(self) -> None:
        # The robot holds up to LEAD_FRAMES of audio when the last frame is sent. Stopping
        # then cut the talking mouth about 1.4 s (four words) early on the 2026-10-19 bench.
        self._sleep(max(0.0, self._play_until - self._clock()) + STOP_TAIL_S)
        asyncio.run_coroutine_threadsafe(
            self._server.stop_audio(self._device_id), self._server._loop
        ).result(timeout=5)

    def flush(self, *, send_stop: bool = True) -> None:
        self._aborted.set()
        with self._lock:
            self._samples = np.zeros(0, dtype=np.float32)
            self._frames.clear()
            self._popped = self._added
            self._cap_open, self._cap_marks = None, []
            self._pitch_buffer = []
            if self._sender_future is not None:
                self._sender_future.cancel()
            self._encoder = self._new_encoder()
        if send_stop:
            return asyncio.run_coroutine_threadsafe(
                self._server.stop_audio(self._device_id), self._server._loop
            )
        return None


def _clock_question(text: str) -> str | None:
    """Recognize plain time and date questions, allowing brief trailing wording."""
    normalized = " ".join(re.sub(r"[^a-z' ]", " ", text.lower()).split())
    for kind, phrases in (
        ("time", ("what time is it", "what's the time", "what is the time")),
        ("date", ("what is the date", "what's today's date", "what is today's date", "what day is it")),
    ):
        if any(normalized == phrase or normalized.startswith(phrase + " ") for phrase in phrases):
            return kind
    return None


def _clock_reply(text: str, wall_clock: Callable[[], float], unit_id: str = "") -> str | None:
    """A short pooled answer from the host's local clock for a recognized question."""
    kind = _clock_question(text)
    if kind is None:
        return None
    now = _local_datetime(wall_clock(), unit_id)
    if kind == "time":
        clock_text = now.strftime("%I:%M %p").lstrip("0")
        return reply_variants.pick("clock_time", time=clock_text)
    return reply_variants.pick(
        "clock_date", weekday=now.strftime("%A"), month=now.strftime("%B"), day=str(now.day)
    )


BUSY_LINE = "I am busy with other requests. One moment."
BUSY_AT = 64  # turns in flight before a new one is told to wait


class StackChanTurnBridge:
    # Turns in flight, for the busy notice (a bridge made without __init__, as some tests do, still counts).
    _inflight = 0
    coach_voice = None  # a bridge made without __init__ (some tests) has the package off
    busy_at = BUSY_AT
    _inflight_lock = threading.Lock()

    nod = None                 # HUM-35: set by the app; a nod through the head gate

    def __init__(
        self,
        server,
        link,
        offline,
        *,
        cache_dir=None,
        stt_factory=SttStreamClient,
        turn_factory=TurnClient,
        tts_factory=TtsPlaybackClient,
        person_attribution=None,
        expression_sink=None,
        live_sink=None,
        uplink_stats=None,
        side_executor=None,
        volume_control=None,
        brightness_control=None,
        head_control=None,
        alarm_control=None,
        gaze_control=None,
        sight_control=None,
        repeat_control=None,
        units=None,
        on_user_words=None,
        on_reply_mood=None,
        clock=time.monotonic,
        wall_clock=time.time,
        speculative_reply: bool = False,
    ) -> None:
        self.server, self.link, self.offline = server, link, offline
        self.speculative_reply = bool(speculative_reply)
        # The light standard's live cue: green while the voice is being sent to the hub.
        self.live_sink = live_sink
        # BOT-SELF-TEST-01: counts of uplink frames and wake detects (never audio).
        self.uplink_stats = uplink_stats
        # "Louder", "volume to 60": answered here, without asking the hub.
        self.volume_control = volume_control
        # Several robots: picks each unit's brain and volume cap by its Device-Id (units.py).
        self.units = units
        # "Brightness 50", "dimmer": answered here too, on the same terms as the volume.
        self.brightness_control = brightness_control
        # "Look left", "nod": answered here too, since the hub's model can only say "I can't".
        self.head_control = head_control
        self.alarm_control = alarm_control
        # Talk games ("play twenty questions", "tell me a riddle"; talk_games.py): started here with a fixed line, then
        # the model plays with the game's rules next to its persona. None means no talk games.
        self.talk_games = None
        # The language coach package's spoken request ("walk me through basic phrases", "quiz me"; maipai_packages/language_coach/voice.py).
        # Set by the host only while the package is switched on; None means those words are an ordinary sentence for the model.
        self.coach_voice = None
        self.talk_fallback = None  # PantryTalk (packages/pantry/talk_fallback.py): riddles and trivia from the library when the model cannot be reached
        # The spoken word "lock" ("bloquear"): locks the unit that heard it (lock_voice.py). None means the word goes to the model.
        self.lock_control = None
        # "What are you looking at?": answered from the head's own reason, never by the hub.
        self.gaze_control = gaze_control
        # "Can you see me?": answered from what the host knows, never "I can't see".
        self.sight_control = sight_control
        # "Say that again", "what did I miss": answered here from memory (repeat.py), no hub call.
        self.repeat_control = repeat_control
        # (kind) -> True when Home described a fresh picture for this question; set by the app.
        self.vision_ask: Callable[[str], bool] | None = None
        # (cue) -> why it did not play, or None: Home's silent body cue on the turn stream (home_cue_moves.py); set by the app.
        self.body_cue: Callable[[object], object] | None = None
        # The lines Home recorded in the companion's voice (a RecordedSet; home_lines.py keeps it fresh); set by the app.
        self.home_lines: object | None = None
        # Why the robot may not hear or say anything ("muted" or "full quiet"), else None.
        self.muted_reason: Callable[[], str | None] = lambda: None
        # Kind words and loving replies earn the heart (reactions.py); both may be None.
        self.on_user_words = on_user_words
        self.on_reply_mood = on_reply_mood
        self.on_turn_end = None
        self._reaction_speaking = False
        self._reaction_ended_at = float("-inf")
        self._reaction_lock = threading.Lock()
        self._reaction_units: set[str] = set()
        # The expression and light sinks make blocking device calls that wait on this very event
        # loop; run inline they froze it until each 5 s timeout (live log 2026-10-20: 5 s to start
        # a turn, 12 s to the first audio frame). One worker keeps their order.
        self._side = side_executor or concurrent.futures.ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="stackchan-side"
        )
        # The ring light has its own worker: a slow light write (5 s timeout) must not hold the
        # face behind it.
        self._light_side = side_executor or concurrent.futures.ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="stackchan-light"
        )
        self._clock = clock
        self._wall_clock = wall_clock
        self.cache_dir = cache_dir
        from maipai_bot_host.speech.fallback_lines import FallbackLines, fallback_dir

        # Pre-rendered "my ears are down" lines, loaded once at start (scripts/render-fallback-lines.sh makes them)
        self.fallback_lines = FallbackLines.load(fallback_dir())
        from maipai_body.bodies.stackchan.speech_backend import HubBackend, LocalBackend

        self.backend = HubBackend(stt_factory, turn_factory, tts_factory)
        self._tts_engine = None
        self._local_speech = self._local_speech_from(units)
        self._caption_rows: dict[str, int] = {}  # a package reply's caption row length per unit, set while the own brain speaks it
        self._own_brain = None  # the local two-way server, made on the first conversation when the brain is own-AI
        if self._local_speech is not None:
            self.backend = LocalBackend(stt_factory, turn_factory, tts_factory)
            from maipai_bot_host.speech.local_speech import LocalSttClient, LocalTtsClient

            from maipai_bot_host.speech.local_speech import builtin_stt_factory, builtin_tts_factory

            stt_url, tts_url, timeout, llm_config = self._local_speech
            stt_engine = None if stt_url else builtin_stt_factory(llm_config)
            tts_engine = None if tts_url else builtin_tts_factory(llm_config)
            self._tts_engine = tts_engine  # the Voice page's sample (browser preview) uses the same loaded engine
            self.stt_factory = lambda _base, _cookie: LocalSttClient(
                stt_url, engine=stt_engine, timeout_s=timeout, wait=lambda: self._wait_level
            )
            self.tts_factory = lambda _base, _cookie, playback: LocalTtsClient(
                tts_url, playback, engine=tts_engine, timeout_s=timeout,
                voice=lambda: (lambda pick: pick if pick is not None else self._unit_voice(getattr(playback, "_device_id", "")))(getattr(playback, "_voice_override", None)),
            )
        self.person_attribution = person_attribution or (lambda: None)
        self.expression_sink = expression_sink
        self.listen_hint = None  # set by the app: called at once when a listen opens
        self._inflight = 0
        self._inflight_lock = threading.Lock()
        self.busy_at = BUSY_AT
        self._captures: dict[str, StackChanAudioCapture] = {}
        self._states: dict[str, str] = {}
        self._aec: dict[str, bool] = {}
        self._stop_audio: dict[str, PlaybackStopAudio] = {}
        # ONE stop-word spotter for the whole host, loaded once (warmed at start when the model is
        # already installed, else on the first reply) and reset, never reloaded, between replies.
        self._stop_shared = None
        self._stop_owner: str | None = None  # the session whose reply the spotter's stream belongs to
        self._stop_lock = threading.Lock()  # one feed at a time into the shared spotter
        self._stop_load_lock = threading.Lock()
        self._stop_unavailable: set[str] = set()  # sessions whose reply found no spotter (retried next reply)
        self._stop_stats: dict[str, StopReplyStats] = {}
        self._stop_reset_pending: set[str] = set()
        self.stop_engine_factory = None  # injectable seam; imports and model load only during playback
        self._speech_ended: dict[str, float] = {}
        self._speaking_since: dict[str, float] = {}
        self._uplink_live = 0
        self._unit_aec = False  # the unit's own report that its echo canceller runs (its hello never says)
        self._uplink_dropped = 0
        self._first_audio_ms: float | None = None
        self._abort_to_silence_ms: float | None = None
        self._abort_started: dict[str, float] = {}
        self._capture_started: dict[str, float] = {}
        self._modes: dict[str, str] = {}
        self._tasks: dict[str, asyncio.Task] = {}
        self._playbacks: dict[str, StackChanAudioPlayback] = {}
        self._cancel_events: dict[str, threading.Event] = {}
        self._settled_sessions: set[str] = set()
        self._last_turn_id: dict[str, object] = {}
        self._cue_hold_s: dict[str, float] = {}
        self._speakers = UnitSpeakers()
        self._self_voice: dict[str, UnitSelfVoice] = {}  # per unit: what it played, to tell its own voice from a person's
        # Voice diagnostics (counts only, never audio or words): frames and bytes per session.
        self._audio_stats: dict[str, list[int]] = {}
        self._popup_dropped = 0
        self._current_session = ""
        self._last_turn_end: dict[str, float] = {}
        self._followup: dict[str, bool] = {}
        self._stray: dict[str, tuple[int, float]] = {}
        self._quiet_idle: set[str] = set()  # sessions the host sent idle after a silent turn
        self.follow_up_s = FOLLOW_UP_S
        self.language = "en"
        self.dropped_utterances = 0
        self._no_answer_feedback_sessions: set[str] = set()
        self._caption_expiry_tasks: dict[str, asyncio.Task] = {}
        # The audio half of the noise gate (steady noise, too little voiced sound). Plumbing tests
        # that feed a synthetic tone as "speech" turn it off; the words check stays on.
        self.audio_noise_gate = True
        self._wait_level = "normal"  # "Wait after you stop talking", read per turn
        # The selected voice record's pitch_semitones (-12 to 12); 0 changes nothing.
        self.pitch_semitones = lambda: 0.0
        self._breaker = ErrorLineBreaker(clock=clock)
        self._quiet_streak = 0
        # Called just before the plain apology is spoken (the error earcon, sounds.py); may be None.
        self.on_error_line = None
        # Streaming: seconds without a first sentence before the thinking cue is shown again and
        # on_slow_reply (a filler-sound hook, None until one exists) is called, once per turn.
        self.filler_after_s = FILLER_AFTER_S
        self.on_slow_reply = None
        # The unit's host-side preferences by Device-Id (unit_prefs.py): emotion faces, overlays, the
        # "While it thinks" choice and its wait. None means every default.
        self.prefs_for: Callable[[str], dict] | None = None
        # Shows overlays asked for by reply tags (overlays.py); None leaves them out.
        self.overlay_director = None
        # Plays the "While it thinks" sound when no first audio arrives in time (fillers.py); None: no sound.
        self.filler_player = None
        # True while something outranks decoration (sleep, the low-battery tired look): no overlay starts.
        self.decoration_blocked: Callable[[], bool] = lambda: False
        # The command bus (command_bus.py): when set, every decoration a reply asks for (overlay, scene, sound, light) goes through
        # its permission, gate, priority and rate checks. None leaves the older direct overlay path.
        self.command_bus = None
        # Whether a child is present and whether a remote cue holds this unit, by Device-Id; Home and the remote page fill them in.
        self._child_until: dict[str, float] = {}
        self.child_present: Callable[[str], bool] = self.child_present_for
        self.remote_active: Callable[[str], bool] = lambda _device_id: False
        # Two-way voice with Home (duplex_voice.py, capability duplex_voice): whether this unit uses it (the app fills it from the
        # setting and the brain choice), the open conversations by session, and the time before which a Home that has it off is not asked.
        self._duplex: dict[str, Any] = {}
        # Home's spoken body commands other than volume (look, turn, ...): payload -> None; None leaves them out.
        self.home_command: Callable[[dict], None] | None = None

    def note_child_present(self, device_id: str, present: bool, seconds: float = 300.0) -> None:
        """Home (or a person on the settings page) says a child is, or is no longer, near this unit."""
        from maipai_bot_host import child_gate

        child_gate.note(device_id, present, seconds)  # packages that must not act near a child read the same note
        if present:
            self._child_until[device_id] = self._clock() + max(1.0, float(seconds))
        else:
            self._child_until.pop(device_id, None)

    def child_present_for(self, device_id: str) -> bool:
        return self._child_until.get(device_id, 0.0) > self._clock()

    async def on_audio(self, session_id: str, data: bytes) -> None:
        stats = self._audio_stats.setdefault(session_id, [0, 0])
        stats[0] += 1
        stats[1] += len(data)
        if stats[0] == 1:
            LOG.info(
                "StackChan voice: first audio frame (%d bytes) for session %s",
                len(data),
                session_id[:8],
            )
        capture = self._captures.get(session_id)
        self._record_uplink(len(data), getattr(capture, "peak", 0.0))
        now = self._clock()
        if capture is None and self._states.get(session_id, "idle") == "idle":
            if await self._listen_from_stray_audio(session_id, now):
                return
        if self._states.get(session_id) == "speaking":
            stats = self._stop_stats.get(session_id)
            if stats is not None:
                stats.packets += 1
            if not (self._aec.get(session_id, False) or self._unit_aec):
                self._uplink_dropped += 1
                if self._uplink_dropped == 1 or self._uplink_dropped % 500 == 0:
                    LOG.info(
                        "StackChan voice: no stop-word spotting while speaking (the unit did not "
                        "report echo cancellation); %d packets dropped so far",
                        self._uplink_dropped,
                    )
                return
            self._uplink_live += 1
            if self._uplink_live == 1 or self._uplink_live % 500 == 0:
                LOG.info(
                    "StackChan voice: stop-word spotting on %d speaking-time packets so far",
                    self._uplink_live,
                )
            phrase = await self._spot_stop_word(session_id, data)
            if phrase:
                LOG.info("stop word heard: %s", phrase)
                if stats is not None:
                    stats.hit = phrase
                device_id = self._device_for_session(session_id)
                self._quiet_idle.add(session_id)
                self._cancel_turn(session_id, send_stop=True)
                if device_id:
                    await self._go_idle(device_id)
            # AEC-cleaned playback audio is private to this spotter. Never enqueue it for STT.
            return
        elif now - self._speech_ended.get(session_id, float("-inf")) < (
            0.18 if self._aec.get(session_id, False) and not self._duplex_alive(session_id) else ECHO_COOLDOWN_S
        ):
            self._uplink_dropped += 1
            return
        # A follow-up listen opens with no tone (the firmware plays it only for a wake word or a
        # tap), so nothing is held back there: the first word of "yes" or "again" is speech.
        if (
            capture is not None
            and not self._followup.get(session_id, False)
            and now - self._capture_started.get(session_id, -1e9) < self._cue_hold_s.get(session_id, POPUP_HOLD_S)
        ):
            self._popup_dropped += 1
            return
        if capture is not None:
            started = self._capture_started.get(session_id, now)
            if self._first_audio_ms is None:
                self._first_audio_ms = max(0.0, (now - started) * 1000)
            try:
                # Decoding and resampling run off the event loop (one frame at a time, in order):
                # inline they delayed the paced send's wake-ups.
                await asyncio.to_thread(capture.feed_opus, data)
                duplex = self._duplex.get(session_id)
                if duplex is not None and duplex.alive:
                    duplex.pump()
            except Exception:
                LOG.exception("StackChan Opus input could not be decoded")

    def _self_voice_for(self, device_id: str | None) -> UnitSelfVoice | None:
        """The unit's own-voice guard (one per unit), or None when the unit is not known."""
        if not device_id:
            return None
        return self._self_voice.setdefault(device_id, UnitSelfVoice())

    def _device_for_session(self, session_id: str) -> str | None:
        return next(
            (d for d, sid in getattr(self.server, "_session_ids", {}).items() if sid == session_id),
            None,
        )

    def _stop_words_on(self, session_id: str) -> bool:
        """The unit's Stop words switch (on unless saved off)."""
        if self.prefs_for is None:
            return True
        return self.prefs_for(self._device_for_session(session_id) or "").get("stop_words") is not False

    def _note_speaking(self, session_id: str) -> None:
        """A reply starts being spoken: stamp the time and open this reply's stop-word counters."""
        now = self._clock()
        self._speaking_since[session_id] = now
        self._stop_stats[session_id] = StopReplyStats(
            reused=self._stop_shared is not None,
            started=now,
            record=bool(os.environ.get(STOP_DEBUG_ENV)),
        )

    def _stop_summary(self, session_id: str) -> None:
        """One log line at the end of a spoken reply (numbers only); with the debug folder set, the clip too."""
        stats = self._stop_stats.pop(session_id, None)
        shared = self._stop_shared
        with self._stop_lock:
            if stats is not None and shared is not None and stats.spotted and self._stop_owner == session_id:
                stats.hypotheses = shared.take_hypotheses()
            if self._stop_owner == session_id:
                self._stop_owner = None  # the next reply starts from a fresh stream
        if stats is None or not self._stop_words_on(session_id):
            return
        speaking_s = max(0.0, self._clock() - stats.started)
        line = stats.line(speaking_s)
        LOG.info("%s", line)
        folder = os.environ.get(STOP_DEBUG_ENV)
        if folder:
            try:
                stats.save_clip(Path(folder).expanduser(), line, speaking_s)
            except OSError as exc:
                LOG.warning("Stop-word debug clip was not saved to %s: %s. Check the folder and its permissions.", folder, exc)

    def _stop_cache_dir(self) -> Path:
        return self.cache_dir or (Path.home() / ".cache" / "maipai-body")

    def _load_stop_detector(self):
        """Build the one shared spotter (blocking; call from a thread). Raises when the model or sherpa-onnx is missing."""
        with self._stop_load_lock:
            if self._stop_shared is not None:
                return self._stop_shared
            started = time.monotonic()
            from maipai_bot_host.speech import kws

            debug = bool(os.environ.get(STOP_DEBUG_ENV))
            if self.stop_engine_factory is not None:
                detector = kws.StopWordsDetector(self.stop_engine_factory())
            else:
                detector = kws.build_stop_detector(self._stop_cache_dir(), probe=debug)
                detector.warm()
            self._stop_shared = detector
            LOG.info(
                "StackChan voice: stop-word spotter loaded and warmed in %.2f s; one instance serves every reply",
                time.monotonic() - started,
            )
            if debug:
                LOG.warning(
                    "%s is set: the last %d speaking-time uplink clips are saved to %s. This records microphone audio; it is for debugging only.",
                    STOP_DEBUG_ENV,
                    STOP_DEBUG_KEEP,
                    os.environ.get(STOP_DEBUG_ENV),
                )
            return detector

    def warm_stop_words(self, wanted: Callable[[], bool] | None = None) -> bool:
        """Load and warm the shared spotter before the first reply (blocking; run it in a thread at host start).

        Does nothing, and imports nothing, when no unit wants Stop words or the pinned model is not already on
        disk (a Home or custom-brain host that never ran the Mini AI setup): it never downloads, so the first
        reply still falls back to the lazy load and its plain warning.
        """
        if self._stop_shared is not None:
            return True
        if wanted is not None and not wanted():
            return False
        if self.stop_engine_factory is None and not (self._stop_cache_dir() / "kws").is_dir():
            return False
        try:
            if self.stop_engine_factory is None:
                from maipai_bot_host.speech.kws import stop_model_ready

                if not stop_model_ready(self._stop_cache_dir()):
                    return False
            self._load_stop_detector()
        except Exception as exc:
            LOG.info("Stop-word spotter was not warmed at start (%s); it loads on the first reply instead.", exc)
            return False
        return True

    async def _spot_stop_word(self, session_id: str, data: bytes) -> str | None:
        if not self._stop_words_on(session_id):
            return None
        if session_id in self._stop_unavailable:
            return None
        stats = self._stop_stats.get(session_id)
        detector = self._stop_shared
        if detector is None:
            try:
                detector = await asyncio.to_thread(self._load_stop_detector)
            except Exception as exc:
                from maipai_bot_host import model_assets
                if "sherpa-onnx is not installed" in str(exc):
                    fix = "Install host extra kws and retry."
                elif isinstance(exc, model_assets.AssetUnavailable) and getattr(model_assets, "_hub_fetcher", None) is None:
                    fix = "Finish the Mini AI setup on the AI page to download the stop-word model."
                else:
                    fix = "Pair with MaiPai Home and sync the pinned keyword model, then retry."
                LOG.warning("Stop word spotting is unavailable: %s. %s", exc, fix)
                self._stop_unavailable.add(session_id)
                if stats is not None:
                    stats.unavailable = True
                return None
        audio = self._stop_audio.get(session_id)
        if audio is None:
            audio = self._stop_audio[session_id] = PlaybackStopAudio(stats)
        audio._stats = stats  # the audio decoder outlives a reply; the numbers belong to this reply
        if stats is not None:
            stats.spotted += 1

        def feed() -> str | None:
            with self._stop_lock:
                if self._stop_owner != session_id:
                    # A new reply (or another unit): fresh stream state on the same loaded spotter.
                    detector.reset()
                    self._stop_owner = session_id
                if session_id in self._stop_reset_pending:
                    self._stop_reset_pending.discard(session_id)
                    audio.sentence_start()
                    detector.reset()
                return audio.feed(data, detector)

        return await asyncio.to_thread(feed)

    def note_unit_aec(self, on: bool) -> None:
        """The unit reports its own echo cancellation state (trace and wake reports)."""
        self._unit_aec = bool(on)

    def session_features(self, session_id: str, features: object) -> None:
        """Carry the unit hello AEC capability into this voice session."""
        if isinstance(features, dict) and isinstance(features.get("aec"), bool):
            self._aec[session_id] = features["aec"]

    async def _listen_from_stray_audio(self, session_id: str, now: float) -> bool:
        """Audio is arriving with no listen start: after a turn, begin the listen from the audio."""
        if session_id in self._quiet_idle:
            # The host just told the unit to go idle after a silent turn; audio still in flight
            # is not a new turn. A real listen start (or a wake) clears this.
            return False
        count, last = self._stray.get(session_id, (0, float("-inf")))
        count = count + 1 if now - last <= STRAY_GAP_S else 1
        self._stray[session_id] = (count, now)
        if count < STRAY_FRAMES_TO_LISTEN:
            return False
        if now - self._last_turn_end.get(session_id, float("-inf")) > STRAY_WINDOW_S:
            return False
        device_id = next(
            (
                device
                for device, sid in getattr(self.server, "_session_ids", {}).items()
                if sid == session_id
            ),
            None,
        )
        if device_id is None:
            return False
        self._stray.pop(session_id, None)
        LOG.info(
            "StackChan voice: audio is arriving with no listen start; starting the turn from it "
            "(session %s)",
            session_id[:8],
        )
        await self.listen(session_id, device_id, "start", mode="auto")
        return True

    async def listen(
        self, session_id: str, device_id: str, state: str, *, mode="auto", aec=None, turn_id=None, cue_ms=None
    ) -> None:
        if state in {"start", "detect"}:
            # LG03: the unit says how long its own cue tone still plays; drop only that (old firmware: 0.3 s).
            if isinstance(cue_ms, (int, float)) and not isinstance(cue_ms, bool):
                self._cue_hold_s[session_id] = min(max(float(cue_ms), 0.0) / 1000.0, 0.6)
            else:
                self._cue_hold_s.pop(session_id, None)
        if state in {"start", "detect"} and turn_id is not None:
            # U70-1: the unit numbers each listen; a second start with the same number is a duplicate, not a new turn.
            if self._last_turn_id.get(session_id) == turn_id:
                LOG.info("StackChan voice: duplicate listen start (turn %s) ignored", turn_id)
                return
            self._last_turn_id[session_id] = turn_id
        if aec is not None:
            self._aec[session_id] = bool(aec)
        if state in {"start", "detect"} and self.listen_hint is not None:
            try:
                self.listen_hint()  # before anything else: no head move may start once the unit is listening
            except Exception:
                LOG.debug("StackChan listen hint failed", exc_info=True)
        LOG.info("StackChan voice: listen %s (mode %s) for session %s", state, mode, session_id[:8])
        if state in {"start", "detect"}:
            silent = self.muted_reason()
            if silent is not None:
                LOG.info("StackChan voice: no turn, the robot is %s", silent)
                await self._go_idle(device_id)
                return
        if state == "start" and self._clock() - self._reaction_ended_at < REACTION_LISTEN_S:
            LOG.info("StackChan voice: no follow-up listen after a line it said on its own")
            self._quiet_idle.add(session_id)
            await self._go_idle(device_id)
            return
        if state == "detect":
            self._record_uplink(0, 0.0, detect=True)
        if state in {"start", "detect"}:
            self._quiet_idle.discard(session_id)
            self._audio_stats[session_id] = [0, 0]
            self._followup[session_id] = (
                state == "start"
                and self._clock() - self._last_turn_end.get(session_id, float("-inf"))
                < FOLLOW_UP_AFTER_S
            )
            duplex = self._duplex.get(session_id)
            if duplex is not None and duplex.alive and self._duplex_wanted(device_id):
                # The same conversation with Home goes on: the unit's microphone is open again, nothing is cut here.
                # A wake word heard while the reply plays (detect) is the unit's own barge-in: the reply stops at the unit.
                if state == "detect":
                    duplex.flush(0)
                duplex.listening()
                self._capture_started[session_id] = self._clock()
                return
            self._cancel_turn(session_id, send_stop=True)
            capture = StackChanAudioCapture()
            capture.self_voice = self._self_voice_for(self._device_for_session(session_id))
            self._captures[session_id] = capture
            self._states[session_id] = "listening"
            self._modes[session_id] = mode if mode in {"auto", "manual", "realtime"} else "auto"
            self._capture_started[session_id] = self._clock()
            if self._followup[session_id]:
                capture.follow_up_window()
            task = asyncio.create_task(self._run_duplex(session_id, device_id, capture))
            self._tasks[session_id] = task
        elif state == "stop":
            capture = self._captures.get(session_id)
            duplex = self._duplex.get(session_id)
            if capture and not (duplex is not None and duplex.alive):  # Home hears the silence itself on a two-way call
                capture.close()
        elif state == "abort":
            self.abort(session_id)

    def on_unit_listen_ended(self, device_id: str, why: str, flags: str = "") -> bool:
        """U70-2: the unit ended a listen itself. Why `no_audio` (no frame reached the host) ends the turn at once and says so,
        instead of waiting 3.5 s and calling it `no_speech`. Returns True when a turn was ended."""
        if why != "no_audio":
            return False
        session_id = next((sid for dev, sid in getattr(self.server, "_session_ids", {}).items() if dev == device_id), None)
        if session_id is None or session_id not in self._captures:
            return False
        LOG.warning(
            "StackChan voice: the unit ended the listen with no audio (%s). The microphone path may not have reopened after playback.",
            flags or "no flags",
        )
        self._cancel_turn(session_id, send_stop=False)
        return True

    def abort(self, session_id: str) -> None:
        self._cancel_turn(session_id, send_stop=True)

    def _cancel_turn(self, session_id: str, *, send_stop: bool) -> None:
        capture = self._captures.pop(session_id, None)
        if capture:
            capture.abort()
        cancel = self._cancel_events.get(session_id)
        if cancel:
            cancel.set()
        playback = self._playbacks.get(session_id)
        flushed = bool(playback)
        if playback:
            stopped_at = self._clock()
            try:
                stop_future = playback.flush(send_stop=send_stop)
            except TypeError:
                stop_future = playback.flush()
            if send_stop and stop_future is not None:
                stop_future.add_done_callback(
                    lambda _future: setattr(
                        self, "_abort_to_silence_ms", max(0.0, (self._clock() - stopped_at) * 1000)
                    )
                )
            elif send_stop:
                self._abort_to_silence_ms = 0.0
        task = self._tasks.pop(session_id, None)
        if task:
            task.cancel()
        self._states[session_id] = "idle"
        self._stop_summary(session_id)
        self._stop_audio.pop(session_id, None)
        self._stop_unavailable.discard(session_id)
        self._stop_reset_pending.discard(session_id)
        self._speaking_since.pop(session_id, None)
        if flushed:
            # Only a real playback leaves an echo tail to ignore; stamping on every listen start
            # dropped the first 180 ms of each utterance.
            self._speech_ended[session_id] = self._clock()
        self._settled_sessions.add(session_id)
        self._emit_expression("settle")

    @property
    def latency_counters(self) -> dict[str, float | None]:
        return {
            "abort_to_silence_ms": self._abort_to_silence_ms,
            "first_audio_ms": self._first_audio_ms,
        }

    def nod_on_hold(self, loop):
        """HUM-35: the person paused mid-thought, so nod while listening: at least 4 s apart, at most 3 per utterance.

        Returns the speech client's ``on_hold`` callback; it is called on the client's thread."""
        nodded: list[float] = []

        def on_hold() -> None:
            now = self._clock()
            if self.nod is None or len(nodded) >= HOLD_NODS or (nodded and now - nodded[-1] < HOLD_NOD_GAP_S):
                return
            nodded.append(now)
            loop.call_soon_threadsafe(self.nod)

        return on_hold

    def _record_uplink(self, nbytes: int, peak: float, *, detect: bool = False) -> None:
        if self.uplink_stats is None:
            return
        try:
            if detect:
                self.uplink_stats.record_detect()
            else:
                self.uplink_stats.record_frame(nbytes, peak)
        except Exception:  # a counter must never break the voice path
            LOG.warning("StackChan uplink counter failed", exc_info=True)

    live_sink_for = None  # optional: (active, unit) -> None, the live cue of the unit that is listening (set by the host for several units)

    def _set_live(self, active: bool) -> None:
        if self.live_sink is None:
            return
        from maipai_body.bodies.stackchan.xiaozhi.server import ACTIVE_UNIT

        unit = ACTIVE_UNIT.get()
        if active:
            self._live_unit = unit
        elif unit is None:
            unit = getattr(self, "_live_unit", None)  # the end of a turn can run outside its unit's scope: end the cue on the unit that raised it
        self._light_side.submit(self._run_live_sink, active, unit)

    def _run_live_sink(self, active: bool, unit: str | None = None) -> None:
        try:
            if self.live_sink_for is not None:
                self.live_sink_for(active, unit)
            else:
                self.live_sink(active)
        except Exception:  # a light must never break the voice path
            LOG.warning("StackChan live cue failed", exc_info=True)

    def _emit_expression(self, state: str, *, mood: str | None = None) -> None:
        if self.expression_sink is None:
            return
        import contextvars

        # The side worker is another thread: carry the talking unit with the event, so the face goes only to the unit that asked.
        if state == "listening" and self.listen_hint is not None:
            try:
                self.listen_hint()  # at once: the sink below runs a moment later on the side worker
            except Exception:
                LOG.debug("StackChan listen hint failed", exc_info=True)
        self._side.submit(contextvars.copy_context().run, self._run_expression_sink, state, mood)


    @staticmethod
    def _log_wait(wait) -> None:
        LOG.info(
            "StackChan voice: turn clock: waited %.1f s for the reply (first sound %s, %d thinking cues, %s)",
            wait.total_s,
            "none" if wait.first_sound_s is None else f"{wait.first_sound_s:.1f} s",
            wait.thought,
            "gave up" if wait.gave_up else "answered",
        )

    def _run_expression_sink(self, state: str, mood: str | None) -> None:
        from maipai_bot_host.hal.errors import BodyLost

        try:
            self.expression_sink(state, mood=mood)
        except (BodyLost, ConnectionError) as exc:  # the unit left in the middle of the turn: not a program error
            LOG.info("StackChan expression event skipped, the unit disconnected: %s", str(exc)[:120])
        except Exception:  # a failed face or head move never fails the answer
            LOG.warning("StackChan expression event failed", exc_info=True)

    def close(self) -> None:
        """Stop the side-effect worker; pending face and light updates are dropped."""
        for task in tuple(self._caption_expiry_tasks.values()):
            task.cancel()
        self._caption_expiry_tasks.clear()
        self._side.shutdown(wait=False, cancel_futures=True)
        self._light_side.shutdown(wait=False, cancel_futures=True)

    def _speaker_evidence(self, stt_result) -> dict | None:
        try:
            # Keep compatibility with the original zero-argument injection,
            # while allowing a provider to inspect a hub STT result.
            try:
                signature = inspect.signature(self.person_attribution)
                takes_result = bool(signature.parameters)
            except (TypeError, ValueError):
                takes_result = True
            attribution = (
                self.person_attribution(stt_result) if takes_result else self.person_attribution()
            )
        except Exception:
            LOG.warning("StackChan person attribution failed", exc_info=True)
            return None
        if not attribution:
            return None
        if isinstance(attribution, dict):
            person_id = attribution.get("person_id") or attribution.get("person")
            confidence = attribution.get("confidence")
            basis = attribution.get("basis", "voice")
            level = attribution.get("level", confidence)
        else:
            person_id = getattr(attribution, "person_id", None)
            confidence = getattr(attribution, "confidence", None)
            basis = getattr(attribution, "basis", "voice")
            level = getattr(attribution, "level", confidence)
        if not person_id:
            return None
        # The household evidence contract permits only a calibrated confirmed
        # match to establish voice identity. Keep legacy numeric providers
        # behind the documented starting threshold until they return a level.
        if level == "tentative" or level == "unknown":
            return None
        if level != "confirmed" and (not isinstance(confidence, (int, float)) or confidence < 0.6):
            return None
        if basis != "voice":
            return None
        # SPEAK-02: the one strict spec-shape builder. A numeric legacy
        # confidence that cleared the bar above is a `confirmed` match.
        if level != "confirmed":
            level = "confirmed"
        try:
            return speaker_evidence(person_id, basis, level)
        except SpeakerEvidenceError:
            LOG.warning("StackChan attribution dropped: malformed person id %r", person_id)
            return None

    # The three client factories live on the backend; the older names stay (tests and callers replace them).
    @property
    def stt_factory(self):
        return self.backend.stt_factory

    @stt_factory.setter
    def stt_factory(self, value) -> None:
        self.backend.stt_factory = value

    @property
    def turn_factory(self):
        return self.backend.turn_factory

    @turn_factory.setter
    def turn_factory(self, value) -> None:
        self.backend.turn_factory = value

    @property
    def tts_factory(self):
        return self.backend.tts_factory

    @tts_factory.setter
    def tts_factory(self, value) -> None:
        self.backend.tts_factory = value

    @staticmethod
    def _local_speech_from(units):
        """(stt_url, tts_url, timeout, llm) when robot.toml sets a model and the brain is not Home:
        the host then runs with no Home. A missing speech address means the built-in engine."""
        base = getattr(units, "base", None)
        llm = getattr(base, "llm", None)
        if llm is None or getattr(base, "brain", "llm") == "home":
            return None
        if llm.url:
            return llm.stt_url or None, llm.tts_url or None, float(llm.timeout_seconds), llm
        return None

    def _noise_level(self, device_id: str) -> str:
        from maipai_bot_host.speech.noise_gate import level_from

        store = getattr(self.units, "store", None)
        return level_from(store.get(device_id).get("ignore_noise") if store is not None else None)

    def _gate_result(self, result, device_id: str):
        """Drop what is not a person talking to the robot; every drop is logged with its reason."""
        from maipai_bot_host.speech.noise_gate import check_audio, check_text

        if result.kind != "final":
            return result
        level = self._noise_level(device_id)
        verdict = None
        audio = getattr(result, "audio", None)
        if self.audio_noise_gate and audio is not None and len(audio):
            verdict = check_audio(audio, level)
        if verdict is not None and not verdict.keep and (result.text or "").strip():
            # A one-word command ("dance", "stop") is too short for the audio test: when the words
            # are clean and name a local command, the words decide.
            if (
                check_text(result.text or "", self.language).keep
                and self._route_of(result.text or "", "speech", device_id)[0] == "local command"
            ):
                LOG.info(
                    "StackChan voice: kept a short local command the audio test would drop (%s)",
                    verdict.reason,
                )
                return result
        if verdict is None or verdict.keep:
            verdict = check_text(result.text or "", self.language)
        if verdict.keep:
            return result
        self.dropped_utterances += 1
        capture = getattr(self, "_active_capture", None)
        LOG.info(
            "StackChan voice: dropped an utterance (%s); noise level %s, %d characters, "
            "voiced %.2f s, rms %.3f, peak %.2f",
            verdict.reason,
            level,
            len(result.text or ""),
            getattr(result, "speech_s", 0.0) or 0.0,
            getattr(capture, "rms", 0.0) if capture else 0.0,
            getattr(capture, "peak", 0.0) if capture else 0.0,
        )
        from maipai_bot_host.speech.stt_stream import SttStreamResult

        dropped = SttStreamResult(kind="no_speech")
        dropped.no_answer_reason = "dropped_quiet" if verdict.reason and ("quiet" in verdict.reason or "steady" in verdict.reason) else "dropped_short"
        dropped.speech_s = getattr(result, "speech_s", None)
        dropped.audio = audio
        return dropped


    def _route_of(self, text: str, outcome: str, device_id: str = "") -> tuple[str, str]:
        """Where this utterance goes: a local command (and which), or the chat model."""
        if outcome != "speech":
            return "none", f"classified {outcome}"
        if _clock_question(text):
            return "local command", "host clock answers the question"
        predicate = getattr(self, "_is_plain_chat", None)
        if predicate is None:
            from maipai_body.bodies.stackchan import brightness as bright
            from maipai_body.bodies.stackchan.head_commands import parse_head_command
            from maipai_body.bodies.stackchan.stop_phrases import is_stop_phrase
            from maipai_body.bodies.stackchan.volume import parse_volume_command
            plain = not is_stop_phrase(text) and not (
                parse_volume_command(text) if getattr(self, "volume_control", None) is not None else None
            ) and not (
                bright.parse_brightness_command(text) if getattr(self, "brightness_control", None) is not None else None
            ) and not (
                parse_head_command(text) if getattr(self, "head_control", None) is not None else None
            )
            return ("chat", "no local command wording; the model answers") if plain else ("local command", "fixed command wording found")
        return ("chat", "no local command wording; the model answers") if predicate(text, device_id) else ("local command", "fixed command parser claimed or could not safely check text")

    def _is_plain_chat(self, text: str, device_id: str) -> bool:
        """Return true only when every normal pre-chat command check leaves text to the brain."""
        from maipai_body.bodies.stackchan import brightness as bright
        from maipai_body.bodies.stackchan.head_commands import parse_head_command
        from maipai_body.bodies.stackchan.stop_phrases import is_stop_phrase
        from maipai_body.bodies.stackchan.volume import parse_volume_command
        if not text or is_stop_phrase(text) or _clock_question(text):
            return False
        checks = []
        if self.repeat_control is not None:
            checks.append((lambda: self.repeat_control.parse(text), self.repeat_control))
        if self.lock_control is not None:
            checks.append((lambda: self.lock_control.parse(text), self.lock_control))
        if self.alarm_control is not None:
            checks.append((lambda: self.alarm_control.parse(text), self.alarm_control))
        if self.brightness_control is not None:
            checks.append((lambda: bright.parse_brightness_command(text), None))
        if self.volume_control is not None:
            checks.append((lambda: parse_volume_command(text), None))
        if self.coach_voice is not None:
            checks.append((lambda: self._coach_command(text, device_id), self.coach_voice))
        if self.talk_games is not None:
            checks.append((lambda: self.talk_games.parse(text, device_id), self.talk_games))
        if self.head_control is not None:
            checks.append((lambda: parse_head_command(text), None))
        if self.gaze_control is not None:
            checks.append((lambda: self.gaze_control.answer(text), self.gaze_control))
        if self.sight_control is not None:
            checks.append((lambda: self.sight_control.kind(text), self.sight_control))
        for parse, parser in checks:
            before = dict(getattr(parser, "__dict__", {})) if parser is not None else None
            try:
                if parse() is not None:
                    return False
                if parser is not None and before != getattr(parser, "__dict__", {}):
                    return False
            except Exception:
                return False
        return True

    def _coach_command(self, text: str, device_id: str):
        """The language coach's spoken request in ``text``, or None. None while the package is off, and while a talk game runs on this unit
        (then "quiz me" belongs to the game)."""
        voice = self.coach_voice
        if voice is None or not text:
            return None
        games = getattr(self, "talk_games", None)
        if games is not None and games.state(device_id) is not None:
            return None
        try:
            return voice.parse(text)
        except Exception:
            LOG.debug("StackChan voice: the coach request check failed", exc_info=True)
            return None


    def _warm_own_model(self, device_id: str) -> None:
        """Heat an own model while the person is still talking; other brains are left alone."""
        try:
            if self.units is None or not self.units.has_own_llm(device_id):
                return
            warm = getattr(getattr(self.units.turn_for(device_id), "_brain", None), "warm", None)
            if callable(warm):
                warm()
        except Exception:
            LOG.debug("StackChan voice: model warm-up skipped", exc_info=True)

    def _turn_for(self, device_id: str, base, cookie):
        """This unit's turn client: its own model when it chose one, else the Home turn client."""
        if self.units is not None and self.units.has_own_llm(device_id):
            return self.units.turn_for(device_id)
        return self.backend.turn(base, cookie)

    def _unit_pitch(self, device_id: str) -> float:
        """The voice record's offset plus this unit's own pitch setting."""
        own = self.units.speech_pitch_for(device_id) if self.units is not None else 0.0
        return float(self.pitch_semitones()) + own

    def _unit_speed(self, device_id: str) -> float:
        return self.units.speech_speed_for(device_id) if self.units is not None else 1.0

    def _unit_voice(self, device_id: str) -> str:
        """The voice this unit picked on the settings page ("" is the default voice)."""
        return self.units.speech_voice_for(device_id) if self.units is not None and device_id else ""

    def _volume_cap(self, device_id: str) -> int | None:
        return self.units.volume_cap_for(device_id) if self.units is not None else None

    def _duplex_alive(self, session_id: str) -> bool:
        """True while a two-way conversation runs. The unit's echo cancel is not proven to work while it speaks (its reference
        channel was empty on build 13523, docs/design/stop-words.md), so the longer guard after a reply stays for these."""
        conversation = self._duplex.get(session_id)
        return conversation is not None and conversation.alive

    def _duplex_wanted(self, device_id: str) -> bool:
        """Every unit talks over the two-way socket: Home's for a Home brain, the local server's (`own_brain.py`) for its own AI."""
        return True

    def _new_playback(self, device_id: str, cancel_event: threading.Event) -> StackChanAudioPlayback:
        try:
            playback = StackChanAudioPlayback(
                self.server,
                device_id,
                clock=self._clock,
                pitch_semitones=lambda d=device_id: self._unit_pitch(d),
                speech_speed=lambda d=device_id: self._unit_speed(d),
            )
        except TypeError:  # a stand-in playback that takes only the server and the unit
            playback = StackChanAudioPlayback(self.server, device_id)
        playback._cancel_event = cancel_event
        playback.self_voice = self._self_voice_for(device_id)
        playback.speaker = self._speakers.for_device(device_id)
        return playback

    async def _run_duplex(self, session_id: str, device_id: str, capture: StackChanAudioCapture) -> None:
        """One conversation over the two-way voice socket: Home's, or this host's own local server for an own-AI unit."""
        with self._inflight_lock:
            self._inflight += 1
            busy = self._inflight > self.busy_at
        try:
            if busy:
                self._say_busy(session_id, device_id)
            await self._run_conversation(session_id, device_id, capture)
        finally:
            with self._inflight_lock:
                self._inflight -= 1

    def _say_busy(self, session_id: str, device_id: str | None = None) -> None:
        """Many robots are asking at once: this one waits its turn for a worker, and the unit is told so in plain words (its caption and
        error tone) instead of staying silent."""
        playback = self._playbacks.get(session_id)
        if playback is None and device_id is not None:
            playback = self._new_playback(device_id, threading.Event())
        LOG.info("StackChan voice: %d conversations at once; this one waits for a free worker", self._inflight)
        if self.on_error_line is not None:
            try:
                self.on_error_line()
            except Exception:
                LOG.debug("StackChan busy earcon failed", exc_info=True)
        if playback is not None:
            self._caption(playback, BUSY_LINE)

    async def _run_conversation(self, session_id: str, device_id: str, capture: StackChanAudioCapture) -> None:
        from maipai_bot_host.speech import duplex as shared

        from maipai_body.bodies.stackchan.duplex_voice import ENDPOINT, StackChanDuplex
        from maipai_body.bodies.stackchan.xiaozhi.server import ACTIVE_UNIT

        ACTIVE_UNIT.set(device_id)  # this conversation is its own task: calls that name no unit go to the talking unit, workers included
        from maipai_body.bodies.stackchan.stop_phrases import is_stop_phrase

        hub = self.link.hub_client
        pairing = self.link.pairing_store.load()
        own = self._local_speech is not None
        if own:  # no Home: the two-way socket is the local server's, on this host only
            from maipai_body.bodies.stackchan.own_brain import OwnBrain

            if self._own_brain is None:
                self._own_brain = OwnBrain(self)
            base, own_cookie = await self._own_brain.endpoint()
            asyncio.get_running_loop().run_in_executor(None, self._warm_own_model, device_id)  # heat the model as the listen opens
        else:
            base = getattr(hub, "active_base_url", None) or (pairing.base_url if pairing else None)
        first = [True]

        def sign_in() -> str:
            if not first[0]:  # the second call comes after Home refused the cookie: redeem the device token again
                hub.refresh()
            first[0] = False
            if own:
                return own_cookie
            cookie = hub.session_cookie
            if not cookie:
                raise shared.DuplexFault("this unit has no Home session; pair it with Home, then try again")
            return cookie

        cancel_event = threading.Event()
        self._cancel_events[session_id] = cancel_event
        if not base:
            LOG.info("StackChan voice: no Home address for two-way voice; saying so")
            await self._home_unreachable(session_id, device_id, capture, cancel_event)
            return
        client = shared.DuplexClient(base, sign_in, endpoint=ENDPOINT, device=device_id)
        conversation = StackChanDuplex(
            self,
            session_id,
            device_id,
            capture,
            client,
            make_playback=lambda: self._new_playback(device_id, cancel_event),
            is_stop_phrase=is_stop_phrase,
            clock=self._clock,
        )
        self._duplex[session_id] = conversation
        started_at = self._clock()
        self._emit_expression("listening")
        self._settled_sessions.discard(session_id)
        LOG.info("StackChan voice: two-way conversation with Home started for session %s", session_id[:8])
        fallback = False
        self._set_live(True)  # the live cue is up for as long as the microphone streams to the conversation
        try:
            try:
                reason = await conversation.run()
                LOG.info("StackChan voice: two-way conversation ended (%s) after %.1f s", reason, self._clock() - started_at)
            except shared.DuplexOff as exc:
                LOG.warning("StackChan voice: %s; telling the person Home cannot answer", exc)
                fallback = True
            except shared.DuplexFault as exc:
                LOG.warning("StackChan voice: two-way voice failed (%s)", exc)
                fallback = conversation.client.socket is None and not conversation.reason
        finally:
            self._set_live(False)
            conversation.alive = False
            if self._duplex.get(session_id) is conversation:
                self._duplex.pop(session_id, None)
        if fallback and not capture.closed:
            await self._home_unreachable(session_id, device_id, capture, cancel_event)
            return
        try:
            if conversation.reason != "stop":
                await self._go_idle(device_id)
        finally:
            self._last_turn_end[session_id] = self._clock()
            self._states[session_id] = "idle"
            if session_id not in self._settled_sessions:
                self._emit_expression("settle")
            self._notify(self.on_turn_end, None)
            self._settled_sessions.discard(session_id)
            if self._captures.get(session_id) is capture:
                self._captures.pop(session_id, None)
            capture.release()
            if self._tasks.get(session_id) is asyncio.current_task():
                self._tasks.pop(session_id, None)
            if self._cancel_events.get(session_id) is cancel_event:
                self._cancel_events.pop(session_id, None)

    async def _home_unreachable(self, session_id: str, device_id: str, capture: StackChanAudioCapture, cancel_event) -> None:
        """Home cannot take the two-way call: say one plain line (a line Home recorded in the companion's voice first, then the
        offline clips) and end the turn. Never a second voice path."""
        try:
            playback = self._new_playback(device_id, cancel_event)
            self._emit_expression("thinking")
            await asyncio.to_thread(self._offline_line, playback)
        except Exception:
            LOG.warning("StackChan voice: the line for an unreachable Home could not play", exc_info=True)
        finally:
            await self._go_idle(device_id)
            self._last_turn_end[session_id] = self._clock()
            self._states[session_id] = "idle"
            self._emit_expression("settle")
            self._notify(self.on_turn_end, None)
            if self._captures.get(session_id) is capture:
                self._captures.pop(session_id, None)
            if self._tasks.get(session_id) is asyncio.current_task():
                self._tasks.pop(session_id, None)
            if self._cancel_events.get(session_id) is cancel_event:
                self._cancel_events.pop(session_id, None)




    async def _local_phrase(self, text: str, device_id: str) -> "LocalPhrase | None":
        """A phrase this host answers itself (lock, alarm, brightness, volume, language coach, talk game, head, gaze), run once, in the
        order the turn has always tried them. None when the words are not one of them. Both the old turn and the two-way conversation
        call this, so a phrase has one definition. Words are never logged."""
        if self.lock_control is not None:
            command = self.lock_control.parse(text)
            if command is not None:
                # Only the word "lock". A spoken code is never taken (lock_voice.py).
                line = await asyncio.to_thread(self.lock_control.run, command, device_id)
                LOG.info("StackChan voice: lock command")
                return LocalPhrase(line or None, go_idle=True)
        if self.alarm_control is not None:
            command = self.alarm_control.parse(text)
            if command is not None:
                line = await asyncio.to_thread(self.alarm_control.run, command)
                LOG.info("StackChan voice: alarm command %s (%r)", command.kind, line)
                return LocalPhrase(line or None)
        if self.brightness_control is not None:
            from maipai_body.bodies.stackchan import brightness as bright

            command = bright.parse_brightness_command(text)
            if command is not None:
                before, after = await asyncio.to_thread(self.brightness_control.apply, command)
                LOG.info("StackChan voice: brightness command %s (%d -> %d)", command.kind, before, after)
                return LocalPhrase(bright.confirmation(command, before, after) or None)
        if self.volume_control is not None:
            from maipai_body.bodies.stackchan.volume import confirmation, parse_volume_command

            command = parse_volume_command(text)
            if command is not None:
                cap = self._volume_cap(device_id)
                capped = (cap,) if cap is not None else ()
                before, after = await asyncio.to_thread(self.volume_control.apply, command, *capped)
                LOG.info("StackChan voice: volume command %s (%d -> %d)", command.kind, before, after)
                return LocalPhrase(confirmation(command, before, after) or None)
        coach_command = self._coach_command(text, device_id)
        if coach_command is not None:
            reply = await asyncio.to_thread(self.coach_voice.run, coach_command)
            LOG.info("StackChan voice: language coach %s", coach_command.kind)
            return LocalPhrase(reply or None, row_chars=getattr(reply, "row_chars", captions.ROW_CHARS) if reply else None)
        if self.talk_games is not None:
            command = self.talk_games.parse(text, device_id)
            if command is not None:
                line = await asyncio.to_thread(self.talk_games.run, command, device_id)
                LOG.info("StackChan voice: talk game %s %s", command.kind, command.game or "")
                return LocalPhrase(line or None)
        if self.head_control is not None:
            from maipai_body.bodies.stackchan.head_commands import parse_head_command

            command = parse_head_command(text)
            if command is not None:
                line = await asyncio.to_thread(self.head_control.run, command)
                LOG.info("StackChan voice: head command %s (%r)", command.kind, line)
                # "Dance": the unit opens a follow-up listen after a spoken line, and a listen would hold the dance back, so refuse that
                # one. "Dance", "turn to me" and a game end the turn: the move starts once the turn is over, never during one.
                if command.kind in ("face", "dance", "game"):
                    LOG.info("StackChan voice: face request answered; going idle for the look")
                return LocalPhrase(line or None, go_idle=command.kind in ("face", "dance", "game"), reaction_ended=command.kind == "dance")
        if self.gaze_control is not None:
            gaze_line = self.gaze_control.answer(text)
            if gaze_line:
                LOG.info("StackChan voice: gaze question answered (%r)", gaze_line)
                return LocalPhrase(gaze_line)
        return None

    async def _sight_phrase(self, text: str) -> "LocalPhrase | None":
        """A question about what the unit sees, for the two-way conversation: the robot's own quick look or its host answer is the line
        (the unit knows its camera and its light sensor). When neither answers, Home is asked for one picture and keeps its own reply. Words
        are never logged."""
        control = self.sight_control
        if control is None:
            return None
        kind = control.kind(text)
        if kind == "picture":
            quick_look = getattr(control, "quick_look", None)
            quick = quick_look() if callable(quick_look) else None
            if quick:
                LOG.info("StackChan voice: quick look answered from the robot's own pass")
                return LocalPhrase(quick)
        line = control.answer(text)
        if line:
            LOG.info("StackChan voice: sight question answered (%r)", line)
            return LocalPhrase(line)
        if kind in {"see_me", "picture"} and self.vision_ask is not None:
            described = bool(await asyncio.to_thread(self.vision_ask, kind))
            LOG.info("StackChan voice: sight question (%s): %s", kind, "Home described a picture" if described else "no description")
            if described:
                return LocalPhrase(None, retry=True)  # Home's first reply began without the picture: have it answer again with it
        return None

    def _unit_prefs(self, device_id: str) -> dict:
        try:
            return dict(self.prefs_for(device_id)) if self.prefs_for is not None else {}
        except Exception:
            LOG.debug("StackChan voice: unit preferences unreadable; using defaults", exc_info=True)
            return {}

    def _overlay_cue(self, device_id: str, cue) -> None:
        """Start or end an overlay named in the reply. Privacy and sleep outrank decoration; never raises."""
        director = self.overlay_director
        if director is None or not device_id:
            return
        if cue.kind == "overlay" and (self.muted_reason() is not None or self.decoration_blocked()):
            return

        def run() -> None:
            try:
                if cue.kind == "overlay":
                    director.set(device_id, cue.name, cue.intensity, cue.seconds or reply_tags.DEFAULT_SECONDS)
                else:
                    director.clear(device_id)
            except Exception:
                LOG.debug("StackChan voice: overlay cue failed", exc_info=True)

        self._side.submit(run)

    def show_mood(self, cue_name: str) -> None:
        """Draw a mood on the face now (the settings page's scene Test); ``cue_name`` is an expression cue such as ``happiness``."""
        self._emit_expression("reply_mood", mood=cue_name)

    def _bus_cue(self, device_id: str, cue, budget) -> str | None:
        """Send one decoration cue from the reply through the command bus as the model's request. Returns the mood a scene may set
        (the caller draws it unless the reply named a mood itself). Never raises; the unit calls run off this thread."""
        bus = self.command_bus
        if bus is None or not device_id:
            return None
        from maipai_body.command_bus import Command

        if cue.kind == "overlay":
            command = Command("fx.set", {"name": cue.name, "intensity": cue.intensity, "seconds": cue.seconds or reply_tags.DEFAULT_SECONDS})
        elif cue.kind == "overlay_end":
            command = Command("fx.clear")
        elif cue.kind == "scene":
            command = Command("scene.set", {"name": cue.name})
        elif cue.kind == "scene_off":
            command = Command("scene.clear")
        elif cue.kind == "sound":
            command = Command("sound.play", {"name": cue.name})
        elif cue.kind == "light":
            command = Command("light.look", {"color": cue.name, "seconds": cue.seconds or reply_tags.DEFAULT_LIGHT_S})
        else:
            return None
        deferred: list = []
        try:
            result = bus.send(device_id, command, budget, defer=deferred)
        except Exception:
            LOG.debug("StackChan voice: decoration cue failed", exc_info=True)
            return None

        def run() -> None:
            for execute, device, args in deferred:
                try:
                    execute(device, args)
                except Exception:
                    LOG.debug("StackChan voice: decoration call failed", exc_info=True)

        if deferred:
            self._side.submit(run)
        return result.mood if command.cmd == "scene.set" else None


    def _speaker_person(self, result) -> str | None:
        evidence = self._speaker_evidence(result)
        person = evidence.get("person") if evidence else None
        return person if isinstance(person, str) else None

    def _keep_for_repeat(self, session_id: str, reply: str, playback, result) -> None:
        """Remember this reply (text and the frames sent) for "say that again"; memory only."""
        control = self.repeat_control
        if control is not None and control.muted():
            return
        frames = getattr(playback, "recorded_frames", None)
        if control is None or not control.enabled or not callable(frames):
            return
        try:
            control.record(session_id, reply, frames(), self._speaker_person(result))
        except Exception:
            LOG.warning("StackChan voice: could not keep the reply for repeat", exc_info=True)


    def _repeat_answer(self, text: str, session_id: str, person: str | None = None):
        """What "say that again" or "what did I miss" asks for, answered from the unit's own memory: a RepeatAnswer, or None when the words
        are not a repeat request. A "what did I miss" summary clears the missed list once it is handed out."""
        control = self.repeat_control
        command = control.parse(text) if control is not None else None
        answer = control.answer(command, session_id, person) if command is not None else None
        if answer is None:
            return None
        LOG.info("StackChan voice: repeat command %s answered on the robot (%s)", command.kind, answer.kind)
        if answer.kind == "say" and answer.clear_missed:
            control.missed.clear()
        return answer

    async def _replay(self, session_id: str, playback, answer) -> None:
        from maipai_body.bodies.stackchan.volume import VolumeCommand

        restore = None
        if answer.louder and self.volume_control is not None:
            before, after = await asyncio.to_thread(self.volume_control.apply, VolumeCommand("up"))
            restore = before if after != before else None
        playback.on_first_audio = lambda: self._emit_expression("speaking")
        self._states[session_id] = "speaking"
        self._note_speaking(session_id)
        try:
            await asyncio.to_thread(playback.replay_frames, list(answer.frames))
            await asyncio.to_thread(playback.end)
        finally:
            if restore is not None:
                try:
                    await asyncio.to_thread(
                        self.volume_control.apply, VolumeCommand("set", restore)
                    )
                except Exception:
                    LOG.warning("StackChan voice: could not put the volume back", exc_info=True)
        self._states[session_id] = "listening"
        self._speech_ended[session_id] = self._clock()
        self._breaker.note_speech()
        LOG.info("StackChan voice: last reply replayed (%d packets)", len(answer.frames))

    def _notify(self, hook, value) -> None:
        """Call an optional hook; a hook can never break the voice path."""
        if hook is None:
            return
        try:
            hook(value)
        except Exception:
            LOG.warning("StackChan voice hook failed", exc_info=True)

    def reaction_state(self, device_id: str | None = None) -> tuple[str | None, str]:
        """(unit, why not): the unit a short line would go to and why it cannot be spoken now, "" when it can. ``why`` is "not_connected", "muted" or "busy"
        (a turn is on or a reply is playing); the same checks as ``speak_reaction``."""
        from maipai_body.bodies.stackchan.xiaozhi.server import ACTIVE_UNIT

        sessions = getattr(self.server, "_sessions", None) or {}
        if device_id is None:
            if len(sessions) != 1:
                return None, "not_connected"
            device_id = next(iter(sessions))
        if device_id not in sessions:
            return None, "not_connected"
        token = ACTIVE_UNIT.set(device_id)
        try:
            if self.muted_reason() is not None:
                return device_id, "muted"
        finally:
            ACTIVE_UNIT.reset(token)
        if device_id in self._tasks or self._states.get(device_id) == "speaking" or device_id in self._reaction_units:
            return device_id, "busy"
        return device_id, ""

    def voice_sample_wav(self, text: str, voice: str, device_id: str | None = None, max_seconds: float = 5.0) -> bytes | None:
        """A WAV of ``text`` in ``voice`` with the unit's own speed and pitch, at most ``max_seconds`` long: what the Voice page plays in the browser when
        the robot is off. None when the speech set-up is not the built-in engine (a speech server or Home speaks on its own)."""
        engine_for = self._tts_engine
        if engine_for is None:
            return None
        import io
        import wave

        import numpy as np
        from maipai_bot_host.speech.pitch import shape_voice

        engine = engine_for()
        say = getattr(engine, "synthesize_voice", None)
        if say is None and voice and hasattr(engine, "select_voice"):
            engine.select_voice(voice)  # an engine without a separate sample call (Kokoro, Kitten): every reply sets its voice again, so this one is undone at the next reply
        segments = list(say(text, voice) if say is not None else engine.synthesize(text))
        if not segments:
            return None
        rate = int(segments[0].sample_rate)
        samples = np.concatenate([np.asarray(seg.samples, dtype=np.float32) for seg in segments])
        samples = shape_voice(samples, rate, self._unit_pitch(device_id or ""), self._unit_speed(device_id or ""))[: int(max_seconds * rate)]
        pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2")
        out = io.BytesIO()
        with wave.open(out, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(rate)
            wav.writeframes(pcm.tobytes())
        return out.getvalue()

    def speak_reaction(self, text: str, device_id: str | None = None, voice: str | None = None) -> bool:
        """Say one short line on the robot's own initiative (not an answer). False if it cannot.

        It speaks through the same text-to-speech path as a reply, and never while a turn is on or
        a reply is playing: the line is dropped, not queued. Never while muted or in full quiet.
        With ``device_id`` (a unit after the first, docs/plan/per-unit-behavior.md) the line goes to that unit and only that
        unit's own turn, speech and mute decide: another unit mid-turn does not silence it. Without it, one connected unit is needed."""
        sessions = getattr(self.server, "_sessions", None)
        if device_id is not None:
            from maipai_body.bodies.stackchan.xiaozhi.server import ACTIVE_UNIT

            if not sessions or device_id not in sessions:
                return False
            token = ACTIVE_UNIT.set(device_id)  # the unit's own mute and full quiet decide
            try:
                if self.muted_reason() is not None:
                    return False
            finally:
                ACTIVE_UNIT.reset(token)
            if device_id in self._tasks or self._states.get(device_id) == "speaking":
                return False
            unit_reaction = True
        else:
            if self.muted_reason() is not None:
                return False
            if self._tasks or any(state == "speaking" for state in self._states.values()):
                return False
            if not sessions or len(sessions) != 1:
                return False
            device_id = next(iter(sessions))
            unit_reaction = False
        try:
            cookie = self.link.hub_client.session_cookie
            pairing = self.link.pairing_store.load()
            base = getattr(self.link.hub_client, "active_base_url", None) or (
                pairing.base_url if pairing else None
            )
            if self.backend.local:
                base, cookie = "local", "local"
            if not cookie or not base:
                return False
            try:
                playback = StackChanAudioPlayback(
                    self.server,
                    device_id,
                    clock=self._clock,
                    pitch_semitones=lambda d=device_id: self._unit_pitch(d),
                speech_speed=lambda d=device_id: self._unit_speed(d),
                )
            except TypeError:
                playback = StackChanAudioPlayback(self.server, device_id)
        except Exception:
            LOG.warning("StackChan reaction line could not start", exc_info=True)
            return False
        playback.self_voice = self._self_voice_for(device_id)
        playback.speaker = self._speakers.for_device(device_id)
        playback.lease_prio = OTHER_PRIORITY
        if not self._speakers.cue_allowed(device_id):
            return False  # a reply or a safety line holds this unit's speaker: the cue line is dropped, never queued
        if voice is not None:
            playback._voice_override = voice  # this one line only (the Voice page's test); replies keep the unit's saved voice
        with self._reaction_lock:
            if unit_reaction:
                if device_id in self._reaction_units:
                    return False
                self._reaction_units.add(device_id)
            else:
                if self._reaction_speaking:
                    return False
                self._reaction_speaking = True
        threading.Thread(
            target=self._say_unit_reaction if unit_reaction else self._say_reaction,
            args=(playback, base, cookie, text) + ((device_id,) if unit_reaction else ()),
            name="stackchan-reaction-speech",
            daemon=True,
        ).start()
        return True

    async def _show_rows(self, device_id: str, rows: list[str], cancel_event) -> None:
        """Send caption rows with no audio (a reply that is shown and not spoken): one ``tts start``, then a ``sentence_start`` per row, each kept up
        for its reading time. The caller closes the reply with ``playback.end``, which sends the ``tts stop``. A stop from the person ends it at once."""
        for index, row in enumerate(rows):
            if cancel_event.is_set():
                return
            await self.server.send_audio(device_id, [], sentence_start=True, start=index == 0, stop=False, caption=row)
            if await asyncio.to_thread(cancel_event.wait, captions.read_seconds(row)):
                return

    @staticmethod
    def _caption(playback, text: str, limit: int | None = None) -> None:
        """Tell the playback which words the next audio speaks (the unit's subtitles); never fails a reply."""
        mark = getattr(playback, "caption", None)
        if mark is None or not text:
            return
        try:
            mark(text) if limit is None else mark(text, limit)
        except Exception:
            LOG.debug("StackChan caption skipped", exc_info=True)

    def _say_unit_reaction(self, playback, base: str, cookie: str, text: str, device_id: str) -> None:
        """A reaction line on a unit after the first: only that unit's flag is held, and no turn-end hook runs (that hook is the first unit's)."""
        from maipai_body.bodies.stackchan.xiaozhi.server import ACTIVE_UNIT

        token = ACTIVE_UNIT.set(device_id)
        try:
            self._say(playback, base, cookie, text)
        finally:
            ACTIVE_UNIT.reset(token)
            with self._reaction_lock:
                self._reaction_units.discard(device_id)

    def _say_reaction(self, playback, base: str, cookie: str, text: str) -> None:
        try:
            self._say(playback, base, cookie, text)
        finally:
            self._reaction_speaking = False
            self._reaction_ended_at = self._clock()
            self._notify(self.on_turn_end, None)

    def _pantry_game_line(self, device_id: str, text: str) -> str | None:
        """The model is out of reach in the middle of a riddle or trivia game: the next line from the pantry library (docs/design/model-games.md, S1),
        scoring and ending the game as it goes. None when no such game runs or it cannot."""
        try:
            if self.talk_fallback is None or self.talk_games is None:
                return None
            state = self.talk_games.state(device_id)
            if state is None or not self.talk_fallback.supports(state.game):
                return None
            out = self.talk_fallback.line(device_id, state.game, state.lang, text or "", state.started)
            if out is None:
                return None
            line, scored = out
            if scored:
                self.talk_games.add_point(device_id)
            if self.talk_fallback.done(device_id):
                self.talk_games.end(device_id, "finished")
            return line
        except Exception as exc:  # the usual offline line follows
            LOG.warning("StackChan pantry game turn failed: %s", type(exc).__name__)
            return None


    def _fallback_line(self, playback, *, gated: bool = True) -> bool:
        """The speech engines are down: say one pre-rendered line with a sad face. False when none is loaded or it could not play."""
        if gated and not self._breaker.allow():  # the same loop breaker as the other canned lines
            return True
        if self._home_line(playback, "unreachable"):  # a line Home recorded in the companion's voice beats the built-in voice
            return True
        if not self.fallback_lines:
            return False
        try:
            self._emit_expression("reply_mood", mood="sad")
            stem = self.fallback_lines.choose()
            if stem is None:
                return False
            from maipai_bot_host.speech.fallback_lines import LINES

            self._caption(playback, LINES[stem])
            self.fallback_lines.say(playback, stem)
            playback.stop()
            playback.end()
            self._breaker.note_speech()
            return True
        except Exception:
            LOG.warning("StackChan voice: the canned fallback line could not play", exc_info=True)
            return False

    def _home_line(self, playback, cls: str) -> bool:
        """Say one of the lines Home recorded in the companion's voice. False when no set is installed or it could not play."""
        lines = self.home_lines
        if lines is None:
            return False
        try:
            text = lines.say(playback, cls)
            if text is None:
                return False
            try:
                self._caption(playback, text)
            except Exception:
                LOG.debug("StackChan recorded line caption skipped", exc_info=True)
            playback.stop()
            playback.end()
            return True
        except Exception:
            LOG.warning("StackChan could not play a line recorded by Home; it says its built-in line instead", exc_info=True)
            return False

    def say_clips(self, device_id: str, clip_ids: list[str], priority: float = SAFETY_PRIORITY) -> bool:
        """Play hub bundle clips on one unit from outside the voice path (the safety alarm). Blocks until they are said: call it from a worker
        thread. It takes the unit's speaker lease at ``priority`` like any other sound and uses the same self-voice guard, so a lower sound
        (a reply, a cue) is cut at the unit and a higher one wins and drops this. Not muted by the person's mute: a safety line is the
        exception. False when a higher sound holds the speaker, the bundle cannot say these clips, or the unit is not connected."""
        from pathlib import Path

        from maipai_bot_host.speech.offline_clips import OfflineSpeaker, ensure_clip_bundle

        if not clip_ids:
            return False

        def speak(playback) -> bool:
            cache = self.cache_dir or (Path.home() / ".cache" / "maipai-body")
            try:
                return bool(OfflineSpeaker(ensure_clip_bundle(cache), playback).say(list(clip_ids)))
            except Exception:
                LOG.warning("StackChan could not play the clips %s; install the verified clip bundle", ",".join(clip_ids), exc_info=True)
                return False

        return self._play_on_unit(device_id, priority, "clips", speak)

    def say_home_line(self, cls: str, device_id: str | None = None, priority: float = OTHER_PRIORITY) -> bool:
        """Say one line of Home's recorded set (class ``unreachable``, ``reconnect``) on a unit outside a turn, through the same lease and
        self-voice guard as ``say_clips``. At the quiet priority: a reply, a cue or a safety line that holds the speaker wins and this is
        dropped, and so is a line while the person's mute or a speech of the unit is on. Blocks until said: call it from a worker thread.
        False when nothing was played (no unit, no set installed, muted, busy)."""
        sessions = list(getattr(self.server, "_sessions", None) or {})
        device_id = device_id or (sessions[0] if sessions else None)
        if device_id is None or self.muted_reason() is not None or self._speaking_since:
            return False
        return self._play_on_unit(device_id, priority, "home-line", lambda playback: self._home_line(playback, cls))

    def _play_on_unit(self, device_id: str, priority: float, label: str, speak: Callable[[Any], bool]) -> bool:
        """The one way to play a sound on a unit from outside the voice path: take the unit's speaker lease at ``priority``, play through a
        playback with the self-voice guard, free the lease. ``speak(playback)`` says it and answers whether it did."""
        from maipai_bot_host.speech.speaker_lease import CUT_IN

        if device_id not in (getattr(self.server, "_sessions", None) or {}):
            return False
        speaker = self._speakers.for_device(device_id)
        playback = self._new_playback(device_id, threading.Event())
        playback.speaker = None  # the lease below is the hold; the playback must not claim a second one
        playback.lease_prio = priority
        played: list[bool] = []

        def play() -> None:
            said = speak(playback)
            playback.stop()
            playback.end()
            played.append(bool(said))

        held = speaker.holder_prio()
        if priority >= CUT_IN and held is not None and held < priority:
            self._cut_reply(device_id)  # a reply of Home's or the own model stops at the unit, which lets the speaker go
        ok = speaker.play(priority, label, play, ttl=30)
        return bool(ok and played and played[0])

    def _cut_reply(self, device_id: str) -> None:
        """Stop what the unit is saying now: the conversation on this unit drops its reply and tells the unit to stop."""
        session_id = (getattr(self.server, "_session_ids", {}) or {}).get(device_id)
        conversation = self._duplex.get(session_id) if session_id else None
        loop = getattr(self.server, "_loop", None)
        if conversation is None or loop is None:
            return
        loop.call_soon_threadsafe(conversation.flush, 0)

    def _offline_line(self, playback) -> None:
        if not self._breaker.allow():  # a canned error line: same loop breaker as the apology
            return
        if self._home_line(playback, "unreachable"):
            return
        try:
            from pathlib import Path

            from maipai_bot_host.speech.offline_clips import OfflineSpeaker, ensure_clip_bundle

            cache = self.cache_dir or (Path.home() / ".cache" / "maipai-body")
            speaker = OfflineSpeaker(ensure_clip_bundle(cache), playback)
            try:
                self._caption(playback, speaker.selected_text(UNREACHABLE) or "")
            except Exception:
                LOG.debug("StackChan offline caption skipped", exc_info=True)
            speaker.say_phrase(UNREACHABLE)
            playback.stop()
            playback.end()
        except Exception:
            LOG.warning("StackChan offline line is unavailable; install the verified clip bundle")
            self._fallback_line(playback, gated=False)



    async def _no_answer(self, session_id, device_id, playback, capture, result, reason: str) -> None:
        if session_id in self._no_answer_feedback_sessions:
            return
        self._no_answer_feedback_sessions.add(session_id)
        voiced = getattr(result, "speech_s", None) if result is not None else None
        audio = getattr(result, "audio", None) if result is not None else None
        audio_s = len(audio) / 16000 if audio is not None else None
        minimum = MIN_SPEECH_S
        level = self._noise_level(device_id)
        rms = getattr(capture, "rms", None)
        LOG.info(
            "StackChan voice: no answer (%s): voiced_s=%s needed_s=%.2f noise_level=%s audio_s=%s rms=%s",
            reason,
            "unknown" if voiced is None else f"{voiced:.2f}",
            minimum,
            level,
            "unknown" if audio_s is None else f"{audio_s:.2f}",
            "unknown" if rms is None else f"{rms:.3f}",
        )
        if self.muted_reason() is not None:
            return
        if reason == "tts_failed":
            text = "I could not speak. Check the speech settings."
        elif reason == "model_failed":
            text = reply_variants.pick("ai_down")
        else:
            text = "I didn't catch that. Try again after Hi, Stack Chan."
        try:
            await self.server.send_audio(
                device_id, [], sentence_start=True, start=False, stop=False, caption=text
            )
        except TypeError:
            # Older test peers do not model caption metadata; the real unit server does.
            mark = getattr(playback, "caption", None)
            if mark is not None:
                mark(text)
            await self.server.send_audio(device_id, [], sentence_start=True)
        self._emit_expression("thinking")

        previous = self._caption_expiry_tasks.pop(session_id, None)
        if previous is not None:
            previous.cancel()

        async def expire_caption() -> None:
            task = asyncio.current_task()
            try:
                await asyncio.sleep(1.0)
                self._emit_expression("neutral")
                await asyncio.sleep(2.0)
                await self.server.send_audio(
                    device_id, [], sentence_start=True, start=False, stop=False, caption="\u200b"
                )
            finally:
                if task is not None and self._caption_expiry_tasks.get(session_id) is task:
                    self._caption_expiry_tasks.pop(session_id, None)

        task = asyncio.create_task(expire_caption())
        self._caption_expiry_tasks[session_id] = task

    async def _go_idle(self, device_id: str) -> None:
        send_idle = getattr(self.server, "send_idle", None)
        if callable(send_idle):
            try:
                await send_idle(device_id)
            except Exception:
                LOG.debug("StackChan voice: idle request failed", exc_info=True)

    def _say(self, playback, base: str, cookie: str, text: str, rows: int | None = None) -> None:
        """Speak one short line through the hub's voice (a confirmation, not a chat reply). ``rows`` cuts its captions to that many characters."""
        try:
            self._caption(playback, text, rows)
            self.backend.tts(base, cookie, playback).speak(text)
            playback.stop()
            playback.end()
        except Exception:
            LOG.warning("StackChan voice: could not speak %r", text, exc_info=True)
            self._mumble(text)

    def _mumble(self, text: str) -> bool:
        """No voice answered: if the unit announced the mumble voice, send it the words as a text-only line (decision 24). False when it cannot."""
        from maipai_body.bodies.stackchan.xiaozhi.server import ACTIVE_UNIT

        loop = getattr(self.server, "_loop", None)
        device_id = ACTIVE_UNIT.get() or next(iter(getattr(self.server, "_sessions", {}) or {}), None)
        send = getattr(self.server, "send_mumble", None)
        if loop is None or send is None or device_id is None:
            return False
        try:
            return bool(asyncio.run_coroutine_threadsafe(send(device_id, text), loop).result(timeout=5))
        except Exception:
            LOG.debug("StackChan voice: the mumble line could not be sent", exc_info=True)
            return False

    def _speak_plain_error(self, playback, base: str, cookie: str) -> None:
        if not self._breaker.allow():
            return
        if self.on_error_line is not None:
            try:
                self.on_error_line()
            except Exception:  # a sound never decides whether the apology is spoken
                LOG.debug("StackChan error earcon failed", exc_info=True)
        try:
            self._caption(playback, "I couldn't understand that. Please try again.")
            self.backend.tts(base, cookie, playback).speak(
                "I couldn't understand that. Please try again."
            )
            playback.stop()
            playback.end()
        except Exception:
            if not self._fallback_line(playback, gated=False):
                self._offline_line(playback)


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part.strip()]
