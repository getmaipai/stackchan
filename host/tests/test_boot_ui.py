"""Patch UX36 (the robot screen kit and the three setup screens, docs/design/unit-ui-kit.md and first-boot-screens.md): the pure core's host test runs against the patch text; the robot has exactly three
setup screens (Wi-Fi setup, adopting, connect to computer); every screen has every string in six languages and every string fits one row or breaks into two; every screen declares a title and a caption
(or says why it has none) in the registry and a test fails when one declares neither; the title bar and the caption row sit where the kit says, in pixels; every contrast pair of the token table is at
least 4.5 to 1 (computed here, apart from the C test); no em dashes; a screen with a missing language fails; the QR is LVGL's own lv_qrcode and nothing in the patch encodes one. The renderer tests (pixel
widths in every language, objects, nothing near the glass edge, the title and caption positions, the review sheet) run when boot_render is built (bash scripts/virtual-unit/build-screens.sh with UX36
in the overlay tree) and skip when it is not. The animations have their own file: test_ui_motion.py."""
import re
import shutil
import subprocess
import zlib
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PATCH = ROOT / "firmware" / "patches" / "UX36-first-boot-ui.patch"
FILES = ["maipai_ui_kit.h", "maipai_boot_ui_core.h", "maipai_ui_motion_core.h", "maipai_boot_ui.h"]
RENDER = ROOT / ".runs" / "vu-screens" / "boot" / "boot_render"
GOLD = HERE / "golden" / "screens"
LANGS = ["en", "es", "fr", "de", "pt", "it"]
SETUP_SCREENS = ["wifi_setup", "adopting", "connect_computer"]
SYSTEM_SCREENS = ["boot", "conn_wifi", "conn_home", "update", "update_usb", "update_done", "update_refused", "error", "wifi_list", "settings", "quick_settings", "reset", "change_wifi"]
SUBSTATE_SCREENS = ["wait_adopt"]   # UX36c: the waiting sub-state shown instead of connect_computer while a computer is on the USB port (the fourth screen of the setup flow, not a fourth setup screen id)
SCREENS = SETUP_SCREENS + SYSTEM_SCREENS + SUBSTATE_SCREENS
REMOVED = ["welcome", "join", "code", "waiting", "phone", "joining", "finding", "found", "ready", "err_pass", "err_host", "pairing", "done"]



def _with_later_patches(text: str) -> str:
    """The core header as the replayed tree has it: UX36 creates it, UX37 changes it (the update screen's channel). Applied with patch(1) to a copy."""
    import subprocess, tempfile
    later = ROOT / "firmware" / "patches" / "UX37-update-wording-and-channel.patch"
    blocks = later.read_text().split("diff --git ")
    mine = [b for b in blocks if b.startswith("a/firmware/main/hal/maipai_boot_ui_core.h")]
    if not mine:
        return text
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "core.h"
        f.write_text(text)
        subprocess.run(["patch", "-s", str(f)], input="diff --git " + mine[0], text=True, check=True, capture_output=True)
        return f.read_text()


def _added(path: str) -> str:
    text = PATCH.read_text().split(f"+++ b/{path}\n", 1)[1].split("\n", 1)[1]
    out = []
    for line in text.splitlines():
        if line.startswith("diff --git"):
            break
        if line.startswith("+"):
            out.append(line[1:])
    text = "\n".join(out) + "\n"
    return _with_later_patches(text) if path.endswith("maipai_boot_ui_core.h") else text


def _stage(tmp: Path, core_edit=None) -> Path:
    for f in FILES:
        text = _added(f"firmware/main/hal/{f}")
        if core_edit and f == "maipai_boot_ui_core.h":
            text = core_edit(text)
        (tmp / f).write_text(text)
    return tmp


def _compile_and_run(tmp: Path):
    if shutil.which("cc") is None:
        pytest.skip("no C compiler on this machine")
    binary = tmp / "t"
    build = subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", f"-I{tmp}", str(HERE / "firmware" / "boot_ui_core_test.c"), "-o", str(binary), "-lm"], capture_output=True, text=True)
    assert build.returncode == 0, build.stderr
    return subprocess.run([str(binary)], capture_output=True, text=True, timeout=120)


