#!/usr/bin/env python3
"""Replay one locally captured speech turn against the configured STT server."""
from __future__ import annotations

import argparse
import io
import os
import sys
import tomllib
import wave
from pathlib import Path

import numpy as np
import requests


def config_path() -> Path:
    return Path(os.environ.get("MAIPAI_ROBOT_TOML") or (Path.home() / ".config/maipai/robot.toml"))


def configured() -> tuple[str, str]:
    path = config_path()
    lab = Path.home() / "stackchan-models/hostdata-lab/robot.toml"
    if not path.is_file() and lab.is_file():
        path = lab
    try:
        with path.open("rb") as stream:
            llm = tomllib.load(stream).get("llm", {})
        return str(llm.get("stt_url") or ""), str(llm.get("model") or "")
    except (OSError, tomllib.TOMLDecodeError):
        return "", ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", type=Path, help="captured WAV file")
    parser.add_argument("--url", help="speech server base URL")
    args = parser.parse_args()
    configured_url, model = configured()
    url = (args.url or configured_url or "http://127.0.0.1:18001").rstrip("/")
    if url.endswith("/v1"):
        endpoint = url + "/audio/transcriptions"
    else:
        endpoint = url + "/v1/audio/transcriptions"
    try:
        raw = args.wav.read_bytes()
        with wave.open(io.BytesIO(raw), "rb") as wav:
            rate, channels, width = wav.getframerate(), wav.getnchannels(), wav.getsampwidth()
            frames = wav.readframes(wav.getnframes())
        if width != 2:
            print("The WAV must contain 16-bit PCM audio.", file=sys.stderr)
            return 2
        samples = np.frombuffer(frames, dtype="<i2").astype(np.float64) / 32768.0
        peak = float(np.max(np.abs(samples))) if samples.size else 0.0
        rms = float(np.sqrt(np.mean(np.square(samples)))) if samples.size else 0.0
        print(f"sample rate: {rate} Hz")
        print(f"channels: {channels}")
        print(f"seconds: {len(samples) / (rate * channels):.3f}")
        print(f"peak: {peak:.6f}")
        print(f"rms: {rms:.6f}")
        with requests.Session() as session:
            response = session.post(endpoint, files={"file": ("speech.wav", raw, "audio/wav")}, data={"model": model} if model else None, timeout=30)
            response.raise_for_status()
            print(f"text: {str(response.json().get('text', '')).strip()}")
        return 0
    except OSError:
        print("Could not read the WAV file. Check its path and permissions.", file=sys.stderr)
        return 1
    except wave.Error:
        print("The WAV file is invalid. Use a captured WAV file.", file=sys.stderr)
        return 1
    except requests.RequestException:
        print("Could not reach the speech server. Check --url and make sure the server is running.", file=sys.stderr)
        return 1
    except ValueError:
        print("The speech server returned an unreadable response. Check the server endpoint.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
