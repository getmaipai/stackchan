# Placement: host (StackChan's part of the shared Time page: the robot's own clock, through the unit tools)
"""What only StackChan adds to the shared Time page (commons ``maipai_bot_host.time_page``).

The shared page owns the source rule, the server list and the Test button. This module reads and changes the robot's own clock: the source and the zone are the
unit's ``self.time.*`` and clock tools, reached through ``unit_extras`` (``time_view``, ``save_time_source``, ``save_zone``). A robot that is not paired with this computer
is refused with a plain sentence; a robot that cannot be asked gives the extras' own sentence."""

from __future__ import annotations

from typing import Any

from maipai_bot_host import time_page

_FIELDS = ("source", "state", "line")


def _backend() -> Any:
    from maipai_body.settings_hooks import backend

    return backend()


def _unit(backend: Any, unit: str) -> str:
    """The picked robot; a bot with one paired robot may be asked with none picked. A robot that is not paired is refused."""
    devices = backend.devices()
    if unit in devices:
        return unit
    if not unit and len(devices) == 1:
        return next(iter(devices))
    raise time_page.Refused("That robot is not paired with this computer. Pick a robot from the list and try again.")


def read(unit: str) -> dict[str, Any]:
    backend = _backend()
    try:
        unit = _unit(backend, unit)
    except time_page.Refused:
        return {"supported": False, "state": "offline", "line": "No robot is paired yet. Pair a robot, then come back here."}
    view = backend.extras.time_view(unit)
    zone = backend.extras.clock_view(unit)
    return {
        **{key: view.get(key) for key in _FIELDS},
        "supported": view.get("supported") is True,
        "zone": {"id": zone.get("zone"), "zones": zone.get("zones")},
    }


def _run(call: Any, unit: str, value: str) -> dict[str, Any]:
    from maipai_body.unit_extras import ExtrasError

    backend = _backend()
    try:
        reply = call(backend.extras, _unit(backend, unit), value)
    except ExtrasError as error:
        raise time_page.Refused(str(error)) from None
    return {"pushed": reply.get("pushed") is True, "message": reply.get("message") or ""}


def save_source(unit: str, source: str) -> dict[str, Any]:
    return _run(lambda extras, u, v: extras.save_time_source(u, v), unit, source)


def save_zone(unit: str, zone: str) -> dict[str, Any]:
    return _run(lambda extras, u, v: extras.save_zone(u, v), unit, zone)