def test_the_patch_has_its_header_lines():
    head = PATCH.read_text().split("diff --git", 1)[0]
    for key in ("# Intent:", "# Placement: unit", "# Upstream:", "# Check after a flash:", "# Kconfig:", "# Memory cost:"):
        assert key in head, f"{key} missing from the header of {PATCH.name}"
    assert len(PATCH.read_text().split("diff --git")) == 5   # four new files, nothing else
    assert PATCH.read_text().count("new file mode 100644") == 4


def test_the_core_test_passes_against_the_patch_text(tmp_path):
    run = _compile_and_run(_stage(tmp_path))
    assert run.returncode == 0 and "all passed" in run.stdout, run.stdout + run.stderr


def test_a_screen_with_a_missing_language_fails(tmp_path):
    # the oracle can fail: blank one language of one string and the same C test must go red and name it
    run = _compile_and_run(_stage(tmp_path, lambda t: t.replace('"Inizia")', '"")', 1)))
    assert run.returncode != 0
    assert "missing USB_START_TITLE lang 5" in run.stdout, run.stdout


def test_a_screen_with_neither_a_caption_nor_a_reason_fails(tmp_path):
    # the registry rule (unit-ui-kit.md, "Title and caption"): every screen declares a title and a caption, or says why it has no caption; the same C test must go red and name the screen
    edit = lambda t: t.replace('MBU_S_WL_TITLE, MBU_NONE, "no caption: the networks are the content"', 'MBU_S_WL_TITLE, MBU_NONE, NULL', 1)
    run = _compile_and_run(_stage(tmp_path, edit))
    assert run.returncode != 0
    assert "registry: wifi_list fails with 2" in run.stdout, run.stdout


def test_a_screen_with_a_fake_title_or_caption_id_fails(tmp_path):
    edit = lambda t: t.replace('{"boot", 2, {MBU_S_BOOT_TITLE, MBU_S_BOOT_CAPTION}, MBU_S_BOOT_TITLE, MBU_S_BOOT_CAPTION,', '{"boot", 2, {MBU_S_BOOT_TITLE, MBU_S_BOOT_CAPTION}, MBU_S_BOOT_TITLE, 200,', 1)
    run = _compile_and_run(_stage(tmp_path, edit))
    assert run.returncode != 0
    assert "registry: boot fails with 4" in run.stdout, run.stdout


def test_a_screen_with_no_title_fails(tmp_path):
    edit = lambda t: t.replace('{"reset", 2, {MBU_S_RESET_TITLE, MBU_S_RESET_CAPTION}, MBU_S_RESET_TITLE,', '{"reset", 2, {MBU_S_RESET_TITLE, MBU_S_RESET_CAPTION}, MBU_NONE,', 1)
    run = _compile_and_run(_stage(tmp_path, edit))
    assert run.returncode != 0
    assert "registry: reset fails with 1" in run.stdout, run.stdout


def test_every_registered_screen_declares_a_title_and_a_caption_or_a_reason():
    core = _added("firmware/main/hal/maipai_boot_ui_core.h")
    block = core.split("static const mbu_screen_t MBU_SCREENS[MBU_SCR_COUNT] = {", 1)[1].split("\n};", 1)[0]
    entries = re.findall(r'^\s*\{"(\w+)", (\d+), \{([^}]*)\}, (\w+), (\w+), (NULL|"[^"]*"), (\d), (\d+), (\w+)\},$', block, re.M)
    assert len(entries) == 17, "every screen has a registry entry"
    names = [e[0] for e in entries]
    assert names == SCREENS or sorted(names) == sorted(SCREENS), names
    for name, n, strs, title, caption, reason, center, objects, anim in entries:
        assert title != "MBU_NONE", f"{name} has no title"
        if caption == "MBU_NONE":
            assert reason.startswith('"no caption: '), f"{name} has neither a caption nor a reason"
        else:
            assert reason == "NULL", f"{name} has a caption and a reason"
        ids = [s.strip() for s in strs.split(",")]
        assert len(ids) == int(n) and title in ids and (caption == "MBU_NONE" or caption in ids), name
    # the three screens without a caption are lists and tiles, and say so
    assert sorted(e[0] for e in entries if e[4] == "MBU_NONE") == ["quick_settings", "settings", "wifi_list"]


