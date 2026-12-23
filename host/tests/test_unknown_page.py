"""An address nothing answers shows a plain page to a browser and one plain sentence to a program."""
from __future__ import annotations

import json
import urllib.error
import urllib.request

import pytest

from maipai_body.settings_page import SettingsBackend
from maipai_bot_host.settings_server import SettingsServer
from maipai_body.unit_settings import UnitSettingsStore


@pytest.fixture()
def server(tmp_path):
    backend = SettingsBackend(devices=lambda: {}, store=UnitSettingsStore(tmp_path / "unit.json"))
    srv = SettingsServer(backend, "127.0.0.1", 0)
    srv.start()
    yield srv
    srv.stop() if hasattr(srv, "stop") else srv.shutdown()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def get(server, path, accept="application/json"):
    opener = urllib.request.build_opener(NoRedirect)
    request = urllib.request.Request(f"http://127.0.0.1:{server.port}{path}", headers={"Accept": accept})
    try:
        with opener.open(request, timeout=10) as reply:
            return reply.status, dict(reply.headers), reply.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read().decode()


def test_root_redirects_to_settings(server):
    status, headers, _ = get(server, "/", "text/html")
    assert status == 302 and headers["Location"] == "/settings/home"


def test_unknown_page_for_a_browser_is_a_plain_page_with_a_link(server):
    status, headers, body = get(server, "/nothing-here", "text/html,application/xhtml+xml")
    assert status == 404 and headers["Content-Type"].startswith("text/html")
    assert "That page does not exist." in body and "href='/settings'" in body and "{" not in body.split("<body")[1].split("<p>")[1]


def test_virtual_page_says_it_moved_and_links_to_the_playground(server):
    status, _, body = get(server, "/virtual", "text/html")
    assert status == 200 and "Moved: use the 3D playground." in body and "http://127.0.0.1:8780/" in body


def test_a_program_gets_one_plain_sentence_in_json(server):
    status, headers, body = get(server, "/api/stackchan/not-a-route")
    assert status == 404 and headers["Content-Type"] == "application/json"
    assert "does not exist" in json.loads(body)["error"] and "Open /settings on this host" not in body
