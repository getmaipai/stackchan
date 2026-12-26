"""The own brain of a StackChan with no Home: the local two-way voice server, fed by this unit's own speech engines and model.

A unit whose brain is its own AI talks over the same two-way socket as one with Home (platform principle 1). The shared server
(`maipai_bot_host.speech.duplex_server`, loopback only, a random secret per start) answers that socket; this module supplies its three seams:

* transcribe: the local speech-to-text client the bridge already builds (a server address or the built-in engine);
* reply: the unit's own model turn (persona, talk-game rules), cut into sentences with the reply tags removed;
* speak: the local text-to-speech client, captured as 16 kHz mono PCM instead of played.

Phrases the unit answers itself (lock, alarm, brightness...) never reach the model: the unit does them and sends `handled`,
the same as with Home. Imported only when the brain is own-AI (nothing here loads for a Home unit). Words are never logged.
"""

from __future__ import annotations

import asyncio
import logging
import queue
import secrets
import threading
from collections.abc import AsyncIterator
from typing import Any

import numpy as np

LOG = logging.getLogger("maipai.stackchan.own_brain")
RATE = 16000
PAUSE_BLOCKS = 18  # 20 ms blocks: 0.36 s of quiet inside an utterance is a pause for thought (the utterance ends at 0.7 s)
MAX_UNITS = 64  # units talking at once on this host; the shared server's own default of 2 refused every unit after the second with Busy (a fleet is one host, many units)
MODEL_DOWN_LINE = "I could not reach my own brain just now. Please try again in a moment."
PLAIN_ERROR_LINE = "I couldn't understand that. Please try again."


class _PcmSink:
    """Stands where a playback would: collects what the local text-to-speech pushes, as 16 kHz mono."""

    generation = 0

    def __init__(self, voice: str = "") -> None:
        self.chunks: list[np.ndarray] = []
        self._voice_override = voice or None
        self._device_id = ""

    def output_samplerate(self) -> int:
        return RATE

    def push(self, audio: np.ndarray, generation: Any = None) -> bool:
        self.chunks.append(np.asarray(audio, dtype=np.float32).reshape(-1))
        return True

    def pcm(self) -> bytes:
        if not self.chunks:
            return b""
        samples = np.clip(np.concatenate(self.chunks), -1.0, 1.0)
        return (samples * 32767).astype("<i2").tobytes()


