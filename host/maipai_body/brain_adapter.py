"""Body services supplied to the shared brain framework."""

from __future__ import annotations

import importlib
import time
import wave
from pathlib import Path
from typing import Any


def _push_state(event: str, error: BaseException | None = None):
    from maipai_body import brain_state_push

    if event == "data":
        return brain_state_push.data_scope()
    if event == "ai_ok":
        brain_state_push.ai_ok()
    elif event == "ai_failed" and error is not None:
        brain_state_push.ai_failed(error)
    return None


def _unit_timezone(unit_id: str) -> str | None:
    from maipai_body.unit_extras import ClockStore, zone_iana

    zone_id = ClockStore().get(unit_id)
    return zone_iana(zone_id) if zone_id else None


def _time_speech(paths: dict[str, str]) -> dict[str, Any]:
    try:
        import numpy as np
        from maipai_bot_host.speech.sherpa_engines import MoonshineStt, PiperTts

        stt = MoonshineStt(paths["stt_model_dir"])
        tts = PiperTts("local", paths["tts_model"], paths["tts_tokens"], paths["tts_data_dir"])
        clip = Path(paths["stt_model_dir"]) / "test_wavs" / "0.wav"
        if clip.is_file():
            with wave.open(str(clip)) as handle:
                rate = handle.getframerate()
                samples = np.frombuffer(handle.readframes(handle.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        else:
            rate, samples = 16000, np.zeros(16000 * 3, dtype=np.float32)
        started = time.monotonic()
        heard = stt.transcribe(samples, rate)
        stt_s = time.monotonic() - started
        started = time.monotonic()
        next(iter(tts.synthesize("Hello. This is a test.")), None)
        return {"stt_s": round(stt_s, 2), "stt_clip_s": round(len(samples) / rate, 1), "stt_heard": heard[:60], "tts_first_sentence_s": round(time.monotonic() - started, 2)}
    except Exception:
        return {}


def _wake_phrase() -> str:
    from maipai_body.bodies.stackchan import barge

    return " ".join(word.capitalize() for word in barge.DEFAULT_PHRASES[0].split())


def configure() -> None:
    from maipai_bot_host import services
    services.configure(
        {
            "load_config": lambda: importlib.import_module("maipai_body.config").load_config(),
            "push_state": _push_state,
            "pairing_path": lambda: importlib.import_module("maipai_body.bodies.stackchan.xiaozhi.pairing").default_pairing_path(),
            "load_spec_assets": lambda: importlib.import_module("maipai_bot_host.link.assets").load_spec_assets(importlib.import_module("maipai_bot_host.link.assets").SPEC_ASSETS_PATH),
            "wake_phrase": _wake_phrase,
            "unit_timezone": _unit_timezone,
            "load_normalizer": lambda: importlib.import_module("maipai_bot_host.speech.normalize").load_normalizer(),
            "resample_audio": lambda *args: importlib.import_module("maipai_bot_host.speech.tts_playback").resample_audio(*args),
            "local_stt_types": lambda: _speech_types("MoonshineStt"),
            "local_tts_types": lambda: _speech_types("PiperTts"),
            "pack_tts": lambda config: importlib.import_module("maipai_bot_host.speech.local_speech")._pack_tts(config),
            "time_speech": _time_speech,
        }
    )


def _speech_types(engine_name: str):
    module = importlib.import_module("maipai_bot_host.speech.sherpa_engines")
    return module.EngineUnavailable, getattr(module, engine_name)
