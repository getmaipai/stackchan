#!/usr/bin/env python3
"""Sign face kit packs: <out>/<name>.mab, .mah and .mah.sig (host/maipai_body/kit_assets.py).

Usage: host/.venv/bin/python scripts/sign-kit-assets.py --key KEY.pem --out DIR --kit PACK.mpk2 [--kit PACK2.mpk2]
A DEV TEST release uses the dev key (scripts/make-dev-release.sh calls this); a real release uses the release key. The robot accepts the files only when its software carries the matching public key.
Placement: host-side release tool. Upstream: none."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "host"))
from maipai_body import kit_assets  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--kit", type=Path, action="append", default=[], required=True, help="a face kit pack (MPK2, from scripts/face-kit-pack.py) to sign as an asset of kind kit; can be repeated")
    a = ap.parse_args()
    if not a.key.is_file():
        print(f"There is no signing key at {a.key}. Make one (scripts/make-dev-release.sh does), then run this again.", file=sys.stderr)
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    key = a.key.read_bytes()
    for pack_file in a.kit:
        try:
            pack = pack_file.read_bytes()
            header, sig = kit_assets.sign_kit(pack, pack_file.stem, key)
        except (OSError, kit_assets.KitError) as error:
            print(f"{error} ({pack_file})", file=sys.stderr)
            return 5
        (a.out / f"{pack_file.stem}.mab").write_bytes(pack)
        (a.out / f"{pack_file.stem}.mah").write_bytes(header)
        (a.out / f"{pack_file.stem}.mah.sig").write_bytes(sig)
    print(f"signed {len(a.kit)} face kit packs into {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
