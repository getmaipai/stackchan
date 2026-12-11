"""SF195: the headless avatar. The face provider core compiles and passes its table, the patch destroys and creates LVGL objects only in the
functions it adds for the LVGL task, touches no flash, and rebuilds the kit face through the boot builders."""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PATCH = ROOT / "firmware" / "patches" / "SF195-headless-avatar.patch"
SF202 = ROOT / "firmware" / "patches" / "SF202-kit-privacy-frames.patch"
SF239 = ROOT / "firmware" / "patches" / "SF239-remove-procedural-face.patch"
C_TEST = Path(__file__).resolve().parent / "firmware" / "faceprov_core_test.c"
DEF = re.compile(r"^(?:[A-Za-z_][\w:<>\*&, ]*\s)?\*?&?(\w+::)?(\w+)\([^;]*$")
LVGL_TASK_FUNCTIONS = {"build_objects", "drop_objects", "setHeadless", "build_dots"}


def _patch_files(patch: Path) -> dict[str, list[str]]:
    files: dict[str, list[str]] = {}
    current = ""
    for line in patch.read_text().splitlines():
        if line.startswith("+++ b/"):
            current = line[6:]
            files[current] = []
        elif current and not line.startswith("--- "):
            files[current].append(line)
    return files


def _files() -> dict[str, list[str]]:
    return _patch_files(PATCH)


def _added_calls(lines: list[str], pattern: str) -> list[tuple[str, str]]:
    """(function, line) for each added line matching pattern; the function is the last non-indented definition seen."""
    function, hits = "", []
    for line in lines:
        body = line[1:] if line[:1] in "+ -" else line
        if line.startswith("@@"):
            function = ""
        elif not body.startswith((" ", "\t", "}", "//", "#", "{")) and DEF.match(body):
            function = DEF.match(body).group(2)
        if line.startswith("+") and re.search(pattern, body):
            hits.append((function, body.strip()))
    return hits


def test_patch_headers_and_no_order_edit() -> None:
    text = PATCH.read_text()
    header = [line for line in text.splitlines() if line.startswith("# ")]
    for key in ("Intent:", "Placement:", "Upstream:", "Check after a flash:", "Kconfig:"):
        assert any(line.startswith(f"# {key}") for line in header)
    assert "firmware/patches/" not in "\n".join(_files())
    assert chr(8212) not in text


@pytest.mark.skipif(shutil.which("cc") is None, reason="no C compiler on this machine")
def test_faceprov_core_table_passes() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        header_path = repo / "firmware/main/hal/maipai_faceprov_core.h"
        header_path.parent.mkdir(parents=True)
        baseline = "\n".join(line[1:] for line in _files()["firmware/main/hal/maipai_faceprov_core.h"] if line.startswith("+"))
        header_path.write_text(baseline + "\n")
        subprocess.run(["git", "-C", tmp, "init", "-q"], check=True)
        subprocess.run(["git", "-C", tmp, "add", str(header_path.relative_to(repo))], check=True)
        subprocess.run(["git", "-C", tmp, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "baseline"], check=True)
        subprocess.run(["git", "-C", tmp, "apply", "--include=firmware/main/hal/maipai_faceprov_core.h", str(SF202)], check=True)
        subprocess.run(["git", "-C", tmp, "apply", "--include=firmware/main/hal/maipai_faceprov_core.h", str(SF239)], check=True)  # SF239 renamed the stock mode to hidden
        exe = Path(tmp) / "t"
        subprocess.run(["cc", "-std=gnu99", "-Wall", "-Wextra", "-Werror", f"-I{header_path.parent}", str(C_TEST), "-o", str(exe)], check=True)
        result = subprocess.run([str(exe)], capture_output=True, text=True)
        assert result.returncode == 0, result.stdout


def test_privacy_bits_keep_the_kit_provider() -> None:
    files = _patch_files(SF202)
    assert "firmware/main/hal/maipai_faceprov_core.h" in files
    added = "\n".join(line[1:] for line in files["firmware/main/hal/maipai_faceprov_core.h"] if line.startswith("+"))
    assert "privacy_bits" in added and "screen_cover" in added


def test_objects_are_made_and_deleted_only_in_the_lvgl_task_functions_the_patch_adds() -> None:
    for name, lines in _files().items():
        for function, line in _added_calls(lines, r"\blv_obj_(?:delete|del|create)\s*\(|\bmake_unique<"):
            assert function in LVGL_TASK_FUNCTIONS, f"{name}: {function}: {line}"
    kitface = _files()["firmware/main/hal/maipai_kitface.cc"]
    assert not _added_calls(kitface, r"\blv_obj_(?:delete|del|create)\s*\(|\blv_image_create\s*\(")


def test_patch_touches_no_flash() -> None:
    added = "\n".join(line for lines in _files().values() for line in lines if line.startswith("+"))
    for word in ("maipai_assets_", "nvs_", "esp_partition", "spi_flash", "Settings", "esp_flash"):
        assert word not in added, word


def test_stock_rebuild_calls_the_boot_builders_not_a_copy() -> None:
    added = {name: "\n".join(line[1:] for line in lines if line.startswith("+")) for name, lines in _files().items()}
    for name, who in (("eyes.cpp", "DefaultEyes"), ("mouth.cpp", "DefaultMouth")):
        text = added[f"firmware/main/stackchan/avatar/skins/default/{name}"]
        assert "build_objects(parent);" in text, "the constructor builds through build_objects"
        assert "build_objects(_parent);" in text, "the rebuild uses the same builder"
        assert f"void {who}::build_objects(lv_obj_t* parent)" in text
    eyes = added["firmware/main/stackchan/avatar/skins/default/eyes.cpp"]
    assert "style_objects();" in eyes
    default = added["firmware/main/stackchan/avatar/skins/default/default.cpp"]
    assert "rebuild_extras();" in default and "build_dots();" in default
    kitface = added["firmware/main/hal/maipai_kitface.cc"]
    assert "face->setHeadless(false);" in kitface and "face->setHeadless(true);" in kitface
    assert "mfp_force_stock(&s_mode);" in kitface and "mfp_step(&s_mode" in kitface


def test_update_is_a_no_op_while_headless() -> None:
    after = "\n".join(line[1:] for line in _files()["firmware/main/stackchan/avatar/skins/default/default.cpp"] if line[:1] in "+ ")
    assert re.search(r"void DefaultAvatar::update\(\)\s*\{\s*if \(_headless\) \{[^}]*return;", after)
