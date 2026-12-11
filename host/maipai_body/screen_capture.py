"""Dev-only screen capture from a paired StackChan."""

from __future__ import annotations

import base64
import binascii
import os
import re
import struct
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

BEGIN = "self.screen.capture_begin"
PIECE = "self.screen.capture_piece"
END = "self.screen.capture_end"
WIDTH, HEIGHT = 320, 240
REPO_ROOT = Path(__file__).resolve().parents[2]


class CaptureError(ValueError):
    """A plain capture error suitable for the lab page."""


def _result(value: Any, description: str) -> dict[str, Any]:
    if isinstance(value, str):
        raise CaptureError(value)
    if not isinstance(value, dict):
        raise CaptureError(f"The robot returned an invalid {description} answer. Check its connection and try again.")
    if value.get("ok") is False:
        message = value.get("error") or value.get("message")
        if isinstance(message, str) and message:
            if "unknown tool" in message.lower() and description == "capture begin":
                raise CaptureError("This robot image has no capture tool. Flash the devcapture image, then try again.")
            raise CaptureError(message)
        raise CaptureError(f"The robot refused {description}. Check its screen capture support and try again.")
    return value


def _rgb565(raw: bytes) -> bytes:
    rgb = bytearray()
    for offset in range(0, len(raw), 2):
        value = raw[offset] | raw[offset + 1] << 8
        red, green, blue = (value >> 11) & 31, (value >> 5) & 63, value & 31
        rgb.extend(((red << 3) | (red >> 2), (green << 2) | (green >> 4), (blue << 3) | (blue >> 2)))
    return bytes(rgb)


def _png(width: int, height: int, rgb: bytes) -> bytes:
    def chunk(kind: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)

    rows = b"".join(b"\0" + rgb[y * width * 3 : (y + 1) * width * 3] for y in range(height))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def capture(call: Callable[[str, str, dict], Any], unit: str, name: str, out_dir: str | Path, *, on_blink: bool = False, timeout_ms: int | None = None) -> dict[str, Any]:
    """Capture the robot display and return the saved path and byte count."""
    folder = Path(out_dir).expanduser().resolve() / "captures"
    try:
        folder.relative_to(REPO_ROOT)
    except ValueError:
        pass
    else:
        raise CaptureError("Screen captures cannot be saved inside the repository. Choose the lab data folder and try again.")
    begun = False
    failure: BaseException | None = None
    try:
        begun = True
        begin_args: dict[str, Any] = {}
        if on_blink:
            begin_args["on_blink"] = True  # the unit takes the picture at the next blink (firmware SF184)
        if timeout_ms is not None:
            begin_args["timeout_ms"] = int(timeout_ms)
        info = _result(call(unit, BEGIN, begin_args), "capture begin")
        width, height = int(info.get("w", 0)), int(info.get("h", 0))
        size, piece, pieces = int(info.get("bytes", 0)), int(info.get("piece", 0)), int(info.get("pieces", 0))
        if info.get("format") != "rgb565le" or width != WIDTH or height != HEIGHT or width * height * 2 != size or piece <= 0 or pieces <= 0 or pieces * piece < size:
            raise CaptureError("The robot returned an unsupported screen format or size. Flash the devcapture image and try again.")
        data = bytearray()
        for index in range(pieces):
            answer = _result(call(unit, PIECE, {"index": index}), "capture piece")
            try:
                data.extend(base64.b64decode(answer["b64"], validate=True))
            except (KeyError, TypeError, binascii.Error) as error:
                raise CaptureError("The robot returned an invalid screen piece. Check its connection and try again.") from error
        if len(data) != size:
            raise CaptureError("The screen pieces do not match the announced image size. Check the robot connection and try again.")
        safe = re.sub(r"[^a-zA-Z0-9_-]", "-", str(name))[:40] or "capture"
        filename = f"{safe}-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.png"
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(folder, 0o700)
        path = folder / filename
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as output:
            output.write(_png(width, height, _rgb565(bytes(data))))
        return {"path": str(path), "bytes": path.stat().st_size}
    except BaseException as error:
        failure = error
        raise
    finally:
        if begun:
            try:
                call(unit, END, {})
            except Exception as end_error:
                if failure is None:
                    raise CaptureError("The robot did not release the screen capture. Check its connection and try again.") from end_error
