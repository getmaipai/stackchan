"""Dev-only: see the robot from another room (step 25). One call reads the screen (firmware patch SF177, devcapture image) and the camera (patch FM08)
over the paired link and returns both as pictures. Nothing is stored here: the caller decides whether to keep a file.

Both tools use one piece scheme: begin answers {w, h, format rgb565le, bytes, piece, pieces}, piece answers base64 pieces, end frees the picture."""

from __future__ import annotations

import base64
import binascii
from typing import Any, Callable

from maipai_body.screen_capture import _png, _rgb565

Call = Callable[[str, dict[str, Any]], Any]
SCREEN = ("self.screen.capture_begin", "self.screen.capture_piece", "self.screen.capture_end")
CAMERA = ("self.camera.snap_begin", "self.camera.snap_piece", "self.camera.snap_end")
MAX_BYTES = 1024 * 1024


class LookError(ValueError):
    """A plain sentence for the person running the command."""


def _answer(value: Any, what: str) -> dict[str, Any]:
    if isinstance(value, str):
        raise LookError(_plain(value, what))
    if not isinstance(value, dict):
        raise LookError(f"The robot returned an invalid {what} answer. Check its connection and try again.")
    if value.get("ok") is False:
        raise LookError(_plain(str(value.get("error") or value.get("reason") or ""), what))
    return value


def _plain(message: str, what: str) -> str:
    if "unknown tool" in message.lower():
        if what == "camera":
            return "This robot image has no camera snapshot. Load a development image with scripts/fw-ship-dev.sh, then try again."
        return "This robot image has no screen capture. Load the devcapture image with scripts/fw-ship-dev.sh, then try again."
    return message or f"The robot refused the {what} read. Check its connection and try again."


def read_picture(call: Call, tools: tuple[str, str, str], what: str) -> dict[str, Any]:
    """One picture as {"w","h","png"} (PNG bytes). The robot's picture is freed at the end, also when a piece fails."""
    begin, piece, end = tools
    started = False
    try:
        info = _answer(call(begin, {}), what)
        started = True
        w, h, size = int(info.get("w", 0)), int(info.get("h", 0)), int(info.get("bytes", 0))
        step, pieces = int(info.get("piece", 0)), int(info.get("pieces", 0))
        if info.get("format") != "rgb565le" or w <= 0 or h <= 0 or w * h * 2 != size or size > MAX_BYTES or step <= 0 or pieces * step < size:
            raise LookError(f"The robot returned an unsupported {what} format or size. Load a matching development image and try again.")
        data = bytearray()
        for index in range(pieces):
            answer = _answer(call(piece, {"index": index}), what)
            try:
                data.extend(base64.b64decode(answer["b64"], validate=True))
            except (KeyError, TypeError, binascii.Error) as error:
                raise LookError(f"The robot returned an invalid {what} piece. Check its connection and try again.") from error
        if len(data) != size:
            raise LookError(f"The {what} pieces do not match the announced size. Check the robot connection and try again.")
        return {"w": w, "h": h, "png": _png(w, h, _rgb565(bytes(data)))}
    finally:
        if started:
            try:
                call(end, {})
            except Exception:  # noqa: BLE001 (the picture also frees itself after 60 seconds)
                pass


def look(call: Call) -> dict[str, Any]:
    """Screen and camera, each as {"w","h","png"} or {"error": sentence}: one failing does not hide the other."""
    out: dict[str, Any] = {}
    for key, tools in (("screen", SCREEN), ("camera", CAMERA)):
        try:
            out[key] = read_picture(call, tools, key)
        except LookError as error:
            out[key] = {"error": str(error)}
        except Exception as error:  # noqa: BLE001 (a robot that dropped off is a plain line)
            out[key] = {"error": f"The robot did not answer ({type(error).__name__}). Check that it is connected, then try again."}
    return out


def _decode_own_png(png: bytes) -> tuple[int, int, bytes]:
    """Read back a PNG this module wrote (8 bit RGB, filter 0 rows)."""
    import struct
    import zlib

    pos, idat, w, h = 8, b"", 0, 0
    while pos < len(png):
        size, kind = struct.unpack(">I4s", png[pos : pos + 8])
        body = png[pos + 8 : pos + 8 + size]
        if kind == b"IHDR":
            w, h = struct.unpack(">II", body[:8])
        elif kind == b"IDAT":
            idat += body
        pos += 12 + size
    raw = zlib.decompress(idat)
    stride = w * 3 + 1
    return w, h, b"".join(raw[y * stride + 1 : (y + 1) * stride] for y in range(h))


def side_by_side(left_png: bytes, right_png: bytes, gap: int = 8) -> bytes:
    """One PNG with the two pictures next to each other (dark gray between and below the shorter one)."""
    lw, lh, left = _decode_own_png(left_png)
    rw, rh, right = _decode_own_png(right_png)
    height, width, fill = max(lh, rh), lw + gap + rw, bytes((32, 32, 32))
    rows = []
    for y in range(height):
        a = left[y * lw * 3 : (y + 1) * lw * 3] if y < lh else fill * lw
        b = right[y * rw * 3 : (y + 1) * rw * 3] if y < rh else fill * rw
        rows.append(a + fill * gap + b)
    return _png(width, height, b"".join(rows))


def darkness_note(png: bytes) -> str:
    """A plain warning when a picture is nearly flat and dark (a dark room or a covered lens), so nobody judges a head move from it; empty otherwise."""
    _w, _h, rgb = _decode_own_png(png)
    if not rgb:
        return ""
    mean = sum(rgb[0::3] + rgb[1::3] + rgb[2::3]) / len(rgb)
    spread = max(rgb) - min(rgb)
    if mean < 40 and spread < 24:
        return f"The camera picture is nearly flat and dark (average brightness {mean:.0f} of 255). The room is probably dark or the lens is covered: turn a light on before judging a move."
    return ""