def test_the_strings_are_in_six_languages_and_fit(tmp_path):
    core = _added("firmware/main/hal/maipai_boot_ui_core.h")
    rows = re.findall(r'^\s*X\((\w+), (\d+), (\d),((?: "[^"]*",?){6})\)\s*\\?$', core, re.M)
    assert len(rows) >= 40
    for key, px, fb, rest in rows:
        texts = re.findall(r'"([^"]*)"', rest)
        assert len(texts) == 6, key
        for lang, t in zip(LANGS, texts):
            assert t.strip(), f"{key} has no {lang} text"
            assert "\u2014" not in t and "\u2013" not in t and "\n" not in t
            if len(t) > 24:
                assert px == "16" or fb == "1", f"{key} {lang} is {len(t)} characters and has no listed 16 px fallback"
            assert len(t) <= (56 if key == "WAIT_LINE" else 44), f"{key} {lang} is over its character cap"   # WAIT_LINE: the owner's two 16 px rows (UX36c)


def _lin(c):
    c /= 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def _lum(h):
    return 0.2126 * _lin(h >> 16 & 255) + 0.7152 * _lin(h >> 8 & 255) + 0.0722 * _lin(h & 255)


def _contrast(a, b):
    x, y = _lum(a), _lum(b)
    return (max(x, y) + 0.05) / (min(x, y) + 0.05)


