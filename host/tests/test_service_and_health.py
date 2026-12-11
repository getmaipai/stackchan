"""`stackchan service`, the health document, its page and its route, and the rotating log."""

import json

from maipai_bot_host import health
from maipai_bot_host.supervisor import Supervisor, Worker


def _doc(failing=False):
    sup = Supervisor()
    sup.add(Worker("settings page", lambda: None, plain="the settings page", advice="Open it again in a minute."), start_now=False)
    sup.add(Worker("privacy", lambda: None, unit="unit-a", plain="the privacy loop"), start_now=False)
    for w in sup._workers.values():
        w.state = "failed" if failing else "ok"
        w.last_error = "port busy"
    return health.build_health(sup, connected=["unit-a"], paired={"unit-a": {"last_seen": 1700000000.0}, "unit-b": {"last_seen": 1700000100.0}}, started=0.0, names={"unit-a": "Kitchen"}, now=7200)


def test_the_settings_routes_serve_the_health_document_to_this_computer_only(tmp_path):
    from maipai_body.settings_sim import build

    backend, _ = build(tmp_path)
    backend.health = lambda: _doc()
    status, ctype, body = backend.route_get("/api/stackchan/health", "en", True)
    assert status == 200 and json.loads(body)["state"] == "ok"
    assert backend.route_get("/health", "en", True)[1].startswith("text/html")
    assert backend.route_get("/health", "en", False)[0] == 403


def test_a_units_away_notice_shows_on_the_health_page_in_plain_words():
    from maipai_body.app import _note_away

    store = {}
    _note_away(store, "unit-a", {"away_s": 720})
    _note_away(store, "unit-b", {"away_s": "x"})  # a malformed event is ignored
    _note_away(store, "", {"away_s": 5})
    assert list(store) == ["unit-a"]
    doc = health.build_health(Supervisor(), connected=["unit-a"], paired={"unit-a": {}}, started=0.0, names={"unit-a": "Kitchen"}, away=store, now=store["unit-a"]["at"] + 60)
    assert doc["units"][0]["away_message"] == "Kitchen lost the host for 12 minutes."
    assert "Kitchen lost the host for 12 minutes." in health.render_text(doc) and "lost the host" in health.render_page(doc).decode()
    old = health.build_health(Supervisor(), connected=["unit-a"], paired={"unit-a": {}}, started=0.0, away=store, now=store["unit-a"]["at"] + 90000)
    assert old["units"][0]["away_message"] == ""  # a day later it is no longer news
