"""Replay recorded turns through the real LocalSttClient end-of-turn logic on a virtual clock (no robot, no wall wait).

Usage: uv run python bench/replay_endpoint.py [--early S] [--gaps 0.3,0.5,0.7]
Prints, per clip, the quiet wait the turn really used and the words it ended with, then a splice test: two clips
joined with a pause of each gap length, reporting whether the turn was cut off after the first sentence.
"""
from __future__ import annotations

import argparse, glob, json, os, wave
from pathlib import Path

import numpy as np

from maipai_bot_host.speech import local_speech as ls

DEBUG = Path(os.environ.get("MAIPAI_DEV_AUDIO_DIR", Path.home() / "stackchan-models/hostdata-lab/audio-debug"))
MODEL = Path.home() / "stackchan-models/hostdata/local-stack/stt/sherpa-onnx-moonshine-tiny-en-int8"


class Clock:
    t = 1000.0

    @classmethod
    def monotonic(cls):
        return cls.t

    @classmethod
    def sleep(cls, s):
        cls.t += s


class Capture:
    """Feeds 32 ms blocks, one per virtual block time; silence forever after the clip (like a live mic)."""

    def __init__(self, samples):
        self.s = samples
        self.i = 0
        self.closed = False
        self.last_loud_at = 0.0

    def poll_blocks(self):
        n = 512
        if self.i + n > len(self.s):
            blk = np.zeros(n, dtype=np.float32)
        else:
            blk = self.s[self.i:self.i + n]
        self.i += n
        Clock.t += 0.032
        return [blk]


def load(path):
    with wave.open(str(path)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768


def trim(x):
    n = len(x) // 512 * 512
    r = np.sqrt((x[:n].astype(np.float64).reshape(-1, 512) ** 2).mean(axis=1))
    loud = np.nonzero(r > 0.012)[0]
    return x[: (loud[-1] + 1) * 512] if loud.size else x


def lead(x):
    n = len(x) // 512 * 512
    r = np.sqrt((x[:n].astype(np.float64).reshape(-1, 512) ** 2).mean(axis=1))
    loud = np.nonzero(r > 0.012)[0]
    return x[max(0, (loud[0] - 3) * 512):] if loud.size else x


def replay(samples, engine, wait="normal", tail_s=3.0):
    samples = np.concatenate([samples, np.zeros(int(16000 * tail_s), np.float32)])
    ls.time.monotonic, ls.time.sleep = Clock.monotonic, Clock.sleep
    client = ls.LocalSttClient(None, engine=lambda: engine, wait=lambda: wait, wake_patience_s=60)
    cap = Capture(samples)
    res = client.run(cap)
    # last loud sample: used = audio consumed beyond the last block above 0.02 rms
    blocks = samples[: (len(samples) // 512) * 512].reshape(-1, 512)
    rms = np.sqrt((blocks.astype(np.float64) ** 2).mean(axis=1))
    loud = np.nonzero(rms > 0.012)[0]
    last = (loud[-1] + 1) * 0.032 if loud.size else 0.0
    consumed = cap.i / 16000
    return res.text, round(consumed - last, 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--early", type=float)
    ap.add_argument("--gaps", default="0.3,0.4,0.5,0.6,0.8")
    a = ap.parse_args()
    if a.early is not None:
        ls.EARLY_QUIET_S = a.early
    from maipai_bot_host.speech.sherpa_engines import MoonshineStt

    eng = MoonshineStt(MODEL)
    clips = []
    for jf in sorted(glob.glob(str(DEBUG / "turn-*.json"))):
        j = json.load(open(jf))
        if j["outcome_kind"] == "final" and j["text"].strip():
            clips.append((Path(jf).stem, load(jf[:-5] + ".wav"), j["text"]))
    waits = []
    for name, s, t in clips:
        text, w = replay(s, eng)
        waits.append(w)
        print(f"{name} quiet_used={w:.2f}s text={text!r}")
    if waits:
        print(f"quiet wait median {np.median(waits):.2f} p90 {np.percentile(waits, 90):.2f} over {len(waits)} clips (early={ls.EARLY_QUIET_S})")
    # splice test
    first = [c for c in clips if c[2].strip() in ("What time is it?", "What is your name?")]
    second = [c for c in clips if c[2].strip() in ("Tell me a short joke.", "How are you today?")]
    cut = total = 0
    for g in [float(x) for x in a.gaps.split(",")]:
        row = []
        for f in first:
            for sec in second:
                mix = np.concatenate([trim(f[1]), np.zeros(int(16000 * g), np.float32), lead(sec[1])])
                text, _ = replay(mix, eng)
                bad = len(text.split()) <= len(f[2].split()) + 1
                if os.environ.get('V'): print('   ', g, repr(text))
                row.append(bad)
        print(f"gap {g:.1f}s: cut off {sum(row)} of {len(row)}")
        cut += sum(row); total += len(row)


if __name__ == "__main__":
    main()
