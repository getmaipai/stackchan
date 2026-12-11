"""SF212 source-level contract for the visible kit look status."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATCH = ROOT / "firmware" / "patches" / "SF212-kit-status-look.patch"


def _added() -> str:
    return "\n".join(line[1:] for line in PATCH.read_text().splitlines() if line.startswith("+"))


def test_status_exposes_all_look_fields() -> None:
    text = _added()
    for key in ("recipe", "ids", "palette", "palette_hash", "pack_version", "source"):
        assert f'\\"{key}\\"' in text


def test_set_saved_and_default_recipes_keep_their_names() -> None:
    text = _added()
    assert 'Property("name", kPropertyTypeString, std::string(""))' in text
    assert 'st.SetString("name", name)' in text
    assert 'st.GetString("name", "")' in text
    assert "MBK_DEFAULT_RECIPE_NAME)" in text
    assert 'nvs_set_str(w, "name", r->kit_recipe)' in text


def test_palette_conversion_and_source_labels_are_in_the_patch() -> None:
    text = _added()
    assert "mk_rgb565_to_hex" in text
    assert "MK_SOURCE_SAVED" in text and "MK_SOURCE_DEFAULT" in text and "MK_SOURCE_SET" in text
    assert "mk_source_name" in text
