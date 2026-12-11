#!/usr/bin/env python3
"""Install one asset on the bench unit through the serial tool path (bench images only).
Usage: bench-install-asset.py KIND FILE NAME [--version N] [--slot N] [--port PORT]
Example: bench-install-asset.py kit path/to/pack.bin base
The unit must run a bench image with the asset store (kind nofontbench or leanbench) and, for the style kind, MAIPAI_BENCH_UNSIGNED_STYLES (set by the bench defaults).
Other kinds need the release signature and are refused by the unit. Placement: host-side development tool. Upstream: none."""
from __future__ import annotations

import argparse
import importlib.util
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "host"))
from maipai_body.asset_transport import AssetTransport, build_header  # noqa: E402


def _load_bench():
    spec = importlib.util.spec_from_file_location("bench_train", ROOT / "scripts" / "bench-train.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("kind")
    ap.add_argument("file")
    ap.add_argument("name")
    ap.add_argument("--version", type=int, default=1)
    ap.add_argument("--slot", type=int, default=-1)
    ap.add_argument("--port")
    a = ap.parse_args()
    body = Path(a.file).read_bytes()
    try:
        header = build_header(kind=a.kind, body=body, name=a.name, version=a.version)
    except ValueError as err:
        print(f"Could not build the header: {err}")
        return 1
    bench = _load_bench()
    unit = bench.SerialUnit(Path(tempfile.mkdtemp(prefix="install-asset-")), a.port)
    unit.start()

    def call(_unit, name, args):
        """The serve process needs a few seconds before its socket answers: retry the call for up to 30 s."""
        deadline = time.time() + 30.0
        while True:
            try:
                return unit.call(name, args, 60.0)
            except (FileNotFoundError, ConnectionError, OSError):
                if time.time() > deadline:
                    raise
                time.sleep(1.0)

    try:
        transport = AssetTransport(call)
        result = transport.install("bench", header, body, slot=a.slot)
    finally:
        unit.stop()
    print(result)
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
