"""No face part may draw into the banner row (the top 28 pixels of the screen), in any pose, with the sway and bounce offsets added."""
import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("face_kit_art", ROOT / "scripts" / "face-kit-art.py")
K = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(K)


def test_no_part_draws_into_the_banner_row():
    assert K.banner_problems() == []


def test_the_checker_catches_a_part_in_the_banner_row():
    assert K._top_edge([K.rect(100, 10, 40, 40, "#000")], False) == 10
    assert K._top_edge([K.path("M 0 20 Q 50 0 100 20", stroke="#000", sw=6)], False) == 7
    assert K._top_edge([K.rect(100, 40, 40, 40, "#000")], True) > 28
