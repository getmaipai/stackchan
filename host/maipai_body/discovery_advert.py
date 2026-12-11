# Placement: host (the mDNS advertisement of the voice server on the home network)
"""The host tells the home network where the robot link is: service ``_maipai-stackchan._tcp.local.`` on the voice-server port (8765, or ``MAIPAI_XIAOZHI_PORT``).

The record shape, which the firmware track reads (docs/design/host-discovery.md): service type ``_maipai-stackchan._tcp.local.``, the port of the xiaozhi websocket, the
instance name ``<host name>._maipai-stackchan._tcp.local.``, TXT ``v=1`` (record shape version) and ``path=/`` (the websocket path). The robot does not query for it yet;
today the robot learns this computer only from the Home address field of its setup page.

It is sent only on the LAN interfaces (the private IPv4 addresses of this computer, never loopback, link-local or Tailscale), so the multicast stays on the home network.
It starts with the host, stops with it, and never stops the host: a failure logs one plain line. ``robot.toml`` ``[discovery] advertise = false`` turns it off. A host that
listens on the loopback address only does not advertise, because a robot could not reach it. zeroconf registers with a probe that takes a moment, so the start runs in
its own thread. Nothing here imports Home code."""

from __future__ import annotations

import ipaddress
import logging
import re
import socket
import threading
from collections.abc import Callable, Sequence
from typing import Any

logger = logging.getLogger("maipai_body.discovery_advert")

SERVICE_TYPE = "_maipai-stackchan._tcp.local."  # the label the shipped robots ask for (16 characters: over RFC 6763's 15; kept for one release)
SERVICE_TYPE_NEW = "_maipai-sc._tcp.local."  # the compliant label (firmware 2026-11-20): the next firmware asks for this first and the old one as the fallback
TXT = {"v": "1", "path": "/"}
_LAN = tuple(ipaddress.ip_network(n) for n in ("192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12"))
_ANY = {"", "0.0.0.0", "::"}


def _label(hostname: str | None) -> str:
    """The first label of the host name as a DNS label: letters, digits, spaces and hyphens, at most 63 characters; ``stackchan-host`` when nothing is left."""
    first = (hostname or "").strip().split(".")[0]
    first = re.sub(r"[^A-Za-z0-9 -]", "", first).strip()
    return first[:63] or "stackchan-host"


def instance_name(hostname: str | None) -> str:
    return f"{_label(hostname)}.{SERVICE_TYPE}"


def _lan_only(addresses: Sequence[str]) -> list[str]:
    out: list[str] = []
    for text in addresses:
        try:
            ip = ipaddress.IPv4Address(text)
        except ValueError:
            continue
        if any(ip in net for net in _LAN) and text not in out:
            out.append(text)
    return out


