"""Kit-only look ownership after SF209 removes the picture-face path."""
from pathlib import Path

PATCH = (Path(__file__).parents[2] / "firmware/patches/SF209-remove-picface-decor-style-assets.patch").read_text()


def test_sf209_removes_picture_face_switches_and_keeps_style_apply():
    added = "\n".join(line[1:] for line in PATCH.splitlines() if line.startswith("+") and not line.startswith("+++"))
    assert "maipai_picface_" not in added
    assert "maipai_decor_" not in added
    assert "maipai_style_assets_" not in added
    assert "if (properties[\"user\"].value<bool>() && next.style != prev.style) maipai_kit_style_chosen();" in added
