"""The address the robot types in its Home address field (host_address.py): this computer's LAN IPv4 and port, found without sending anything, never the loopback.

The socket and the ifconfig command are faked, so no test touches the network. The settings API carries the result as ``host_lan_address`` and ``host_name``."""

from __future__ import annotations

import json
import socket
from pathlib import Path
from typing import Any

from maipai_body import robot_address as ha
from maipai_body.settings_sim import build

MAC_IFCONFIG = """lo0: flags=8049<UP,LOOPBACK,RUNNING,MULTICAST> mtu 16384
\tinet 127.0.0.1 netmask 0xff000000
\tinet6 ::1 prefixlen 128
en0: flags=8863<UP,BROADCAST,SMART,RUNNING,SIMPLEX,MULTICAST> mtu 1500
\tinet6 fe80::1c2b%en0 prefixlen 64 scopeid 0xb
\tinet 192.0.2.10 netmask 0xfffff000 broadcast 192.0.2.255
utun3: flags=8051<UP,POINTOPOINT,RUNNING,MULTICAST> mtu 1280
\tinet 100.101.102.103 --> 100.101.102.103 netmask 0xffffffff
bridge100: flags=8863<UP> mtu 1500
\tinet 169.254.7.7 netmask 0xffff0000
"""
LINUX_IP = """1: lo    inet 127.0.0.1/8 scope host lo
2: docker0    inet 172.17.0.1/16 brd 172.17.255.255 scope global docker0
3: eth0    inet 192.168.1.20/24 brd 192.168.1.255 scope global eth0
"""


class FakeSocket:
    """A UDP socket that records the connect and answers getsockname with a chosen address."""

    made: list[tuple[Any, Any]] = []

    def __init__(self, local: str = "192.0.2.10", fail: bool = False) -> None:
        self.local, self.fail, self.connected, self.sent, self.closed = local, fail, None, 0, False

    def settimeout(self, _s: float) -> None:
        pass

    def connect(self, address: tuple[str, int]) -> None:
        if self.fail:
            raise OSError("Network is unreachable")
        self.connected = address

    def getsockname(self) -> tuple[str, int]:
        return (self.local, 40000)

    def send(self, *_a: Any) -> int:  # a UDP connect sends nothing; a send would be a bug
        self.sent += 1
        return 0

    sendto = send

    def close(self) -> None:
        self.closed = True

    def __enter__(self) -> FakeSocket:
        return self

    def __exit__(self, *_a: Any) -> None:
        self.close()


def factory(sock: FakeSocket):
    def make(family: int, kind: int) -> FakeSocket:
        assert (family, kind) == (socket.AF_INET, socket.SOCK_DGRAM)
        return sock

    return make


def test_the_outbound_address_comes_from_a_udp_connect_to_a_test_net_address_and_sends_nothing() -> None:
    sock = FakeSocket("192.168.1.44")
    assert ha.outbound_ipv4(factory(sock)) == "192.168.1.44"
    assert sock.connected and sock.connected[0].startswith("192.0.2.") and sock.sent == 0 and sock.closed


def test_a_loopback_or_empty_answer_is_never_returned() -> None:
    for bad in ("127.0.0.1", "0.0.0.0", "169.254.3.3", ""):
        assert ha.outbound_ipv4(factory(FakeSocket(bad))) is None, bad


def test_no_route_gives_none_and_does_not_raise() -> None:
    assert ha.outbound_ipv4(factory(FakeSocket(fail=True))) is None


def test_ifconfig_text_gives_the_lan_address_not_loopback_link_local_or_tailscale() -> None:
    assert ha.parse_ifconfig(MAC_IFCONFIG) == "192.0.2.10"


def test_ifconfig_prefers_a_home_range_over_a_docker_bridge() -> None:
    assert ha.parse_ifconfig(LINUX_IP) == "192.168.1.20"


def test_a_tailscale_address_is_the_last_choice() -> None:
    assert ha.parse_ifconfig("lo0\n\tinet 127.0.0.1 netmask 0xff000000\nutun3\n\tinet 100.101.102.103 netmask 0xffffffff\n") == "100.101.102.103"
    assert ha.parse_ifconfig("nothing useful here") is None


def test_lan_ipv4_falls_back_to_ifconfig_when_the_socket_trick_fails() -> None:
    calls: list[list[str]] = []

    def run(cmd: list[str]) -> str:
        calls.append(cmd)
        return MAC_IFCONFIG

    assert ha.lan_ipv4(socket_factory=factory(FakeSocket(fail=True)), run=run) == "192.0.2.10"
    assert calls and calls[0][0] == "ifconfig"


