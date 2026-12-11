#!/usr/bin/env python3
"""Make the robot's whole install-time NVS image from one JSON file (docs/design/provisioning.md).

  python3 scripts/make-provisioning-image.py spec.json --out nvs.bin [--csv nvs.csv] [--python <ESP-IDF python>]

The JSON (every key optional except wifi):
  {"wifi": [{"ssid": "...", "password": "..."}], "host": "host:port", "name": 6, "lang": "en",
   "hub": "...", "tskey": "tskey-...", "pairkey_hex": "<64 hex characters from the host's CSPRNG>",
   "route": 0, "token": "<pairing token from the host>", "finish": true}

Deterministic for the same input. It checks every field the way the robot does and prints field names only, never a
value: no password, key or address reaches the output. The image goes to the nvs partition at 0x9000 (size 0x4000).
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("provision_nvs", HERE / "provision-nvs.py")
prov = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prov)

KNOWN = {"wifi", "host", "name", "lang", "hub", "tskey", "pairkey_hex", "route", "finish", "token"}


def build(data: dict) -> str:
    extra = set(data) - KNOWN
    if extra:
        raise prov.RecordError(f"Unknown field(s) {sorted(extra)}. Remove them or check the spelling.")
    nets = [(str(n.get("ssid", "")), str(n.get("password", ""))) for n in data.get("wifi", [])]
    pk = None
    if "pairkey_hex" in data:
        try:
            pk = bytes.fromhex(data["pairkey_hex"])
        except ValueError as e:
            raise prov.RecordError("pairkey_hex is not hexadecimal. Give 64 hex characters.") from e
    name = data.get("name")
    mode = data.get("route")
    for label, val in (("name", name), ("route", mode)):
        if val is not None and (isinstance(val, bool) or not isinstance(val, int)):
            raise prov.RecordError(f"{label} must be a whole number.")
    args = (nets, str(data.get("host", "")), name, data.get("lang"), str(data.get("hub", "")), str(data.get("tskey", "")))
    kw = dict(pairkey=pk, mode=mode, finish=bool(data.get("finish")), token=str(data.get("token", "")))
    prov.validate(*args, **kw)
    return prov.csv_text(*args, **kw)


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("spec")
    ap.add_argument("--out", required=True, help="NVS image to write (0x4000 bytes)")
    ap.add_argument("--csv", help="also keep the CSV (it holds the secrets; delete it)")
    ap.add_argument("--python", help="the ESP-IDF Python interpreter (has esp_idf_nvs_partition_gen)")
    a = ap.parse_args(argv)
    try:
        text = build(json.loads(Path(a.spec).read_text()))
    except (prov.RecordError, json.JSONDecodeError, OSError) as e:
        print(f"Cannot make the provisioning image. {e}", file=sys.stderr)
        return 2
    csv_path = Path(a.csv) if a.csv else Path(a.out).with_suffix(".tmp.csv")
    csv_path.write_text(text)
    csv_path.chmod(0o600)
    try:
        r = subprocess.run([a.python or sys.executable, "-m", "esp_idf_nvs_partition_gen", "generate", str(csv_path), a.out, hex(prov.NVS_SIZE)], capture_output=True, text=True)
    except OSError:
        r = None
    finally:
        if not a.csv:
            csv_path.unlink(missing_ok=True)
    if r is None or r.returncode != 0:
        print("Cannot build the NVS image. Pass --python with the ESP-IDF Python (the one that has esp_idf_nvs_partition_gen).", file=sys.stderr)
        return 4
    keys = [line.split(",")[0] for line in text.splitlines()[2:]]
    print(f"Wrote {a.out} with {len(keys)} field(s): {', '.join(keys)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
