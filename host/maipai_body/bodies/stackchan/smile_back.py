# ruff: noqa: E501
"""Smile back on StackChan: a held smile gets the happy face for a moment.

The shared gate decides (``maipai_bot_host.presence.smile_reflex``: two smiling reads in a row, at most once a minute,
only while Home allows reading faces). This file is only the body's part: the face crop from the host detector's box and
the happy face. It needs an expression model to say "smiling"; none is pinned yet, so ``build`` returns None, nothing is
created and the feature costs nothing. When a model is pinned in commons, ``classifier`` is the one place to load it.
Placement: body (this robot's face and camera frames).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from maipai_bot_host.presence.smile_reflex import SmileReflex, SmileSettings


def classifier() -> Callable[[Any], bool] | None:
    """The expression model's ``crop -> smiling``, or None while no model is pinned."""
    return None


class SmileBack:
    def __init__(self, classify: Callable[[Any], bool], show_happy: Callable[[], object], *, held: Callable[[], bool], asleep: Callable[[], bool], clock: Callable[[], float] | None = None) -> None:
        self._reflex = SmileReflex(classify, show_happy, **({"clock": clock} if clock else {}))
        self._held, self._asleep = held, asleep
        self._settings = SmileSettings()
        self.on = False

    def apply_settings(self, values: Mapping[str, Any]) -> None:
        """What Home said: ``robot.perception.attributes`` and ``robot.vision``."""
        wanted = self._settings.apply(values)
        if wanted is not None:
            self.on = wanted

    @property
    def count(self) -> int:
        return self._reflex.count

    def see(self, frame: Any, faces: Sequence[Any]) -> bool:
        """One camera look with the detector's faces. True when the robot smiled back."""
        if not self.on or not faces:
            return self._reflex.observe(None, enabled=False)
        x, y, w, h = (int(v) for v in faces[0].bbox)
        crop = frame[max(0, y) : y + h, max(0, x) : x + w]
        return self._reflex.observe(crop, enabled=True, held=bool(self._held()), asleep=bool(self._asleep()))


def build(show_happy: Callable[[], object], *, held: Callable[[], bool], asleep: Callable[[], bool], classify: Callable[[Any], bool] | None = None) -> SmileBack | None:
    """The smile seam, or None while this robot has no expression model."""
    classify = classify or classifier()
    return None if classify is None else SmileBack(classify, show_happy, held=held, asleep=asleep)
