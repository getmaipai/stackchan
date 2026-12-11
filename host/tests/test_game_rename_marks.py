"""The waiting marks for the firmware's plain game names cannot be forgotten.

tests/game_rename_waiting.txt lists host tests that read firmware files by their old names. They are xfail until the firmware track lands its rename
(firmware/games/molepop.json, doit.json, askorb.json and the plain ids). This test FAILS when those files are already on main while any line is still listed."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIST = Path(__file__).with_name("game_rename_waiting.txt")
NEW_FILES = ("molepop.json", "doit.json", "askorb.json")


def waiting() -> list[str]:
    return [line.strip() for line in LIST.read_text().splitlines() if line.strip()] if LIST.is_file() else []


def test_the_waiting_marks_are_removed_once_the_firmware_rename_is_on_main():
    landed = all((ROOT / "firmware" / "games" / name).is_file() for name in NEW_FILES)
    assert not (landed and waiting()), (
        "The firmware's plain game files are on main, so the host tests in tests/game_rename_waiting.txt must run for real. "
        "Empty that file (delete it) and fix any test that still fails."
    )


def test_every_waiting_line_names_a_test_that_exists():
    for line in waiting():
        path, name = line.split("::")
        source = (ROOT / "host" / path).read_text(encoding="utf-8")
        assert f"def {name}(" in source, f"{line} is listed as waiting but no such test exists: remove the line"
