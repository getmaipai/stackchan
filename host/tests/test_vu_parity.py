"""Checks for scripts/virtual-unit/parity_check.py: the playground's picture equals the robot's, pixel by pixel and field by field."""
import importlib.util
import json
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SCRIPT = ROOT / "scripts" / "virtual-unit" / "parity_check.py"
GOLDEN = HERE / "golden" / "parity" / "atlas-neutral.png"
ROBOT_PACK_REFRESH_PENDING = True   # (2026-12-10, release 0.3.0: golden regenerated; the capture needs a robot on the current pack) the art moved ahead of the robot's pack (darker Atlas swoop); the capture test is skipped until the robot is flashed

SPEC = importlib.util.spec_from_file_location("parity_check", SCRIPT)
PC = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PC)

LOOK = {
    "recipe": "atlas",
    "ids": [2, 1, 1, 0, 3, 2, 0, 0, 0, 0, 0, 0, 1, 1],
    "palette565": [9330, 2341, 7022, 65502, 10865, 4228, 65535, 2405, 2341, 64628, 65502, 30135, 48891, 65236, 4714, 63356, 40537],
    "pack_version": 2,
}


def _render():
    """The playground's render of recipe atlas pose neutral, or skip with the reason when the renderer is unavailable."""
    try:
        return PC.render_playground("atlas", "neutral")
    except RuntimeError as err:
        pytest.skip(str(err))


def _run(*args):
    return subprocess.run([sys.executable, str(SCRIPT)] + list(args), capture_output=True, text=True, cwd=ROOT)


def _pattern(width, height):
    """A deterministic RGB picture: the three channels are three different linear walks over the pixel index."""
    return bytes((x * 7 + 11) % 256 for x in range(width * height * 3))


def _paeth(a, b, c):
    p = a + b - c
    da, db, dc = abs(p - a), abs(p - b), abs(p - c)
    if da <= db and da <= dc:
        return a
    if db <= dc:
        return b
    return c


