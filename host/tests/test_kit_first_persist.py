"""SF213's saved first-frame path stays on the main task and fails closed at boot."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATCH = ROOT / "firmware/patches/SF213-kit-first-persistent.patch"
SCHEMA = ROOT / "schema/asset-kinds.json"


def _patch_text() -> str:
    return PATCH.read_text()


def _added_and_context(text: str) -> str:
    return "\n".join(line[1:] if line.startswith(("+", " ")) else line for line in text.splitlines() if not line.startswith(("-", "\\")))


def test_internal_kind_is_unit_owned_after_existing_kinds():
    kinds = json.loads(SCHEMA.read_text())["kinds"]
    assert [x["kind"] for x in kinds][-2:] == ["kit", "kitfirst"]
    assert kinds[-1]["max_slots"] == 1
    assert kinds[-1]["max_item_bytes"] == 65535
    assert kinds[-1]["trust"] == "unit"
    text = _added_and_context(_patch_text())
    table = re.search(r'static const mas_kind_t MAS_KIND\[MAS_KINDS\] = \{(.+?)\n\};', text, re.S)
    assert table and '"kitfirst", 1, 65535u, 2' in table.group(1)
    assert '"kit", 1, 65535u, 0' in table.group(1)


def test_store_write_is_scheduled_after_compose_on_main_task():
    text = _added_and_context(_patch_text())
    assert re.search(r'Application::GetInstance\(\)\.Schedule\(\[ids, pal, name, save, persist, version\]\(\)\s*\{\s*save_recipe_on_main\(ids, pal, name, save\);\s*if \(persist\) persist_first_frames_on_main\(ids, pal, version\);', text)
    assert "maipai_assets_put_kitfirst(body, used)" in text
    worker_start = text.find("void worker(void*)")
    worker_end = text.find("@@", worker_start)
    worker = text[worker_start:worker_end if worker_end >= 0 else worker_start + 3000]
    assert "maipai_assets_put_kitfirst" not in worker
    assert "maipai_update_active()" in text and "s_installing" in text


def test_heap_install_copies_to_psram_and_preserves_const_blob():
    text = _added_and_context(_patch_text())
    start = text.find("bool maipai_kitface_install_heap(")
    end = text.find("bool maipai_kitface_frame_blob", start)
    body = text[start:end]
    assert "heap_caps_malloc(len, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT)" in body
    assert "memcpy(copy, rle, len)" in body
    assert "if (old && !old_const) heap_caps_free(const_cast<uint8_t*>(old))" in body


def test_boot_mismatch_and_read_failures_show_nothing():
    text = _added_and_context(_patch_text())
    start = text.find("@@ -326,14 +325,26 @@")
    end = text.find("@@ -369,6 +380,29 @@", start)
    body = text[start:end]
    assert "if (!maipai_assets_read" in body and "return;" in body
    assert "if (!mkf1_parse(item, size, wanted_hash, &frames))" in body
    assert "if (recipe_state < 0) return;" in body
    assert "maipai_kitface_clear()" in body
