"""StackChan's side of the two-way voice socket with Home (capability ``duplex_voice``).

The shared client (``maipai_bot_host.speech.duplex``) owns the socket: sign-in, hello, microphone blocks, ``played`` reports
and the dispatch of what Home sends. This file is the unit's half: it turns the xiaozhi uplink (Opus, decoded to 16 kHz PCM
by ``StackChanAudioCapture``) into microphone blocks, and plays Home's reply (16 kHz PCM) through ``StackChanAudioPlayback``,
which encodes it for the unit. Home owns recognition, the model and talk-over; the host keeps two things local:

* the spoken stop phrases ("stop", "never mind"): the reply is cut at the unit at once, without waiting for Home;
* the unit's own listening state: without echo canceling (the hello ``aec`` flag) the uplink is not sent while the unit speaks,
  so the unit never answers itself and barge-in then needs the wake word (the unit's detect), as on the turn-by-turn path.

Bodies of the other commands Home sends (look, turn) are a hook (``on_command``); volume is handled here.
"""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from collections.abc import Callable
from typing import Any

import av
import numpy as np
from maipai_bot_host.speech import duplex

LOG = logging.getLogger(__name__)
ENDPOINT = "stackchan"
IDLE_S = 12.0  # no word, state or sound from Home for this long while nobody speaks: the conversation ends
OUT_RATE = 24000  # what StackChanAudioPlayback takes
FRAME_S = 0.06  # one unit packet
# Packets queued before the first one is sent. The turn-by-turn path waits for 14 (0.84 s of speech) because its voice makes
# a whole sentence first; Home streams the reply as it is made, so waiting for 14 adds 0.84 s to the first sound. 4 is 0.24 s.
DUPLEX_LEAD_FRAMES = 4


