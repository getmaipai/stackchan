"""No internal name, exception text or traceback reaches a person through the banner, the health summary or the health page."""

from __future__ import annotations

import re
import sys

import pytest
from pathlib import Path

from maipai_bot_host import health
from maipai_bot_host import part_labels
from maipai_body.degraded_banner import MAX_TEXT, line_for
from maipai_bot_host.supervisor import Supervisor, Worker

APP = Path(__file__).resolve().parents[1] / "maipai_body"


@pytest.fixture(autouse=True)
def _no_leaked_notes_lockouts(monkeypatch):
    """The health page adds the notes package's recent lockout notices when that package is loaded; another test's lockout (a room name, say) must not leak into these pages."""
    monkeypatch.delitem(sys.modules, "maipai_packages.memory_notes.store", raising=False)


def _thread_names() -> set[str]:
    found = set()
    for path in APP.rglob("*.py"):
        text = path.read_text()
        found |= set(re.findall(r"service_threads\.start\([^)]*?name=\"([^\"]+)\"", text))
        found |= set(re.findall(r"service_threads\.start\(\s*\n?\s*[^\n]*name=\"([^\"]+)\"", text))
    return found


def _doc(name: str, state: str, error: str = "RuntimeError: Traceback (most recent call last): /usr/lib/x.py boom"):
    sup = Supervisor()
    w = sup.add(Worker(name, lambda: None), start_now=False)
    w.state, w.last_error = state, error
    return health.build_health(sup, connected=[], paired={}, started=0.0, now=10)


def test_every_registered_service_thread_has_a_plain_table_entry():
    names = _thread_names()
    assert {"remote-heartbeat", "alarm-backstop", "degraded-banner"} <= names, "the scan must see the threads"
    missing = sorted(n for n in names if n not in part_labels.PARTS)
    assert not missing, f"add {missing} to part_labels.PARTS (what it does for the household, a next step)"


def test_no_rendered_text_carries_the_raw_name_a_hyphenated_token_or_a_traceback():
    names = sorted(set(part_labels.PARTS) | _thread_names() | {"totally-new-worker", "some_internal_name"})
    for name in names:
        for state in ("failed", "restarting"):
            doc = _doc(name, state)
            shown = [doc["summary"], health.render_text(doc), health.render_page(doc).decode(), line_for(doc), *doc["advice"]]
            for text in shown:
                low = re.sub(r"<[^>]+>", " ", text).lower()
                assert not re.search(r"[-_]", name) or name.lower() not in low, (name, text)
                assert "traceback" not in low and "runtimeerror" not in low and "/usr/" not in low, (name, text)
            for text in (doc["summary"], line_for(doc), *doc["advice"]):
                assert not re.search(r"\b[a-z0-9]+[-_][a-z0-9_-]+\b", text.lower()), (name, text)


def test_the_banner_fits_the_row_and_only_action_worthy_failures_show():
    for name, part in part_labels.PARTS.items():
        text = line_for(_doc(name, "failed"))
        assert len(text) <= MAX_TEXT, (name, text)
        assert (text != "") == part.banner, (name, text)
    assert line_for(_doc("remote-heartbeat", "restarting")) == "", "a part that restarts by itself stays off the screen"
    assert line_for(_doc("brand-new-thing", "failed")) == "Needs you: a part"


def test_unknown_names_get_a_generic_label_without_the_name():
    doc = _doc("brand-new-thing", "failed")
    assert "brand-new-thing" not in doc["summary"] and "background" in doc["summary"]
