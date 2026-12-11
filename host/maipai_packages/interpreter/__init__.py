"""Interpreter (docs/plan/language-coach-and-interpreter.md, part A): you speak, the robot shows the translation as captions in the language you pick
and says it aloud. One toggle and one language on the dashboard (More, Interpreter). Off by default; imported only when switched on in robot.toml
(`[packages.interpreter]`). The sentence goes to the model the person chose and nowhere else. Nothing is stored.

The host never imports Home code; with MaiPai Home as the brain, Home's translation takes over when it offers one."""

from maipai_packages.interpreter.core import (
    LANGUAGES,
    NATIVE,
    ROW_CHARS,
    Interpreter,
    InterpreterError,
    InterpreterHandler,
    Translation,
    bind_captions,
    rows,
)
from maipai_packages.interpreter.wiring import configure, reset, shared

__all__ = ["LANGUAGES", "NATIVE", "ROW_CHARS", "Interpreter", "InterpreterError", "InterpreterHandler", "Translation", "bind_captions", "configure", "reset", "rows", "shared"]
