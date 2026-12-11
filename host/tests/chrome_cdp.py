"""A small Chrome driver for page tests: start headless Chrome, open a page, run JavaScript in it, wait for a condition, click. It talks to Chrome over the DevTools
protocol with the ``websockets`` package the host already depends on, so a test can do what a person does (tap a card, pick a language) and read the result.
Tests that use it skip when this machine has no Chrome. Placement: host tests."""

from __future__ import annotations

import json
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path
from typing import Any

CHROME = shutil.which("google-chrome") or shutil.which("chromium") or next((p for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",) if Path(p).exists()), None)


class ChromePage:
    """One headless Chrome with one page. Use it as a context manager; ``profile`` keeps localStorage between two pages that share it."""

    def __init__(self, profile: Path, size: tuple[int, int] = (1100, 900), *, before: str = "") -> None:
        from websockets.sync.client import connect

        profile.mkdir(parents=True, exist_ok=True)
        self.proc = subprocess.Popen(
            [CHROME or "", "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--remote-debugging-port=0", f"--user-data-dir={profile}", f"--window-size={size[0]},{size[1]}", "about:blank"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        port_file = profile / "DevToolsActivePort"
        deadline = time.time() + 30
        while (not port_file.exists() or not port_file.read_text().split()) and time.time() < deadline:  # Chrome creates the file before it writes the port
            time.sleep(0.1)
        if not port_file.exists() or not port_file.read_text().split():
            self.proc.kill()
            raise RuntimeError("Chrome did not start: check that Chrome is installed and can run headless.")
        port = port_file.read_text().split()[0]
        pages = []
        while not pages and time.time() < deadline:
            pages = [t for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=10)) if t.get("type") == "page"]
            time.sleep(0.1)
        self.ws = connect(pages[0]["webSocketDebuggerUrl"], max_size=None)
        self._id = 0
        self.call("Page.enable")
        if before:
            self.call("Page.addScriptToEvaluateOnNewDocument", source=before)  # runs before the page's own script in every load

    def __enter__(self) -> ChromePage:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def close(self) -> None:
        try:
            self.ws.close()
        finally:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()

    def call(self, method: str, **params: Any) -> dict[str, Any]:
        self._id += 1
        self.ws.send(json.dumps({"id": self._id, "method": method, "params": params}))
        while True:
            message = json.loads(self.ws.recv(timeout=60))
            if message.get("id") == self._id:
                if "error" in message:
                    raise RuntimeError(f"Chrome refused {method}: {message['error']}")
                return message.get("result", {})

    def goto(self, url: str) -> None:
        """Open a page from nothing: a second visit to the same address (or the same address with another #hash) is a real load, never a scroll."""
        self.call("Page.navigate", url="about:blank")
        self.wait_for("location.href==='about:blank'&&document.readyState==='complete'")
        self.call("Page.navigate", url=url)
        self.wait_for("document.readyState==='complete'")

    def eval(self, expression: str) -> Any:
        result = self.call("Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in result:
            raise RuntimeError(f"The page script failed: {result['exceptionDetails'].get('text')} {result['exceptionDetails'].get('exception', {}).get('description', '')}")
        return result["result"].get("value")

    def wait_for(self, expression: str, timeout: float = 20.0) -> Any:
        end = time.time() + timeout
        value: Any = None
        while time.time() < end:
            try:
                value = self.eval(f"!!({expression})")
            except RuntimeError:
                value = None
            if value:
                return value
            time.sleep(0.15)
        raise AssertionError(f"The page never showed: {expression} (last value {value!r})")

    def click(self, selector: str) -> None:
        self.wait_for(f"!!document.querySelector({json.dumps(selector)})")
        self.eval(f"document.querySelector({json.dumps(selector)}).click()")

    def text(self, selector: str) -> str:
        return self.eval(f"(document.querySelector({json.dumps(selector)})||{{textContent:''}}).textContent") or ""
