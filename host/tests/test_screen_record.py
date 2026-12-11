from __future__ import annotations

import base64
import struct

import pytest

from maipai_body import screen_record
from maipai_body.screen_capture import CaptureError


def _words(*values: int) -> bytes:
    return struct.pack("<%dH" % len(values), *values)


def test_unpack_literal_repeat_and_same_as_before() -> None:
    rows, px = 1, 320
    first = _words((2 << 14) | 300, 0x1111, 5, 1, 2, 3, 4, 5, (2 << 14) | 15, 0x2222)  # 300 x 0x1111, five literals, 15 x 0x2222
    second = _words((1 << 14) | 310, 3, 9, 8, 7, (1 << 14) | 7)  # same for 310, three changed, same for 7
    frames = screen_record.unpack(first + second, [10, 6], rows)
    a = struct.unpack("<320H", frames[0])
    b = struct.unpack("<320H", frames[1])
    assert a[:300] == (0x1111,) * 300 and a[300:305] == (1, 2, 3, 4, 5) and a[305:] == (0x2222,) * 15
    assert b[:310] == a[:310] and b[310:313] == (9, 8, 7) and b[313:] == a[313:] and len(b) == px


def test_unpack_refuses_a_short_frame() -> None:
    with pytest.raises(CaptureError):
        screen_record.unpack(_words((2 << 14) | 100, 7), [2], 1)


def test_record_fetches_pieces_and_always_ends() -> None:
    stream = _words((2 << 14) | 320, 0xF800)
    calls: list[str] = []

    def fake(unit: str, tool: str, args: dict) -> dict:
        calls.append(tool)
        if tool == screen_record.BEGIN:
            return {"ok": True, "state": "recording"}
        if tool == screen_record.STATUS:
            return {"ok": True, "state": "done", "count": 1, "rows": 1, "y0": 40, "bytes": len(stream), "pieces": 1, "ts": [100], "words": [2]}
        if tool == screen_record.PIECE:
            return {"ok": True, "index": 0, "b64": base64.b64encode(stream).decode()}
        return {"ok": True}

    out = screen_record.record(fake, "unit", frames=1, rows=1)
    assert out["ts"] == [100] and len(out["frames"][0]) == 640
    assert calls[-1] == screen_record.END
