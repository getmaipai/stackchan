# Placement: unit (host test of patch UX32)
"""Every game the unit registers has a card on the Games wall: a picture and a color. The registered games are read from the firmware patches (the seven data packs in firmware/games and every row of
the grid kind table), so a game added later without a card makes this test fail before the blank card reaches a unit. The card table is compiled from the patch text and checked by
host/tests/firmware/game_cards_core_test.c."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PATCHES = ROOT / "firmware" / "patches"
PATCH = "UX32-games-wall-cards.patch"
ROW = re.compile(r'^[+ ]\s*\{"([a-z0-9]+)",\s*"[^"]+",\s*"[^"]+",\s*(?:true|false)\},', re.M)


def registered_games() -> list[str]:
    """The seven data packs plus every grid kind named in a patch that adds rows to the grid kind table."""
    ids = [json.loads(p.read_text())["id"] for p in sorted((ROOT / "firmware" / "games").glob("*.json")) if "id" in json.loads(p.read_text())]
    for patch in sorted(PATCHES.glob("*.patch")):
        text = patch.read_text(errors="ignore")
        if "const Info kInfo" in text or re.search(r"^[+ ]\s*\{\"[a-z0-9]+\", \"[^\"]+\", \"[^\"]+\", (true|false)\},", text, re.M) and "maipai_grid" in text:
            ids += ROW.findall(text)
    seen: list[str] = []
    for game in ids:
        if game not in seen:
            seen.append(game)
    return seen


def final_header(tmp_path: Path) -> Path:
    """The card table as the unit gets it: patch UX32 (the table), then UX35 (the seven data packs become cards, the shared drawer). Returns the folder holding the headers."""
    root = tmp_path / "tree"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    for name in (PATCH, "UX35-games-pager-cards.patch"):
        subprocess.run(["git", "apply", "--include=firmware/main/hal/maipai_game_cards_*.h", str(PATCHES / name)], cwd=root, check=True, capture_output=True)
    return root / "firmware" / "main" / "hal"


def added(name: str, path: str) -> str:
    text = (PATCHES / name).read_text()
    block = text.split(f"+++ b/{path}\n", 1)[1].split("\n", 1)[1]
    out = []
    for line in block.splitlines():
        if line.startswith("diff --git"):
            break
        if line.startswith("+"):
            out.append(line[1:])
    return "\n".join(out) + "\n"


def test_the_registry_reading_finds_every_known_game():
    games = registered_games()
    for must in ("memory", "molepop", "fourrow", "match", "hangman", "mines", "slide", "snake", "hilo", "reversi", "dicepoker", "fleethunt", "paddleball", "flyer", "balance", "maze"):
        assert must in games, f"{must} should be registered: the reading of the patches or firmware/games is broken ({games})"
    assert len(games) >= 21


def test_every_registered_game_has_a_card_and_the_table_obeys_the_budget(tmp_path):
    if shutil.which("cc") is None:
        pytest.skip("no C compiler on this machine")
    assert (PATCHES / PATCH).exists(), f"{PATCH} is missing: without it every grid game shows a blank card"
    include = final_header(tmp_path)
    binary = tmp_path / "t"
    build = subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", f"-I{include}", str(HERE / "firmware" / "game_cards_core_test.c"), "-o", str(binary)], capture_output=True, text=True)
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(binary), *registered_games()], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0 and "all passed" in run.stdout, run.stdout + run.stderr


def test_a_game_without_a_card_makes_the_check_fail(tmp_path):
    if shutil.which("cc") is None:
        pytest.skip("no C compiler on this machine")
    include = final_header(tmp_path)
    binary = tmp_path / "t"
    build = subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", f"-I{include}", str(HERE / "firmware" / "game_cards_core_test.c"), "-o", str(binary)], capture_output=True, text=True)
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(binary), "maze", "a-new-game-nobody-drew"], capture_output=True, text=True, timeout=60)
    assert run.returncode == 1 and "NO CARD for the registered game 'a-new-game-nobody-drew'" in run.stdout


def test_the_wall_uses_the_cards_and_no_longer_caps_at_sixteen():
    text = (PATCHES / PATCH).read_text()
    assert "constexpr int kMaxGames         = 32;" in text and "card_art(a, c != nullptr ? c : mgc_pack_card());" in text
    assert "mgc_accent(id)" in text
    head = text.split("diff --git", 1)[0]
    for key in ("# Intent:", "# Placement: unit", "# Upstream:", "# Check after a flash:", "# Kconfig:", "# Memory cost:"):
        assert key in head
    assert chr(0x2013 + 1) not in text   # no dash of the long kind
