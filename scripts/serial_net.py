"""A serial port that is a network address: rfc2217:// or socket:// (a small always-on computer next to the robot shares its USB port).
Intent: one definition of what counts as a network port, shared by fw-serial.py and fw-coredump.py (host/scripts/stackchan_flash_nonvs.py keeps its own copy of
the two-line test because it lives in another folder). Stage 4 step 29. Bootloader and partition table writes never go over the network."""

from __future__ import annotations

import re

NETWORK_SCHEMES = ("rfc2217://", "socket://")
_ADDRESS = re.compile(r"^(rfc2217|socket)://[A-Za-z0-9._\-\[\]:]+:[0-9]{1,5}(\?[A-Za-z0-9_=&.\-]*)?$")


def is_network_port(port: str) -> bool:
    return port.startswith(NETWORK_SCHEMES)


def check_port(port: str) -> str:
    """The port as given when it is a device path or a well-formed network address; a plain sentence error otherwise."""
    if is_network_port(port) and not _ADDRESS.match(port):
        raise ValueError(
            f"'{port}' is not a serial port address. Write it as rfc2217://HOST:PORT or socket://HOST:PORT, for example rfc2217://192.0.2.10:2217."
        )
    return port
