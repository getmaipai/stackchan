"""Time the built-in voices (Piper, Kokoro, Kitten) on this computer and write their clips as wavs. Plays nothing.

One engine per process, so the resident memory of each is its own::

    uv run python scripts/measure_voices.py piper  --pack <vits-piper folder> --out <dir>
    uv run python scripts/measure_voices.py kokoro --pack <kokoro folder> --out <dir> --voice af_heart --voice am_michael
    uv run python scripts/measure_voices.py kitten --pack <kitten folder> --out <dir>
    uv run python scripts/measure_voices.py transcribe --stt <moonshine folder> --out <dir>

Each run prints one JSON line per (voice, text): time to first audio (the first sentence done), the whole reply, the audio length and the real-time
factor (synthesis seconds per audio second), medians over ``--repeats`` warm runs, plus the first cold run and the engine's load time and memory.
``transcribe`` reads every wav in ``--out`` with Moonshine and prints what it heard, as an intelligibility check.
"""

from __future__ import annotations

import argparse
import json
import resource
import statistics
import sys
import time
import wave
from pathlib import Path

import numpy as np

ONE = "Hello, I am your little robot, and I am happy to see you."
THREE = "Hello, I am your little robot. The weather today is mild, with a light breeze from the west. Would you like me to set a timer for the tea?"
TEXTS = {"one_sentence": ONE, "three_sentences": THREE}


def _rss_mb() -> float:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / 1e6 if sys.platform == "darwin" else peak / 1e3  # macOS reports bytes, Linux kilobytes


def _write_wav(path: Path, samples: np.ndarray, rate: int) -> None:
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())


def _run(engine, text: str) -> tuple[float, float, np.ndarray, int]:
    began = time.perf_counter()
    first = None
    parts, rate = [], 0
    for segment in engine.synthesize(text):
        if first is None:
            first = time.perf_counter() - began
        parts.append(segment.samples)
        rate = segment.sample_rate
    total = time.perf_counter() - began
    return first or total, total, np.concatenate(parts), rate


def synth(args) -> None:
    from maipai_bot_host.speech import kokoro_tts
    from maipai_bot_host.speech.sherpa_engines import PiperTts

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    before = _rss_mb()
    began = time.perf_counter()
    if args.engine == "piper":
        pack = Path(args.pack)
        engine = PiperTts("local", next(iter(sorted(pack.glob("*.onnx")))), pack / "tokens.txt", pack / "espeak-ng-data", num_threads=args.threads)
        voices = [None]
    else:
        engine = kokoro_tts.build(args.engine, args.pack, num_threads=args.threads)
        voices = args.voice or list(engine.voice_ids)[:3]
    load_s = time.perf_counter() - began
    for voice in voices:
        if voice is not None:
            engine.select_voice(voice)
        for label, text in TEXTS.items():
            cold_first, cold_total, samples, rate = _run(engine, text)
            firsts, totals = [], []
            for _ in range(args.repeats):
                f, t, samples, rate = _run(engine, text)
                firsts.append(f)
                totals.append(t)
            audio_s = len(samples) / rate
            _write_wav(out / f"{args.engine}-{voice or 'ljspeech'}-{label}.wav", samples, rate)
            print(json.dumps({
                "engine": args.engine, "voice": voice or "ljspeech", "text": label, "threads": args.threads,
                "cold_first_audio_s": round(cold_first, 3), "first_audio_s": round(statistics.median(firsts), 3),
                "reply_s": round(statistics.median(totals), 3), "audio_s": round(audio_s, 2), "rtf": round(statistics.median(totals) / audio_s, 3),
                "load_s": round(load_s, 2), "rss_mb_before": round(before), "rss_mb_peak": round(_rss_mb()),
            }), flush=True)


def transcribe(args) -> None:
    from maipai_bot_host.speech.sherpa_engines import MoonshineStt
    from maipai_bot_host.speech.tts_playback import resample_audio

    stt = MoonshineStt(args.stt)
    for path in sorted(Path(args.out).glob("*.wav")):
        with wave.open(str(path)) as handle:
            rate = handle.getframerate()
            samples = np.frombuffer(handle.readframes(handle.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
        heard = stt.transcribe(resample_audio(samples, rate, 16000), 16000)
        print(json.dumps({"clip": path.name, "heard": heard}), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("engine", choices=("piper", "kokoro", "kitten", "transcribe"))
    parser.add_argument("--pack", help="the unpacked voice package folder")
    parser.add_argument("--out", required=True, help="where the wavs are written (and read by transcribe)")
    parser.add_argument("--voice", action="append", help="a voice id; repeat for several (default: the first three)")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--stt", help="the Moonshine folder for transcribe")
    args = parser.parse_args()
    if args.engine == "transcribe":
        transcribe(args)
    else:
        if not args.pack:
            parser.error("--pack names the unpacked voice folder. Pass it and run again.")
        synth(args)


if __name__ == "__main__":
    main()