def test_every_token_pair_is_readable():
    core = _added("firmware/main/hal/maipai_boot_ui_core.h")
    macros = {m.group(1): int(m.group(2), 16) for m in re.finditer(r"#define (MBU_C_\w+) (0x[0-9A-Fa-f]+)u", core)}
    card = macros["MBU_C_CARD"]

    def val(expr):
        m = re.match(r"MBU_CHIP_TINT\((\w+)\)", expr)
        if m:
            c = macros[m.group(1)]
            return sum(((((c >> s) & 255) * 51 + ((card >> s) & 255) * 204 + 127) // 255) << s for s in (16, 8, 0))
        return macros[expr]
    pairs = re.findall(r'\{"([^"]+)", (MBU_[\w()]+), (MBU_[\w()]+), (\d+)\},', core)
    assert len(pairs) >= 20
    for name, fg, bg, least in pairs:
        assert _contrast(val(fg), val(bg)) >= int(least) / 10, name
        assert int(least) >= 45, f"{name} allows less than 4.5 to 1"
    # the design note's numbers
    base = macros["MBU_C_BASE"]
    assert round(_contrast(macros["MBU_C_TEXT"], base), 1) == 19.1
    assert round(_contrast(macros["MBU_C_MUTED"], card), 1) == 5.5
    assert _contrast(macros["MBU_C_TEXT"], macros["MBU_C_ACCENT"]) < 4.5   # why the primary pill takes base-colored text


def test_no_em_dash_and_no_leftover_marks():
    for path in (PATCH, ROOT / "scripts" / "fw-face-render" / "boot_render.cc", ROOT / "scripts" / "virtual-unit" / "system_screens_sheet.py", HERE / "firmware" / "boot_ui_core_test.c"):
        text = path.read_text()
        assert "\u2014" not in text, f"an em dash in {path.name}"
        assert "TODO" not in text and "FIXME" not in text
    # no bitmap, no timer, no heap beyond lv_malloc of the screen's own State
    ui = "".join(_added(f"firmware/main/hal/{f}") for f in FILES)
    ui = re.sub(r"/\*.*?\*/", "", ui, flags=re.S)
    ui = re.sub(r"//[^\n]*", "", ui)
    for banned in ("lv_image", "LV_IMG", "lv_timer_create", "malloc(", "new ", "lv_canvas"):
        assert banned not in ui.replace("lv_malloc(", ""), banned


def test_the_setup_screens_are_exactly_three_and_never_use_the_signal_bars_icon():
    core = _added("firmware/main/hal/maipai_boot_ui_core.h")
    ui = _added("firmware/main/hal/maipai_boot_ui.h")
    ids = re.search(r"enum \{\s*MBU_SCR_WIFI_SETUP = 0, MBU_SCR_ADOPTING, MBU_SCR_CONNECT_COMPUTER,(.*?)MBU_SCR_COUNT", core, re.S)
    assert ids, "the screen enum changed shape"
    assert "#define MBU_SETUP_SCREENS 3" in core
    for gone in ("WELCOME", "JOIN", "CODE", "WAITING", "PHONE", "JOINING", "FINDING", "FOUND", "READY", "ERR_PASS", "ERR_HOST", "PAIRING", "DONE"):
        assert f"MBU_SCR_{gone}," not in core and f"MBU_SCR_{gone} " not in core, f"the removed screen {gone} is back"
    # no setup screen draws the wifi arcs (the signal icon); only the system "connecting" screen does
    for fn in ("draw_wifi_setup", "draw_adopting", "draw_connect_computer"):
        body = ui.split(f"inline void {fn}", 1)[1].split("\n}\n", 1)[0]
        assert "kIconWifi" not in body, fn
    assert "kIconWifi" in ui.split("inline void draw_connecting", 1)[1].split("\n}\n", 1)[0]
    # the revised strings are in the table
    for key in ("WIFI_TITLE", "WIFI_SCAN", "WIFI_RETRY", "ADOPT_TITLE", "STEP_START", "STEP_SETUP", "STEP_WIFI", "STEP_FIND", "STEP_FACE", "STEP_APPROVE", "STEP_CHECK", "USB_START_TITLE", "USB_START_LINE", "USB_FINISH_TITLE", "USB_FINISH_LINE", "HELLO",
                "BOOT_TITLE", "BOOT_CAPTION", "CONN_TITLE", "UPD_TITLE", "UPD_CAPTION", "UPD_DONE_TITLE", "UPD_DONE_CAPTION", "UPD_REFUSED_TITLE", "UPD_REFUSED_CAPTION", "ERR_TITLE", "ERR_CAPTION", "RESET_TITLE", "RESET_CAPTION", "QS_TITLE", "CHANGE_WIFI_TITLE"):
        assert f"X({key}," in core, key
    for key in ("PAIR_TITLE", "KEEP", "CODE_TITLE", "CODE_HINT", "JOIN_ALT", "ST_WAIT", "ERR_PASS", "ERR_HOST", "CHK_1", "WELCOME_TITLE", "UPD_WARN", "BOOT_HINT", "UPD_DONE_HINT", "UPD_REFUSED_FIX"):
        assert f"X({key}," not in core, f"the string of a removed screen is back: {key}"


def test_the_qr_is_lvgls_own_and_nothing_here_encodes_one():
    ui = _added("firmware/main/hal/maipai_boot_ui.h")
    kit = _added("firmware/main/hal/maipai_ui_kit.h")
    core = _added("firmware/main/hal/maipai_boot_ui_core.h")
    assert "lv_qrcode_create(" in ui and "lv_qrcode_set_data(" in ui
    for text in (ui, kit, core):
        for banned in ("mqr_", "qrcodegen", "reed_sol", "Reed-Solomon", "polynomial", "mask_pattern", "mbu_row_runs", "mbu_qr_rect_count", "qr_frame("):
            assert banned not in text, banned
    # the payload is the Wi-Fi join text with a WPA2 password
    assert '"WIFI:T:WPA;S:"' in core and '";P:"' in core
    assert "nopass" not in core + ui + kit


def test_the_patch_adds_no_file_beyond_its_four_headers():
    assert re.findall(r"^\+\+\+ b/(\S+)", PATCH.read_text(), re.M) == [f"firmware/main/hal/{f}" for f in FILES]


# ---- the renderer ----
needs_render = pytest.mark.skipif(not RENDER.exists(), reason="boot_render is not built (bash scripts/virtual-unit/build-screens.sh with UX36 in the overlay tree)")


def _render(script: str) -> list:
    res = subprocess.run([str(RENDER)], input=script, text=True, capture_output=True, timeout=120)
    assert res.returncode == 0, res.stderr
    return res.stdout.splitlines()


@needs_render
def test_every_string_fits_its_row_in_every_language():
    words = [l.split() for l in _render("widths\n") if l.startswith("word ")]
    assert len(words) >= 30 * 6
    core = _added("firmware/main/hal/maipai_boot_ui_core.h")
    texts = {}
    for key, _px, _fb, rest in re.findall(r'^\s*X\((\w+), (\d+), (\d),((?: "[^"]*",?){6})\)\s*\\?$', core, re.M):
        texts[key] = re.findall(r'"([^"]*)"', rest)
    for _, key, lang, px, width, row, verdict, rows, colrows in words:
        assert verdict == "fits", f"{key} in {lang} is {width} px at {px} px against a row of {row} and needs {rows} rows"
        assert px in ("16", "20"), "text is 16 or 20 px, never another size"
        assert int(rows) <= 2 and int(colrows) <= 3, f"{key} in {lang} breaks into {rows} rows ({colrows} in its column)"
        # at most 24 characters, or a proven fit: one row at its size (or 16 px) or a break into two rows that fit
        text = texts[key][["en", "es", "fr", "de", "pt", "it"].index(lang)]
        if len(text) > 24:
            assert int(width) <= int(row) or int(rows) == 2, f"{key} in {lang} is {len(text)} characters and neither fits one row nor breaks into two"


@needs_render
def test_objects_stay_inside_the_budget_in_every_language():
    budget = {l.split()[1]: int(l.split()[7]) for l in _render("screens\n") if l.startswith("screen ")}
    assert set(budget) == set(SCREENS)
    for name in SCREENS:
        for lang in LANGS:
            line = [l for l in _render(f"screen {name} {lang}\nobjcount\n") if l.startswith("objects")][0]
            n = int(line.split()[1])
            assert n <= budget[name] <= 12, f"{name} {lang} holds {n} objects (budget {budget[name]})"


def _png_rgb(data: bytes):
    pos, idat = 8, b""
    while pos < len(data):
        n = int.from_bytes(data[pos:pos + 4], "big")
        if data[pos + 4:pos + 8] == b"IDAT":
            idat += data[pos + 8:pos + 8 + n]
        pos += 12 + n
    raw, w, h = zlib.decompress(idat), 320, 240
    rows, prev = [], bytearray(w * 3)
    for y in range(h):
        f, line = raw[y * (w * 3 + 1)], bytearray(raw[y * (w * 3 + 1) + 1:(y + 1) * (w * 3 + 1)])
        for i in range(len(line)):
            a = line[i - 3] if i >= 3 else 0
            b = prev[i]
            c = prev[i - 3] if i >= 3 else 0
            if f == 1:
                line[i] = (line[i] + a) & 255
            elif f == 2:
                line[i] = (line[i] + b) & 255
            elif f == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else (b if pb <= pc else c))) & 255
        rows.append(bytes(line))
        prev = line
    return rows


