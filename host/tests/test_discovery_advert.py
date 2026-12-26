"""The host advertises itself on the home network (discovery_advert.py): service ``_maipai-stackchan._tcp.local.`` on the voice-server port, TXT ``v=1`` and ``path=/``,
LAN interfaces only, started with the host, stopped on exit, never fatal. The zeroconf module is faked, so no packet is sent."""

from __future__ import annotations

import logging
import socket
import types
from pathlib import Path
from typing import Any

import pytest

from maipai_body import config as config_mod
from maipai_body import discovery_advert as da


class FakeZeroconf:
    instances: list[FakeZeroconf] = []
    fail_register = False

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs, self.registered, self.unregistered, self.closed = kwargs, [], [], False
        FakeZeroconf.instances.append(self)

    def register_service(self, info: Any, **_: Any) -> None:
        if FakeZeroconf.fail_register:
            raise OSError("Address already in use")
        self.registered.append(info)

    def unregister_service(self, info: Any) -> None:
        self.unregistered.append(info)

    def close(self) -> None:
        self.closed = True


class FakeInfo:
    def __init__(self, type_: str, name: str, **kwargs: Any) -> None:
        self.type, self.name, self.kwargs = type_, name, kwargs


def fake_module() -> Any:
    FakeZeroconf.instances, FakeZeroconf.fail_register = [], False
    return types.SimpleNamespace(Zeroconf=FakeZeroconf, ServiceInfo=FakeInfo, IPVersion=types.SimpleNamespace(V4Only="v4"))


def advert(port: int = 8765, host: str = "0.0.0.0", **kw: Any) -> da.Advertiser:
    return da.Advertiser(port, bind_host=host, hostname=kw.pop("hostname", "kitchen-pc"), addresses=kw.pop("addresses", ["192.168.1.20"]), zeroconf_module=fake_module(), **kw)


def test_the_service_shape_is_the_one_the_firmware_will_query() -> None:
    assert da.SERVICE_TYPE == "_maipai-stackchan._tcp.local." and da.TXT == {"v": "1", "path": "/"}


def test_start_registers_the_right_name_port_type_and_txt() -> None:
    a = advert()
    assert a.start(block=True) is True
    zc = FakeZeroconf.instances[0]
    (info, new_label) = zc.registered  # the old label first, the compliant one next to it
    assert info.type == "_maipai-stackchan._tcp.local." and info.name == "kitchen-pc._maipai-stackchan._tcp.local."
    assert info.kwargs["port"] == 8765 and info.kwargs["properties"] == {"v": "1", "path": "/"}
    assert info.kwargs["addresses"] == [socket.inet_aton("192.168.1.20")] and info.kwargs["server"] == "kitchen-pc.local."


def test_it_uses_the_configured_port() -> None:
    a = advert(port=9001)
    a.start(block=True)
    assert FakeZeroconf.instances[0].registered[0].kwargs["port"] == 9001


def test_only_the_lan_interfaces_are_used_never_loopback_or_every_interface() -> None:
    a = advert(addresses=["192.168.1.20", "127.0.0.1", "169.254.1.1", "100.101.102.103", "10.0.0.5"])
    a.start(block=True)
    zc = FakeZeroconf.instances[0]
    assert zc.kwargs["interfaces"] == ["192.168.1.20", "10.0.0.5"] and zc.kwargs["ip_version"] == "v4"
    assert zc.registered[0].kwargs["addresses"] == [socket.inet_aton("192.168.1.20"), socket.inet_aton("10.0.0.5")]


def test_a_host_that_listens_on_one_address_advertises_only_that_address() -> None:
    a = advert(host="10.0.0.5", addresses=["192.168.1.20", "10.0.0.5"])
    a.start(block=True)
    assert FakeZeroconf.instances[0].kwargs["interfaces"] == ["10.0.0.5"]


def test_a_host_that_listens_on_loopback_only_does_not_advertise_and_says_why(caplog: pytest.LogCaptureFixture) -> None:
    a = advert(host="127.0.0.1")
    with caplog.at_level(logging.INFO, logger="maipai_bot_host.lan_advert"):  # the shared module logs the line
        assert a.start(block=True) is False
    assert not FakeZeroconf.instances
    lines = [r.getMessage() for r in caplog.records]
    assert len(lines) == 1 and "127.0.0.1 only" in lines[0] and "0.0.0.0" in lines[0]


def test_no_lan_address_means_no_advert_and_one_plain_line(caplog: pytest.LogCaptureFixture) -> None:
    a = advert(addresses=["127.0.0.1"])
    with caplog.at_level(logging.INFO, logger="maipai_bot_host.lan_advert"):
        assert a.start(block=True) is False
    assert not FakeZeroconf.instances and len(caplog.records) == 1
    assert "no home network address" in caplog.records[0].getMessage()


def test_stop_unregisters_and_closes() -> None:
    a = advert()
    a.start(block=True)
    a.stop()
    zc = FakeZeroconf.instances[0]
    assert zc.unregistered == zc.registered and zc.closed
    a.stop()  # a second stop is harmless
    assert len(zc.unregistered) == 2


def test_stop_without_start_is_harmless() -> None:
    advert().stop()


