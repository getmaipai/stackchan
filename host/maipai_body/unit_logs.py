"""Dev-only: read the robot's recent log lines over the paired link (firmware patch FM07, tool self.logs.read).

A development image keeps the last 48 KB of log text; this reads it in pieces and returns the last N lines. A release image has no such tool and
the answer says so in plain words."""

from __future__ import annotations

from typing import Any, Callable

TOOL = "self.logs.read"
MAX_LINES = 1000
MAX_PIECES = 80  # the ring is 48 KB and a piece carries up to about 1 KB: a runaway loop ends here


class LogsError(ValueError):
    """A plain sentence for the person running the command."""


def _answer(value: Any) -> dict[str, Any]:
    if isinstance(value, str):
        raise LogsError(_plain(value))
    if not isinstance(value, dict):
        raise LogsError("The robot returned an invalid log answer. Check its connection and try again.")
    if value.get("ok") is False:
        message = value.get("error") or value.get("reason") or ""
        raise LogsError(_plain(str(message)))
    return value


def _plain(message: str) -> str:
    if "unknown tool" in message.lower():
        return "This robot image has no log reader. Load a development image with scripts/fw-ship-dev.sh, then try again."
    return message or "The robot refused to give its log lines. Check its connection and try again."


def read_tail(call: Callable[[str, dict[str, Any]], Any], lines: int = 200) -> dict[str, Any]:
    """The last ``lines`` log lines: {"lines": [...], "lost": bool, "bytes": n}. ``call(tool, args)`` is the robot tool call."""
    if not isinstance(lines, int) or isinstance(lines, bool) or not 1 <= lines <= MAX_LINES:
        raise LogsError(f"Ask for between 1 and {MAX_LINES} lines.")
    text: list[str] = []
    lost = False
    first = _answer(call(TOOL, {"from": 0, "lines": lines}))
    for _ in range(MAX_PIECES):
        piece = first
        text.append(str(piece.get("text", "")))
        lost = lost or piece.get("lost") == 1
        nxt, end = piece.get("next"), piece.get("end")
        if not isinstance(nxt, int) or not isinstance(end, int) or isinstance(nxt, bool):
            raise LogsError("The robot returned an unreadable log position. Reboot it and try again.")
        if nxt >= end:
            break
        first = _answer(call(TOOL, {"from": nxt, "lines": 0}))
    else:
        raise LogsError("The robot kept sending log text without an end. Reboot it and try again.")
    joined = "".join(text)
    rows = joined.split("\n")
    if rows and rows[-1] == "":
        rows.pop()
    return {"lines": rows[-lines:], "lost": lost, "bytes": len(joined)}
