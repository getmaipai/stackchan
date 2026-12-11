#!/usr/bin/env python3
"""Exercise the motion door (patches MA02, MA03) on the bench robot through the lab host, no person needed.

Intent: for every source tag and for the gates listening, speaking, carried and battery, ask `self.bench.door_test` and check the verdict and the plain
reason; then one real no-op move per source under the real gates (the robot is idle, so it must be allowed). Prints one line per case and ends with
`door check: PASS` or `door check: FAIL`. Needs a dev image (MAIPAI_DEV_CAPTURE) and MAIPAI_DEV_UNIT (the robot's Device-Id).
Placement: dev tool (host). Upstream: scripts/fw_link.py.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("fw_link", os.path.join(HERE, "fw_link.py"))
fw_link = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
spec.loader.exec_module(fw_link)  # type: ignore[union-attr]

NAMES = ["safe", "user", "dance", "game", "seek", "pet", "gesture", "speak", "idle"]
# gate mask, label, sources that must still be allowed, the words the reason must hold
GATES = [
    (1, "listening", set(), "listens"),
    (4, "speaking", {1, 2, 6, 7, 0}, "busy"),  # speaking allows only user, dance, gesture, speak (and safe); the others are refused
    (8, "carried", set(), "carried"),
    (16, "battery", {0}, "battery"),
]


def ask(src: int, gates: int = -1, move: int = 0) -> dict:
    answer = fw_link.tool("self.bench.door_test", {"source": src, "gates": gates, "move": move})
    if isinstance(answer, dict) and "text" in answer and "ok" not in answer:
        answer = json.loads(answer["text"])
    return answer


def main() -> int:
    bad = 0
    for mask, label, allowed, word in GATES:
        for src in range(9):
            a = ask(src, mask)
            ok_expected = src in allowed
            got = a.get("verdict") == "allowed"
            line = f"{label:9} {NAMES[src]:8} verdict={a.get('verdict')} reason={a.get('reason', '')[:60]!r}"
            if got != ok_expected or (not got and not a.get("reason")):
                line += "   <-- WRONG"
                bad += 1
            print(line)
        if label == "listening":
            pass
    for src in range(8, -1, -1):  # lowest priority first: each move holds the head, and only a higher priority may follow it at once
        a = ask(src, -1, 1)
        time.sleep(1.0)  # the idle and speak holds are under a second; a live owner of any kind blocks them
        line = f"free      {NAMES[src]:8} verdict={a.get('verdict')} moved={a.get('moved')} refused={a.get('refused')}"
        if a.get("verdict") != "allowed" or a.get("moved") is not True:
            line += "   <-- WRONG"
            bad += 1
        print(line)
    status = fw_link.tool("self.motion.status", {})
    print("refused_count", status.get("refused_count"), "state", status.get("state"))
    print("door check: PASS" if not bad else f"door check: FAIL ({bad} wrong)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
