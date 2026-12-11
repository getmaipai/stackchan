"""SF204 record wiring stays optional and the accepted kit keys match the saved character recipe."""
from __future__ import annotations

import re
from pathlib import Path

from firmware_order_cores import cores_dir

ROOT = Path(__file__).resolve().parents[2]
PATCH = ROOT / "firmware" / "patches" / "SF204-record-kit-face.patch"


def test_patch_reads_kit_fields_beside_the_face_words_after_the_record_check():
    patch = PATCH.read_text()
    assert patch.startswith(
        "# Intent: Let an install record save a validated kit recipe and palette for the first boot.\n"
        "# Placement: unit (adoption by cable, kit).\n"
    )
    assert re.search(
        r'get_str\(h, "face_bg"[^\n]+\n'
        r'\s*\+?\s*kit_group_present \|= get_kit_str\(h, "kit_recipe"[^\n]+\n'
        r'\s*\+?\s*kit_group_present \|= get_kit_str\(h, "kit_ids"[^\n]+\n'
        r'\s*\+?\s*kit_group_present \|= get_kit_str\(h, "kit_pal"[^\n]+\n'
        r'\s*\+?\s*kit_group_present \|= nvs_get_u8\(h, "kit_ver"',
        patch,
    )
    provision = patch[patch.index("diff --git a/firmware/portal/maipai_provision.cc") :]
    assert provision.index("mpv_check(r, url") < provision.index("mpk_parse(")
    assert "if (rc == MPV_OK && kit_group_present)" in patch
    assert "else ESP_LOGW(TAG, \"Setup record kit face ignored:" in patch
    group = patch[patch.index("if (rc == MPV_OK && kit_group_present)") : patch.index("if (rc == MPV_BAD)")]
    assert not re.search(r"\brc\s*=(?!=)", group)


def test_optional_kit_fields_do_not_change_mpv_check(tmp_path_factory):
    patch = PATCH.read_text()
    prov_core_diff = patch[patch.index("diff --git a/firmware/portal/maipai_prov_core.h") :]
    end = prov_core_diff.find("\ndiff --git ", 1)
    if end >= 0:
        prov_core_diff = prov_core_diff[:end]
    assert '+    char kit_recipe[25];' in prov_core_diff
    assert '+    char kit_ids[64];' in prov_core_diff
    assert '+    char kit_pal[128];' in prov_core_diff
    assert '+    uint8_t kit_ver;' in prov_core_diff
    additions = [line[1:] for line in prov_core_diff.splitlines() if line.startswith("+")]
    assert not any("MPV_FAIL" in line for line in additions)

    core_dir = cores_dir(tmp_path_factory)
    core = (core_dir / "maipai_prov_core.h").read_text()
    check = core[core.index("static inline int mpv_check") : core.index("#undef MPV_FAIL")]
    assert "kit_" not in check and "mpk_" not in check


def test_valid_group_saves_self_character_recipe_keys_and_version_stays_in_sync(tmp_path):
    patch = PATCH.read_text()
    assert 'nvs_open("mp_char", NVS_READWRITE, &w)' in patch
    assert 'nvs_set_str(w, "ids", r->kit_ids)' in patch
    assert 'nvs_set_str(w, "pal", r->kit_pal)' in patch
    assert "nvs_commit(w)" in patch

    core_dir = cores_dir(tmp_path)
    kit_parser = (core_dir / "maipai_prov_kit_core.h").read_text()
    parts = (core_dir / "maipai_parts_core.h").read_text()
    mpk = re.search(r"#define MPK_KIT_MAX_VERSION (\d+)", kit_parser)
    mpp = re.search(r"#define MPP_KIT_MAX_VERSION (\d+)", parts)
    assert mpk and mpp and mpk.group(1) == mpp.group(1)
