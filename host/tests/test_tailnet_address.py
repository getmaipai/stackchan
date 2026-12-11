# ruff: noqa: E501
"""The host reads its own Tailscale address from this computer only (maipai_body/tailnet_address.py).

Sources, in order: the interface list of this computer, then the `tailscale ip -4` command. Nothing here
contacts Tailscale or any network, and the tests pass a fake runner so they never touch the real machine."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest
from maipai_body.settings_sim import KITCHEN, build
from maipai_body.settings_ui_p_network import JS
from maipai_bot_host import tailnet_address as ta

MAC_IFCONFIG = """lo0: flags=8049<UP,LOOPBACK,RUNNING,MULTICAST> mtu 16384
\tinet 127.0.0.1 netmask 0xff000000
en0: flags=8863<UP,BROADCAST,SMART,RUNNING,SIMPLEX,MULTICAST> mtu 1500
\tinet 192.0.2.20 netmask 0xffffff00 broadcast 192.0.2.255
utun3: flags=8051<UP,POINTOPOINT,RUNNING,MULTICAST> mtu 1380
\tinet 100.101.102.103 --> 100.101.102.103 netmask 0xffffffff
utun4: flags=8051<UP,POINTOPOINT,RUNNING,MULTICAST> mtu 1500
\tinet6 fe80::1%utun4 prefixlen 64 scopeid 0x10
"""

LINUX_IP = """1: lo    inet 127.0.0.1/8 scope host lo\\       valid_lft forever preferred_lft forever
2: eth0    inet 192.0.2.30/24 brd 192.0.2.255 scope global eth0\\       valid_lft forever preferred_lft forever
5: tailscale0    inet 100.64.1.2/32 scope global tailscale0\\       valid_lft forever preferred_lft forever
"""

LINUX_IP_PLAIN = """1: lo: <LOOPBACK,UP,LOWER_UP> mtu 65536 qdisc noqueue state UNKNOWN group default qlen 1000
    inet 127.0.0.1/8 scope host lo
5: tailscale0: <POINTOPOINT,MULTICAST,NOARP,UP,LOWER_UP> mtu 1280 qdisc fq_codel state UNKNOWN group default qlen 500
    inet 100.127.255.254/32 scope global tailscale0
