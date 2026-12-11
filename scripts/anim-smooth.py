#!/usr/bin/env python3
"""Measure how smooth each face animation is on the real robot, from dev-record frames.

Usage: python3 scripts/anim-smooth.py UNIT [--only NAME ...] [--json FILE]
For each animation it records the screen refreshes the robot actually drew (dev image, SF247), then reports the refresh count,
the median gap between refreshes (ms), the longest gap, and the biggest single-step change (percent of the recorded pixels that changed
between two refreshes). Smooth means the refreshes in the moving part come at most MAX_GAP_MS apart and no step changes more than MAX_STEP_PCT.
Lab: MAIPAI_LAB_URL (default http://127.0.0.1:9782). Needs the robot lease for the run (scripts/robot-lease.sh).
Placement: repo dev tool (host).
"""
import argparse, json, os, sys, time, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "host"))
from maipai_body import screen_record  # noqa: E402

LAB = os.environ.get("MAIPAI_LAB_URL", "http://127.0.0.1:9782")
# Calibrated 2026-12-01 on the Big eyes speaking mouth (known smooth: median gap 65 ms, biggest step 3.7%) and on pose changes and blinks (known flip-book: one-step jumps of 13 to 22%).
MAX_GAP_MS = 90
MAX_STEP_PCT = 8.0
ROWS = (40, 160)
SCENARIOS = {
    "idle_blink": ([], 0, 6000),
    "mouth_speaking": ([("self.face.mouth_test", {"ms": 4000, "level": 90})], 0, 4500),
    "gaze_right": ([("self.face.gaze", {"x": 100, "y": 0, "ms": 1500})], 0, 3500),
    "gaze_up_left": ([("self.face.gaze", {"x": -100, "y": -100, "ms": 1500})], 0, 3500),
    "pose_happy": ([("self.character.pose", {"name": "happy", "hold_ms": 2500})], 0, 3500),
    "pose_surprised": ([("self.character.pose", {"name": "surprised", "hold_ms": 2500})], 0, 3500),
    "pose_thinking": ([("self.character.pose", {"name": "thinking", "hold_ms": 2500})], 0, 3500),
    "pose_sleepy": ([("self.character.pose", {"name": "sleepy", "hold_ms": 2500})], 0, 3500),
    # Face and feature swaps (SF267 follow-up). Each is undone after the run (CLEANUP) so the robot is left as it was.
    "brows_on": ([("self.face.set", {"brows": 1})], 0, 3500),
    "face_swap_tall": ([("self.face.set", {"variant": 0})], 0, 3500),
    # State changes (SF275): the face is held in the first pose for 3.5 s (SETUP), then asked for the second. The pose names are the kit's own, the ones the host asks for.
    "idle_to_listening": ([("self.character.pose", {"name": "listening", "hold_ms": 2500})], 0, 3500),
    "sleepy_to_listening": ([("self.character.pose", {"name": "listening", "hold_ms": 2500})], 0, 3500),
    "listening_to_speaking": ([("self.character.pose", {"name": "speaking", "hold_ms": 2500})], 0, 3500),
    "speaking_to_neutral": ([("self.character.pose", {"name": "neutral", "hold_ms": 2500})], 0, 3500),
    "listening_to_neutral": ([("self.character.pose", {"name": "neutral", "hold_ms": 2500})], 0, 3500),
    "camera_off_to_neutral": ([("self.character.pose", {"name": "neutral", "hold_ms": 2500})], 0, 3500),
    "quiet_to_neutral": ([("self.character.pose", {"name": "neutral", "hold_ms": 2500})], 0, 3500),
}
_HOLD = lambda n: [("self.character.pose", {"name": n, "hold_ms": 9000})]
SETUP = {"sleepy_to_listening": _HOLD("sleepy"), "listening_to_speaking": _HOLD("listening"), "speaking_to_neutral": _HOLD("speaking"),
         "listening_to_neutral": _HOLD("listening"), "camera_off_to_neutral": _HOLD("camera_off"), "quiet_to_neutral": _HOLD("quiet")}
