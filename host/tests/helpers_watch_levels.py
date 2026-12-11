"""Helpers that lived in test_watch_levels.py before its tests moved to bot-host."""

from __future__ import annotations

import numpy as np
from maipai_bot_host.vision.gallery import FaceGallery, FacePrint

from maipai_body.vision.detect import FiveLandmarks

MODEL = "sface-2021dec"


SHA = "0ba9fbfa" + "0" * 56


def _face(x: float = 100.0, y: float = 80.0, size: float = 60.0) -> FiveLandmarks:
    return FiveLandmarks(
        bbox=(x, y, size, size),
        right_eye=(x + 0.3 * size, y + 0.35 * size),
        left_eye=(x + 0.7 * size, y + 0.35 * size),
        nose=(x + 0.5 * size, y + 0.55 * size),
        right_mouth=(x + 0.35 * size, y + 0.8 * size),
        left_mouth=(x + 0.65 * size, y + 0.8 * size),
    )


class _Camera:
    def __init__(self, shape=(480, 640, 3)) -> None:
        self.reads = 0
        self.shape = shape

    def get_frame(self):
        self.reads += 1
        return np.zeros(self.shape, dtype=np.uint8)


class _Detector:
    def __init__(self) -> None:
        self.faces: list[FiveLandmarks] = []
        self.seen_shapes: list[tuple[int, ...]] = []

    def detect(self, frame):
        self.seen_shapes.append(frame.shape)
        return list(self.faces)


class _Embedder:
    """Counts calls; returns whichever vector the test set."""

    def __init__(self) -> None:
        self.calls = 0
        self.vector = np.zeros(128, dtype=np.float32)

    def embed(self, aligned):
        self.calls += 1
        return self.vector.copy()


class _Clock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


def _unit(i: int) -> np.ndarray:
    v = np.zeros(128, dtype=np.float32)
    v[i] = 1.0
    return v


def _gallery(*people: tuple[str, int, str]) -> FaceGallery:
    gallery = FaceGallery(MODEL, SHA)
    gallery.replace_all(
        FacePrint(
            id=f"print-{pid}",
            person_id=pid,
            model_id=MODEL,
            model_sha256=SHA,
            embedding=_unit(axis),
            watch=watch,  # type: ignore[arg-type]
        )
        for pid, axis, watch in people
    )
    return gallery
