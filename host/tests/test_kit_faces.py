"""The kit faces module (host/maipai_body/kit_faces.py): the list the dashboard shows, the default, the
validator and the record the install writes, all built from the vendored snapshot."""

from __future__ import annotations

import re

import pytest

from maipai_body.kit_faces import KitFaceError, default_face, faces, get, levels, record

LEGACY_STYLES = ["minimal", "classic", "eyes_only"]
SIX_HEX = re.compile(r"(?:[0-9a-f]{6},){16}[0-9a-f]{6}")


def test_the_default_is_bigeyes() -> None:
    face = default_face()
    assert face["name"] == "bigeyes"
    assert face["kind"] == "calm"
    assert face["palette"] == "bigeyes"


def test_get_refuses_an_unknown_name_with_the_plain_sentence() -> None:
    with pytest.raises(KitFaceError) as e:
        get("atlas-L9")
    assert str(e.value) == "That face does not exist. Pick one from the list."
    with pytest.raises(KitFaceError) as e:
        record("no-such-face")
    assert str(e.value) == "That face does not exist. Pick one from the list."


def test_the_atlas_full_look_record_has_13_ids_and_a_17_entry_palette() -> None:
    rec = record("atlas-L3")
    assert rec["recipe"] == "atlas-L3"
    assert len(rec["ids"]) == 13 and all(isinstance(v, int) for v in rec["ids"])
    assert re.fullmatch(SIX_HEX, rec["palette"]) is not None
    assert rec["pack_version"] == 10


def test_every_face_in_the_list_builds_a_record() -> None:
    for face in faces():
        rec = record(face["id"])
        assert rec["recipe"] == face["id"]
        assert len(rec["ids"]) == 13
        assert re.fullmatch(SIX_HEX, rec["palette"]) is not None
        assert get(face["id"])["id"] == face["id"]


def test_the_characters_show_their_own_recipe_by_default_and_the_levels_are_variants() -> None:
    by_name = {face["name"]: face for face in faces()}
    characters = [face for face in faces() if face["kind"] == "character" and face["id"] in {"atlas", "bruno", "clover", "cosmo", "daisy", "ember", "robo"}]
    assert len(characters) == 7   # the Classic kit; the twelve Icons faces are checked in test_icons_pack.py
    assert all(face["level"] is None and face["id"] == face["name"] for face in characters), "the default is the character's own recipe, not a ladder level"
    for face in characters:
        assert levels(face["name"]) == [0, 1, 2, 3]
        assert "%s-L0" % face["name"] not in by_name
    assert len([face for face in faces() if face["kind"] == "calm"]) == 7


def test_no_face_name_is_a_legacy_style_word() -> None:
    names = set()
    for face in faces():
        assert face["name"] not in LEGACY_STYLES
        assert face["id"] not in LEGACY_STYLES
        names.add(face["name"])
    # the calm faces bigeyes and eyesonly carry the same idea in different words
    assert "bigeyes" in names and "eyesonly" in names
    assert "eyes_only" not in names


def test_rgb565_expands_with_the_top_bits_copied_into_the_low_bits():
    from maipai_body.kit_faces import _rgb565_to_hex

    assert _rgb565_to_hex(0xF800) == "ff0000" and _rgb565_to_hex(0x07E0) == "00ff00" and _rgb565_to_hex(0x001F) == "0000ff"
    assert _rgb565_to_hex(9330) == "218e94"
