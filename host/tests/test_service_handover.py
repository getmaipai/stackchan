"""The "Keep the host running" handover (decision 28): success, and every failure leaves the person with a running host."""

from __future__ import annotations


def test_the_button_route_needs_the_host_computer_a_confirm_and_a_service_that_is_not_installed(tmp_path):
    from maipai_body.settings_page import SettingsBackend

    backend = SettingsBackend.__new__(SettingsBackend)
    backend.language = "en"
    started: list[int] = []
    backend.service_state = lambda: {"can_install": True}
    backend.service_handover = lambda: started.append(1) or {"ok": True, "message": "Starting"}
    url = "/api/stackchan/service/keep-running"
    assert backend.route_post(url, {"confirm": True}, False)[0] == 403
    assert backend.route_post(url, {}, True)[0] == 400 and not started
    status, payload = backend.route_post(url, {"confirm": True}, True)
    assert status == 200 and payload["ok"] and started == [1]
    backend.service_state = lambda: {"can_install": False}
    assert backend.route_post(url, {"confirm": True}, True)[0] == 400 and started == [1], "an installed service is not installed twice"
