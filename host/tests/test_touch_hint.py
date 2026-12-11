"""Keep ignored face feedback on the existing banner row."""

from pathlib import Path


def test_patch_posts_face_hint_without_creating_lvgl_objects():
    patch = Path(__file__).resolve().parents[2] / "firmware" / "patches" / "SF180-ignored-touch-hint.patch"
    text = patch.read_text()
    start = text.index("void StackChanAvatarDisplay::OnFaceRelease")
    end = text.find("\n@@", start)
    body = text[start:] if end < 0 else text[start:end]
    assert "CONFIG_MAIPAI_BANNER_ROW" in body
    assert "maipai_banner_post(" in body
    assert "MB_PRIO_PRIVACY" in body
    assert "3000" in body
    for forbidden in ("lv_obj_create", "lv_timer_create", "lv_label_create"):
        assert forbidden not in text
