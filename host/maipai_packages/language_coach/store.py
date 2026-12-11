"""Files the coach keeps in its folder, all plain JSON, nothing leaves the computer.

``progress/<person>-<language>.json``: cards seen and the last quiz scores, one small file per person and language.
``extra/<language>.json``: the cards your own model added, each marked ``model``.
``last-language.json``: the language last chosen on the dashboard page, so a spoken lesson or quiz starts in it. All are written whole through a temporary file, so a crash never leaves half a file."""

from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path

from maipai_packages.language_coach.errors import CoachError

MAX_QUIZZES = 10
MAX_SEEN = 400
HOUSEHOLD = "household"
_PERSON = re.compile(r"[a-z0-9_-]{1,32}")


def person_key(person: str | None) -> str:
    """The lowercase name used in the file name. Empty means the household's shared file. Anything that could leave the folder is refused."""
    name = (person or "").strip().lower()
    if not name:
        return HOUSEHOLD
    if not _PERSON.fullmatch(name):
        raise CoachError("A person name uses letters, digits, dash and underscore, 32 at most. Fix the name and try again.")
    return name


def _write(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def _read(path: Path, default):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default
    return data if isinstance(data, type(default)) else default


class Store:
    def __init__(self, folder: Path) -> None:
        self.folder = Path(folder)
        self._lock = threading.RLock()

    # -- progress ---------------------------------------------------------------------------------------------------------
    def _progress_path(self, person: str, language: str) -> Path:
        return self.folder / "progress" / f"{person_key(person)}-{language}.json"

    def progress(self, person: str, language: str) -> dict:
        with self._lock:
            data = _read(self._progress_path(person, language), {})
        seen = [x for x in data.get("seen", []) if isinstance(x, str)]
        quizzes = [q for q in data.get("quizzes", []) if isinstance(q, dict) and isinstance(q.get("score"), int) and isinstance(q.get("of"), int)]
        return {"seen": seen, "quizzes": quizzes[-MAX_QUIZZES:]}

    def _save_progress(self, person: str, language: str, data: dict) -> None:
        _write(self._progress_path(person, language), {"seen": data["seen"][-MAX_SEEN:], "quizzes": data["quizzes"][-MAX_QUIZZES:]})

    def mark_seen(self, person: str, language: str, ids: list[str]) -> int:
        with self._lock:
            data = self.progress(person, language)
            have = set(data["seen"])
            data["seen"] += [i for i in dict.fromkeys(ids) if i not in have]
            self._save_progress(person, language, data)
            return len(data["seen"])

    def add_quiz(self, person: str, language: str, score: int, of: int, seen_ids: list[str]) -> None:
        with self._lock:
            data = self.progress(person, language)
            have = set(data["seen"])
            data["seen"] += [i for i in dict.fromkeys(seen_ids) if i not in have]
            data["quizzes"].append({"score": score, "of": of, "at": int(time.time())})
            self._save_progress(person, language, data)

    def forget(self, person: str, language: str) -> bool:
        with self._lock:
            path = self._progress_path(person, language)
            if not path.exists():
                return False
            path.unlink()
            return True

    # -- the language last chosen ---------------------------------------------------------------------------------------------
    def last_language(self, default: str) -> str:
        with self._lock:
            data = _read(self.folder / "last-language.json", {})
        value = data.get("language")
        return value if isinstance(value, str) else default

    def set_last_language(self, language: str) -> None:
        with self._lock:
            if self.last_language("") != language:
                _write(self.folder / "last-language.json", {"language": language})

    # -- cards the model added ----------------------------------------------------------------------------------------------
    def _extra_path(self, language: str) -> Path:
        return self.folder / "extra" / f"{language}.json"

    def extra(self, language: str) -> list[dict]:
        with self._lock:
            rows = _read(self._extra_path(language), [])
        return [r for r in rows if isinstance(r, dict) and all(isinstance(r.get(k), str) for k in ("topic", "text", "meaning"))]

    def add_extra(self, language: str, rows: list[dict]) -> None:
        with self._lock:
            _write(self._extra_path(language), self.extra(language) + rows)
