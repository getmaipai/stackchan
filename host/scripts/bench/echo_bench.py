"""FIX-31: score StackChan's echo canceling from a recorded trace.

    python scripts/bench/echo_bench.py TRACE [TRACE ...]

A trace holds the host's own "unit aec trace" log lines and, one JSON object per line,
what the person running the bench saw:

    {"kind": "reply_start"}                     one per reply (50 at default, 50 at full volume)
    {"kind": "speech_start", "self": true}      the robot heard itself and opened a turn
    {"kind": "interrupt", "detected_ms": 310}   spoke over a reply; null when never heard

`aec_trace` JSON objects with mic_rms, ref_rms and out_rms are read like the log line.
PASS needs no self-triggered turn in 100 replies, at least 25 dB of reduction and at least
18 of 20 interruptions caught within 500 ms. Record the reduction traces while nobody talks:
a person's voice during playback would read as echo that was not removed.

This script only reads; it plays nothing and changes no setting.
"""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

MIN_REPLIES = 100
MIN_REDUCTION_DB = 25.0
MIN_INTERRUPTS = 20
MIN_CAUGHT_SHARE = 0.9  # 18 of 20
INTERRUPT_LIMIT_MS = 500
# Below this reference level nothing is playing, so the frame says nothing about echo.
REF_FLOOR_RMS = 50

LOG_LINE = re.compile(r"unit aec trace: mic ([\d.]+), ref ([\d.]+), out ([\d.]+)")


def read_events(text: str) -> list[dict]:
    events: list[dict] = []
    for line in text.splitlines():
        match = LOG_LINE.search(line)
        if match:
            mic, ref, out = (float(value) for value in match.groups())
            events.append({"kind": "aec_trace", "mic_rms": mic, "ref_rms": ref, "out_rms": out})
        elif line.lstrip().startswith("{"):
            events.append(json.loads(line))
    return events


def analyze(events: list[dict]) -> dict:
    replies = sum(e.get("kind") == "reply_start" for e in events)
    self_triggered = sum(e.get("kind") == "speech_start" and bool(e.get("self")) for e in events)
    echo = [
        e
        for e in events
        if e.get("kind") == "aec_trace"
        and (e.get("ref_rms") or 0) >= REF_FLOOR_RMS
        and (e.get("mic_rms") or 0) > 0
    ]
    reduction = None
    if echo:
        # Energy in against energy out over every frame with playback, not a mean of ratios.
        mic = sum(e["mic_rms"] ** 2 for e in echo)
        out = sum(max(float(e.get("out_rms") or 0), 1.0) ** 2 for e in echo)
        reduction = 10 * math.log10(mic / out)
    interrupts = [e for e in events if e.get("kind") == "interrupt"]
    caught = sum(
        e.get("detected_ms") is not None and e["detected_ms"] <= INTERRUPT_LIMIT_MS
        for e in interrupts
    )
    passed = (
        replies >= MIN_REPLIES
        and self_triggered == 0
        and reduction is not None
        and reduction >= MIN_REDUCTION_DB
        and len(interrupts) >= MIN_INTERRUPTS
        and caught >= MIN_CAUGHT_SHARE * len(interrupts)
    )
    return {
        "replies": replies,
        "self_triggered": self_triggered,
        "echo_reduction_db": reduction,
        "interrupts": len(interrupts),
        "interrupts_caught": caught,
        "verdict": "PASS" if passed else "FAIL",
    }


def main(argv: list[str]) -> int:
    if not argv:
        print(
            "Give at least one trace file: python scripts/bench/echo_bench.py TRACE",
            file=sys.stderr,
        )
        return 2
    events: list[dict] = []
    for name in argv:
        events += read_events(Path(name).read_text(encoding="utf-8"))
    report = analyze(events)
    reduction = report["echo_reduction_db"]
    measured = "not measured" if reduction is None else f"{reduction:.1f} dB"
    print(f"replies {report['replies']} (needs {MIN_REPLIES})")
    print(f"self-triggered turns {report['self_triggered']} (needs 0)")
    print(f"echo reduction {measured} (needs {MIN_REDUCTION_DB:.0f})")
    caught = f"{report['interrupts_caught']} of {report['interrupts']}"
    print(f"interruptions caught {caught} (needs 18 of 20)")
    print(f"Verdict: {report['verdict']}")
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
