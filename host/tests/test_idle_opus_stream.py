"""The idle stream as Opus (firmware patch IS01): the host splits the length-led packets and decodes them to 16 kHz samples."""

import base64

import av
import numpy as np
import pytest

from maipai_body.bodies.stackchan.xiaozhi.idle_opus import IdleOpusDecoder, split_packets


def test_split_packets_drops_a_truncated_tail():
    raw = bytes([3, 1, 2, 3, 2, 9, 9, 5, 1])
    assert split_packets(raw) == [bytes([1, 2, 3]), bytes([9, 9])]
    assert split_packets(bytes([0, 1, 2])) == []


def test_bad_frames_are_none():
    d = IdleOpusDecoder()
    assert d.pcm(None) is None
    assert d.pcm("not base64 !!") is None
    assert d.pcm("A" * 5000) is None
    assert d.pcm(base64.b64encode(bytes([4, 1, 2])).decode()) is None  # a length that runs past the end


def test_a_real_opus_frame_decodes_to_16k_samples():
    try:
        enc = av.CodecContext.create("libopus", "w")
    except av.error.FFmpegError:
        pytest.skip("this av build has no Opus encoder")
    enc.sample_rate, enc.layout, enc.format, enc.bit_rate = 16000, "mono", "s16", 24000
    enc.options = {"frame_duration": "60"}
    enc.open()
    t = np.arange(960 * 6) / 16000
    pcm = (np.sin(2 * np.pi * 440 * t) * 8000).astype(np.int16)
    packets = []
    for i in range(0, len(pcm), 960):
        frame = av.AudioFrame.from_ndarray(pcm[i : i + 960].reshape(1, -1), format="s16", layout="mono")
        frame.sample_rate = 16000
        for p in enc.encode(frame):
            packets.append(bytes(p))
    assert packets and all(0 < len(p) < 256 for p in packets)
    data = b"".join(bytes([len(p)]) + p for p in packets)
    out = IdleOpusDecoder().pcm(base64.b64encode(data).decode())
    assert out is not None and len(out) >= 960 * 2  # int16 mono, some 16 kHz samples
    assert np.abs(np.frombuffer(out, dtype=np.int16)).max() > 1000  # the tone came through
