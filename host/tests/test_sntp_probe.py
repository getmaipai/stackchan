# ruff: noqa: E501
"""The host-side SNTP test of a time server (sntp_probe.py): the server name rule and a real UDP exchange with a fake server on this computer."""

from __future__ import annotations

import socket
import struct
import threading
import time

import pytest

from maipai_body import sntp_probe as sp


class FakeServer:
    """A one-shot UDP time server on 127.0.0.1. ``shift`` seconds are added to the time it reports; ``mode`` picks what it does with a request."""

    def __init__(self, shift: float = 0.0, mode: str = "ok") -> None:
        self.shift, self.mode = shift, mode
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.settimeout(5)
        self.port = self.sock.getsockname()[1]
        self.seen: list[bytes] = []
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self) -> None:
        try:
            data, addr = self.sock.recvfrom(512)
        except OSError:
            return
        self.seen.append(data)
        if self.mode == "silent":
            return
        now = time.time() + self.shift
        stamp = struct.pack("!II", int(now) + sp.NTP_EPOCH_OFFSET, int((now % 1) * 2**32))
        mode = 3 if self.mode == "wrong_mode" else 4
        stratum = 0 if self.mode == "kiss" else 2
        reply = bytearray(48)
        reply[0] = (0 << 6) | (4 << 3) | mode
        reply[1] = stratum
        reply[24:32] = data[40:48] if self.mode != "stray" else b"\x00" * 8  # the originate field echoes the request's transmit time
        reply[32:40] = stamp
        reply[40:48] = stamp
        self.sock.sendto(bytes(reply if self.mode != "short" else reply[:20]), addr)

    def close(self) -> None:
        self.sock.close()


@pytest.fixture
def fake():
    made: list[FakeServer] = []

    def make(**kwargs) -> FakeServer:
        server = FakeServer(**kwargs)
        made.append(server)
        return server

    yield make
    for server in made:
        server.close()


@pytest.mark.parametrize("name", ["pool.ntp.org", "time.google.com", "TIME.Apple.COM", "my-server", "a", "192.0.2.10", "ntp1.example-site.net", "x" * 63])
def test_a_good_name_or_address_is_kept_as_typed(name: str) -> None:
    assert sp.check_source(name) == name


def test_host_in_any_case_means_this_computer_and_is_written_in_lower_case() -> None:
    for text in ("host", "HOST", "Host"):
        assert sp.check_source(text) == "host"
    assert sp.check_source("  time.google.com  ") == "time.google.com"  # spaces around the text are not part of the name


@pytest.mark.parametrize("name", ["time.example.com/x", "has space.com", "a_b.com", "-bad.com", "bad-.com", "two..dots", ".lead", "trail.", "http://time.google.com", "999.1.1.1", "1.2.3", "1.2.3.4.5", "fe80::1", "caf\u00e9.com", "a,b"])
def test_a_bad_name_gets_the_plain_error(name: str) -> None:
    with pytest.raises(sp.SourceError) as caught:
        sp.check_source(name)
    assert caught.value.code == "bad"


def test_empty_and_too_long_have_their_own_codes() -> None:
    with pytest.raises(sp.SourceError) as caught:
        sp.check_source("   ")
    assert caught.value.code == "empty"
    with pytest.raises(sp.SourceError) as caught:
        sp.check_source("x" * 64)
    assert caught.value.code == "too_long"
    with pytest.raises(sp.SourceError) as caught:
        sp.check_source(None)  # type: ignore[arg-type]
    assert caught.value.code == "empty"


def test_the_popular_list_has_six_servers_that_all_pass_the_rule_with_plain_titles() -> None:
    addresses = [a for a, _ in sp.POPULAR]
    assert addresses == ["pool.ntp.org", "time.cloudflare.com", "time.google.com", "time.apple.com", "time.nist.gov", "time.windows.com"]
    for address, title in sp.POPULAR:
        assert sp.check_source(address) == address and title and "\u2014" not in title


def test_the_query_is_a_48_byte_client_packet_version_4() -> None:
    packet = sp.build_request(1_700_000_000.25)
    assert len(packet) == 48 and packet[0] == 0x23
    seconds, fraction = struct.unpack("!II", packet[40:48])
    assert seconds == 1_700_000_000 + sp.NTP_EPOCH_OFFSET and abs(fraction / 2**32 - 0.25) < 1e-6


def test_a_server_that_is_ahead_gives_a_positive_offset(fake) -> None:
    server = fake(shift=0.5)
    result = sp.probe("127.0.0.1", port=server.port, timeout=3)
    assert result["ok"] is True and result["server"] == "127.0.0.1"
    assert 350 <= result["offset_ms"] <= 650, result  # the server says half a second later than this computer
    assert len(server.seen) == 1 and server.seen[0][0] == 0x23


def test_a_server_that_is_behind_gives_a_negative_offset(fake) -> None:
    server = fake(shift=-0.25)
    result = sp.probe("127.0.0.1", port=server.port, timeout=3)
    assert result["ok"] is True and -400 <= result["offset_ms"] <= -100, result


def test_an_exact_server_is_near_zero(fake) -> None:
    server = fake(shift=0.0)
    result = sp.probe("127.0.0.1", port=server.port, timeout=3)
    assert result["ok"] is True and abs(result["offset_ms"]) < 150, result


def test_no_answer_is_reported_after_the_timeout_not_after_a_hang(fake) -> None:
    server = fake(mode="silent")
    started = time.monotonic()
    result = sp.probe("127.0.0.1", port=server.port, timeout=0.5)
    assert result == {"ok": False, "error": "no_answer", "server": "127.0.0.1"}
    assert time.monotonic() - started < 3


@pytest.mark.parametrize("mode", ["short", "wrong_mode", "kiss", "stray"])
def test_an_answer_that_is_not_a_time_is_refused(fake, mode: str) -> None:
    server = fake(mode=mode)
    result = sp.probe("127.0.0.1", port=server.port, timeout=2)
    assert result["ok"] is False and result["error"] == "bad_reply", (mode, result)


def test_a_name_that_does_not_resolve_says_not_found() -> None:
    result = sp.probe("no-such-host.invalid", port=123, timeout=2)
    assert result["ok"] is False and result["error"] in {"not_found", "no_answer"}, result


def test_a_bad_name_is_refused_before_any_packet_is_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_a, **_k):
        raise AssertionError("a socket was opened for a bad name")

    monkeypatch.setattr(sp.socket, "socket", boom)
    monkeypatch.setattr(sp.socket, "getaddrinfo", boom)
    with pytest.raises(sp.SourceError):
        sp.probe("not a name!", timeout=1)


def test_a_private_address_is_tested_like_any_other(fake) -> None:
    server = fake(shift=0.0)
    assert sp.probe("127.0.0.1", port=server.port, timeout=3)["ok"] is True  # the person asked for this address: no refusal for a private network
