#!/usr/bin/env python3
"""Capture the device lab at review sizes and themes."""
from __future__ import annotations

import shutil
import socket
import subprocess
import sys
import time
import tempfile
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
VIEW = ROOT / "scripts" / "virtual-unit" / "view.py"
OUT = ROOT / "docs" / "playground" / "img"
CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def main() -> int:
    chrome = str(CHROME) if CHROME.exists() else shutil.which("google-chrome") or shutil.which("chromium")
    if not chrome:
        raise SystemExit("Chrome not found. Install Google Chrome or add chrome to PATH.")
    OUT.mkdir(parents=True, exist_ok=True)
    port = free_port()
    server = subprocess.Popen([sys.executable, str(VIEW), str(port)], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            if server.poll() is not None:
                raise SystemExit("view.py exited before the screenshot server became ready")
            try:
                with urlopen(f"http://127.0.0.1:{port}/", timeout=1):
                    break
            except Exception:
                time.sleep(0.1)
        else:
            raise SystemExit("view.py did not become ready")
        for width, height in ((1280, 720), (1440, 900)):
            for theme in ("dark", "light"):
                for tab in ("robot", "faces", "voice"):
                    dest = OUT / f"shot-{width}x{height}-{theme}-{tab}.png"
                    url = f"http://127.0.0.1:{port}/?theme={theme}#{tab}"
                    with tempfile.TemporaryDirectory(prefix="vu-design-chrome-") as profile:
                        subprocess.run([chrome, "--headless=new", "--user-data-dir=" + profile, "--enable-unsafe-swiftshader", "--no-sandbox", "--hide-scrollbars", "--no-first-run",
                                    f"--window-size={width},{height}", "--virtual-time-budget=100",
                                    f"--screenshot={dest}", url], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
                    try:
                        from PIL import Image
                        with Image.open(dest) as image:
                            image.save(dest, format="PNG", optimize=True)
                    except ImportError:
                        pass
                    size = dest.stat().st_size
                    if size > 400 * 1024:
                        raise SystemExit(f"{dest.relative_to(ROOT)} exceeds 400 KB ({size} bytes)")
                    print(f"{dest.relative_to(ROOT)} {size} bytes")
        return 0
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()


if __name__ == "__main__":
    raise SystemExit(main())
