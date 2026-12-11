"""No patch may leave code after hal_bridge::start_xiaozhi_app() in Hal::startXiaozhi.

That call runs the voice app's loop and never returns, so any statement after it never runs. It happened twice (2026-11-25): maipai_privacy_boot()
since patch 106 and maipai_avatar_start() in SF44b. A start-up step that needs the app goes in the update task, once, when the app is ready
(maipai_boot_once_core.h, patches PB01 and SF44d).

The scan reads firmware/patches/ORDER in order and keeps the lines each patch adds after the call in hal.cpp; a later patch that removes a line takes
it out again. What is left at the end runs never, and the test fails naming the patch.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATCHES = ROOT / "firmware" / "patches"
ANCHOR = "start_xiaozhi_app();"
FILE = "firmware/main/hal/hal.cpp"


def lines_left_after_the_loop(patches: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """(patch name, line) for every code line that the patches add after the anchor and none removes."""
    live: list[tuple[str, str]] = []
    for name, text in patches:
        in_file = False
        after = False
        for line in text.splitlines():
            if line.startswith("diff --git"):
                in_file = line.endswith(f"b/{FILE}")
                after = False
                continue
            if not in_file or line.startswith(("+++", "---", "index ")):
                continue
            if line.startswith("@@"):
                after = False
                continue
            kind, body = line[:1], line[1:]
            stripped = body.strip()
            if kind == "-":
                live = [item for item in live if item[1] != stripped]
                continue
            if kind not in (" ", "+"):
                continue
            if ANCHOR in stripped and not stripped.startswith("//"):
                after = True
                continue
            if after and body == "}":
                after = False  # the end of Hal::startXiaozhi
                continue
            if after and kind == "+" and stripped and not stripped.startswith("//"):
                live.append((name, stripped))
    return live


def _series() -> list[tuple[str, str]]:
    order = [line.strip() for line in (PATCHES / "ORDER").read_text().splitlines() if line.strip() and not line.startswith("#")]
    return [(name, (PATCHES / name).read_text()) for name in order]


def test_no_patch_leaves_code_after_the_never_returning_app_loop() -> None:
    left = lines_left_after_the_loop(_series())
    assert not left, (
        "Code after hal_bridge::start_xiaozhi_app() in Hal::startXiaozhi never runs (the app loop never returns): "
        + "; ".join(f"{name}: {line}" for name, line in left)
        + ". Run it from the update task once the app is ready (maipai_boot_once_core.h)."
    )


def test_the_scan_sees_a_line_added_after_the_loop_and_forgets_it_when_a_later_patch_removes_it() -> None:
    first = (
        "diff --git a/firmware/main/hal/hal.cpp b/firmware/main/hal/hal.cpp\n--- a/firmware/main/hal/hal.cpp\n+++ b/firmware/main/hal/hal.cpp\n@@ -1,3 +1,4 @@\n"
        "     hal_bridge::start_xiaozhi_app();\n+    maipai_thing_boot();\n }\n"
    )
    assert lines_left_after_the_loop([("P1", first)]) == [("P1", "maipai_thing_boot();")]
    removal = (
        "diff --git a/firmware/main/hal/hal.cpp b/firmware/main/hal/hal.cpp\n--- a/firmware/main/hal/hal.cpp\n+++ b/firmware/main/hal/hal.cpp\n@@ -1,4 +1,3 @@\n"
        "     hal_bridge::start_xiaozhi_app();\n-    maipai_thing_boot();\n }\n"
    )
    assert lines_left_after_the_loop([("P1", first), ("P2", removal)]) == []
    elsewhere = first.replace("hal.cpp", "hal_other.cpp")
    assert lines_left_after_the_loop([("P3", elsewhere)]) == []
