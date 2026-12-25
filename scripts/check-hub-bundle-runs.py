#!/usr/bin/env python3
# Intent: prove a built MaiPai Home bundle really serves: unpack it, start it the way Home does (`run`), and require the
# voice port to accept a connection and the program to stay up. A bundle that only answers --help does not pass.
# Usage: check-hub-bundle-runs.py <bot-PLATFORM.tar.gz> [--seconds 30] [--start-timeout 90]
# Exit 0: the voice port answered for the whole time. Exit 1: the program stopped or the port never opened (its last lines are printed).
# Used by: scripts/build-hub-bundle.sh (before it adds the bundle to the checksum list) and by hand on a published bundle.
# Placement: repo release tool (host). Upstream: none.
# ruff: noqa: E501
import argparse
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import time


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def accepts(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def fail(message: str, log: pathlib.Path) -> int:
    tail = "\n".join(log.read_text(errors="replace").splitlines()[-15:]) if log.exists() else ""
    print(f"{message}\nLast lines from the program:\n{tail}", file=sys.stderr)
    return 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle")
    parser.add_argument("--seconds", type=float, default=30)
    parser.add_argument("--start-timeout", type=float, default=90)
    args = parser.parse_args()
    bundle = pathlib.Path(args.bundle)
    if not bundle.is_file():
        print(f"There is no bundle at {bundle}. Build it with scripts/build-hub-bundle.sh, then run this again.", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as work:
        root = pathlib.Path(work)
        subprocess.run(["tar", "-xzf", str(bundle), "-C", work], check=True)
        launcher = root / "bot" / "bin" / "maipai-bot-host"
        if not launcher.is_file():
            print(f"{bundle} holds no bot/bin/maipai-bot-host. Rebuild it with scripts/build-hub-bundle.sh.", file=sys.stderr)
            return 1
        voice, avatar, vision = free_port(), free_port(), free_port()
        log = root / "run.log"
        # Port 9 on this machine answers nothing: the program must serve the robot even while Home is unreachable.
        command = [str(launcher), "run", "--data-dir", str(root / "data"), "--hub-url", "http://127.0.0.1:9",
                   "--voice-port", str(voice), "--avatar-port", str(avatar), "--vision-port", str(vision), "--label", "Bundle check"]
        env = {"PATH": "/usr/bin:/bin", "HOME": str(root / "home"), "TMPDIR": work}
        # The encrypted link has fixed ports: a check that took them kept a real robot program on this computer from opening its own (2026-12-24).
        for name in ("MAIPAI_LINK_VOICE_PORT", "MAIPAI_LINK_AVATAR_PORT", "MAIPAI_LINK_HTTP_PORT"):
            env[name] = str(free_port())
        (root / "home").mkdir()
        with log.open("wb") as out:
            program = subprocess.Popen(command, stdout=out, stderr=subprocess.STDOUT, env=env, cwd=work, start_new_session=True)
        try:
            deadline = time.monotonic() + args.start_timeout
            while not accepts(voice):
                if program.poll() is not None:
                    return fail(f"The bundled program stopped with code {program.returncode} before its voice port opened. "
                                "Nothing was released; fix the error below and rebuild.", log)
                if time.monotonic() > deadline:
                    return fail(f"The bundled program did not open its voice port within {args.start_timeout:.0f} seconds. "
                                "Nothing was released; read the lines below and rebuild.", log)
                time.sleep(0.5)
            until = time.monotonic() + args.seconds
            while time.monotonic() < until:
                time.sleep(1)
                if program.poll() is not None:
                    return fail(f"The bundled program opened its voice port, then stopped with code {program.returncode}. "
                                "Nothing was released; fix the error below and rebuild.", log)
                if not accepts(voice):
                    return fail("The bundled program stopped answering on its voice port. "
                                "Nothing was released; read the lines below and rebuild.", log)
        finally:
            if program.poll() is None:
                try:
                    os.killpg(program.pid, 15)
                    program.wait(timeout=10)
                except (ProcessLookupError, subprocess.TimeoutExpired):
                    try:
                        os.killpg(program.pid, 9)
                    except ProcessLookupError:
                        pass
                    program.wait(timeout=10)
    print(f"bundle runs: voice port answered for {args.seconds:.0f} seconds")
    return 0


if __name__ == "__main__":
    sys.exit(main())
