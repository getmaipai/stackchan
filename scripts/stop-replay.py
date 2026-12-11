#!/usr/bin/env python3
"""Replay audio through the real stop-word spotter and print hypotheses and hits.

Placement: repo dev tool (host). No audible output: wavs are read and written, never played.

Run from the repo root (it adds host/ to the path):

  cd host && uv run --extra kws python ../scripts/stop-replay.py replay WAV_OR_DIR... [--opus] [--probe]
  cd host && uv run --extra kws python ../scripts/stop-replay.py sweep  WAV_OR_DIR... [--thresholds ...] [--scores ...] [--phases ...]
  cd host && uv run --extra kws python ../scripts/stop-replay.py make-corpus [--out DIR]

The model comes from MAIPAI_KWS_MODELS_DIR (a folder holding the four model files and bpe.model, what
``ensure_kws_model`` unpacks) or from the host cache (``--cache-dir``, default ~/.cache/maipai-body).
The spotter is built by ``kws.build_stop_detector``, the same call the host makes, so a replay is the
live detector fed one 32 ms block at a time. ``--opus`` sends the audio through Opus 16 kHz mono 60 ms
packets and the host's own ``PlaybackStopAudio`` (the path of a speaking-time uplink packet).

File names say what is expected: ``pos__...`` should hit (an optional ``pos__<phrase>__...`` names the
phrase, underscores for spaces), ``neg__...`` must not hit. Any other name is just replayed.
The debug clips of ``MAIPAI_STOP_DEBUG_DIR`` (``stop-*.wav``) are replayed the same way, unlabeled.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import subprocess
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "host"))

import numpy as np  # noqa: E402

SAMPLE_RATE = 16000
BLOCK = 512
TAIL_S = 0.6  # silence after the clip: playback keeps flowing in the live path, so the last token can decode

# Words people say, and the replies the robot speaks (none contains a stop phrase).
POSITIVE_PHRASES = ("stop", "quiet", "shut up", "stop it", "be quiet", "enough", "cancel", "never mind", "hush")
REQUIRED_PHRASES = ("stop", "quiet", "shut up")
SAY_VOICES = ("Samantha", "Alex", "Daniel", "Karen", "Moira", "Fred", "Kathy", "Ralph", "Tessa", "Rishi")
BACKGROUND_DB = (None, -12.0, -6.0, 0.0)  # robot residual versus the spoken word; None means no background
ROBOT_REPLIES = (
    "Good morning. It is sunny today, with a high of about seventy two degrees and a light breeze from the west.",
    "I found three things on your calendar this afternoon. The first one is a dentist visit at two o'clock.",
    "Sure. Here is a short story. Once there was a little lighthouse on a rocky island, and every night it sang.",
    "The capital of Australia is Canberra, not Sydney. It was chosen as a compromise between the two big cities.",
    "To make pancakes, mix one cup of flour with a cup of milk, an egg, and a pinch of salt, then fry them gently.",
    "Your timer for the pasta has twelve minutes left. I will tell you when it is nearly done.",
    "That is a great question. Honeybees dance to tell each other where the flowers are, and how far away.",
    "I am doing well, thank you for asking. It has been a calm day here, and I have been watching the rain.",
    "The moon is about three hundred eighty four thousand kilometers from the earth, which light crosses in a second.",
    "Here are three ideas for the weekend: a walk by the river, a board game after dinner, or a movie night at home.",
    "Okay, I have added milk, eggs and bread to your shopping list. Would you like me to add anything else?",
    "Frogs breathe through their skin as well as their lungs, which is why they like to stay damp and cool.",
    "The train to the city leaves at seven fifteen and takes about forty minutes, so you have plenty of time.",
    "Let me think about that for a moment. I believe the answer is seventeen, because three times five is fifteen, plus two.",
    "A rainbow appears when sunlight passes through raindrops, bends, and splits into many different colors.",
    "I can help with that. First, open the lid and rinse the beans. Then cover them with fresh water and wait.",
    "The tallest mountain on earth is Everest, which stands at just under nine thousand meters above sea level.",
    "Here is a riddle for you. What has hands, but cannot clap? I will give you a few seconds to think.",
    "Your package should arrive on Thursday between noon and four. I will remind you that morning.",
    "Sleep is when your brain tidies up. It sorts the day's memories and clears away things you do not need.",
    "Penguins are birds that cannot fly, but they are excellent swimmers, and they huddle together to stay warm.",
    "It is a quarter past six. Dinner is in about half an hour, and the oven is already warm.",
    "Gentle reminder that it is almost bedtime for the little ones. Shall I dim the lights in the hallway?",
    "The recipe calls for two tablespoons of olive oil, a clove of garlic, and a handful of fresh basil leaves.",
    "Octopuses have three hearts and blue blood, and each of their arms has a bit of its own little brain.",
)


# Other people talking in the room; none holds a stop phrase.
TALK_LINES = (
    "Can you pass the salt, please? I think the soup needs a little more.",
    "We should leave at about eight so we are not late for the train.",
    "Did you see the game last night? The second half was unbelievable.",
    "I left my keys on the kitchen table, so could you check for me?",
    "She said the meeting moved to Thursday afternoon, after lunch.",
    "Let's order pizza tonight, and maybe get a salad on the side.",
    "The kids are doing their homework in the other room right now.",
    "Remember to turn off the oven before we go out for the evening.",
    "It looks like rain, so take an umbrella when you walk the dog.",
    "I just talked to grandma, and she is coming over on Sunday.",
    "Where did you put the red folder with all the school papers?",
    "That movie was a bit long, but the ending was really nice.",
    "Could you turn the music down a little? I am on the phone.",
    "The plumber will come tomorrow morning to fix the kitchen sink.",
    "We ran out of milk again, so I will pick some up later today.",
    "He told me the new restaurant downtown opens next weekend.",
    "I think the blue jacket looks better with those shoes, honestly.",
    "Please close the window, because it is getting cold in here.",
    "Our flight lands at noon, then we take a taxi to the hotel.",
    "Maybe we can call them back after dinner, when things are calmer.",
)


def load_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as f:
        if f.getframerate() != SAMPLE_RATE or f.getnchannels() != 1 or f.getsampwidth() != 2:
            raise SystemExit(f"{path} must be 16 kHz mono 16-bit. Convert it with afconvert -f WAVE -d LEI16@16000 -c 1.")
        return np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").astype(np.float32) / 32768.0


def save_wav(path: Path, samples: np.ndarray) -> None:
    pcm = (np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SAMPLE_RATE)
        f.writeframes(pcm.tobytes())


def rms(samples: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(samples)))) if samples.size else 0.0


def gather(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for item in paths:
        p = Path(item)
        files.extend(sorted(p.glob("*.wav")) if p.is_dir() else [p])
    if not files:
        raise SystemExit("No wav files found. Pass wav files or a folder of them.")
    return files


def expectation(path: Path) -> tuple[str, str | None]:
    """('pos'|'neg'|'any', phrase or None) from the file name."""
    parts = path.stem.split("__")
    if parts[0] == "pos":
        return "pos", (parts[1].replace("_", " ") if len(parts) > 1 else None)
    if parts[0] == "neg":
        return "neg", None
    return "any", None


def model_dir(args) -> Path | None:
    env = os.environ.get("MAIPAI_KWS_MODELS_DIR")
    return Path(env) if env else None


def build_detector(args, threshold=None, score=None, probe=False, phases=None, paths=None):
    from maipai_bot_host.speech import kws

    cache = Path(args.cache_dir) if args.cache_dir else Path.home() / ".cache" / "maipai-body"
    return kws.build_stop_detector(
        cache,
        probe=probe,
        threshold=kws.STOP_KEYWORDS_THRESHOLD if threshold is None else threshold,
        score=kws.STOP_KEYWORDS_SCORE if score is None else score,
        probe_threshold=args.probe_threshold,
        model_dir=model_dir(args),
        phases=kws.STOP_PHASES if phases is None else phases,
        max_active_paths=kws.STOP_MAX_ACTIVE_PATHS if paths is None else paths,
    )


def opus_packets(samples: np.ndarray) -> list[bytes]:
    import av

    encoder = av.CodecContext.create("libopus", "w")
    encoder.sample_rate = SAMPLE_RATE
    encoder.layout = "mono"
    encoder.format = "s16"
    encoder.bit_rate = 24000
    encoder.options = {"frame_duration": "60", "application": "voip"}
    encoder.open()
    frame_len = 960  # 60 ms
    pcm = (np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2")
    pcm = np.pad(pcm, (0, (-len(pcm)) % frame_len))
    packets: list[bytes] = []
    for i in range(0, len(pcm), frame_len):
        frame = av.AudioFrame.from_ndarray(pcm[i : i + frame_len].reshape(1, -1), format="s16", layout="mono")
        frame.sample_rate = SAMPLE_RATE
        frame.pts = i
        packets.extend(bytes(p) for p in encoder.encode(frame))
    packets.extend(bytes(p) for p in encoder.encode(None))
    return packets


def replay_one(detector, samples: np.ndarray, *, opus: bool) -> tuple[list[tuple[str, float]], list[str]]:
    """Feed one clip; return [(phrase, seconds)] and the probe's near misses."""
    padded = np.concatenate((samples, np.zeros(int(TAIL_S * SAMPLE_RATE), np.float32)))
    detector.reset()
    hits: list[tuple[str, float]] = []
    if opus:
        from maipai_body.bodies.stackchan.turn import PlaybackStopAudio

        audio = PlaybackStopAudio()
        for n, packet in enumerate(opus_packets(padded)):
            phrase = audio.feed(packet, detector)
            if phrase:
                hits.append((phrase, (n + 1) * 0.06))
    else:
        for i in range(0, len(padded) - BLOCK + 1, BLOCK):
            phrase = detector.accept(padded[i : i + BLOCK])
            if phrase:
                hits.append((phrase, (i + BLOCK) / SAMPLE_RATE))
    return hits, detector.take_hypotheses()


