#!/usr/bin/env python3
"""Write the robot's provisioning record (docs/design/provisioning.md) as a CSV for ESP-IDF's nvs_partition_gen.py, and
optionally as the ready 0x4000-byte NVS image to flash at 0x9000.

The checks are the ones the firmware makes (firmware maipai_prov_core.h); a record that fails here would fail on the
robot, so the installer says so before anything is flashed. Every error says what is wrong and what to do.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

NVS_SIZE = 0x4000
MAX_NETS = 3


class RecordError(ValueError):
    pass


def host_url(typed: str) -> str:
    """Same rule as the setup page (mp_host_url): host, host:port or ws://host:port; saved form ws://host:port."""
    if not typed:
        return ""
    p = typed
    scheme = "ws"
    if p.startswith("ws://"):
        p = p[5:]
    elif p.startswith("wss://"):
        scheme, p = "wss", p[6:]
    elif "://" in p:
        raise RecordError(f'Host address "{typed[:40]}" is not an address. Use host, host:port or ws://host:port.')
    if not p or not re.fullmatch(r"[A-Za-z0-9.\-:_]+", p) or p.count(":") > 1:
        raise RecordError(f'Host address "{typed[:40]}" is not an address. Use host, host:port or ws://host:port.')
    if ":" in p:
        h, port = p.split(":")
        if not h or not port.isdigit() or len(port) > 5:
            raise RecordError(f'Host address "{typed[:40]}" is not an address. Use host, host:port or ws://host:port.')
        if not 1 <= int(port) <= 65535:
            raise RecordError(f"Host port {int(port)} is out of range. Use a port from 1 to 65535.")
        return f"{scheme}://{p}"
    return f"{scheme}://{p}:8765"




def validate(nets: list[tuple[str, str]], host: str, name: int | None, lang: str | None, hub: str, tskey: str,
             pairkey: bytes | None = None, mode: int | None = None, finish: bool = False,
             token: str = "") -> None:
    if not 1 <= len(nets) <= MAX_NETS:
        raise RecordError(f"{len(nets)} Wi-Fi networks given; give 1 to {MAX_NETS}.")
    for i, (ssid, pw) in enumerate(nets, 1):
        b = ssid.encode()
        if not b or len(b) > 32 or any(c < 0x20 for c in b):
            raise RecordError(f"Network {i} has no name, a name over 32 bytes, or a control character. Fix the name.")
        if pw and not 8 <= len(pw) <= 63:
            raise RecordError(f"Network {i} has a password of {len(pw)} characters; a Wi-Fi password is 8 to 63 characters, or empty for an open network.")
    host_url(host)
    if name is not None and not 0 <= name <= 6:
        raise RecordError(f"Name {name} is not one of the seven names (0 to 6).")
    if lang is not None and lang.lower() not in ("en", "es"):
        raise RecordError("Language must be en or es.")
    if bool(hub) != bool(tskey):
        raise RecordError("Give the hub address and the travel key together, or neither.")
    if pairkey is not None and len(pairkey) != 32:
        raise RecordError("The pairing key must be 32 bytes (64 hex characters). Make it with the host's random number generator.")
    if mode is not None and not 0 <= mode <= 3:
        raise RecordError("Brain route must be 0 Home, 1 own servers, 2 set one up for me, or 3 hosted.")
    if token and (len(token) > 131 or not re.fullmatch(r"[A-Za-z0-9._-]+", token)):
        raise RecordError("The token may hold only letters, digits, -, _ and . and at most 131 characters.")
    if finish and (name is None or lang is None or mode is None):
        raise RecordError("finish needs the name, language and brain route too.")


def csv_text(nets, host, name, lang, hub, tskey, pairkey=None, mode=None, finish=False, token="") -> str:
    rows = ["key,type,encoding,value", "mp_prov,namespace,,", "ver,data,u8,1"]
    for i, (ssid, pw) in enumerate(nets):
        rows.append(f"ssid{i},data,string,{ssid}")
        rows.append(f"pass{i},data,string,{pw}")
    if host:
        rows.append(f"host,data,string,{host}")
    if name is not None:
        rows.append(f"name,data,u8,{name}")
    if lang:
        rows.append(f"lang,data,string,{lang.lower()}")
    if hub:
        rows.append(f"hub,data,string,{hub}")
        rows.append(f"tskey,data,string,{tskey}")
    if pairkey is not None:
        rows.append(f"pairkey,data,hex2bin,{pairkey.hex()}")
    if mode is not None:
        rows.append(f"mode,data,u8,{mode}")
    if token:
        rows.append(f"token,data,string,{token}")
    if finish:
        rows.append("finish,data,u8,1")
    for r in rows[3:]:
        if "," in r.split(",", 3)[3] or "\n" in r:
            raise RecordError("A value has a comma or a line break, which the NVS CSV cannot hold. Remove it from the value.")
    return "\n".join(rows) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ssid", action="append", default=[], help="Wi-Fi network name (repeat for up to 3)")
    ap.add_argument("--pass", dest="passwords", action="append", default=[], help="password for the network at the same position; empty = open")
    ap.add_argument("--host", default="", help="host, host:port or ws://host:port (optional)")
    ap.add_argument("--name", type=int, default=None, help="name index 0 to 6 (optional)")
    ap.add_argument("--lang", default=None, help="en or es (optional)")
    ap.add_argument("--hub", default="")
    ap.add_argument("--tskey", default="")
    ap.add_argument("--out", required=True, help="CSV file to write")
    ap.add_argument("--image", help="also build the NVS image here (needs the ESP-IDF Python: --python)")
    ap.add_argument("--nvs-gen", help="path to nvs_partition_gen.py (older ESP-IDF)")
    ap.add_argument("--python", help="the ESP-IDF Python interpreter")
    a = ap.parse_args(argv)
    passwords = a.passwords + [""] * (len(a.ssid) - len(a.passwords))
    nets = list(zip(a.ssid, passwords))
    try:
        validate(nets, a.host, a.name, a.lang, a.hub, a.tskey)
        text = csv_text(nets, a.host, a.name, a.lang, a.hub, a.tskey)
    except RecordError as e:
        print(f"Cannot write the setup record. {e}", file=sys.stderr)
        return 2
    Path(a.out).write_text(text)
    if a.image:
        import os
        py = a.python or sys.executable
        cmds = [[py, "-m", "esp_idf_nvs_partition_gen", "generate", a.out, a.image, hex(NVS_SIZE)]]
        gen = a.nvs_gen or (str(Path(os.environ["IDF_PATH"]) / "components/nvs_flash/nvs_partition_generator/nvs_partition_gen.py") if os.environ.get("IDF_PATH") else "")
        if gen and Path(gen).exists():
            cmds.append([py, gen, "generate", a.out, a.image, hex(NVS_SIZE)])
        last = ""
        for cmd in cmds:
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode == 0:
                last = ""
                break
            last = r.stderr.strip()[-300:]
        if last:
            print(f"Cannot build the NVS image. Run with --python set to the ESP-IDF Python (the one that has esp_idf_nvs_partition_gen). The CSV was written. {last}", file=sys.stderr)
            return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