VARIANTS = [("wifi_setup", "retry=1"), ("change_wifi", "retry=1"), ("adopting", "step=0"), ("adopting", "step=1"), ("adopting", "step=2"), ("adopting", "step=3"), ("adopting", "step=4"), ("adopting", "step=5"), ("adopting", "step=6"), ("connect_computer", "finish=1"),
            ("wifi_setup", "pass=k7Qm2xVd9RaB3cD4e"), ("update", "pct=62"), ("update", "pct=100"), ("update", "pct=3")]


def _edge_clean(rows, what):
    """Nothing within 8 px of the left, right and bottom edges, nor within 3 px of the top (the accent rule of the title bar starts at y 3)."""
    bg = rows[0][0:3]
    for y in range(240):
        edge = rows[y] if (y < 3 or y >= 232) else rows[y][: 8 * 3] + rows[y][(320 - 8) * 3:]
        assert edge == bg * (len(edge) // 3), f"{what} draws near the glass edge at row {y}"


@needs_render
def test_nothing_is_drawn_near_the_glass_edge(tmp_path):
    cases = [(name, lang, "") for name in SCREENS for lang in (("en", "de") if name not in SETUP_SCREENS + SUBSTATE_SCREENS else LANGS)] + [(n, lang, v) for n, v in VARIANTS for lang in ("en", "de")]
    for i, (name, lang, extra) in enumerate(cases):
        out = tmp_path / f"{i}.png"
        _render(f"screen {name} {lang} {extra}\nsnap {out}\n")
        _edge_clean(_png_rgb(out.read_bytes()), f"{name} {lang} {extra}")


ACCENT, TEXT2, WHITE = (90, 170, 255), (189, 194, 213), (255, 255, 255)


def _pixels(rows, color, y0, y1, tol=0):
    return [(x, y) for y in range(y0, y1) for x in range(320) if max(abs(rows[y][x * 3 + c] - color[c]) for c in range(3)) <= tol]


def _title_screens():
    """(screen, extra keys) for every drawing that has a screenTitle: everything but the hello face."""
    return [(n, "") for n in SCREENS if n != "adopting"] + [("adopting", f"step={k}") for k in (0, 1, 2, 3, 5, 6)] + [("wifi_setup", "retry=1"), ("connect_computer", "finish=1")]


@needs_render
def test_every_screen_has_its_title_in_the_title_bar_and_its_caption_in_the_caption_row(tmp_path):
    """The rule of unit-ui-kit.md in pixels: the accent rule is 3 rows high (y 3 to 5) above the title; the title text sits in the 32 px bar with its baseline at y 24 and is the white text of the
    screen; the caption is text2-colored, in the row y 200 to 224 (a two-row caption ends at y 224) or, for a screen that says it has none, absent."""
    core = _added("firmware/main/hal/maipai_boot_ui_core.h")
    block = core.split("static const mbu_screen_t MBU_SCREENS[MBU_SCR_COUNT] = {", 1)[1].split("\n};", 1)[0]
    has_caption = {m[0]: m[4] != "MBU_NONE" for m in re.findall(r'^\s*\{"(\w+)", (\d+), \{([^}]*)\}, (\w+), (\w+),', block, re.M)}
    centered = {m[0]: m[6] == "1" for m in re.findall(r'^\s*\{"(\w+)", (\d+), \{([^}]*)\}, (\w+), (\w+), (NULL|"[^"]*"), (\d),', block, re.M)}
    i = 0
    for name, extra in _title_screens():
        for lang in LANGS:
            i += 1
            out = tmp_path / f"{i}.png"
            _render(f"screen {name} {lang} {extra}\nsnap {out}\n")
            rows = _png_rgb(out.read_bytes())
            what = f"{name} {extra} {lang}"
            # the accent rule: exactly rows 3 to 5, 32 px wide, centered or at the left margin
            rule_rows = sorted({y for _, y in _pixels(rows, ACCENT, 0, 34)})
            assert rule_rows[:3] == [3, 4, 5], f"{what}: the accent rule is at rows {rule_rows[:4]}, not 3 to 5"
            xs = [x for x, y in _pixels(rows, ACCENT, 3, 6)]
            assert max(xs) - min(xs) + 1 >= 32 and min(xs) == (144 if centered[name] else 16), f"{what}: the rule is at x {min(xs)}"
            # the title text: white pixels in the bar, none above row 6, the lowest letter bottoms near the baseline 24 (descenders reach 29)
            white = _pixels(rows, WHITE, 0, 34, 12)
            assert white, f"{what}: no title text"
            ys = [y for _, y in white]
            assert min(ys) >= 6 and max(ys) <= 30, f"{what}: the title spans rows {min(ys)} to {max(ys)}"
            assert any(y in (23, 24) for y in ys) or max(ys) >= 24, f"{what}: no letter rests on the baseline at 24"
            # the title is the largest, highest-contrast text: no white text of the same screen above the content except in the bar
            # the caption
            low = _pixels(rows, TEXT2, 184, 240, 30)
            if has_caption[name]:
                cy = [y for _, y in low]
                assert cy, f"{what}: no caption"
                assert max(cy) <= 226 and max(cy) >= 214, f"{what}: the caption row ends at {max(cy)}"
                assert min(cy) >= 184
            # a screen with no caption (the lists and tiles) shows its rows down there, in the same colors: the registry's reason is what says there is no caption


@needs_render
def test_a_two_row_caption_ends_at_the_bottom_of_the_caption_row(tmp_path):
    out = tmp_path / "fin.png"
    _render(f"screen connect_computer fr finish=1\nsnap {out}\n")
    rows = _png_rgb(out.read_bytes())
    cy = [y for _, y in _pixels(rows, TEXT2, 170, 240, 30)]
    assert min(cy) < 200 and max(cy) <= 226, (min(cy), max(cy))   # two rows: it starts above y 200, ends at y 224
    out1 = tmp_path / "start.png"
    _render(f"screen connect_computer en\nsnap {out1}\n")
    cy1 = [y for _, y in _pixels(_png_rgb(out1.read_bytes()), TEXT2, 170, 240, 30)]
    assert 198 <= min(cy1) and max(cy1) <= 226, (min(cy1), max(cy1))   # one row: inside y 200 to 224 (a 20 px line may touch 198 and 226 with its glyph box)


def _costs(out: list) -> dict:
    return {l.split()[1]: dict(zip(l.split()[2::2], map(int, l.split()[3::2]))) for l in out if l.startswith("cost")}


@needs_render
def test_the_qr_is_made_by_lv_qrcode_and_holds_the_join_text():
    line = [l for l in _render("screen wifi_setup en\nqrinfo\n") if l.startswith("qr ")][0].split()
    assert line[2:] == ["29", "module_px", "4", "text_bytes", "42", "object", "lv_qrcode"]
    longer = [l for l in _render("screen wifi_setup en pass=k7Qm2xVd9RaB3cD4e\nqrinfo\n") if l.startswith("qr ")][0].split()
    assert longer[2] == "33" and longer[4] == "3"


def test_wait_adopt_is_the_waiting_sub_state_of_the_computer_screen_with_its_own_dots():
    core = _added("firmware/main/hal/maipai_boot_ui_core.h")
    ui = _added("firmware/main/hal/maipai_boot_ui.h")
    motion = _added("firmware/main/hal/maipai_ui_motion_core.h")
    assert "#define MBU_SETUP_SCREENS 3" in core and "MBU_SCR_WAIT_ADOPT," in core, "three setup screen ids plus the waiting sub-state"
    assert '{"wait_adopt", 2, {MBU_S_WAIT_TITLE, MBU_S_WAIT_LINE}, MBU_S_WAIT_TITLE, MBU_S_WAIT_LINE, NULL, 1, 2, MBU_ANIM_WAIT_DOTS},' in core
    body = ui.split("inline void draw_wait_adopt", 1)[1].split("\n}\n", 1)[0]
    assert "kIconWifi" not in body and "MBU_S_WAIT_TITLE" in body and "MBU_S_WAIT_LINE" in body and "dots(p, 160, MBU_WAIT_DOTS_Y" in body and "usb_graphic" in body
    assert '{"wait_dots", MBU_ANIM_WAIT_DOTS, MUM_DOTS_FPS, 2400' in motion
    assert "unadopted_usb_connected" in ui, "the header names the firmware state the call site uses"


@needs_render
def test_adopting_steps_5_and_6_draw_the_ring_at_66_percent_and_never_the_check(tmp_path):
    # UX36d: the host closed the connection before its hello. Step 5 (waiting for the computer to approve) and step 6 (check the dashboard) keep the ring where step 3 of 4 (66 percent) has it, the dots turn,
    # no check (the check's green is MBU_C_GOOD) and no face; only the caption row differs from the ring of step 2
    good = (0x46, 0xBE, 0x6E)
    shots = {}
    for step in (2, 5, 6):
        out = tmp_path / f"s{step}.png"
        _render(f"screen adopting en step={step} name=Nova\nsnap {out}\n")
        shots[step] = _png_rgb(out.read_bytes())
    ring_rows = lambda rows: rows[34:182]   # the ring ends at y 180; the two-row caption starts below it
    assert ring_rows(shots[5]) == ring_rows(shots[2]) == ring_rows(shots[6]), "steps 5 and 6 draw the same ring as 66 percent"
    assert shots[5][200:] != shots[6][200:] and shots[5][200:] != shots[2][200:], "each step has its own caption"
    for step in (2, 5, 6):
        assert not _pixels(shots[step], good, 34, 182, 10), f"step {step} draws a check"
    # the caption row: the approve line is two 16 px rows (broken between words), the check line one row
    core = _added("firmware/main/hal/maipai_boot_ui_core.h")
    assert 'X(STEP_APPROVE, 20, 1, "Waiting for your computer to approve"' in core and 'X(STEP_CHECK, 20, 1, "Check the dashboard"' in core
    rows_used = lambda rows: sum(1 for y in range(184, 226) if any(rows[y][x * 3:x * 3 + 3] != rows[0][0:3] for x in range(320)))
    assert rows_used(shots[5]) > rows_used(shots[6]) + 8, "the approve caption takes two rows, the check caption one"


def test_the_golden_frames_of_the_brief_exist_and_the_removed_ones_are_gone():
    names = ["wifi-setup", "wifi-setup-retry", "adopting-0", "adopting-33", "adopting-66", "adopting-100", "adopting-hello", "adopting-approve", "adopting-check", "adopting-approve-es", "adopting-check-es", "connect-computer-start", "connect-computer-finish",
             "boot", "connecting-wifi", "connecting-home", "update-62", "update-usb-62", "update-installed", "update-refused", "error", "wifi-list", "settings", "quick-settings", "reset", "change-wifi", "wait-adopt"]
    for lang in LANGS[1:]:
        names += [f"wifi-setup-{lang}", f"adopting-33-{lang}", f"connect-computer-start-{lang}", f"wait-adopt-{lang}"]
    for n in names:
        assert (GOLD / f"boot-ui-{n}.png").exists(), f"no golden frame boot-ui-{n}.png"
        assert (GOLD / f"boot-ui-{n}.png").stat().st_size > 1500
    have = {p.name for p in GOLD.glob("boot-ui-*.png")}
    assert have == {f"boot-ui-{n}.png" for n in names}, f"goldens of removed screens are left: {sorted(have - {f'boot-ui-{n}.png' for n in names})}"


@needs_render
def test_the_sheet_is_one_self_contained_file(tmp_path):
    out = tmp_path / "sheet.html"
    run = subprocess.run(["python3", str(ROOT / "scripts" / "virtual-unit" / "system_screens_sheet.py"), str(out)], capture_output=True, text=True, timeout=300)
    assert run.returncode == 0, run.stdout + run.stderr
    page = out.read_text()
    assert page.count("BEFORE") >= 12 and page.count(">AFTER<") >= 12
    assert page.count("data:image/png;base64,") >= 40
    for must in ("Wi-Fi page (mock)", "Per-frame cost of the adopting ring", "usb-cable", "6,500", "16,000", "cover-wifi-setup", "Hello, I&#x27;m Nova", "Title and caption", "Animations"):
        assert must in page, must
    if (ROOT / ".runs" / "ux36" / "round2").is_dir():   # the round 2 frames are kept in the lane's own checkout only
        assert "ROUND 2" in page
    assert "no setup code field" in page
    stripped = re.sub(r"base64,[A-Za-z0-9+/=]+", "base64,", page)
    assert not re.search(r"(src|href)=\"(?!data:)", stripped) and "http://" not in stripped and "https://" not in stripped
    for must in ("Resource statement", "Tokens and contrast", "docs/dev/gate-numbers.md", "is not written yet", "86,000 B", "Tailscale", "prefers-color-scheme", "What was left out"):
        assert must in page, must
    assert "OVER" not in page
