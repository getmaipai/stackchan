#!/usr/bin/env python3
"""Record the robot's screen on a dev image (patch SF247) through the lab host and save PNG frames.

Usage: python3 scripts/dev-record.py UNIT OUTDIR [--frames N] [--every K] [--y0 Y] [--rows R] [--do TOOL=JSON ...] [--say TEXT]
  --do runs a robot tool once recording has started (the lab can call self.face.gaze and self.character.pose). --say speaks TEXT through the Remote route.
Writes OUTDIR/f00.png ... and OUTDIR/times.txt (ms since frame 0). OUTDIR must be outside the repository. Lab: MAIPAI_LAB_URL (default http://127.0.0.1:9782).
Placement: repo dev tool (host).
"""
import argparse, json, os, sys, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "host"))
from maipai_body import screen_record  # noqa: E402

LAB = os.environ.get("MAIPAI_LAB_URL", "http://127.0.0.1:9782")


def post(path: str, body: dict) -> dict:
    req = urllib.request.Request(LAB + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.load(response)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("unit"); ap.add_argument("outdir")
    ap.add_argument("--frames", type=int, default=24); ap.add_argument("--every", type=int, default=1)
    ap.add_argument("--y0", type=int, default=40); ap.add_argument("--rows", type=int, default=160)
    ap.add_argument("--do", action="append", default=[]); ap.add_argument("--say")
    ap.add_argument("--wait", type=float, default=20.0)
    a = ap.parse_args()
    unit = a.unit.lower()
    base = f"/api/stackchan/unit/{unit}/dev/tool"

    def call(u, tool, args):
        return post(base, {"name": tool, "args": args})["answer"]

    def trigger():
        for item in a.do:
            name, _, raw = item.partition("=")
            print(name, call(unit, name, json.loads(raw or "{}")))
        if a.say:
            print("say", post(f"/api/stackchan/settings/{unit}/remote", {"do": "say", "text": a.say}))

    out = Path(a.outdir).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    result = screen_record.record(call, unit, frames=a.frames, every=a.every, y0=a.y0, rows=a.rows, wait_s=a.wait, trigger=trigger)
    t0 = result["ts"][0]
    with open(out / "times.txt", "w") as times:
        for i, (ts, frame) in enumerate(zip(result["ts"], result["frames"])):
            (out / f"f{i:02d}.png").write_bytes(screen_record.frame_png(frame, result["rows"]))
            times.write(f"f{i:02d} {ts - t0}\n")
    print(f"{len(result['frames'])} frames in {out} (rows {result['y0']}..{result['y0'] + result['rows'] - 1})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