def test_a_failed_register_is_not_fatal_logs_one_plain_line_and_closes(caplog: pytest.LogCaptureFixture) -> None:
    a = advert()
    FakeZeroconf.fail_register = True
    with caplog.at_level(logging.WARNING, logger="maipai_body.discovery_advert"):
        assert a.start(block=True) is False
    lines = [r.getMessage() for r in caplog.records]
    assert len(lines) == 1 and "turn the advertisement off" in lines[0] and "Address already in use" in lines[0]
    assert FakeZeroconf.instances[0].closed
    a.stop()


def test_a_missing_zeroconf_module_is_not_fatal(caplog: pytest.LogCaptureFixture) -> None:
    a = da.Advertiser(8765, bind_host="0.0.0.0", hostname="kitchen-pc", addresses=["192.168.1.20"], zeroconf_module=None, loader=lambda: (_ for _ in ()).throw(ImportError("no zeroconf")))
    with caplog.at_level(logging.WARNING, logger="maipai_body.discovery_advert"):
        assert a.start(block=True) is False
    assert len(caplog.records) == 1
    a.stop()


def test_a_zeroconf_that_raises_on_close_still_stops_quietly() -> None:
    a = advert()
    a.start(block=True)
    zc = FakeZeroconf.instances[0]
    zc.close = lambda: (_ for _ in ()).throw(RuntimeError("loop gone"))  # type: ignore[method-assign]
    a.stop()


def test_the_background_start_does_not_block_the_caller() -> None:
    gate = []

    class Slow(FakeZeroconf):
        def register_service(self, info: Any, **_: Any) -> None:
            gate.append("registering")  # a real register waits for the probe; the host must not wait with it

    module = fake_module()
    module.Zeroconf = Slow
    a = da.Advertiser(8765, bind_host="0.0.0.0", hostname="kitchen-pc", addresses=["192.168.1.20"], zeroconf_module=module)
    a.start()
    a.wait(5)
    assert gate == ["registering", "registering"]  # both labels
    a.stop()


def test_instance_name_is_a_valid_dns_label_for_an_odd_host_name() -> None:
    assert da.instance_name("Kitchen PC.local") == "Kitchen PC._maipai-stackchan._tcp.local."
    assert da.instance_name("") == "stackchan-host._maipai-stackchan._tcp.local."
    assert da.instance_name("a" * 80).split("._")[0] == "a" * 63


def test_the_config_default_is_on_and_it_can_be_turned_off(tmp_path: Path) -> None:
    assert config_mod.RobotConfig().discovery.advertise is True
    path = tmp_path / "robot.toml"
    path.write_text("[discovery]\nadvertise = false\n", encoding="utf-8")
    assert config_mod.load_config(path).discovery.advertise is False


def test_the_example_config_and_the_justification_table_carry_the_row() -> None:
    root = Path(__file__).resolve().parents[1]
    assert "[discovery]" in (root / "robot.example.toml").read_text(encoding="utf-8")
    assert "`discovery.advertise`" in (root.parent / "docs" / "dev" / "settings-justification.md").read_text(encoding="utf-8")


def test_start_from_config_honors_the_switch() -> None:
    off = da.start_from_config(False, "0.0.0.0", 8765, zeroconf_module=fake_module())
    assert off is None and not FakeZeroconf.instances
    on = da.start_from_config(True, "0.0.0.0", 8765, hostname="kitchen-pc", addresses=["192.168.1.20"], zeroconf_module=fake_module())
    assert on is not None
    on.wait(5)
    on.stop()


def test_the_real_service_info_accepts_the_shape() -> None:
    zeroconf = pytest.importorskip("zeroconf")
    info = zeroconf.ServiceInfo(da.SERVICE_TYPE, da.instance_name("kitchen-pc"), port=8765, properties=da.TXT, addresses=[socket.inet_aton("192.168.1.20")], server="kitchen-pc.local.")
    assert info.port == 8765 and info.properties == {b"v": b"1", b"path": b"/"} and info.parsed_addresses() == ["192.168.1.20"]


def test_the_real_zeroconf_accepts_the_service_name_the_robot_asks_for():
    """The name is 16 characters; zeroconf's strict check allows 15. The host registers it with strict=False, or no robot can ever find it by itself."""
    import inspect


    from maipai_bot_host import lan_advert

    assert "strict=False" in inspect.getsource(lan_advert)
    from zeroconf import ServiceInfo, Zeroconf

    zc = Zeroconf(interfaces=["127.0.0.1"])
    try:
        info = ServiceInfo("_maipai-stackchan._tcp.local.", "t._maipai-stackchan._tcp.local.", port=8765, addresses=[bytes([127, 0, 0, 1])], properties={"v": "1"})
        zc.register_service(info, strict=False)
    finally:
        zc.close()


def test_the_compliant_label_is_advertised_next_to_the_old_one_and_both_are_taken_down():

    from maipai_body import discovery_advert as da

    assert da.SERVICE_TYPE_NEW == "_maipai-sc._tcp.local." and len(da.SERVICE_TYPE_NEW.split(".")[0]) - 1 <= 15
    assert da.Advertiser(8765)._types == (da.SERVICE_TYPE, da.SERVICE_TYPE_NEW)
