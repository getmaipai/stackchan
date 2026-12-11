#!/usr/bin/env python3
"""Read the flash core dump of a StackChan unit and decode it with the ELF of the build (patch FM02).

Intent: after a panic or a watchdog reset the unit keeps registers and task stacks in its coredump partition
(0xFF0000, 64 KB). This script reads that partition (over the serial port with esptool, or from a file read earlier),
checks that it holds a whole dump, and decodes it with `esp-coredump` and the ELF the unit runs. It never writes
to the unit except with --erase, which clears only the coredump partition.
Placement: host tooling for the developer (the unit and its ELF are the inputs; nothing runs on the robot).
Upstream: the esp-coredump tool of ESP-IDF (Apache-2.0), run as a command.

Usage:
  python3 scripts/fw-coredump.py --port /dev/cu.usbmodem1101 --elf firmware/build/stackchan.elf
  python3 scripts/fw-coredump.py --file dump.bin --elf firmware/build/stackchan.elf
  python3 scripts/fw-coredump.py --port PORT --save dump.bin      (read and keep the raw partition, no ELF needed)
  python3 scripts/fw-coredump.py --summary-file crash.json --elf firmware/build/stackchan.elf   (patch SF200, no cable)
  python3 scripts/fw-coredump.py --summary '{"reason":"PANIC","pc":"4200abcd",...}' --elf firmware/build/stackchan.elf

The summary mode takes the "last_crash" JSON the unit reports in its hello (or the answer of self.system.crash_info), checks
that the ELF is the build that crashed (the first characters of the ELF's sha256 against the summary's "sha"), and names the
function, file and line of the pc and of every backtrace address with the toolchain's addr2line (override with --addr2line).

The USB lock: while ~/stackchan-models/usb-switch.lock exists, the port belongs to another session and this script
refuses to open it. Pass --lock-held only when this session took that lock itself.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

PARTITION_OFFSET = 0xFF0000
PARTITION_SIZE = 0x10000
LOCK = Path.home() / "stackchan-models" / "usb-switch.lock"
HEADER = struct.Struct("<III")  # total length (header, data and checksum), version, chip revision
CHECKSUM_LEN = 32  # SHA-256 at the end of the data (CRC-32 would be 4); the length check below accepts both


class DumpError(Exception):
    """A problem with the partition contents; the text says what to do next."""


def inspect(blob: bytes) -> tuple[str, int]:
    """Classify the partition bytes: ("empty", 0), ("whole", length) or raise DumpError for a damaged or cut dump."""
    if len(blob) < HEADER.size:
        raise DumpError("The file is shorter than the 12 byte core dump header. Read the whole 64 KB partition again.")
    if blob[: HEADER.size] == b"\xff" * HEADER.size or blob[:4] == b"\x00\x00\x00\x00":
        return "empty", 0
    total, version, _chip = HEADER.unpack_from(blob)
    if version == 0 or total < HEADER.size + CHECKSUM_LEN:
        raise DumpError(
            f"The header does not look like a core dump (length {total}, version {version}). "
            "Read the partition again; if it repeats, erase it with --erase."
        )
    if total > len(blob):
        raise DumpError(
            f"The dump is {total} bytes but the partition holds {len(blob)}: it was cut short and cannot be decoded. "
            "Lower CONFIG_ESP_COREDUMP_MAX_TASKS_NUM in firmware/sdkconfig.core.defaults, rebuild and reproduce the crash."
        )
    return "whole", total


def port_is_free() -> None:
    if LOCK.exists():
        raise DumpError(
            f"{LOCK} exists: another session holds the unit's USB port. Wait for it to end, "
            "or read a dump file you already have with --file."
        )


def _port_ok(port: str) -> str:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from serial_net import check_port

    try:
        return check_port(port)
    except ValueError as error:
        raise DumpError(str(error)) from error


def read_partition(port: str, lock_held: bool) -> bytes:
    port = _port_ok(port)
    if not lock_held and not port.startswith(("rfc2217://", "socket://")):  # a network port has no local USB lock to wait for
        port_is_free()
    tool = shutil.which("esptool.py") or shutil.which("esptool")
    if tool is None:
        raise DumpError("esptool is not on the path. Run: source scripts/fw-env.sh")
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "coredump.bin"
        cmd = [tool, "--port", port, "read_flash", hex(PARTITION_OFFSET), hex(PARTITION_SIZE), str(out)]
        done = subprocess.run(cmd, capture_output=True, text=True)
        if done.returncode != 0:
            raise DumpError(
                f"esptool could not read the unit ({done.stderr.strip() or done.stdout.strip()}). "
                "Check the cable (or the serial server address) and that no other program has the port open."
            )
        return out.read_bytes()


def decode(blob: bytes, elf: Path, gdb: bool) -> int:
    tool = shutil.which("esp-coredump")
    if tool is None:
        raise DumpError("esp-coredump is not on the path. Run: source scripts/fw-env.sh")
    if not elf.is_file():
        raise DumpError(f"The ELF {elf} is missing. Use the .elf of the exact build the unit ran (firmware/build/*.elf).")
    status, total = inspect(blob)
    if status == "empty":
        print("no core dump: the partition is empty.")
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        core = Path(tmp) / "core.bin"
        core.write_bytes(blob[:total])
        verb = "dbg_corefile" if gdb else "info_corefile"
        cmd = [tool, verb, "--core-format", "raw", "--core", str(core), str(elf)]
        return subprocess.run(cmd).returncode


def find_addr2line(explicit: str | None = None) -> str:
    """The xtensa addr2line: --addr2line, then $ADDR2LINE, then the PATH, then the ESP-IDF toolchain folder."""
    for cand in (explicit, os.environ.get("ADDR2LINE")):
        if cand:
            return cand
    name = "xtensa-esp32s3-elf-addr2line"
    on_path = shutil.which(name)
    if on_path:
        return on_path
    found = sorted((Path.home() / ".espressif" / "tools" / "xtensa-esp-elf").glob(f"*/xtensa-esp-elf/bin/{name}"))
    if found:
        return str(found[-1])
    raise DumpError(f"{name} was not found. Run: source scripts/fw-env.sh, or pass --addr2line with its path.")


def parse_summary(text: str) -> dict:
    """The crash object from the hello's last_crash, from self.system.crash_info ({ok, crash}) or from a hello message."""
    try:
        data = json.loads(text)
    except ValueError as err:
        raise DumpError(f"The summary is not valid JSON ({err}). Paste the last_crash object from the host log whole.") from err
    if isinstance(data, dict) and "last_crash" in data:
        data = data["last_crash"]
    if isinstance(data, dict) and "crash" in data:
        data = data["crash"]
    if not isinstance(data, dict):
        raise DumpError("There is no crash in this summary: the unit reported none (its last start was normal).")
    return data


