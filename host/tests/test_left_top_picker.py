"""The robot picker sits above the search field on every page the shared shell draws, from the paired robots."""

from __future__ import annotations

import maipai_body  # noqa: F401  (registers the identity, seams and hooks)
from maipai_bot_host import dashboard_shell, seams

from maipai_body import stackchan_dashboard

PAGE = "<html><head><style>body{}</style></head><body><main><h1>Status</h1></main></body></html>"


class _Store:
    def __init__(self, devices):
        self._d = devices

    def paired_devices(self):
        return self._d


def _use(monkeypatch, devices):
    monkeypatch.setattr("maipai_body.bodies.stackchan.xiaozhi.pairing.PairingStore", lambda *a, **k: _Store(devices))


def test_the_seam_is_registered():
    assert seams.left_top_html is not None


def test_two_robots_draw_a_picker_above_the_search_field_on_a_wrapped_page(monkeypatch):
    _use(monkeypatch, {"aa:bb:cc:dd:ee:01": {"name": "Atlas"}, "aa:bb:cc:dd:ee:02": {}})
    out = dashboard_shell.apply(PAGE, "health")
    side = out[out.index('<nav class="side"') : out.index("</nav>")]
    assert side.index("data-unit-picker") < side.index('<form class="find"')
    assert "Atlas" in side and 'value="aa:bb:cc:dd:ee:02"' in side


def test_one_robot_or_none_draws_no_picker(monkeypatch):
    _use(monkeypatch, {"aa:bb:cc:dd:ee:01": {"name": "Atlas"}})
    assert "data-unit-picker" not in dashboard_shell.apply(PAGE, "health")
    _use(monkeypatch, {})
    assert "data-left-top" not in dashboard_shell.apply(PAGE, "health")


def test_a_store_that_cannot_be_read_draws_nothing_instead_of_breaking_the_page(monkeypatch):
    def boom(*a, **k):
        raise OSError("pairing file unreadable")

    monkeypatch.setattr("maipai_body.bodies.stackchan.xiaozhi.pairing.PairingStore", boom)
    assert "<h1>Status</h1>" in dashboard_shell.apply(PAGE, "health")
    assert stackchan_dashboard.left_top_html() == ""


def test_the_pairing_page_is_drawn_in_the_shared_shell():
    page = dashboard_hooks_page()
    assert '<nav class="side"' in page and '<form class="find"' in page and "StackChan pairing" in page
    assert "async function load()" in page, "the page keeps its own script"


def dashboard_hooks_page() -> str:
    return stackchan_dashboard.pairing_page().decode()


class _Handler:
    def __init__(self):
        self.sent = []

    def send_response(self, code):
        self.sent.append(("status", int(code)))

    def send_header(self, k, v):
        self.sent.append((k, v))

    def end_headers(self):
        self.sent.append(("end", None))


def test_the_dashboard_root_goes_to_the_shared_home_not_the_old_body_page():
    h = _Handler()
    assert stackchan_dashboard.get_route(h, "/") is True
    assert ("status", 302) in h.sent and ("Location", "/settings/home") in h.sent
