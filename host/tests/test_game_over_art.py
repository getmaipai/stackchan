# Placement: unit (host test of patch UX34)
"""Every game the unit registers has its own game-over picture for each way it can end. The registered games come from the firmware patches and firmware/games (the same reading as
test_game_cards.py) plus the question games and the tilt games; GAMES below is the audit of docs/design/game-over-art.md in data form: how each game ends and the picture idea for each outcome.
A game that is registered and not audited, an outcome the audit lists and the table does not draw, or a game that has an outcome and no art makes this test fail before the generic trophy reaches a
unit. The table (maipai_game_over_art_core.h) is compiled from the patch text and checked by host/tests/firmware/game_over_art_core_test.c."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_game_cards import added, registered_games  # noqa: E402

ROOT = HERE.parents[1]
PATCHES = ROOT / "firmware" / "patches"
PATCH = "UX34-game-over-art.patch"
CORE = "firmware/main/hal/maipai_game_over_art_core.h"
DOC = ROOT / "docs" / "design" / "game-over-art.md"
OUTCOME_WORDS = {"won": "You won!", "lost": "You lost", "draw": "Draw", "over": "Game over", "timeup": "Time's up"}

# id: (title, family, {outcome: the picture in a few words}). An empty dict is a game that never shows the game-over screen.
GAMES = {
    "memory": ("Color Memory", "Reflex", {"over": "four pads, the missed one crossed out and ringed"}),
    "molepop": ("Mole Pop", "Reflex", {"timeup": "a tired mole peeks out of its hole, a drop of sweat, a small clock"}),
    "tictactoe": ("Tic-Tac-Toe", "Boards", {"won": "three amber rings in a glowing line", "lost": "three blue crosses in a line", "draw": "a board with no line"}),
    "doit": ("Do It", "Reflex", {"over": "the big button with a red cross over it"}),
    "rps": ("Rock Paper Scissors", "Table", {"won": "a rock breaks the scissors", "lost": "paper wraps the rock", "draw": "two rocks and an equals sign"}),
    "askorb": ("Ask the Orb", "Oracle", {}),
    "dice": ("Dice and Coin", "Table", {}),
    "fourrow": ("Four in a Row", "Boards", {"won": "your four glow amber", "lost": "the unit's four glow red", "draw": "a full board and no four"}),
    "match": ("Memory Match", "Boards", {"won": "all pairs turned, a green check"}),
    "hangman": ("Hangman", "Boards", {"won": "the rope is cut and the figure stands free", "lost": "the figure is complete on the gallows"}),
    "mines": ("Mine Finder", "Boards", {"won": "the field is cleared, a flag on the last tile", "lost": "a mine going off"}),
    "slide": ("Tile Merge", "Boards", {"won": "the big tile is made, with a sparkle", "over": "a packed board with no move left"}),
    "snake": ("Snake", "Reflex", {"over": "the snake meets the wall"}),
    "hilo": ("Higher or Lower", "Table", {"over": "the streak ends: an up arrow and a red cross"}),
    "reversi": ("Reversi", "Boards", {"won": "your discs take the board", "lost": "the unit's discs take the board", "draw": "equal discs on both sides"}),
    "dicepoker": ("Dice Poker", "Table", {"over": "the last hand, a bar under three of a kind"}),
    "fleethunt": ("Fleet Hunt", "Boards", {"won": "the last ship goes down", "lost": "the shots ran out and the fleet sails away"}),
    "paddleball": ("Paddle Ball", "Reflex", {"won": "the ball passes the unit's paddle", "lost": "the ball passes your paddle"}),
    "flyer": ("Flyer", "Reflex", {"over": "a dizzy bird, feathers flying, a pipe"}),
    "balance": ("Balance", "Tilt", {"over": "the ball rolls into the hole"}),
    "maze": ("Maze", "Tilt", {"won": "the marble reaches the door"}),
    "riddle": ("Riddles", "Oracle", {}),
    "joke": ("Jokes", "Oracle", {}),
    "trivia": ("Trivia", "Oracle", {"won": "a lit bulb", "lost": "a dark bulb and three dots of thought"}),
    "twenty": ("20 Questions", "Oracle", {"won": "the robot is stumped: a question mark over a dizzy head", "lost": "the robot guessed it: a happy head and a check"}),
    "racing": ("Racing", "Tilt", {"over": "a flat front tire, smoke over a crumpled bumper"}),
    "flying": ("Flying", "Tilt", {"over": "the plane tumbles past a missed ring, smoke behind"}),
}
# Games that are registered by a patch that does not add a row to the grid kind table (the question games run through self.qa.*, racing and flying through the cards of UX32).
EXTRA_REGISTERED = ["riddle", "joke", "trivia", "twenty", "racing", "flying"]


def all_registered() -> list[str]:
    games = registered_games()
    return games + [g for g in EXTRA_REGISTERED if g not in games]


def args_for(games: dict[str, tuple]) -> list[str]:
    return [f"{gid}:{','.join(outcomes) if outcomes else '-'}" for gid, (_, _, outcomes) in games.items()]


def build_core_test(tmp_path: Path, core_text: str) -> Path:
    if shutil.which("cc") is None:
        pytest.skip("no C compiler on this machine")
    (tmp_path / "maipai_game_over_art_core.h").write_text(core_text)
    binary = tmp_path / "t"
    build = subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", f"-I{tmp_path}", str(HERE / "firmware" / "game_over_art_core_test.c"), "-o", str(binary)], capture_output=True, text=True)
    assert build.returncode == 0, build.stderr
    return binary


def core_text() -> str:
    assert (PATCHES / PATCH).exists(), f"{PATCH} is missing: without it every game ends on the generic trophy"
    return added(PATCH, CORE)


def test_every_registered_game_is_in_the_audit():
    for game in all_registered():
        assert game in GAMES, f"'{game}' is registered but not audited: add it to GAMES in this test and to the audit table of docs/design/game-over-art.md, with its outcomes and a picture idea each"
    for game in GAMES:
        assert game in all_registered(), f"'{game}' is audited but no patch or pack registers it: remove it from GAMES or fix the reading of the registry"


def test_every_outcome_of_every_game_has_art_and_the_table_obeys_its_rules(tmp_path):
    binary = build_core_test(tmp_path, core_text())
    run = subprocess.run([str(binary), *args_for(GAMES)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0 and "all passed" in run.stdout, run.stdout + run.stderr


def test_a_game_with_an_outcome_and_no_art_makes_the_check_fail(tmp_path):
    binary = build_core_test(tmp_path, core_text())
    fake = subprocess.run([str(binary), "maze:won", "a-new-game-nobody-drew:won,lost"], capture_output=True, text=True, timeout=60)
    assert fake.returncode == 1 and "NO ART for the registered game 'a-new-game-nobody-drew'" in fake.stdout
    # an outcome of a known game that the table does not draw: say the game reaches a draw when it only has a win
    miss = subprocess.run([str(binary), "match:won,draw"], capture_output=True, text=True, timeout=60)
    assert miss.returncode == 1 and "NO ART for the outcome draw of the registered game 'match'" in miss.stdout


def test_removing_a_picture_from_the_table_is_caught(tmp_path):
    text = core_text()
    cut = re.sub(r"    /\* Snake, Game over: .*?\n    \{MGOA_G_SNAKE, MGOA_OVER.*?\}\},\n", "", text, flags=re.S)
    assert cut != text and "MGOA_G_SNAKE, MGOA_OVER" not in cut
    binary = build_core_test(tmp_path, cut)
    run = subprocess.run([str(binary), *args_for(GAMES)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 1 and "NO ART for the outcome over of the registered game 'snake'" in run.stdout


def test_a_picture_for_an_outcome_the_game_cannot_reach_is_caught(tmp_path):
    text = core_text().replace('{"match", MGOA_BOARDS, MGOA_W},', '{"match", MGOA_BOARDS, MGOA_W | MGOA_D},')
    binary = build_core_test(tmp_path, text)
    run = subprocess.run([str(binary), *args_for(GAMES)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 1 and "'match' draw: reachable but has no picture" in run.stdout


def canon(gid):
    """The id after the 2026-11-19 rename (schema/game-names.json): docs use the new ids, the unit patches may still use the old ones."""
    import json
    for g in json.load(open(DOC.parents[2] / "schema" / "game-names.json"))["games"]:
        if gid in g["old_ids"]: return g["id"]
    return gid


def test_the_audit_doc_lists_every_game_and_outcome():
    text = DOC.read_text()
    for gid, (title, _family, outcomes) in GAMES.items():
        row = next((line for line in text.splitlines() if line.startswith("|") and (f"`{gid}`" in line.split("|")[1] or f"`{canon(gid)}`" in line.split("|")[1])), None)
        assert row is not None, f"docs/design/game-over-art.md has no audit row for `{gid}`"
        for outcome in outcomes:
            assert OUTCOME_WORDS[outcome] in row, f"the audit row of `{gid}` does not name the outcome {OUTCOME_WORDS[outcome]}"


def test_the_patch_has_its_header_and_keeps_to_its_files():
    text = (PATCHES / PATCH).read_text()
    head = text.split("diff --git", 1)[0]
    for key in ("# Intent:", "# Placement: unit", "# Upstream:", "# Check after a flash:", "# Kconfig:", "# Memory cost:"):
        assert key in head, f"the patch header lacks {key}"
    files = re.findall(r"^diff --git a/(\S+) b/", text, re.M)
    assert CORE in files and "firmware/main/hal/maipai_game_over.h" in files
    assert all(f.startswith("firmware/main/hal/") for f in files), files
    for needle in ("mgo::set_art(", "draw_art(p, s->art)", "static_assert(MGOA_BAND_W == MGO2_BAND_W"):
        assert needle in text, f"the patch lost {needle}"
    assert chr(0x2013 + 1) not in text and chr(0x2013) not in text   # no long dashes
    order = (PATCHES / "ORDER").read_text().split()
    assert PATCH not in order, "UX34 stays out of ORDER until the combined resource proof (docs/dev/resource-budget.md) says there is headroom"


def test_the_screen_header_in_the_patch_keeps_the_generic_emblem_as_the_fallback():
    text = (PATCHES / PATCH).read_text()
    assert "if (s->art != nullptr && !s->new_best) draw_art(p, s->art);" in text
    assert "else if (s->new_best) emblem_new_best(p, dy, tq, mv);" in text   # a new best keeps the shared crown
    assert "s.st->art = mgoa_find(game_id, s.st->result);" in text


# ---- the renderer checks: the real screen, drawn by the unit's own code on the host (skipped when the renderers are not built) ----

@pytest.fixture(scope="module")
def sheet():
    sys.path.insert(0, str(ROOT / "scripts" / "virtual-unit"))
    import game_over_art_sheet

    try:
        exe = game_over_art_sheet.build_renderer()
    except SystemExit:
        pytest.skip("the renderers are not built (bash scripts/virtual-unit/build-face.sh, then build-screens.sh)")
    game_over_art_sheet.exe = exe
    return game_over_art_sheet


def test_the_renderer_has_a_picture_for_every_outcome_the_audit_lists(sheet):
    script = "game c4 3\n" + "".join(f"overart {gid} {sheet.OUTCOME_NUMBER[o]}\n" for gid, (_, _, outcomes) in GAMES.items() for o in outcomes) + "overart a-new-game-nobody-drew 1\n"
    out = sheet.run(sheet.exe, script).splitlines()
    assert out[-1] == "overart a-new-game-nobody-drew 1 none 0"
    for line in out[:-1]:
        assert " shapes " in line and not line.endswith(" 0"), f"the renderer has no picture for: {line}"


def test_a_picture_changes_only_the_emblem_band(sheet):
    for gid, outcome in sheet.SIX:
        themed = sheet.decode(sheet.frame(sheet.exe, gid, outcome, True))[2]
        generic = sheet.decode(sheet.frame(sheet.exe, gid, outcome, False))[2]
        inside, outside = sheet.changed(themed, generic)
        assert inside > 500, f"{gid} {outcome}: the picture is the generic emblem"
        assert outside == 0, f"{gid} {outcome}: {outside} pixels changed outside the emblem band"


def test_a_new_best_an_unknown_game_a_game_without_art_and_look_zero_keep_the_generic_screen(sheet):
    def same(gid, outcome, **kw):
        return sheet.frame(sheet.exe, gid, outcome, True, **kw) == sheet.frame(sheet.exe, gid, outcome, False, **kw)

    assert same("racing", "over", new_best=1), "a new best must keep the shared crown"
    assert same("some-installed-pack", "over"), "a game the table does not know must keep the generic emblem"
    assert same("askorb", "won"), "a game that never ends has no picture"
    assert same("racing", "won"), "an outcome the game cannot reach has no picture"
    assert same("racing", "over", look=0), "look 0 is today's screen"
    assert not same("racing", "over")