def _encode_png(width, height, rows, channels, filters):
    """Encode rows (bytes per row, width by channels long) with one filter type per row, the way a capture tool does."""
    stride = width * channels
    out = [b"\x89PNG\r\n\x1a\n"]

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    color_type = 2 if channels == 3 else 6
    out.append(chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)))
    body = b""
    prev = b"\x00" * stride
    for y, row in enumerate(rows):
        f = filters[y % len(filters)]
        cur = bytearray(stride)
        for x in range(stride):
            left = row[x - channels] if x >= channels else 0
            up = prev[x]
            upleft = prev[x - channels] if x >= channels else 0
            if f == 1:
                cur[x] = (row[x] - left) & 0xFF
            elif f == 2:
                cur[x] = (row[x] - up) & 0xFF
            elif f == 3:
                cur[x] = (row[x] - (left + up) // 2) & 0xFF
            elif f == 4:
                cur[x] = (row[x] - _paeth(left, up, upleft)) & 0xFF
            else:
                cur[x] = row[x]
        body += bytes([f]) + bytes(cur)
        prev = bytes(row)
    out.append(chunk(b"IDAT", zlib.compress(body, 9)))
    out.append(chunk(b"IEND", b""))
    return b"".join(out)


def test_tables_equal():
    assert PC.compare_tables(LOOK, LOOK) == []
    assert PC.compare_tables({"host": LOOK}, LOOK) == []
    assert PC.compare_tables({"host": LOOK}, {"host": LOOK}) == []


def test_table_differences_are_named_by_field():
    robot = json.loads(json.dumps(LOOK))
    robot["ids"][4] = 0
    assert PC.compare_tables(robot, LOOK) == ["ids[4]: robot 0, playground 3"]
    robot = json.loads(json.dumps(LOOK))
    robot["palette565"][2] = 999
    assert PC.compare_tables(robot, LOOK) == ["palette565[2]: robot 999, playground 7022"]
    robot = json.loads(json.dumps(LOOK))
    robot["pack_version"] = 3
    assert PC.compare_tables(robot, LOOK) == ["pack_version: robot 3, playground 2"]


def test_table_mode_cli(tmp_path):
    robot = tmp_path / "robot_look.json"
    playground = tmp_path / "playground_look.json"
    robot.write_text(json.dumps(LOOK))
    playground.write_text(json.dumps(LOOK))
    same = _run("--table", str(robot), str(playground))
    assert same.returncode == 0
    assert "parity: tables match" in same.stdout
    diff = json.loads(json.dumps(LOOK))
    diff["ids"][4] = 0
    robot.write_text(json.dumps({"host": diff}))
    other = _run("--table", str(robot), str(playground))
    assert other.returncode == 1
    assert "ids[4]: robot 0, playground 3" in other.stdout


def test_compare_png_of_itself_is_zero():
    rgb = _pattern(320, 240)
    result = PC.compare_png(rgb, rgb, 320, 240, 4.0)
    assert result["ok"] is True
    assert result["mean"] == 0.0
    assert result["changed_pct"] == 0.0


def test_compare_png_shifted_by_6_pixels_fails():
    width, height = 320, 240
    stripes = bytes(255 if (x // 12) % 2 == 0 else 0 for x in range(width)) * 3
    rgb = bytes(b for y in range(height) for b in stripes)
    shifted = b"".join(row[6 * 3:] + row[:6 * 3] for row in (rgb[y * width * 3:(y + 1) * width * 3] for y in range(height)))
    result = PC.compare_png(rgb, shifted, width, height, 4.0)
    assert result["ok"] is False
    assert result["changed_pct"] > 4.0


def test_read_png_round_trip_rgb(tmp_path):
    width, height = 40, 30
    rgb = _pattern(width, height)
    path = tmp_path / "rgb.png"
    PC.write_png(path, width, height, rgb)
    assert PC.read_png(path) == (width, height, rgb)
    rows = [rgb[y * width * 3:(y + 1) * width * 3] for y in range(height)]
    path.write_bytes(_encode_png(width, height, rows, 3, [0, 1, 2, 3, 4]))
    assert PC.read_png(path) == (width, height, rgb)


def test_read_png_round_trip_rgba(tmp_path):
    width, height = 20, 15
    rgba = bytes((x * 13 + 5) % 256 for x in range(width * height * 4))
    rgb = bytes(b for i, b in enumerate(rgba) if i % 4 != 3)
    rows = [rgba[y * width * 4:(y + 1) * width * 4] for y in range(height)]
    path = tmp_path / "rgba.png"
    path.write_bytes(_encode_png(width, height, rows, 4, [4, 3, 2, 1, 0]))
    assert PC.read_png(path) == (width, height, rgb)


def test_wrong_size_capture_exits_2(tmp_path):
    robot = tmp_path / "capture.png"
    PC.write_png(robot, 160, 120, _pattern(160, 120))
    proc = _run("--recipe", "atlas", "--pose", "neutral", "--robot", str(robot))
    assert proc.returncode == 2
    assert "160" in proc.stdout and "120" in proc.stdout and "320" in proc.stdout and "240" in proc.stdout


def test_pixel_mode_writes_diff_png(tmp_path):
    width, height, rgb = _render()
    robot = tmp_path / "capture.png"
    PC.write_png(robot, width, height, rgb)
    diff = tmp_path / "diff.png"
    proc = _run("--recipe", "atlas", "--pose", "neutral", "--robot", str(robot), "--tolerance", "4.0", "--diff", str(diff))
    assert proc.returncode == 0, proc.stdout
    assert "parity: pass" in proc.stdout
    data = diff.read_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    read_back = PC.read_png(diff)
    assert read_back[0] == width and read_back[1] == height
    assert read_back[2] == bytes((v * 2 // 5 for v in rgb))


def test_pixel_mode_reports_failure(tmp_path):
    width, height, rgb = _render()
    stripes = bytes(255 if (x // 12) % 2 == 0 else 0 for x in range(width)) * 3
    robot = tmp_path / "capture.png"
    PC.write_png(robot, width, height, bytes(b for y in range(height) for b in stripes))
    proc = _run("--recipe", "atlas", "--pose", "neutral", "--robot", str(robot), "--tolerance", "4.0")
    assert proc.returncode == 1, proc.stdout
    assert "parity: FAIL" in proc.stdout


def test_emotion_render_matches_query():
    width, height, neutral = _render()
    _, _, loved = PC.render_playground("atlas", "neutral", "love")
    assert (width, height, loved) != (width, height, neutral)


def test_golden_atlas_neutral():
    width, height, rgb = _render()
    if not GOLDEN.is_file():
        proc = _run("--write-golden", str(GOLDEN), "--recipe", "atlas", "--pose", "neutral")
        assert proc.returncode == 0, proc.stdout
        assert GOLDEN.is_file()
    gw, gh, gold = PC.read_png(GOLDEN)
    assert (gw, gh) == (width, height)
    result = PC.compare_png(rgb, gold, width, height, 0.5)
    assert result["ok"], "the playground's render drifted from the golden by %.2f%% (rebuild it with --write-golden)" % result["changed_pct"]


def test_the_playground_matches_the_real_robot_capture():
    """The robot on pack v11 shows Atlas (recipe atlas, the full look) as host/tests/golden/parity/robot-atlas-v11.png, captured from the
    real unit. The playground's picture of the same recipe and pose must equal it: this is the parity proof for the owner's rule that the
    virtual unit shows what the robot shows. When the look changes on purpose, replace the capture from the robot."""
    if ROBOT_PACK_REFRESH_PENDING:
        pytest.skip("Atlas got a darker swoop on 2026-11-21 and the robot still shows the older pack: refresh the robot, replace robot-atlas-v11.png with a new capture and set ROBOT_PACK_REFRESH_PENDING to False")
    width, height, rgb = _render()
    cap = ROOT / "host" / "tests" / "golden" / "parity" / "robot-atlas-v11.png"
    cw, ch, robot = PC.read_png(cap)
    assert (cw, ch) == (width, height)
    result = PC.compare_png(rgb, robot, width, height, 0.5)
    assert result["ok"], "the playground differs from the robot capture by %.2f%% of pixels" % result["changed_pct"]
