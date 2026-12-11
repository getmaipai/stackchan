"""Drive the optional renderer mode that links the firmware kit-face object."""
from __future__ import annotations

import json
import select
import shlex
import subprocess
from pathlib import Path


class KitReal:
    def __init__(self, render_path: str | Path):
        self.process = subprocess.Popen(
            [str(render_path)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, bufsize=1,
        )

    def close(self) -> None:
        if self.process.stdin and not self.process.stdin.closed:
            self.process.stdin.close()
        try:
            self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            self.process.wait(timeout=2)

    def _send(self, command: str, response: bool = False):
        if self.process.poll() is not None:
            raise RuntimeError("The kit renderer exited before replying.")
        assert self.process.stdin is not None
        self.process.stdin.write(command + "\n")
        self.process.stdin.flush()
        if not response:
            return None
        assert self.process.stdout is not None
        ready, _, _ = select.select([self.process.stdout], [], [], 1.5)
        if not ready:
            return None
        line = self.process.stdout.readline()
        if not line.startswith("kitreal "):
            return None
        return json.loads(line[len("kitreal "):])

    def probe(self) -> bool:
        return self._send("kitreal status", response=True) is not None

    def bootframe(self):
        return self._send("kitreal bootframe", response=True)

    def compose(self, pack, ids: str, pal: str):
        return self._send(f"kitreal compose {shlex.quote(str(pack))} {ids} {pal}", response=True)

    def boot(self, store_pack):
        """The unit's boot look (patch SF240): the base recipe from the pack in the store (a path, or None for an empty store), falling back to the kit in the app image."""
        return self._send(f"kitreal boot {shlex.quote(str(store_pack)) if store_pack else 'none'}", response=True)

    def emotion(self, n: int):
        self._send(f"kitreal emotion {int(n)}")

    def face_options(self, variant: int = 0, mouth: bool = False, brows: bool = False, night: bool = False):
        """Patch SF250: the face options of the live face (variant 0 tall eyes, 1 Big eyes; the mouth, the brows and the night palette switches)."""
        self._send(f"kitreal faceopt {int(variant)} {int(bool(mouth))} {int(bool(brows))} {int(bool(night))}")

    def gaze(self, x: int, y: int, hold_ms: int):
        """Patch SF251: the host's gaze of the live face (x and y from -100 to 100, held for hold_ms), as the dance and self.face.gaze set it."""
        self._send(f"kitreal gaze {int(x)} {int(y)} {int(hold_ms)}")

    def named(self, name: str, hold: int):
        self._send(f"kitreal named {shlex.quote(name)} {int(hold)}")

    def speaking(self, on: bool):
        self._send(f"kitreal speaking {int(on)}")

    def listening(self, on: bool):
        self._send(f"kitreal listening {int(on)}")

    def thinking(self, on: bool):
        self._send(f"kitreal thinking {int(on)}")

    def error(self, on: bool):
        self._send(f"kitreal error {int(on)}")

    def privacy(self, bits: int):
        self._send(f"kitreal privacy {int(bits)}")

    def timer(self, on: bool):
        self._send(f"kitreal timer {int(on)}")

    def clock(self, on: bool):
        self._send(f"kitreal clock {int(on)}")

    def force(self, name: str, hold: int):
        self._send(f"kitreal force {shlex.quote(name)} {int(hold)}")

    def clear(self):
        self._send("kitreal clear")

    def status(self):
        return self._send("kitreal status", response=True)

    def objects(self):
        return self._send("kitreal objects", response=True)

    def snap(self, path):
        self._send(f"kitreal snap {shlex.quote(str(path))}")

    def advance(self, ms: int):
        self._send(f"advance {int(ms)}")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