def cmd_replay(args) -> int:
    files = gather(args.paths)
    detector = build_detector(args, args.threshold, args.score, probe=args.probe, phases=args.phases, paths=args.max_paths)
    pos = pos_hit = pos_exact = neg = neg_false = 0
    for path in files:
        kind, want = expectation(path)
        hits, near = replay_one(detector, load_wav(path), opus=args.opus)
        first = hits[0][0] if hits else None
        verdict = ""
        if kind == "pos":
            pos += 1
            pos_hit += bool(hits)
            pos_exact += first == want if want else bool(hits)
            verdict = "HIT" if hits else "MISS"
        elif kind == "neg":
            neg += 1
            neg_false += bool(hits)
            verdict = "FALSE STOP" if hits else "ok"
        shown = ", ".join(f"{p}@{t:.2f}s" for p, t in hits) or "none"
        print(f"{path.name}: {verdict:10s} hits [{shown}] near misses [{', '.join(near) or 'none'}]")
    print(f"summary: files {len(files)}, positives hit {pos_hit}/{pos} (right phrase {pos_exact}), false stops {neg_false}/{neg}")
    return 1 if neg_false else 0


def parse_floats(text: str) -> list[float]:
    return [float(x) for x in text.split(",") if x.strip()]


def sweep_one(job):
    args, files, threshold, score, phases, paths = job
    clips = [(p, *expectation(p), load_wav(p)) for p in files]
    detector = build_detector(args, threshold, score, phases=phases, paths=paths)
    by_phrase: dict[str, list[int]] = {}
    by_bg: dict[str, list[int]] = {}
    pos = hit = neg = false = near = near_hit = 0
    false_by: dict[str, list[int]] = {}
    for path, kind, want, samples in clips:
        hits, _ = replay_one(detector, samples, opus=args.opus)
        if kind == "pos":
            pos += 1
            hit += bool(hits)
            if path.stem.endswith(("clean", "bg-12dB")):  # the conditions a working echo canceller leaves
                near += 1
                near_hit += bool(hits)
            for table, key in ((by_phrase, want or "any"), (by_bg, path.stem.split("__")[-1])):
                row = table.setdefault(key, [0, 0])
                row[0] += bool(hits)
                row[1] += 1
        elif kind == "neg":
            neg += 1
            false += bool(hits)
            group = "other talk" if "__talk" in path.stem else ("robot replies, residual level" if path.stem.endswith("__res") else "robot replies, loud")
            row = false_by.setdefault(group, [0, 0])
            row[0] += bool(hits)
            row[1] += 1
    head = (
        f"threshold {threshold:<5} score {score:<4} phases {phases} paths {paths:<2} "
        f"hits {hit}/{pos} ({100.0 * hit / max(pos, 1):.0f}%), clean or -12 dB {near_hit}/{near} "
        f"({100.0 * near_hit / max(near, 1):.0f}%), false stops {false}/{neg}"
    )
    head += "\n    false stops by group: " + "  ".join(f"{k}: {v[0]}/{v[1]}" for k, v in sorted(false_by.items()))
    if args.by_phrase:
        head += "\n    by phrase: " + "  ".join(f"{k}: {v[0]}/{v[1]}" for k, v in sorted(by_phrase.items()))
        head += "\n    by background: " + "  ".join(f"{k}: {v[0]}/{v[1]}" for k, v in sorted(by_bg.items()))
    return head


