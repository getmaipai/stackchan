from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATCH = ROOT / "firmware/patches/SF190-kit-emotion-frames.patch"
PATCH_192 = ROOT / "firmware/patches/SF192-kit-wink-brow-tint.patch"
PATCH_197 = ROOT / "firmware/patches/SF197-emotion-table-v2.patch"
SCRIPT = ROOT / "scripts/emotions-gen.py"
SNAPSHOT = ROOT / "docs/design/emotions-snapshot.json"


def table_from_patch(text: str) -> str:
    lines = text.splitlines()
    marker = "+++ b/firmware/main/hal/maipai_emotions_table.h"
    start = lines.index(marker) + 1
    while start < len(lines) and not lines[start].startswith("@@"):
        start += 1
    output = []
    for line in lines[start + 1 :]:
        if line.startswith(("--- ", "+++ ", "@@ ")):
            break
        if line.startswith("+"):
            output.append(line[1:])
        elif line.startswith(" "):
            output.append(line[1:])
    return "\n".join(output) + "\n"


def table_after_sf197(tmp_path) -> str:
    """The table as the unit has it after SF190, SF192 and SF197 (each later patch edits the first one's file)."""
    target = tmp_path / "firmware/main/hal"
    target.mkdir(parents=True)
    (target / "maipai_emotions_table.h").write_text(table_from_patch(PATCH.read_text()))
    text = PATCH_192.read_text()
    subprocess.run(["git", "init", "-q", "."], cwd=tmp_path, check=True)
    for number, patch in (("192", PATCH_192), ("197", PATCH_197)):
        text = patch.read_text()
        diff = tmp_path / ("sf%s.diff" % number)
        diff.write_text(text[text.index("--- a/") :] if number == "192" else text[text.index("diff --git") :])
        subprocess.run(
            ["git", "apply", "--include=firmware/main/hal/maipai_emotions_table.h", str(diff)], cwd=tmp_path, check=True
        )
    return (target / "maipai_emotions_table.h").read_text()


def test_generator_output_matches_header_after_sf197(tmp_path):
    if shutil.which("git") is None:
        return
    generated = tmp_path / "generated.h"
    subprocess.run([sys.executable, str(SCRIPT), "--output", str(generated)], check=True)
    assert generated.read_text() == table_after_sf197(tmp_path / "ordered")


def test_new_table_fields_flow_from_the_snapshot(tmp_path):
    data = json.loads(SNAPSHOT.read_text())
    assert data["variants_slots"] == {"angry": {"sig": "ff7043", "white": "ffb199"}}
    assert data["emotions"]["winking"]["eyes_b"] == 5
    data["emotions"]["confused"].update({"brow_b": 3, "brow_dy": 12, "brow_tilt": 900})
    changed = tmp_path / "snapshot.json"
    changed.write_text(json.dumps(data))
    out = tmp_path / "table.h"
    subprocess.run([sys.executable, str(SCRIPT), "--snapshot", str(changed), "--output", str(out)], check=True)
    text = out.read_text()
    assert '{"confused", {2, 8, 5, 10, 0}, 0, {0, 0, 0, 0, 0, 0}, 0, 0, 2, 3, 0, 12, 450},' in text   # the tilt is capped at 450
    assert '{"angry", {13, 6, 15, 7, 0}, 1, {-4, 4, -3, 3, 0, 0}, 5, 55, 13, 6, 1, 0, 0},' in text
    assert '{"winking", {1, 0, 1, 0, 0}, 0, {0, 0, 0, 0, 0, 0}, 0, 0, 5, 0, 0, 0, 0},' in text
    assert "{1, 12, 0xff7043}," in text and "{1, 3, 0xffb199}," in text


def test_a_variant_without_slots_or_a_bad_slot_is_refused(tmp_path):
    data = json.loads(SNAPSHOT.read_text())
    data["variants_slots"]["angry"]["sky"] = "000000"
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(data))
    run = subprocess.run([sys.executable, str(SCRIPT), "--snapshot", str(bad), "--output", str(tmp_path / "o.h")], capture_output=True, text=True)
    assert run.returncode != 0 and "17 palette slots" in run.stderr


def test_generator_names_are_the_sf190_names_plus_dizzy(tmp_path):
    generated = tmp_path / "maipai_emotions_table.h"
    subprocess.run([sys.executable, str(SCRIPT), "--output", str(generated)], check=True)
    old = [ln.split('"')[1] for ln in table_from_patch(PATCH.read_text()).splitlines() if ln.startswith("    {\"") and ", {" in ln]
    new = [ln.split('"')[1] for ln in generated.read_text().splitlines() if ln.startswith("    {\"") and ", {" in ln]
    assert [n for n in new if n != "dizzy"] == old and "dizzy" in new


def test_frame_count_is_39_and_dizzy_is_present(tmp_path):
    data = json.loads(SNAPSHOT.read_text())
    assert data["frame_count"] == 39 and "dizzy" in data["emotions"]
    out = tmp_path / "table.h"
    subprocess.run([sys.executable, str(SCRIPT), "--output", str(out)], check=True)
    text = out.read_text()
    assert "#define MEM_COUNT 27" in text and '{"dizzy", {2, 8, 5, 11, 0}, 1,' in text
    assert '{"closing", "sleepy"},' in text and '{"listening", "listening"},' in text


def test_a_wrong_frame_count_is_refused_in_plain_words(tmp_path):
    data = json.loads(SNAPSHOT.read_text())
    data["frame_count"] = 40
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(data))
    run = subprocess.run([sys.executable, str(SCRIPT), "--snapshot", str(bad), "--output", str(tmp_path / "o.h")], capture_output=True, text=True)
    assert run.returncode != 0 and "frame_count 40" in run.stderr and "39 frames" in run.stderr


def test_alias_object_form_stores_the_target_name_only(tmp_path):
    data = json.loads(SNAPSHOT.read_text())
    data["emotion_aliases"]["hush"] = {"target": "quiet", "pose": True}
    data["emotion_aliases"]["nap"] = {"target": "sleeping"}
    changed = tmp_path / "s.json"
    changed.write_text(json.dumps(data))
    out = tmp_path / "o.h"
    subprocess.run([sys.executable, str(SCRIPT), "--snapshot", str(changed), "--output", str(out)], check=True)
    text = out.read_text()
    assert '{"hush", "quiet"},' in text and '{"nap", "sleeping"},' in text
    data["emotion_aliases"]["bad"] = {"target": "sleeping", "pose": True}
    changed.write_text(json.dumps(data))
    run = subprocess.run([sys.executable, str(SCRIPT), "--snapshot", str(changed), "--output", str(out)], capture_output=True, text=True)
    assert run.returncode != 0 and "not a base frame" in run.stderr


def test_snapshot_emotion_names_match_playground_golden_when_present():
    recipes = ROOT / "host/tests/golden/face-kit/recipes.json"
    if not recipes.exists():
        return
    assert list(json.loads(recipes.read_text())["emotions"]) == list(json.loads(SNAPSHOT.read_text())["emotions"])