def elf_sha_matches(elf: Path, want: str) -> tuple[bool, str]:
    have = hashlib.sha256(elf.read_bytes()).hexdigest()
    n = min(len(want), len(have))
    return n > 0 and have[:n] == want[:n].lower(), have


def resolve_summary(text: str, elf: Path, addr2line: str | None = None, out=print) -> int:
    """Prints the reset reason and each address of the summary as function, file and line."""
    crash = parse_summary(text)
    if not elf.is_file():
        raise DumpError(f"The ELF {elf} is missing. Use the .elf of the exact build the unit ran (firmware/build/*.elf).")
    reason, task = crash.get("reason", "?"), crash.get("task", "")
    out(f"reset reason {reason}" + (f", task {task}" if task else ""))
    if not crash.get("dump"):
        out("The unit had no core dump for this reset, so there are no addresses to resolve (the reason above is all it knows).")
        return 0
    want = str(crash.get("sha", ""))
    ok, have = elf_sha_matches(elf, want)
    if not ok:
        raise DumpError(
            f"This ELF is not the build that crashed (its sha256 starts {have[:16]}, the unit reported {want or 'none'}). "
            "Use the .elf saved with the image the unit was running."
        )
    tool = find_addr2line(addr2line)
    addrs = [("pc", str(crash.get("pc", "")))] + [(f"bt{i}", str(a)) for i, a in enumerate(crash.get("bt", []))]
    out(f"cause {crash.get('cause')}, vaddr {crash.get('vaddr')}" + (", backtrace marked corrupted" if crash.get("bt_bad") else ""))
    for label, addr in addrs:
        if not addr:
            continue
        run = subprocess.run([tool, "-pfC", "-e", str(elf), "0x" + addr.removeprefix("0x")], capture_output=True, text=True)
        if run.returncode != 0:
            raise DumpError(f"addr2line failed on {addr} ({run.stderr.strip() or 'no message'}). Check the path with --addr2line.")
        out(f"{label:>4} 0x{addr.removeprefix('0x')}  {run.stdout.strip()}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--port", help="serial port of the unit: a device path, or rfc2217://HOST:PORT or socket://HOST:PORT")
    src.add_argument("--file", type=Path, help="a raw partition read earlier")
    src.add_argument("--summary", help="the last_crash JSON the unit reported (needs --elf, no cable)")
    src.add_argument("--summary-file", type=Path, help="a file holding that JSON (needs --elf)")
    ap.add_argument("--addr2line", help="path of xtensa-esp32s3-elf-addr2line (summary mode)")
    ap.add_argument("--elf", type=Path, help="the ELF of the build the unit ran")
    ap.add_argument("--save", type=Path, help="write the raw partition here")
    ap.add_argument("--gdb", action="store_true", help="open gdb on the dump instead of printing the summary")
    ap.add_argument("--erase", action="store_true", help="after reading, erase the coredump partition (needs --port)")
    ap.add_argument("--lock-held", action="store_true", help="this session holds the USB lock")
    args = ap.parse_args(argv)
    try:
        if args.summary is not None or args.summary_file is not None:
            if args.elf is None:
                raise DumpError("Summary mode needs the ELF of the build: add --elf firmware/build/stackchan.elf.")
            text = args.summary if args.summary is not None else args.summary_file.read_text()
            return resolve_summary(text, args.elf, args.addr2line)
        blob = read_partition(args.port, args.lock_held) if args.port else args.file.read_bytes()
        if args.save:
            args.save.write_bytes(blob)
            print(f"saved {len(blob)} bytes to {args.save}")
        if args.elf is None:
            status, total = inspect(blob)
            print("no core dump: the partition is empty." if status == "empty" else f"a whole dump of {total} bytes; pass --elf to decode it.")
            code = 0
        else:
            code = decode(blob, args.elf, args.gdb)
        if args.erase and args.port:
            tool = shutil.which("esptool.py") or shutil.which("esptool")
            subprocess.run([tool, "--port", _port_ok(args.port), "erase_region", hex(PARTITION_OFFSET), hex(PARTITION_SIZE)], check=True)
            print("coredump partition erased.")
        return code
    except DumpError as err:
        print(f"fw-coredump: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
