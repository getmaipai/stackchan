"""Dev-only frame recording from a paired StackChan (firmware patch SF247, development images only).

The robot keeps the screen rows it drew at each changed refresh and hands them back packed: 16 bit tokens, the top two bits say 0 literal run, 1 same-as-before run,
2 repeat of the next pixel. Frame 0 is whole; every later frame is the change from the one before it.
"""

from __future__ import annotations

import base64
import binascii
import struct
import time
from typing import Any, Callable

from maipai_body.screen_capture import CaptureError, _png, _result, _rgb565

BEGIN = "self.screen.record_begin"
STATUS = "self.screen.record_status"
PIECE = "self.screen.record_piece"
END = "self.screen.record_end"
WIDTH = 320


def unpack(stream: bytes, words: list[int], rows: int) -> list[bytes]:
    """Packed stream to one rgb565le byte string per frame (320 x rows pixels each)."""
    pixels = WIDTH * rows
    if len(stream) % 2:
        raise CaptureError("The recording has an odd length. Record again.")
    data = struct.unpack("<%dH" % (len(stream) // 2), stream)
    frames: list[bytes] = []
    prev: list[int] | None = None
    pos = 0
    for count in words:
        end = pos + count
        if end > len(data):
            raise CaptureError("The recording is shorter than announced. Record again.")
        cur: list[int] = []
        while pos < end:
            token = data[pos]
            kind, n = token >> 14, token & 0x3FFF
            pos += 1
            if kind == 0:
                cur.extend(data[pos : pos + n])
                pos += n
            elif kind == 1:
                if prev is None:
                    raise CaptureError("The recording's first frame repeats a frame that does not exist. Record again.")
                cur.extend(prev[len(cur) : len(cur) + n])
            elif kind == 2:
                cur.extend([data[pos]] * n)
                pos += 1
            else:
                raise CaptureError("The recording has an unknown token. Record again.")
        if len(cur) != pixels or pos != end:
            raise CaptureError("A recorded frame does not fill its rows. Record again.")
        frames.append(struct.pack("<%dH" % pixels, *cur))
        prev = cur
    return frames


def record(call: Callable[[str, str, dict], Any], unit: str, *, frames: int = 24, every: int = 1, y0: int = 40, rows: int = 160, wait_s: float = 20.0, trigger: Callable[[], Any] | None = None) -> dict[str, Any]:
    """Record on the robot, run trigger() once recording has started, wait, fetch and unpack. Returns {"ts": [...], "frames": [rgb565le bytes], "y0", "rows"}."""
    _result(call(unit, BEGIN, {"frames": frames, "every": every, "y0": y0, "rows": rows}), "record begin")
    try:
        if trigger is not None:
            trigger()
        deadline = time.monotonic() + wait_s
        status = _result(call(unit, STATUS, {}), "record status")
        while status.get("state") == "recording" and time.monotonic() < deadline:
            time.sleep(0.25)
            status = _result(call(unit, STATUS, {}), "record status")
        if status.get("state") == "recording":
            status = _result(call(unit, STATUS, {"stop": True}), "record status")
        if status.get("state") != "done":
            raise CaptureError("The screen did not change while recording, so nothing was kept. Trigger the motion and record again.")
        stream = bytearray()
        for index in range(int(status["pieces"])):
            answer = _result(call(unit, PIECE, {"index": index}), "record piece")
            try:
                stream.extend(base64.b64decode(answer["b64"], validate=True))
            except (KeyError, TypeError, binascii.Error) as error:
                raise CaptureError("The robot returned an invalid recording piece. Check its connection and try again.") from error
        if len(stream) != int(status["bytes"]):
            raise CaptureError("The recording pieces do not match the announced size. Record again.")
        return {"ts": [int(t) for t in status["ts"]], "frames": unpack(bytes(stream), [int(w) for w in status["words"]], int(status["rows"])), "y0": int(status["y0"]), "rows": int(status["rows"])}
    finally:
        try:
            call(unit, END, {})
        except Exception:
            pass


def frame_png(frame: bytes, rows: int) -> bytes:
    return _png(WIDTH, rows, _rgb565(frame))