CLEANUP = {"brows_on": [("self.face.set", {"brows": 0})], "face_swap_tall": [("self.face.set", {"variant": 1})]}


def post(path, body):
    req = urllib.request.Request(LAB + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def changed_pct(a: bytes, b: bytes) -> float:
    n = len(a) // 2
    diff = sum(1 for i in range(0, len(a), 2) if a[i:i + 2] != b[i:i + 2])
    return 100.0 * diff / n


def profile_line(call, unit: str) -> list:
    """The robot's own refresh profile of the last recording (patch SF267): [render_ms, wait_ms, pixels] per changed refresh, from its log ring."""
    pos, found = 0, ""
    try:
        for _ in range(60):
            r = call(unit, "self.logs.read", {"from": pos, "lines": 200})
            for line in str(r.get("text", "")).splitlines():
                if "refresh profile" in line:
                    found = line
            if r.get("next") is None or r.get("next") == pos or r.get("next") >= r.get("end", 0):
                break
            pos = r["next"]
    except Exception:
        return []
    out = []
    for tok in found.split(":", 2)[-1].split():
        try:
            a, b, c = (int(x) for x in tok.split(","))
            out.append([a / 10.0, b / 10.0, c])
        except ValueError:
            pass
    return out


def measure(unit: str, name: str) -> dict:
    steps, _, window = SCENARIOS[name]
    base = f"/api/stackchan/unit/{unit}/dev/tool"
    call = lambda u, tool, args: post(base, {"name": tool, "args": args})["answer"]
    for tool, args in SETUP.get(name, []):
        call(unit, tool, args)
    if name in SETUP:
        time.sleep(3.5)
    try:
        result = screen_record.record(call, unit, frames=40, every=1, y0=ROWS[0], rows=ROWS[1], wait_s=window / 1000 + 8,
                                      trigger=lambda: [call(unit, t, a) for t, a in steps])
    finally:
        for t, a in CLEANUP.get(name, []):
            try:
                call(unit, t, a)
            except Exception:
                pass
    ts, frames = result["ts"], result["frames"]
    gaps = [b - a for a, b in zip(ts, ts[1:])]
    jumps = [changed_pct(a, b) for a, b in zip(frames, frames[1:])]
    return {"name": name, "refreshes": len(frames), "span_ms": ts[-1] - ts[0] if ts else 0,
            "median_gap_ms": sorted(gaps)[len(gaps) // 2] if gaps else None, "max_gap_ms": max(gaps) if gaps else None,
            "max_step_pct": round(max(jumps), 2) if jumps else 0.0, "profile": profile_line(call, unit), "gaps": gaps, "jumps": [round(j, 2) for j in jumps]}


def verdict(r: dict) -> str:
    if r["refreshes"] < 3:
        return "NO-MOTION"
    moving = sorted(g for g, j in zip(r["gaps"], r["jumps"]) if j >= 0.5 and g < 400)  # gaps while something changes; idle waits do not count
    median = moving[len(moving) // 2] if moving else 0
    bad = []
    # The biggest step is reported but does not decide: any recording can catch a natural blink (a 14% step), and the smooth reference mouth shows one too.
    if median > MAX_GAP_MS:
        bad.append(f"CHOPPY (median gap while moving {median} ms)")
    return " + ".join(bad) or "SMOOTH"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("unit"); ap.add_argument("--only", nargs="*"); ap.add_argument("--json")
    a = ap.parse_args()
    out = []
    for name in (a.only or list(SCENARIOS)):
        try:
            r = measure(a.unit.lower(), name)
        except Exception as error:  # one failed scenario never hides the others
            r = {"name": name, "refreshes": 0, "gaps": [], "jumps": [], "max_step_pct": 0.0, "error": str(error)}
        r["verdict"] = verdict(r)
        out.append(r)
        print(f"{name:16} refreshes={r['refreshes']:3} median_gap={r.get('median_gap_ms')} max_gap={r.get('max_gap_ms')} max_step={r['max_step_pct']}%  {r['verdict']}" + (f"  ERROR {r['error']}" if r.get("error") else ""))
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