"""

NONE_IFCONFIG = """lo0: flags=8049<UP,LOOPBACK,RUNNING,MULTICAST> mtu 16384
\tinet 127.0.0.1 netmask 0xff000000
en0: flags=8863<UP,BROADCAST,SMART,RUNNING,SIMPLEX,MULTICAST> mtu 1500
\tinet 192.0.2.20 netmask 0xffffff00 broadcast 192.0.2.255
"""

OUTSIDE_RANGE = """en5: flags=8863<UP,BROADCAST,RUNNING> mtu 1500
\tinet 100.63.255.255 netmask 0xffffff00
utun2: flags=8051<UP,POINTOPOINT,RUNNING,MULTICAST> mtu 1380
\tinet 100.128.0.1 --> 100.128.0.1 netmask 0xffffffff
tailscale0: flags=8051<UP> mtu 1280
\tinet 100.200.1.1 netmask 0xffffffff
"""

OTHER_NAME = """en7: flags=8863<UP,BROADCAST,RUNNING> mtu 1500
\tinet 100.100.100.100 netmask 0xffffff00
"""

IPV6_ONLY = """utun3: flags=8051<UP,POINTOPOINT,RUNNING,MULTICAST> mtu 1380
\tinet6 fd7a:115c:a1e0::1 prefixlen 128
tailscale0: flags=8051<UP> mtu 1280
\tinet6 fe80::2 prefixlen 64
"""


def runner_for(outputs: dict[str, str | None]):
    """A fake runner: the first word of the command picks the canned output, and calls are recorded."""
    calls: list[list[str]] = []

    def run(argv: list[str], timeout: float) -> str | None:
        calls.append(list(argv))
        assert timeout <= 5, "a short timeout is required"
        return outputs.get(argv[0])

    run.calls = calls  # type: ignore[attr-defined]
    return run


# ---- parsing the interface list ----


def test_macos_utun_is_found() -> None:
    assert ta.parse_interfaces(MAC_IFCONFIG) == "100.101.102.103"


def test_linux_tailscale0_one_line_format() -> None:
    assert ta.parse_interfaces(LINUX_IP) == "100.64.1.2"


def test_linux_tailscale0_plain_format_and_top_of_the_range() -> None:
    assert ta.parse_interfaces(LINUX_IP_PLAIN) == "100.127.255.254"


def test_no_tailnet_interface_gives_none() -> None:
    assert ta.parse_interfaces(NONE_IFCONFIG) is None
    assert ta.parse_interfaces("") is None


def test_a_100_address_outside_the_tailnet_range_is_ignored() -> None:
    assert ta.parse_interfaces(OUTSIDE_RANGE) is None


def test_the_interface_name_must_look_like_a_tailnet_one() -> None:
    assert ta.parse_interfaces(OTHER_NAME) is None


def test_ipv6_only_gives_none() -> None:
    assert ta.parse_interfaces(IPV6_ONLY) is None


@pytest.mark.parametrize("value,ok", [("100.64.0.0", True), ("100.127.255.255", True), ("100.63.255.255", False), ("100.128.0.0", False), ("100.64.0", False), ("abc", False), ("100.64.0.1/32", False), ("", False)])
def test_range_check(value: str, ok: bool) -> None:
    assert ta.in_tailnet_range(value) is ok


# ---- the pure function with an injected runner ----


def test_the_interface_list_wins_and_the_command_is_not_run() -> None:
    run = runner_for({"ifconfig": MAC_IFCONFIG, "tailscale": "100.64.9.9\n"})
    assert ta.host_tailnet_address(run) == "100.101.102.103"
    assert not any(c[0] == "tailscale" for c in run.calls)


def test_ip_command_is_used_when_ifconfig_is_missing() -> None:
    run = runner_for({"ifconfig": None, "ip": LINUX_IP})
    assert ta.host_tailnet_address(run) == "100.64.1.2"


def test_the_cli_is_the_fallback() -> None:
    run = runner_for({"ifconfig": NONE_IFCONFIG, "ip": None, "tailscale": "100.88.1.5\n"})
    assert ta.host_tailnet_address(run) == "100.88.1.5"
    cli = [c for c in run.calls if c[0] == "tailscale"][0]
    assert cli == ["tailscale", "ip", "-4"]


def test_cli_output_outside_the_range_or_garbage_is_ignored() -> None:
    assert ta.host_tailnet_address(runner_for({"tailscale": "100.200.0.1\n"})) is None
    assert ta.host_tailnet_address(runner_for({"tailscale": "not signed in\n"})) is None
    assert ta.host_tailnet_address(runner_for({"tailscale": "fd7a:115c:a1e0::1\n"})) is None


def test_nothing_found_gives_none() -> None:
    assert ta.host_tailnet_address(runner_for({})) is None


def test_a_runner_that_times_out_or_fails_gives_none() -> None:
    def timing_out(argv: list[str], timeout: float) -> str | None:
        raise subprocess.TimeoutExpired(argv, timeout)

    def broken(argv: list[str], timeout: float) -> str | None:
        raise OSError("no such program")

    assert ta.host_tailnet_address(timing_out) is None
    assert ta.host_tailnet_address(broken) is None


def test_a_timed_out_interface_list_still_allows_the_cli() -> None:
    def run(argv: list[str], timeout: float) -> str | None:
        if argv[0] == "tailscale":
            return "100.70.0.2\n"
        raise subprocess.TimeoutExpired(argv, timeout)

    assert ta.host_tailnet_address(run) == "100.70.0.2"


# ---- the default runner: no shell, short timeout, never raises ----


def test_default_runner_uses_no_shell_and_a_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, object] = {}

    def fake_run(argv, **kwargs):
        seen["argv"], seen["kwargs"] = argv, kwargs
        return subprocess.CompletedProcess(argv, 0, stdout="ok\n", stderr="")

    monkeypatch.setattr(ta.subprocess, "run", fake_run)
    assert ta.run_command(["ifconfig"], 2.0) == "ok\n"
    kwargs = seen["kwargs"]
    assert isinstance(kwargs, dict)
    assert not kwargs.get("shell") and kwargs["timeout"] == 2.0


def test_default_runner_turns_timeout_missing_program_and_failure_into_none(monkeypatch: pytest.MonkeyPatch) -> None:
    def timeout(argv, **kwargs):
        raise subprocess.TimeoutExpired(argv, 2.0)

    def missing(argv, **kwargs):
        raise FileNotFoundError(argv[0])

    def failing(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 1, stdout="partial", stderr="no")

    for fake in (timeout, missing, failing):
        monkeypatch.setattr(ta.subprocess, "run", fake)
        assert ta.run_command(["tailscale", "ip", "-4"], 2.0) is None


def test_the_module_opens_no_network_connection() -> None:
    source = Path(ta.__file__).read_text()
    for banned in ("urllib", "requests", "http.client", "socket.create_connection", "httpx", "aiohttp"):
        assert banned not in source, banned


# ---- travel_view and the page ----

GET = "/api/stackchan/unit/{}/travel"


def _view(tmp_path: Path, found: str | None, *, lang: str = "en", peer: str | None = None) -> dict:
    backend, units = build(tmp_path)
    backend.extras._host_tailnet = lambda: found
    if peer:
        units[KITCHEN].travel.update({"peer": peer, "peer_saved": True})
    status, _, body = backend.route_get(GET.format(KITCHEN), lang, True)
    assert status == 200
    return json.loads(body)


def test_travel_view_has_the_found_address_and_the_line(tmp_path: Path) -> None:
    view = _view(tmp_path, "100.101.102.103")
    assert view["host_tailnet_address"] == "100.101.102.103"
    assert view["host_tailnet_state"] == "found"
    assert view["host_tailnet_note"] == "Found this computer's Tailscale address: 100.101.102.103. Save it to use it."
    assert view["host_tailnet_button"] == "Save"


def test_travel_view_says_plainly_when_none_is_found(tmp_path: Path) -> None:
    view = _view(tmp_path, None)
    assert view["host_tailnet_address"] == ""
    assert view["host_tailnet_state"] == "none"
    assert view["host_tailnet_note"] == "This computer has no Tailscale address. Install Tailscale on it and sign in, then reload this page."
    assert view["host_tailnet_button"] == ""


def test_a_saved_different_address_is_never_overwritten_silently(tmp_path: Path) -> None:
    view = _view(tmp_path, "100.101.102.103", peer="100.64.0.7")
    assert view["peer"] == "100.64.0.7"
    assert view["host_tailnet_state"] == "differs"
    assert view["host_tailnet_note"] == "Saved: 100.64.0.7. This computer now has: 100.101.102.103. Use 100.101.102.103?"
    assert view["host_tailnet_button"] == "Use 100.101.102.103"


def test_the_same_saved_address_needs_no_button(tmp_path: Path) -> None:
    view = _view(tmp_path, "100.64.0.7", peer="100.64.0.7")
    assert view["host_tailnet_state"] == "same"
    assert view["host_tailnet_button"] == ""
    assert "100.64.0.7" in view["host_tailnet_note"]


def test_the_lines_come_in_the_page_language(tmp_path: Path) -> None:
    es = _view(tmp_path, None, lang="es")
    assert es["host_tailnet_note"] != _view(tmp_path / "en", None)["host_tailnet_note"]
    assert es["host_tailnet_note"]


def test_a_failing_finder_does_not_break_the_view(tmp_path: Path) -> None:
    backend, _units = build(tmp_path)

    def boom() -> str | None:
        raise RuntimeError("no interface list")

    backend.extras._host_tailnet = boom
    status, _, body = backend.route_get(GET.format(KITCHEN), "en", True)
    view = json.loads(body)
    assert status == 200 and view["ok"] is True and view["host_tailnet_state"] == "none"


def test_saving_the_found_address_goes_through_the_same_peer_save(tmp_path: Path) -> None:
    backend, units = build(tmp_path, link_secure=False)
    status = backend.route_post(GET.format(KITCHEN), {"lang": "en", "peer": "100.101.102.103"}, True)[0]
    assert status == 200 and units[KITCHEN].travel["peer"] == "100.101.102.103"


def test_the_page_prefills_and_shows_the_server_lines() -> None:
    away = (Path(__file__).resolve().parents[1] / "maipai_body" / "settings_ui_p_network.py").read_text(encoding="utf-8")  # the Away wizard is in the Network page module
    assert "host_tailnet_address" in away and "This computer" in away
    assert "st.addr!=null?st.addr:(savedAddr()||d.host_tailnet_address||'')" in away  # what is typed wins, then the saved one; the found address only fills an empty field
    assert "Use this one" in away and "addrNow()!==d.host_tailnet_address" in away  # a different found address is only a suggestion
    assert "Edit address" in away  # a found address is read-only until the person taps the pencil
    assert "\u2014" not in away