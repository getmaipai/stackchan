"""A lab-only text and WAV turn through the host's voice services."""
from __future__ import annotations

import base64
import io
import time
import wave

import numpy as np
import requests

from maipai_bot_host.brain.interface import TurnRequest
from maipai_bot_host.brain.own_llm import OwnLLMBrain
from maipai_bot_host.speech.local_speech import LocalSttClient, _url
from maipai_bot_host.speech.follow_up import DEFAULT_SECONDS


class VirtualRobot:
    def __init__(self, config, *, brain=None, stt=None, session=None):
        self.config = config
        self.brain = brain or OwnLLMBrain(config.llm)
        self.stt = stt or LocalSttClient(config.llm.stt_url)
        self.session = session or requests.Session()

    @staticmethod
    def _samples(data: bytes) -> np.ndarray:
        try:
            with wave.open(io.BytesIO(data), "rb") as wav:
                rate, channels, width, count = wav.getframerate(), wav.getnchannels(), wav.getsampwidth(), wav.getnframes()
                if width != 2 or channels not in (1, 2):
                    raise ValueError
                if count / rate > 20:
                    raise ValueError("long")
                pcm = np.frombuffer(wav.readframes(count), dtype="<i2").astype(np.float32) / 32768.0
            if channels == 2:
                pcm = pcm.reshape(-1, 2).mean(axis=1)
            if rate != 16000:
                size = max(1, round(len(pcm) * 16000 / rate))
                pcm = np.interp(np.linspace(0, len(pcm) - 1, size), np.arange(len(pcm)), pcm).astype(np.float32)
            return pcm.astype(np.float32)
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("invalid") from exc

    def turn(self, *, text=None, wav=None, followup=False):
        if (text is None) == (wav is None):
            raise ValueError("Send text or a WAV file.")
        transcript = str(text or "").strip()
        stt_s = 0.0
        vad = None
        speech_found = True
        if wav is not None:
            try:
                samples = self._samples(wav)
                began = time.monotonic()
                class Capture:
                    def __init__(self, values):
                        self.blocks = [values[i:i + 512] for i in range(0, len(values), 512)]
                        self.closed = False
                    def poll_blocks(self):
                        out, self.blocks = self.blocks[:8], self.blocks[8:]
                        if not self.blocks:
                            self.closed = True
                        return out
                vad = {}
                result = self.stt.run(Capture(samples), patience_s=8.0 if followup else 20.0, stats=vad)
                stt_s = time.monotonic() - began
                transcript = result.text if result.kind == "final" else ""
                speech_found = bool(vad.get("speech_found"))
            except ValueError as error:
                if str(error) == "long":
                    raise ValueError("That WAV is over 20 seconds. Choose a shorter WAV and try again.")
                raise ValueError("That WAV is not mono or stereo 16-bit PCM. Choose a supported WAV and try again.")
            except Exception as error:
                raise RuntimeError(f"Speech recognition failed ({type(error).__name__}). Check the speech service and try again.") from error
        if not transcript and wav is not None and not speech_found:
            return {"transcript": "", "reply": "I didn't catch that. Try again after Hi, Stack Chan.", "stt_s": stt_s,
                    "model_s": 0.0, "tts_s": 0.0, "audio_wav_b64": "", "audio_seconds": 0.0,
                    "vad": vad, "speech_found": False, "dropped": True}
        if not transcript:
            raise ValueError("Enter a sentence or choose a WAV with speech.")
        if len(transcript) > 500:
            raise ValueError("That sentence is over 500 characters. Shorten it and try again.")
        try:
            began = time.monotonic()
            events = list(self.brain.stream_turn(TurnRequest(text=transcript, conversation_id="virtual-robot")))
            model_s = time.monotonic() - began
            reply = next((str(e.reply_text).strip() for e in reversed(events) if getattr(e, "reply_text", None)), "")
            if not reply:
                raise RuntimeError
        except Exception as error:
            code = getattr(getattr(error, "response", None), "status_code", None)
            detail = f"HTTP {code}" if code else type(error).__name__
            raise RuntimeError(f"The model did not answer ({detail}). Check the model service and try again.") from error
        try:
            began = time.monotonic()
            response = self.session.post(_url(self.config.llm.tts_url, "/v1/audio/speech"), json={"model": self.config.llm.tts_model, "input": reply, "response_format": "wav"}, timeout=60)
            response.raise_for_status()
            audio = response.content
            with wave.open(io.BytesIO(audio), "rb") as out:
                audio_seconds = out.getnframes() / out.getframerate()
            tts_s = time.monotonic() - began
        except Exception as error:
            code = getattr(getattr(error, "response", None), "status_code", None)
            detail = f"HTTP {code}" if code else type(error).__name__
            raise RuntimeError(f"Speech synthesis failed ({detail}). Check the speech service and try again.") from error
        return {"transcript": transcript, "reply": reply, "stt_s": stt_s, "model_s": model_s, "tts_s": tts_s, "audio_wav_b64": base64.b64encode(audio).decode("ascii"), "audio_seconds": audio_seconds, "vad": vad, "speech_found": speech_found, "dropped": False}
