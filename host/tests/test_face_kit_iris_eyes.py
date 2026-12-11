"""The iris palette and the glossy eyes kind: every pose draws, and each pose differs from neutral."""
import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("face_kit", ROOT / "scripts" / "face-kit-art.py")
K = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(K)


def test_iris_palette_exists_and_stays_out_of_the_shuffle():
    assert K.PAL["iris"]["bg"] == "#0e1424"
    assert "iris" not in K.SHUFFLE_PALETTES
    assert K.SHELVES["eyes"][15] == "glossy"


def test_glossy_eyes_draw_for_all_sixteen_poses():
    assert len(K.POSE_MODES["eyes"]) == 16
    neutral = K.eyes("glossy", K.Ctx(K.PAL["iris"], "neutral"))
    assert neutral and all(isinstance(s, str) for s in neutral)
    for pose in K.POSE_MODES["eyes"]:
        shapes = K.eyes("glossy", K.Ctx(K.PAL["iris"], pose))
        assert shapes, pose
        assert all(isinstance(s, str) for s in shapes), pose
        if pose != "neutral":
            assert shapes != neutral, pose
