"""A missing face model must be loud: one WARNING that names the fix, a camera line that says
"face detection OFF", and a face-watch loop that keeps running. With the model and a portrait
(MAIPAI_TEST_FACE_IMAGE, not committed) the detector finds the face."""

from __future__ import annotations

import logging
import os
from pathlib import Path

import numpy as np
import pytest

from maipai_body.bodies.stackchan.frame_check import FrameCheck
from maipai_body.bodies.stackchan.presence_watch import CameraStats
from maipai_bot_host.vision.yunet import LazyFaceDetector


def _missing_model() -> Path:
    raise RuntimeError("face_detection_yunet_2026may.onnx is not synced")


def test_a_missing_model_warns_once_with_the_fix_and_never_raises(caplog):
    detector = LazyFaceDetector(_missing_model, clock=lambda: 0.0, retry_s=60.0)
    with caplog.at_level(logging.WARNING, logger="maipai_bot_host.vision.yunet"):
        assert detector.detect(np.zeros((240, 320, 3), np.uint8)) == []
        assert detector.detect(np.zeros((240, 320, 3), np.uint8)) == []
    warnings = [r.getMessage() for r in caplog.records]
    assert len(warnings) == 1
    assert "OFF" in warnings[0] and "scripts/fetch-models.sh" in warnings[0]
    assert detector.ready is False
    assert detector.best_score == 0.0  # this raised once and stopped the whole face-watch loop


def test_frame_check_survives_an_off_detector_and_says_so():
    check = FrameCheck(clock=lambda: 0.0)
    detector = LazyFaceDetector(_missing_model, clock=lambda: 0.0, retry_s=60.0)
    check.note(detector, np.zeros((240, 320, 3), np.uint8), 1700)
    check.report(0.0)
    line = check.report(10_000.0)
    assert line is not None and "face detection is off" in line


def test_the_camera_line_names_an_off_detector_and_a_too_dark_picture():
    stats = CameraStats(lambda: (20, 36_000))
    stats.report(0.0)
    for _ in range(5):
        stats.looked(0.4, False, flat=True, mean=6.0, detector_ready=False)
    line = stats.report(61.0)
    assert line is not None
    assert "face detection OFF for 5 looks" in line
    assert "average brightness 6 to 6 of 255" in line and "too dark to see" in line


def test_the_camera_line_has_no_off_note_while_the_detector_works():
    stats = CameraStats(lambda: (20, 36_000))
    stats.report(0.0)
    stats.looked(0.4, True, luma=140.0, mean=120.0)
    line = stats.report(61.0)
    assert line is not None and "OFF" not in line and "too dark" not in line


MODEL = Path(
    os.environ.get(
        "MAIPAI_TEST_YUNET_MODEL",
        str(Path.home() / "stackchan-models/hostdata-lab/models/face_detection_yunet_2026may.onnx"),
    )
)
FACE = os.environ.get("MAIPAI_TEST_FACE_IMAGE", "")


def test_the_lab_host_has_the_face_model_when_it_has_frames():
    """Fails on the lab machine (the one with ~/stackchan-models) when the model was never fetched."""
    lab = Path.home() / "stackchan-models" / "hostdata-lab"
    if not lab.is_dir():
        pytest.skip("not the lab machine")
    assert MODEL.is_file(), "the lab host has no face model: run `bash scripts/fetch-models.sh ~/stackchan-models/hostdata-lab`"


@pytest.mark.skipif(not (MODEL.is_file() and FACE and Path(FACE).is_file()), reason="needs the model and MAIPAI_TEST_FACE_IMAGE")
def test_the_real_detector_finds_a_face_in_a_portrait():
    import av

    frame = next(av.open(FACE).decode(video=0)).to_ndarray(format="bgr24")
    detector = LazyFaceDetector(lambda: MODEL)
    assert len(detector.detect(frame)) == 1
    assert detector.ready is True


def test_warm_loads_the_model_at_start_and_a_missing_one_is_loud_not_fatal(caplog):
    # Right after a host start the detector must already be ready, not 25 s later on the first frame.
    detector = LazyFaceDetector(_missing_model, clock=lambda: 0.0, retry_s=60.0)
    with caplog.at_level(logging.WARNING, logger="maipai_bot_host.vision.yunet"):
        assert detector.warm() is False
    assert len(caplog.records) == 1 and detector.ready is False
    model = os.environ.get("MAIPAI_TEST_YUNET")
    if model:
        assert LazyFaceDetector(lambda: Path(model)).warm() is True
