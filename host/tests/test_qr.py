"""The QR component: the inline SVG (qr.py), its route (/api/stackchan/qr) and the dashboard helper qrEl (maipai_bot_host.settings_ui_p_qr)."""

import http.client
import json
import xml.etree.ElementTree as ET

import pytest
from maipai_bot_host.settings_server import SettingsServer

from maipai_body import settings_ui_table
from maipai_body.settings_sim import build

SVG_NS = "{http://www.w3.org/2000/svg}"


def _root(markup: str) -> ET.Element:
    return ET.fromstring(markup)


@pytest.fixture
def backend(tmp_path):
    return build(tmp_path)[0]


def _get(backend, query, admin=True):
    return backend.route_get("/api/stackchan/qr", "en", admin, query=query)


def test_the_route_returns_the_svg(backend):
    status, ctype, body = _get(backend, "text=http%3A%2F%2F192.0.2.10%3A8051%2Finstall&label=Open%20the%20page")
    assert status == 200 and ctype.startswith("image/svg+xml")
    assert _root(body.decode()).get("aria-label") == "Open the page"


def test_the_route_refuses_empty_and_long_text_in_plain_words(backend):
    for query in ("", "text=", "label=x"):
        status, ctype, body = _get(backend, query)
        assert status == 400 and ctype.startswith("application/json") and "Send the text" in json.loads(body)["error"]
    status, _, body = _get(backend, "text=" + "a" * 257)
    assert status == 400 and "256 characters" in json.loads(body)["error"] and "shorter" in json.loads(body)["error"]


def test_the_route_is_for_the_dashboard_only(backend):
    assert _get(backend, "text=hi", admin=False)[0] == 403


def test_the_route_works_through_the_real_server_and_sends_no_cors_header(tmp_path):
    server = SettingsServer(build(tmp_path)[0], "127.0.0.1", 0)
    server.start()
    try:
        conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
        conn.request("GET", "/api/stackchan/qr?text=hello&label=Hello", headers={"Host": f"127.0.0.1:{server.port}"})
        reply = conn.getresponse()
        body = reply.read()
        assert reply.status == 200 and reply.getheader("Content-Type").startswith("image/svg+xml")
        assert reply.getheader("Access-Control-Allow-Origin") is None  # another page cannot read it
        assert _root(body.decode()).get("aria-label") == "Hello"
        conn.request("GET", "/api/stackchan/qr?text=" + "a" * 300, headers={"Host": f"127.0.0.1:{server.port}"})
        assert conn.getresponse().status == 400
        conn.close()
    finally:
        server.stop()


def test_the_dashboard_helper_is_found_and_exported():
    from maipai_bot_host import settings_ui_p_qr

    assert "function qrEl(" in settings_ui_table.js() and "/api/stackchan/qr?text=" in settings_ui_p_qr.js()
    css = settings_ui_p_qr.CSS
    assert ".qr{" in css and "padding" in css and "background:#fff" in css and "color:#000" in css  # dark squares on a light card, readable in dark mode