class UnitPlayer:
    """What the shared client reports as played: the reply generation and how many ms of it the unit has had time to play."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self.generation = 0
        self.pushed_ms = 0.0
        self.playback: Any = None
        self.clock = clock

    def position_ms(self) -> float:
        playback = self.playback
        if playback is None:
            return self.pushed_ms
        queued = len(getattr(playback, "_frames", ())) * FRAME_S
        on_unit = max(0.0, getattr(playback, "_play_until", 0.0) - self.clock())
        return max(0.0, self.pushed_ms - (queued + on_unit) * 1000)


class StackChanDuplex(duplex.DuplexHandler):
    """One conversation between a unit and Home. ``bridge`` is the turn bridge (state tables, face, server)."""

    def __init__(
        self,
        bridge: Any,
        session_id: str,
        device_id: str,
        capture: Any,
        client: duplex.DuplexClient,
        *,
        make_playback: Callable[[], Any],
        is_stop_phrase: Callable[[str], bool],
        clock: Callable[[], float] = time.monotonic,
        idle_s: float = IDLE_S,
    ) -> None:
        self.bridge, self.session_id, self.device_id = bridge, session_id, device_id
        self.capture, self.client = capture, client
        self.make_playback, self.is_stop_phrase = make_playback, is_stop_phrase
        self.clock, self.idle_s = clock, idle_s
        self.mic: asyncio.Queue = asyncio.Queue()
        self.player = UnitPlayer(clock)
        self.alive = True
        self.reason = ""
        self._left = b""
        self._resampler: Any = None
        self._muted_generation: int | None = None
        self._finishing: threading.Thread | None = None
        self._last = clock()
        self._on_command: Callable[[dict[str, Any]], None] | None = getattr(bridge, "home_command", None)

    # --- uplink: the unit's microphone to Home -------------------------------------------------

    def pump(self) -> None:
        """Move what the capture has decoded to Home, as 20 ms blocks."""
        if self.client.socket is None:
            return  # still connecting: the capture keeps the first words (and a fall back to turn-by-turn still has them)
        pcm = self.capture.take_pcm()
        if not pcm:
            return
        blocks, self._left = duplex.pcm_blocks(pcm, self._left)
        for block in blocks:
            duplex.hold(self.mic, block)

    def touch(self) -> None:
        self._last = self.clock()

    def listening(self) -> None:
        """The unit opened its microphone again (a follow-up listen): the same conversation goes on."""
        self.touch()

    # --- the conversation ------------------------------------------------------------------------

    async def run(self) -> str:
        """Talk to Home until it ends the conversation, goes quiet, or this task is canceled. Returns why."""
        runner = asyncio.create_task(self.client.run(self.mic, self, self.player, hello={"woke": "wake_word"}))
        idler = asyncio.create_task(self._idle())
        try:
            done, _ = await asyncio.wait({runner, idler}, return_when=asyncio.FIRST_COMPLETED)
            if runner in done:
                try:
                    self.reason = runner.result()
                except StopConversation:
                    self.reason = "stop"
            else:
                self.reason = "quiet"
            return self.reason
        finally:
            self.alive = False
            for task in (runner, idler):
                task.cancel()
            await asyncio.gather(runner, idler, return_exceptions=True)
            self._drop_reply(send_stop=True)

    async def _idle(self) -> None:
        while True:
            await asyncio.sleep(0.25)
            speaking = self.bridge._states.get(self.session_id) == "speaking"
            if not speaking and self.clock() - self._last > self.idle_s:
                return

    # --- what Home sends -------------------------------------------------------------------------

    def audio_start(self, generation: int) -> None:
        self.touch()
        self._drop_reply(send_stop=False)
        self.player.generation = generation
        self.player.pushed_ms = 0.0
        self._muted_generation = None
        self._resampler = av.AudioResampler(format="flt", layout="mono", rate=OUT_RATE)
        playback = self.make_playback()
        playback.lead_frames = DUPLEX_LEAD_FRAMES
        playback.on_first_audio = lambda: self.bridge._emit_expression("speaking")
        self.player.playback = playback
        self.bridge._playbacks[self.session_id] = playback
        self.bridge._states[self.session_id] = "speaking"
        self.bridge._speaking_since[self.session_id] = self.clock()

    def audio(self, pcm: bytes) -> None:
        self.touch()
        playback = self.player.playback
        if playback is None or self._muted_generation == self.player.generation or len(pcm) < 2:
            return
        samples = np.frombuffer(pcm[: len(pcm) // 2 * 2], "<i2")
        frame = av.AudioFrame.from_ndarray(samples.reshape(1, -1), format="s16", layout="mono")
        frame.sample_rate = duplex.RATE
        for converted in self._resampler.resample(frame):
            playback.push_audio_sample(converted.to_ndarray().reshape(-1).astype(np.float32))
        self.player.pushed_ms += len(samples) * 1000 / duplex.RATE

    def flush(self, fade_ms: int) -> None:
        """A person talked over the reply: cut it at the unit (the unit's own queue is what is audible)."""
        self.touch()
        self._muted_generation = self.player.generation
        self._drop_reply(send_stop=True)

    def state(self, value: str) -> None:
        self.touch()
        if value == "speaking":
            self.bridge._states[self.session_id] = "speaking"
        elif value in ("listening", "thinking"):
            self._finish_reply()
            self.bridge._states[self.session_id] = "listening"
            self.bridge._emit_expression(value)

    def transcript(self, role: str, text: str) -> None:
        self.touch()
        if role != "user":
            return
        stop = self.is_stop_phrase(text)
        LOG.info("StackChan duplex: heard %d words, stop phrase %s", len(text.split()), "yes" if stop else "no")
        if stop:
            self._muted_generation = self.player.generation
            self._drop_reply(send_stop=True)
            talk_games = getattr(self.bridge, "talk_games", None)
            if talk_games is not None:
                talk_games.on_stop_phrase(self.device_id, text)
            self.bridge._quiet_idle.add(self.session_id)
            self.alive = False
            self.reason = "stop"
            asyncio.get_running_loop().create_task(self.bridge._go_idle(self.device_id))
            raise StopConversation
        self.bridge._notify(self.bridge.on_user_words, text)

    def command(self, payload: dict[str, Any]) -> None:
        self.touch()
        if payload.get("name") == "volume":
            control = self.bridge.volume_control
            level = payload.get("level")
            if control is not None and isinstance(level, (int, float)) and not isinstance(level, bool):
                from maipai_body.bodies.stackchan.volume import MAX_LEVEL, MIN_LEVEL, VolumeCommand

                cap = self.bridge._volume_cap(self.device_id)
                target = int(max(MIN_LEVEL, min(MAX_LEVEL if cap is None else cap, level)))
                threading.Thread(target=control.apply, args=(VolumeCommand("set", target),), daemon=True).start()
            return
        if self._on_command is not None:
            self._on_command(payload)

    def cue(self, payload: dict[str, Any]) -> None:
        body_cue = getattr(self.bridge, "body_cue", None)
        if body_cue is not None:
            try:
                body_cue(payload.get("cue"), payload.get("bearing_rad"))
            except Exception:
                LOG.debug("StackChan duplex: body cue failed", exc_info=True)

    def drained(self) -> bool:
        return self._finishing is None or not self._finishing.is_alive()

    # --- the reply on the unit -------------------------------------------------------------------

    def _finish_reply(self) -> None:
        """The reply is all here: let the unit play it out, then stop (off the event loop; it waits for the unit)."""
        playback = self.player.playback
        if playback is None:
            return
        self.player.playback = None
        self.bridge._playbacks.pop(self.session_id, None)

        def finish() -> None:
            try:
                playback.end_sentence()
                playback.stop_playing()
                playback.end()
            except Exception:
                LOG.debug("StackChan duplex: the reply could not be finished", exc_info=True)
            self.bridge._speech_ended[self.session_id] = self.clock()

        self._finishing = threading.Thread(target=finish, daemon=True, name="stackchan-duplex-finish")
        self._finishing.start()

    def _drop_reply(self, *, send_stop: bool) -> None:
        playback = self.player.playback
        if playback is None:
            return
        self.player.playback = None
        self.bridge._playbacks.pop(self.session_id, None)
        try:
            playback.flush(send_stop=send_stop)
        except TypeError:
            playback.flush()
        if send_stop:
            self.bridge._speech_ended[self.session_id] = self.clock()
        self.bridge._states[self.session_id] = "listening"


class StopConversation(Exception):
    """A stop phrase ended the conversation; raised inside the shared client's listen loop to close it."""