def _is_loopback(host: str) -> bool:
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class Advertiser:
    """Registers the service and takes it down again. ``start`` and ``stop`` never raise."""

    def __init__(
        self,
        port: int,
        *,
        bind_host: str = "0.0.0.0",
        hostname: str | None = None,
        addresses: Sequence[str] | None = None,
        zeroconf_module: Any = None,
        loader: Callable[[], Any] | None = None,
    ) -> None:
        self.port, self.bind_host, self._hostname, self._addresses = port, bind_host, hostname, addresses
        self._module, self._loader = zeroconf_module, loader
        self._zc: Any = None
        self._info: Any = None
        self._extra: list[Any] = []  # the same record under the compliant label
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._result = False

    def start(self, block: bool = False) -> bool:
        """Begin advertising. ``block=False`` (the host) returns at once and registers in a thread; ``block=True`` waits and returns whether the service is registered."""
        try:
            plan = self._plan()
        except Exception as error:  # the advert is a convenience: nothing here may stop the host
            self._say_failed(error)
            return False
        if plan is None:
            return False
        if block:
            self._register(*plan)
            return self._result
        self._thread = threading.Thread(target=self._register, args=plan, name="discovery-advert", daemon=True)
        self._thread.start()
        return True

    def wait(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    def stop(self) -> None:
        """Take the service down and close the sockets. Safe to call twice, or without a start."""
        self.wait(5)
        with self._lock:
            zc, info, extra, self._zc, self._info, self._extra = self._zc, self._info, list(self._extra), None, None, []
        if zc is None:
            return
        for step, args in tuple((zc.unregister_service, (one,)) for one in (info, *extra)) + ((zc.close, ()),):
            try:
                step(*args)
            except Exception:
                logger.debug("The network advertisement did not close cleanly.", exc_info=True)

    def _plan(self) -> tuple[list[str], str] | None:
        host = self.bind_host.strip()
        if _is_loopback(host):
            logger.info("The host listens on %s only, so robots cannot find it on the network. Set MAIPAI_XIAOZHI_HOST to 0.0.0.0 to let robots connect, then restart.", host)
            return None
        if self._addresses is None:
            from maipai_body import host_address

            self._addresses = host_address.lan_ipv4s()
        lan = _lan_only(self._addresses)
        if host not in _ANY and host in lan:
            lan = [host]
        if not lan:
            logger.info("This computer has no home network address, so the network advertisement is off. Connect it to your home network and restart the host.")
            return None
        name = self._hostname
        if name is None:
            try:
                name = socket.gethostname()
            except OSError:
                name = ""
        return lan, name

    def _register(self, interfaces: list[str], hostname: str) -> None:
        zc = None
        try:
            module = self._module
            if module is None:
                module = self._loader() if self._loader else _load_zeroconf()
            zc = module.Zeroconf(interfaces=interfaces, ip_version=module.IPVersion.V4Only)
            info = module.ServiceInfo(
                SERVICE_TYPE,
                instance_name(hostname),
                port=self.port,
                properties=dict(TXT),
                addresses=[socket.inet_aton(a) for a in interfaces],
                server=f"{_label(hostname).replace(' ', '-')}.local.",
            )
            zc.register_service(info, strict=False)  # the service name is 16 characters, one over the 15 the strict check allows; the robot asks for exactly this name (host-find.md)
            extra: list[Any] = []
            try:  # the compliant label next to the old one: a robot that asks for either finds the host
                second = module.ServiceInfo(SERVICE_TYPE_NEW, f"{_label(hostname)}.{SERVICE_TYPE_NEW}", port=self.port, properties=dict(TXT),
                                            addresses=[socket.inet_aton(a) for a in interfaces], server=f"{_label(hostname).replace(' ', '-')}.local.")
                zc.register_service(second)
                extra.append(second)
            except Exception:
                logger.debug("The compliant service label did not register.", exc_info=True)
        except Exception as error:
            if zc is not None:
                try:
                    zc.close()
                except Exception:
                    logger.debug("The network advertisement did not close cleanly.", exc_info=True)
            self._say_failed(error)
            return
        with self._lock:
            self._zc, self._info, self._extra, self._result = zc, info, extra, True
        logger.info("Robots can find this computer on the home network as %s on port %s.", info.name if hasattr(info, "name") else SERVICE_TYPE, self.port)

    @staticmethod
    def _say_failed(error: Exception) -> None:
        logger.warning("Robots cannot find this computer by itself: the network advertisement did not start (%s). Type this computer's address on the robot's setup page, or set advertise = false under [discovery] in robot.toml to stop this message.", error)


def _load_zeroconf() -> Any:
    import zeroconf

    return zeroconf


def start_from_config(enabled: bool, bind_host: str, port: int, **kw: Any) -> Advertiser | None:
    """What the host calls at start: None when ``[discovery] advertise`` is off, else a started Advertiser (the caller calls ``stop`` on exit)."""
    if not enabled:
        return None
    advert = Advertiser(port, bind_host=bind_host, **kw)
    advert.start()
    return advert
