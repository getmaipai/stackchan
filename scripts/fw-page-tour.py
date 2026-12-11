#!/usr/bin/env python3
"""Page tour: free internal RAM on every page, one robot, read through the lab host's dev tool route.

Intent: measure the memory the pages cost (docs/design/memory-and-cpu-budget.md section 1) the same way every time, so the budget table
holds numbers with a build id and a date. Needs the lab host up (scripts/run-host-lab.sh --keep-data, robot lease held) and a dev image
that answers self.bench.heap_info and self.page.show. Read-only except that it shows each page and goes back to the face.
Usage: MAIPAI_DEV_UNIT=<id> python3 scripts/fw-page-tour.py [--out FILE.json] [--settle 5] [--games 2]
Prints a markdown table: page, total_free, largest_free (lowest of two reads), change against the face reading, and what came back
after returning to the face. Exit 1 when a page read is missing or the lowest total_free is under the 24,000 floor.
Placement: host tooling. Upstream: none.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

HOST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "host")
sys.path.insert(0, HOST)
from maipai_body.dev_link_cli import lab_url, pick_unit, post_json  # noqa: E402

PAGES = ["clock", "timers", "shortcuts", "actions", "frame", "tiles", "sheet", "games_wall", "apps_wall", "settings", "wifi", "more"]
FLOOR_FREE = 24000
FLOOR_BIG = 16000


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--unit", default=None)
    ap.add_argument("--lab-url", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--settle", type=float, default=5.0)
    ap.add_argument("--marks", default=None, help="host log with the 15 second heap marks (they run for 20 minutes after a boot); use when heap_info is not in the image: each page is held 17 s and the marks inside the window are read")
    ap.add_argument("--games", type=int, default=2, help="how many games to start and stop (0 skips)")
    args = ap.parse_args()
    unit = pick_unit(args.unit)
    base = f"{lab_url(args.lab_url)}/api/stackchan/unit/{unit}/dev/tool"

    def call(name: str, a: dict | None = None) -> dict:
        status, payload = post_json(base, {"name": name, "args": a or {}}, timeout=30.0)
        if status != 200:
            return {"_error": str(payload.get("error") or f"HTTP {status}")}
        ans = payload.get("answer")
        if isinstance(ans, str):
            try:
                ans = json.loads(ans)
            except ValueError:
                return {"_raw": ans}
        return ans if isinstance(ans, dict) else {"_raw": ans}

    def heap() -> dict:
        if args.marks:
            return heap_window()
        reads = []
        for _ in range(2):
            r = call("self.bench.heap_info", {"min_used": 65536})
            if "total_free" in r:
                reads.append((int(r["total_free"]), int(r["largest_free"])))
            time.sleep(0.7)
        if not reads:
            return {"error": "no heap_info answer"}
        return {"total_free": min(x[0] for x in reads), "largest_free": min(x[1] for x in reads)}

    import re
    import datetime as dt
    rx = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d),\d+ .*heap_mark tag=t up_s=(\d+) int_free=(\d+) int_min=(\d+) int_big=(\d+)")

    def heap_window() -> dict:
        t0 = dt.datetime.now()
        time.sleep(17.5)
        t1 = dt.datetime.now()
        free, big, mn = [], [], []
        for line in open(args.marks, errors="replace"):
            m = rx.match(line)
            if not m:
                continue
            t = dt.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S")
            if t0 - dt.timedelta(seconds=1) <= t <= t1 + dt.timedelta(seconds=1):
                free.append(int(m.group(3))); mn.append(int(m.group(4))); big.append(int(m.group(5)))
        if not free:
            return {"error": "no heap mark inside the window (marks stop 20 minutes after boot)"}
        return {"total_free": min(free), "largest_free": min(big), "life_min": min(mn), "marks": len(free)}

    out: dict = {"unit": unit, "version": call("self.version.get"), "rows": []}
    call("self.page.show", {"name": "face"})
    time.sleep(1 if args.marks else args.settle)
    face = heap()
    out["face"] = face
    rows = out["rows"]
    for page in PAGES:
        shown = call("self.page.show", {"name": page})
        open_ = heap()
        call("self.page.show", {"name": "face"})
        back = heap()
        rows.append({"page": page, "shown": shown.get("ok", False), "open": open_, "back": back})
    games = []
    if args.games > 0:
        listing = call("self.game.list")
        ids = [g.get("id") or g.get("name") for g in listing.get("games", []) if isinstance(g, dict)][: args.games]
        for gid in ids:
            call("self.game.start", {"id": gid, "name": gid})
            running = heap()
            call("self.game.stop")
            call("self.page.show", {"name": "face"})
            games.append({"game": gid, "open": running, "back": heap()})
    out["games"] = games
    out["diag"] = call("self.diag.run")
    if args.out:
        with open(args.out, "w") as f:
            json.dump(out, f, indent=1)

    print("| page | total_free | largest_free | vs face | after return |")
    print("|---|---:|---:|---:|---:|")
    print(f"| face (idle) | {face.get('total_free', '?')} | {face.get('largest_free', '?')} | 0 | |")
    low_free, low_big, bad = 10**9, 10**9, 0
    for r in rows + [{"page": "game " + str(g["game"]), "shown": True, "open": g["open"], "back": g["back"]} for g in games]:
        o, b = r["open"], r["back"]
        if "total_free" not in o or not r["shown"]:
            bad += 1
            print(f"| {r['page']} | not read | | | |")
            continue
        low_free = min(low_free, o["total_free"])
        low_big = min(low_big, o["largest_free"])
        delta = o["total_free"] - face.get("total_free", 0)
        print(f"| {r['page']} | {o['total_free']} | {o['largest_free']} | {delta:+d} | {b.get('total_free', '?')} |")
    print(f"lowest total_free {low_free} (floor {FLOOR_FREE}), lowest largest_free {low_big} (floor {FLOOR_BIG}), unread rows {bad}")
    return 0 if bad == 0 and low_free >= FLOOR_FREE and low_big >= FLOOR_BIG else 1


if __name__ == "__main__":
    raise SystemExit(main())