def test_lan_ipv4_tries_ip_addr_when_there_is_no_ifconfig() -> None:
    def run(cmd: list[str]) -> str:
        if cmd[0] == "ifconfig":
            raise FileNotFoundError(cmd[0])
        return LINUX_IP

    assert ha.lan_ipv4(socket_factory=factory(FakeSocket("127.0.0.1")), run=run) == "192.168.1.20"


def test_lan_ipv4_is_none_with_no_network_at_all() -> None:
    def run(_cmd: list[str]) -> str:
        raise OSError("not found")

    assert ha.lan_ipv4(socket_factory=factory(FakeSocket(fail=True)), run=run) is None


def test_the_port_is_the_running_xiaozhi_port_or_the_default() -> None:
    assert ha.xiaozhi_port({}) == 8765
    assert ha.xiaozhi_port({"MAIPAI_XIAOZHI_PORT": "9001"}) == 9001
    assert ha.xiaozhi_port({"MAIPAI_XIAOZHI_PORT": "not a port"}) == 8765
    assert ha.xiaozhi_port({"MAIPAI_XIAOZHI_PORT": "70000"}) == 8765


def test_the_name_form_is_hostname_dot_local() -> None:
    assert ha.mdns_name("Studio") == "Studio.local"
    assert ha.mdns_name("Studio.local") == "Studio.local"
    assert ha.mdns_name("studio.home.arpa") == "studio.home.arpa"
    assert ha.mdns_name("localhost") is None and ha.mdns_name("") is None and ha.mdns_name("my computer") is None


def test_describe_gives_address_name_and_port() -> None:
    out = ha.describe(env={"MAIPAI_XIAOZHI_PORT": "8800"}, socket_factory=factory(FakeSocket("10.0.0.7")), run=lambda _c: "", hostname="kitchen-pc")
    assert out == {"host_lan_address": "10.0.0.7:8800", "host_name": "kitchen-pc.local:8800", "host_ip": "10.0.0.7", "host_port": 8800}


def test_describe_with_no_address_says_so_with_empty_values_and_still_gives_the_port() -> None:
    def run(_c: list[str]) -> str:
        raise OSError("no")

    out = ha.describe(env={}, socket_factory=factory(FakeSocket(fail=True)), run=run, hostname="kitchen-pc")
    assert out["host_lan_address"] == "" and out["host_ip"] == "" and out["host_port"] == 8765
    assert out["host_name"] == ""  # a name without an address is no help: the person has no network to type it over


def test_the_settings_api_carries_the_two_fields(tmp_path: Path) -> None:
    backend, _units = build(tmp_path)
    backend.host_lookup = lambda: {"host_lan_address": "192.0.2.10:8765", "host_name": "lab.local:8765"}
    status, _, body = backend.route_get("/api/stackchan/settings", "en", True)
    data = json.loads(body)
    assert status == 200 and data["host_lan_address"] == "192.0.2.10:8765" and data["host_name"] == "lab.local:8765"


def test_the_settings_api_keeps_working_when_the_lookup_breaks(tmp_path: Path) -> None:
    backend, _units = build(tmp_path)

    def boom() -> dict[str, Any]:
        raise RuntimeError("no interfaces")

    backend.host_lookup = boom
    status, _, body = backend.route_get("/api/stackchan/settings", "en", True)
    data = json.loads(body)
    assert status == 200 and data["host_lan_address"] == "" and data["host_name"] == ""


def test_the_real_lookup_never_answers_loopback() -> None:
    out = ha.describe()
    assert not out["host_lan_address"].startswith(("127.", "0.0.0.0"))


def test_the_mac_network_name_comes_from_scutil_not_the_computer_name() -> None:
    """The name other devices resolve is the Bonjour LocalHostName (Jesses-Mac-Studio), not socket.gethostname() (JessesMacStudio)."""
    seen: list[list[str]] = []

    def run(cmd: list[str]) -> str:
        seen.append(cmd)
        return "Jesses-Mac-Studio\n" if cmd[:3] == ["scutil", "--get", "LocalHostName"] else ""

    assert ha.local_host_name(run=run, platform="darwin") == "Jesses-Mac-Studio"
    assert seen and seen[0] == ["scutil", "--get", "LocalHostName"]
    out = ha.describe(env={}, socket_factory=factory(FakeSocket("10.0.0.7")), run=run, platform="darwin")
    assert out["host_name"] == "Jesses-Mac-Studio.local:8765"


def test_the_network_name_falls_back_to_the_host_name_off_a_mac_or_when_scutil_fails() -> None:
    def broken(_c: list[str]) -> str:
        raise OSError("no scutil")

    assert ha.local_host_name(run=broken, platform="darwin", fallback="kitchen-pc") == "kitchen-pc"
    assert ha.local_host_name(run=lambda _c: "ignored", platform="linux", fallback="kitchen-pc") == "kitchen-pc"
