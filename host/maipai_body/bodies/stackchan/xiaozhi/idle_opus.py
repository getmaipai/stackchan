"""Decode the unit's idle stream (firmware patch IS01) into 16 kHz mono int16 samples.

The unit sends a ``maipai_media_audio`` frame with ``"codec":"opus"`` and ``data`` holding base64 of packets, each led by one length byte.
One decoder serves one connection, so its state follows the unit's stream. A frame that does not decode is dropped, never logged with audio.
"""

from __future__ import annotations

import base64
from typing import Any

import av

MAX_B64 = 4096  # one frame is four to eight packets of about 180 bytes


def split_packets(raw: bytes) -> list[bytes]:
    """The packets of ``[length][bytes]...``; a truncated tail is dropped."""
    out: list[bytes] = []
    i = 0
    while i < len(raw):
        n = raw[i]
        if n == 0 or i + 1 + n > len(raw):
            break
        out.append(raw[i + 1 : i + 1 + n])
        i += 1 + n
    return out


class IdleOpusDecoder:
    def __init__(self) -> None:
        self._decoder: Any = av.CodecContext.create("opus", "r")
        self._resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)

    def pcm(self, value: object) -> bytes | None:
        """The samples of one frame, or None when it is not a sane one."""
        if not isinstance(value, str) or len(value) > MAX_B64:
            return None
        try:
            raw = base64.b64decode(value, validate=True)
        except ValueError:
            return None
        chunks: list[bytes] = []
        for packet in split_packets(raw):
            try:
                for frame in self._decoder.decode(av.Packet(packet)):
                    for out in self._resampler.resample(frame):
                        chunks.append(bytes(out.planes[0])[: out.samples * 2])
            except av.error.FFmpegError:
                continue
        return b"".join(chunks) if chunks else None
