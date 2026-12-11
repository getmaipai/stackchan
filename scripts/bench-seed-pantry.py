#!/usr/bin/env python3
"""Install the built-in pantry shelves (jokes and lines of one language) on the bench unit, through the serial tool path (bench images with the asset store).
Usage: bench-seed-pantry.py [--language en] [--kinds joke,line] [--count 40] [--port PORT]
The shelves are packed by the host's own packer (maipai_packages.pantry.shelf) from the seed files, so they are the shelves the host would send. Then check:
self.pantry.status (state ok, counts), self.pantry.tell, self.lines.say with {"situation":"greeting_day"}. Placement: host-side development tool. Upstream: none."""
from __future__ import annotations

import argparse
import importlib.util
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "host"))
from maipai_body.asset_transport import AssetTransport  # noqa: E402
from maipai_packages.pantry import seed_loader, shelf  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--language", default="en")
    ap.add_argument("--kinds", default="joke,line")
    ap.add_argument("--count", type=int, default=0, help="records per shelf; 0 takes the whole seed file (all 20 situations of the line shelf)")
    ap.add_argument("--port")
    a = ap.parse_args()
    spec = importlib.util.spec_from_file_location("bench_train", ROOT / "scripts" / "bench-train.py")
    bench = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bench)
    unit = bench.SerialUnit(Path(tempfile.mkdtemp(prefix="seed-pantry-")), a.port)
    unit.start()

    def call(_unit, name, args):
        deadline = time.time() + 30.0
        while True:
            try:
                return unit.call(name, args, 60.0)
            except (FileNotFoundError, ConnectionError, OSError):
                if time.time() > deadline:
                    raise
                time.sleep(1.0)

    code = 0
    try:
        transport = AssetTransport(call)
        for kind in a.kinds.split(","):
            path = Path(seed_loader.__file__).parent / "seed" / f"{a.language}-{kind}.json"
            records = seed_loader.seed_records(path)[: a.count] if a.count > 0 else seed_loader.seed_records(path)
            body = shelf.pack(records, rating_ceiling="kid")
            result = transport.install_pantry_shelf("bench", kind, a.language, body, len(records))
            print(kind, len(records), len(body), result)
            code |= 0 if result.ok else 1
    finally:
        unit.stop()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