class OwnBrain:
    def __init__(self, bridge: Any) -> None:
        self.bridge = bridge
        self.server: Any = None
        self.cookie = secrets.token_urlsafe(24)
        self._device = ""
        self._lock = asyncio.Lock()

    async def endpoint(self) -> tuple[str, str]:
        """The server's address and the secret for the client; starts the server on first use."""
        async with self._lock:
            if self.server is None:
                from maipai_bot_host.speech.duplex_server import DuplexServer

                self.server = DuplexServer(self._seams(), cookie=self.cookie, max_sessions=MAX_UNITS)
                await self.server.start()
                LOG.info("StackChan own brain: the local two-way voice server is up")
        return self.server.base, self.cookie

    async def stop(self) -> None:
        if self.server is not None:
            await self.server.stop()
            self.server = None

    def _seams(self) -> Any:
        from maipai_bot_host.speech.duplex_server import Seams, UtteranceTranscriber

        brain = self

        class Warming(UtteranceTranscriber):
            """Heats the own model the moment a person starts talking, and nods when they pause mid-thought (HUM-35)."""

            on_hold = None

            async def push(self, block: bytes):
                events = await super().push(block)
                if any(event.kind == "speechStart" for event in events):
                    loop = asyncio.get_running_loop()
                    self.on_hold = brain.bridge.nod_on_hold(loop)  # a fresh count for each utterance
                    for conversation in list(brain.bridge._duplex.values()):  # the units talking now (one per open conversation)
                        loop.run_in_executor(None, brain.bridge._warm_own_model, conversation.device_id)
                elif self.inside and self.quiet_run == PAUSE_BLOCKS and self.on_hold is not None:
                    self.on_hold()  # a pause shorter than the end of the utterance: the person is thinking, so the robot nods
                return events

        return Seams(
            transcriber=lambda: Warming(self._transcribe),
            reply=self._reply,
            speak=self._speak,
            unheard_line=self._error_line,
        )

    def _error_line(self) -> str | None:
        """The one apology for a line the speech engine could not read, spoken at most once in a row (the loop breaker) and never when a
        person is not engaged. The error earcon plays first."""
        bridge = self.bridge
        if not bridge._breaker.allow():
            return None
        if bridge.on_error_line is not None:
            try:
                bridge.on_error_line()
            except Exception:  # a sound never decides whether the apology is spoken
                LOG.debug("StackChan error earcon failed", exc_info=True)
        return PLAIN_ERROR_LINE

    # --- the three seams --------------------------------------------------------------------------

    def _transcribe(self, audio: bytes) -> str:
        samples = np.frombuffer(audio[: len(audio) // 2 * 2], "<i2").astype(np.float32) / 32768.0
        client = self.bridge.stt_factory(None, None)
        text = str(client._transcribe(samples)).strip()
        if not text:
            return ""
        # The same noise gate as ever: what is not a person talking to the robot (steady noise, a stray word) starts no turn.
        from types import SimpleNamespace

        heard = SimpleNamespace(kind="final", text=text, audio=samples, speech_s=len(samples) / RATE)
        kept = self.bridge._gate_result(heard, self._device)
        return text if getattr(kept, "kind", "final") == "final" else ""

    async def _reply(self, text: str, history: list[dict[str, str]], context: dict[str, Any]) -> AsyncIterator[str]:
        device = str(context.get("device") or self._device)
        self._device = device
        self.bridge._caption_rows.pop(device, None)  # a plain reply uses the plain caption length
        sentences: queue.Queue = queue.Queue()
        done = object()
        cancel = threading.Event()

        loop = asyncio.get_running_loop()
        if await self._answered_locally(text, device):
            await asyncio.sleep(2.0)  # the unit says its own line (`handled` cuts this reply); the model is never asked
            return

        def work() -> None:
            from maipai_body.bodies.stackchan.xiaozhi.server import ACTIVE_UNIT

            token = ACTIVE_UNIT.set(device)  # the model's tool calls that name no unit go to the talking unit
            try:
                for sentence in self._sentences(text, device, cancel, loop):
                    sentences.put(sentence)
            except BaseException as exc:  # handed to the speaking side
                sentences.put(exc)
            finally:
                ACTIVE_UNIT.reset(token)
                sentences.put(done)

        worker = loop.run_in_executor(None, work)
        try:
            while True:
                item = await loop.run_in_executor(None, sentences.get)
                if item is done:
                    break
                if isinstance(item, BaseException):
                    raise item
                yield item
        finally:
            cancel.set()
            await asyncio.shield(worker)

    async def _answered_locally(self, text: str, device: str) -> bool:
        """Whether the unit's own phrases (timer, lock, brightness, volume, head, games...) take these words. The server starts the reply as soon as
        the words are final, so the model waits here until the conversation has run the local phrases on them: a timer set by voice never wakes
        the model (it would answer, or set a second timer)."""
        loop = asyncio.get_running_loop()
        end = loop.time() + 1.0
        conversation = None
        while loop.time() < end:
            for candidate in list(self.bridge._duplex.values()):
                held = candidate.local_text
                if candidate.device_id == device and held and text.strip().endswith(held.strip()):
                    conversation = candidate
                    break
            if conversation is not None:
                break
            await asyncio.sleep(0.005)
        task = conversation._local_task if conversation is not None else None
        if task is None:
            return False
        try:
            await asyncio.wait_for(asyncio.shield(task), 3.0)
        except (asyncio.TimeoutError, Exception):
            return False
        answered, conversation.local_text = bool(conversation.local_answered), ""  # used: the next reply waits for its own words
        return answered

    def _sentences(self, text: str, device: str, cancel: threading.Event, loop: asyncio.AbstractEventLoop | None = None):
        """The own model's reply, one speakable sentence at a time, tags removed (moods shown on the face as they come)."""
        from maipai_bot_host import reply_tags

        from maipai_body.bodies.stackchan import captions
        from maipai_bot_host.brain.own_llm import spoken_text
        from maipai_bot_host.speech.reply_stream import ReplyTagger

        bridge = self.bridge
        turn = bridge._turn_for(device, None, None)
        games = getattr(bridge, "talk_games", None)
        if games is not None:
            rules = games.begin_turn(device)
            if rules:
                from maipai_body.bodies.stackchan.talk_games import GameTurn

                turn = GameTurn(turn, rules, persona_path=bool(bridge.units is not None and bridge.units.has_own_llm(device)))
        prefs = bridge._unit_prefs(device) if hasattr(bridge, "_unit_prefs") else {}
        tagger = ReplyTagger(moods=prefs.get("emotion_faces", True) is not False, overlays=prefs.get("overlays_enabled", True) is not False)

        bus = getattr(bridge, "command_bus", None)
        budget = bus.new_reply() if bus is not None else None
        named_mood = False  # the reply named a mood itself: a scene's mood never replaces it

        def perform(cues) -> None:
            """The decoration a reply asks for: moods, overlays, scenes, sounds and lights (the same as it always did)."""
            nonlocal named_mood
            for cue in cues:
                if cue.kind == "mood":
                    named_mood = True
                    mood = cue.name
                elif bus is not None:
                    scene_mood = bridge._bus_cue(device, cue, budget)
                    mood = scene_mood if scene_mood and not named_mood else None
                elif cue.kind in ("overlay", "overlay_end"):
                    bridge._overlay_cue(device, cue)
                    continue
                else:
                    continue
                if mood and mood in reply_tags.MOOD_CUE:
                    bridge._emit_expression("reply_mood", mood=reply_tags.MOOD_CUE[mood])
                    bridge._notify(bridge.on_reply_mood, reply_tags.MOOD_CUE[mood])

        def items(found):
            for item in found:
                if item.cues:
                    perform(item.cues)
                spoken = spoken_text(item.text) if item.text else ""
                if spoken:
                    yield spoken

        style = None  # a package's reply can say how it is shown: caption row length, and whether it is spoken at all
        rows: list[str] = []

        def shown(sentences):
            """A reply that is shown and not spoken: its rows are kept for the strip, and nothing goes to the voice."""
            for sentence in sentences:
                if style is not None and not style.speak:
                    rows.extend(captions.pieces(sentence, style.row_chars))
                else:
                    yield sentence

        try:
            streamed = False
            final_text = ""  # a brain that sends no pieces ends with one whole reply: it is spoken from that, just later
            for event in turn.stream(text):
                if cancel.is_set():
                    break
                delta = getattr(event, "delta_text", None)
                if delta:
                    streamed = True
                    if isinstance(delta, captions.Styled) and style is None:
                        style = delta
                        bridge._caption_rows[device] = style.row_chars
                    yield from shown(items(tagger.feed(str(delta), whole=bool(getattr(event, "delta_whole", False)))))
                elif not streamed:
                    final_text = getattr(event, "reply_text", None) or final_text
            if final_text and not cancel.is_set():
                yield from shown(items(tagger.feed(str(final_text), whole=True)))
            if not cancel.is_set():
                yield from shown(items(tagger.flush()))
            if rows and not cancel.is_set() and loop is not None:
                asyncio.run_coroutine_threadsafe(bridge._show_rows(device, rows, cancel), loop).result()
        except Exception as exc:
            LOG.warning("StackChan own brain: the model turn failed (%s)", type(exc).__name__)
            if cancel.is_set():
                return
            # A riddle or trivia game goes on from the pantry library; anything else gets one plain line (what happened, what to do).
            line = bridge._pantry_game_line(device, text)
            if line is None and bridge._breaker.allow():
                line = MODEL_DOWN_LINE
            if line:
                yield line

    async def _speak(self, text: str) -> bytes:
        bridge = self.bridge
        device = self._device
        sink = _PcmSink(bridge._unit_voice(device) if hasattr(bridge, "_unit_voice") else "")
        sink._device_id = device
        client = bridge.tts_factory(None, None, sink)
        await asyncio.to_thread(client.speak, text)
        return sink.pcm()
