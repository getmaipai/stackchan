from pathlib import Path


def test_vendored_face_kit_matches_golden_snapshot():
    root = Path(__file__).parents[1]
    assert (root / "maipai_body" / "face_kit.mpk2").read_bytes() == (root / "tests" / "golden" / "face-kit" / "kit.mpk2").read_bytes(), (
        "Face kit pack snapshot differs; run cp host/tests/golden/face-kit/kit.mpk2 host/maipai_body/face_kit.mpk2"
    )