def cmd_sweep(args) -> int:
    from concurrent.futures import ProcessPoolExecutor

    files = gather(args.paths)
    grid = itertools.product(
        parse_floats(args.thresholds),
        parse_floats(args.scores),
        [int(x) for x in parse_floats(args.phases)],
        [int(x) for x in parse_floats(args.paths_list)],
    )
    jobs = [(args, files, *g) for g in grid]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for line in pool.map(sweep_one, jobs):
            print(line, flush=True)
    return 0


def cmd_make_corpus(args) -> int:
    """Spoken words (macOS `say`, saved to files, never played) over the robot's own Piper voice."""
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    replies = synth_replies(Path(args.tts_dir), out)
    words: dict[tuple[str, str], np.ndarray] = {}
    for voice in SAY_VOICES:
        for phrase in POSITIVE_PHRASES:
            aiff = out / f"_{voice}_{phrase.replace(' ', '_')}.aiff"
            wav = aiff.with_suffix(".wav")
            if subprocess.run(["say", "-v", voice, "-o", str(aiff), phrase], capture_output=True).returncode:
                print(f"voice {voice} is not installed; skipped", file=sys.stderr)
                break
            subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", str(aiff), str(wav)], check=True)
            words[(voice, phrase)] = load_wav(wav)
            aiff.unlink()
            wav.unlink()
    count = 0
    pick = itertools.count()
    for (voice, phrase), word in sorted(words.items()):
        word = word / max(rms(word), 1e-6) * 0.06  # the word at a fixed level; the background moves
        for db in BACKGROUND_DB:
            reply = replies[next(pick) % len(replies)]
            reply = reply / max(rms(reply), 1e-6)
            lead = int(rng.uniform(0.8, 3.0) * SAMPLE_RATE)
            length = max(len(reply), lead + len(word) + SAMPLE_RATE)
            mix = np.zeros(length, np.float32)
            if db is not None:
                bg = reply[:length] if len(reply) >= length else np.pad(reply, (0, length - len(reply)))
                mix += bg * (0.06 * 10 ** (db / 20.0))
            else:
                mix = np.zeros(lead + len(word) + SAMPLE_RATE, np.float32)
            mix[lead : lead + len(word)] += word
            tag = "clean" if db is None else f"bg{int(db)}dB"
            save_wav(out / f"pos__{phrase.replace(' ', '_')}__{voice}__{tag}.wav", mix)
            count += 1
    # Negatives: the robot's own speech alone at its residual level and 12 dB louder than that.
    negs = 0
    for n, reply in enumerate(replies):
        for label, level in (("res", 0.03), ("loud", 0.12)):
            save_wav(out / f"neg__reply{n:02d}__{label}.wav", reply / max(rms(reply), 1e-6) * level)
            negs += 1
    docs = synth_replies(Path(args.tts_dir), out, doc_sentences(args.doc_sentences)) if args.doc_sentences else []
    for n, reply in enumerate(docs):
        label, level = (("res", 0.03), ("loud", 0.12))[n % 2]
        save_wav(out / f"neg__doc{n:03d}__{label}.wav", reply / max(rms(reply), 1e-6) * level)
        negs += 1
    # More negatives: other people talking (macOS voices, never played), none with a stop phrase.
    talk = 0
    for n, text in enumerate(TALK_LINES):
        voice = SAY_VOICES[n % len(SAY_VOICES)]
        aiff, wav = out / "_t.aiff", out / "_t.wav"
        if subprocess.run(["say", "-v", voice, "-o", str(aiff), text], capture_output=True).returncode:
            continue
        subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", str(aiff), str(wav)], check=True)
        said = load_wav(wav)
        aiff.unlink()
        wav.unlink()
        save_wav(out / f"neg__talk{n:02d}__{voice}.wav", said / max(rms(said), 1e-6) * 0.06)
        talk += 1
    print(f"wrote {count} positive clips, {negs} robot-speech clips and {talk} other-talk clips to {out}")
    return 0


