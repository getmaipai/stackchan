#!/usr/bin/env python3
"""Compare sherpa-onnx Moonshine models against the same macOS voice samples.

Example:
  uv run --project host --extra kws python scripts/stt-compare.py \
    --tiny-dir /tmp/models/sherpa-onnx-moonshine-tiny-en-int8 \
    --base-dir /tmp/models/sherpa-onnx-moonshine-base-en-int8

The model directories are read only. Audio and worker manifests live in a
temporary directory unless --work-dir is supplied.
"""

from __future__ import annotations

import argparse
import json
import re
import resource
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

SENTENCES = (
    "When is the new Dune movie coming out?",
    "What did you think I said?",
    "Who is the president?",
    "What's the weather in Paris?",
    "Play tic tac toe.",
    "Set a timer for ten minutes.",
    "How tall is the Eiffel Tower?",
    "Tell me about Spider-Man.",
    "When does the new Avatar movie come out?",
    "I'm making cherry slushies.",
    "My wife likes strawberries.",
    "Stop.",
)
VOICES = ("Samantha", "Daniel")


def _normalize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def word_error_rate(reference: str, hypothesis: str) -> float:
    """Word edit distance divided by the number of reference words."""
    ref, hyp = _normalize(reference), _normalize(hypothesis)
    row = list(range(len(hyp) + 1))
    for i, word in enumerate(ref, 1):
        next_row = [i]
        for j, heard in enumerate(hyp, 1):
            next_row.append(min(next_row[-1] + 1, row[j] + 1, row[j - 1] + (word != heard)))
        row = next_row
    return row[-1] / max(1, len(ref))


def _audio_files(root: Path) -> list[dict[str, str]]:
    """Generate each voice/text pair as 16 kHz, mono, signed 16-bit PCM WAV."""
    samples: list[dict[str, str]] = []
    for voice in VOICES:
        for index, sentence in enumerate(SENTENCES):
            stem = f"{voice.lower()}-{index:02d}"
            aiff, wav = root / f"{stem}.aiff", root / f"{stem}.wav"
            subprocess.run(["say", "-v", voice, "-o", str(aiff), sentence], check=True)
            subprocess.run(
                ["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", str(aiff), str(wav)],
                check=True,
            )
            aiff.unlink()
            with wave.open(str(wav), "rb") as audio:
                if audio.getframerate() != 16000 or audio.getnchannels() != 1:
                    raise RuntimeError(f"{wav} is not 16 kHz mono audio")
            samples.append({"voice": voice, "reference": sentence, "wav": str(wav)})
    return samples


def _decode_worker(model_dir: Path, manifest: Path) -> int:
    try:
        import numpy as np
        import sherpa_onnx
    except ImportError as exc:
        raise SystemExit(f"Missing runtime dependency: {exc}. Run `uv sync --extra kws` in host/.")

    model = str(model_dir)
    recognizer = sherpa_onnx.OfflineRecognizer.from_moonshine(
        preprocessor=str(Path(model) / "preprocess.onnx"),
        encoder=str(Path(model) / "encode.int8.onnx"),
        uncached_decoder=str(Path(model) / "uncached_decode.int8.onnx"),
        cached_decoder=str(Path(model) / "cached_decode.int8.onnx"),
        tokens=str(Path(model) / "tokens.txt"),
        num_threads=2,
    )
    results = []
    for sample in json.loads(manifest.read_text(encoding="utf-8")):
        with wave.open(sample["wav"], "rb") as audio:
            frames = audio.readframes(audio.getnframes())
        pcm = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
        stream = recognizer.create_stream()
        stream.accept_waveform(16000, pcm)
        start = time.perf_counter()
        recognizer.decode_stream(stream)
        seconds = time.perf_counter() - start
        transcript = str(stream.result.text).strip()
        results.append({
            **sample,
            "transcript": transcript,
            "wer": word_error_rate(sample["reference"], transcript),
            "decode_s": seconds,
        })
    # Darwin reports ru_maxrss in bytes; other supported hosts report KiB.
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_mib = peak / (1024 * 1024 if sys.platform == "darwin" else 1024)
    print(json.dumps({"results": results, "peak_mib": peak_mib}))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tiny-dir", type=Path)
    parser.add_argument("--base-dir", type=Path)
    parser.add_argument("--work-dir", type=Path, help="Keep generated WAVs and manifest in this directory")
    parser.add_argument("--_worker", nargs=2, metavar=("MODEL_DIR", "MANIFEST"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args._worker:
        return _decode_worker(Path(args._worker[0]), Path(args._worker[1]))
    models = [(name, path) for name, path in (("tiny", args.tiny_dir), ("base", args.base_dir)) if path]
    if not models:
        parser.error("pass at least one model directory with --tiny-dir or --base-dir")
    for name, directory in models:
        if not directory.is_dir():
            parser.error(f"{name} model directory does not exist: {directory}")

    keep_work = args.work_dir is not None
    if keep_work:
        work = args.work_dir
        work.mkdir(parents=True, exist_ok=True)
        return _compare(models, work)
    with tempfile.TemporaryDirectory(prefix="stackchan-stt-compare-") as temp:
        return _compare(models, Path(temp))


def _compare(models: list[tuple[str, Path]], work: Path) -> int:
    samples = _audio_files(work)
    manifest = work / "samples.json"
    manifest.write_text(json.dumps(samples), encoding="utf-8")
    model_data = {}
    for name, directory in models:
        command = [sys.executable, str(Path(__file__).resolve()), "--_worker", str(directory), str(manifest)]
        completed = subprocess.run(command, check=True, capture_output=True, text=True)
        model_data[name] = json.loads(completed.stdout)

    print("Model summary")
    print("model  mean WER  mean decode s  max decode s  peak memory MiB")
    for name, _ in models:
        rows = model_data[name]["results"]
        mean_wer = sum(row["wer"] for row in rows) / len(rows)
        mean_s = sum(row["decode_s"] for row in rows) / len(rows)
        max_s = max(row["decode_s"] for row in rows)
        print(f"{name:<6} {mean_wer:>8.3f}  {mean_s:>12.3f}  {max_s:>12.3f}  {model_data[name]['peak_mib']:>15.1f}")
    print("\nPer utterance")
    print("voice     reference | " + " | ".join(f"{name}: transcript / WER / decode s" for name, _ in models))
    for i, sample in enumerate(samples):
        fields = [f"{sample['voice']:<9} {sample['reference']}"]
        for name, _ in models:
            result = model_data[name]["results"][i]
            fields.append(f"{result['transcript']} / {result['wer']:.3f} / {result['decode_s']:.3f}")
        print(" | ".join(fields))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