def doc_sentences(count: int) -> list[str]:
    """Plain sentences from docs/user, none containing a stop phrase: more of the robot's kind of speech."""
    import re

    banned = re.compile(r"stop|quiet|shut up|enough|cancel|never mind|hush", re.I)
    found: list[str] = []
    for md in sorted((Path(__file__).resolve().parents[1] / "docs" / "user").glob("*.md")):
        for line in md.read_text(encoding="utf-8").splitlines():
            if line.startswith(("#", "|", "-", "*", "`", ">", " ")) or "`" in line or "](" in line:
                continue
            for sentence in re.split(r"(?<=[.!?])\s+", line):
                if 50 <= len(sentence) <= 150 and re.fullmatch(r"[A-Za-z ,.'\-!?]+", sentence) and not banned.search(sentence):
                    found.append(sentence)
    step = max(1, len(found) // max(count, 1))
    return found[::step][:count]


def synth_replies(tts_dir: Path, out: Path, texts=ROBOT_REPLIES) -> list[np.ndarray]:
    """The robot's voice (Piper en_US-lessac-medium, speaker 0, speed 1.0) saying each reply, as 16 kHz float."""
    import sherpa_onnx
    from scipy.signal import resample_poly

    model = tts_dir / "en_US-lessac-medium.onnx"
    if not model.is_file():
        raise SystemExit(
            f"{model} is missing. Unpack vits-piper-en_US-lessac-medium.tar.bz2 from the k2-fsa/sherpa-onnx tts-models release "
            "and pass its folder with --tts-dir."
        )
    config = sherpa_onnx.OfflineTtsConfig(
        model=sherpa_onnx.OfflineTtsModelConfig(
            vits=sherpa_onnx.OfflineTtsVitsModelConfig(
                model=str(model), tokens=str(tts_dir / "tokens.txt"), data_dir=str(tts_dir / "espeak-ng-data")
            ),
            num_threads=2,
            provider="cpu",
        )
    )
    tts = sherpa_onnx.OfflineTts(config)
    replies = []
    for text in texts:
        audio = tts.generate(text, sid=0, speed=1.0)
        samples = np.asarray(audio.samples, dtype=np.float32)
        g = np.gcd(audio.sample_rate, SAMPLE_RATE)
        replies.append(resample_poly(samples, SAMPLE_RATE // g, audio.sample_rate // g).astype(np.float32))
    return replies


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache-dir", help="host model cache (default ~/.cache/maipai-body); MAIPAI_KWS_MODELS_DIR wins")
    ap.add_argument("--probe-threshold", type=float, default=0.05, help="threshold of the near-miss probe")
    sub = ap.add_subparsers(dest="cmd", required=True)
    rp = sub.add_parser("replay", help="replay wavs and print hits")
    rp.add_argument("paths", nargs="+")
    rp.add_argument("--threshold", type=float)
    rp.add_argument("--score", type=float)
    rp.add_argument("--probe", action="store_true", help="also show near misses from a low-threshold probe")
    rp.add_argument("--opus", action="store_true", help="send the audio through Opus and the host's PlaybackStopAudio")
    rp.add_argument("--phases", type=int, help="staggered streams on the one spotter")
    rp.add_argument("--max-paths", type=int, help="max active paths")
    rp.set_defaults(fn=cmd_replay)
    sw = sub.add_parser("sweep", help="try threshold and score pairs over labeled wavs")
    sw.add_argument("paths", nargs="+")
    sw.add_argument("--thresholds", default="0.1,0.15,0.2,0.25,0.3")
    sw.add_argument("--scores", default="1.0,1.5,2.0,3.0")
    sw.add_argument("--phases", default="1", help="comma list of stream counts")
    sw.add_argument("--paths-list", default="4", help="comma list of max active paths")
    sw.add_argument("--jobs", type=int, default=6, help="settings tried at once")
    sw.add_argument("--opus", action="store_true")
    sw.add_argument("--by-phrase", action="store_true")
    sw.set_defaults(fn=cmd_sweep)
    mk = sub.add_parser("make-corpus", help="make the labeled clips with say and the robot's Piper voice")
    mk.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / ".runs" / "stop-replay" / "corpus"))
    mk.add_argument("--tts-dir", default=str(Path(__file__).resolve().parents[1] / ".runs" / "stop-replay" / "tts" / "vits-piper-en_US-lessac-medium"))
    mk.add_argument("--doc-sentences", type=int, default=120, help="extra robot-voice replies made from docs/user sentences")
    mk.set_defaults(fn=cmd_make_corpus)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
