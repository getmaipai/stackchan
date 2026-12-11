# ruff: noqa: E501
"""Helpers for the wizard tests: serve the settings stand-in, drive a real browser with keys and clicks, and read what the dialog shows. Placement: host tests."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

from maipai_bot_host.settings_server import SettingsServer
from maipai_body.settings_sim import KITCHEN, build

HOST_ADDR = "100.101.102.103"
DEN_PEER = "100.64.0.7"
KEY = "tskey-auth-FAKETESTKEY0000000000"
ERRORS = "window.__errs=[];addEventListener('error',e=>window.__errs.push(e.message));addEventListener('unhandledrejection',e=>window.__errs.push(String(e.reason)))"

CODES = {"Tab": 9, "Enter": 13, "Escape": 27}


def serve(tmp: Path, **kw: Any) -> tuple[SettingsServer, dict[str, Any], Any]:
    """Two stand-in robots. Defaults: the Kitchen is paired and takes a sealed key, the Den is online, takes one and is not paired (host and unit)."""
    args: dict[str, Any] = {"sealed": True, "link_secure": False, "host_tailnet": lambda: HOST_ADDR, "den_online": True, "den_sealed": True, "den_paired": False, "den_unit_paired": False}
    args.update(kw)
    backend, units = build(tmp, **args)
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    return server, units, backend


def away_url(server: SettingsServer, unit: str = KITCHEN) -> str:
    return f"http://127.0.0.1:{server.port}/settings?unit={unit}#more/network-away"


def press(page: Any, key: str, *, shift: bool = False) -> None:
    """A real key press at the focused element (DevTools input events, so the browser's own Tab order and the page's handlers both run)."""
    code = CODES.get(key, 0)
    mods = 8 if shift else 0
    text = "\r" if key == "Enter" else ""
    page.call("Input.dispatchKeyEvent", type="keyDown" if text else "rawKeyDown", key=key, code=key, windowsVirtualKeyCode=code, modifiers=mods, text=text)
    page.call("Input.dispatchKeyEvent", type="keyUp", key=key, code=key, windowsVirtualKeyCode=code, modifiers=mods)


def phone(page: Any, width: int = 390, height: int = 800) -> None:
    page.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)


def shot(page: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(base64.b64decode(page.call("Page.captureScreenshot", format="png")["data"]))


def errors(page: Any) -> list[str]:
    return page.eval("window.__errs||[]")


def active(page: Any) -> str:
    """A short name of the focused element: its tag, and its text or aria-label."""
    return page.eval("(()=>{const e=document.activeElement;return e?e.tagName+':'+((e.getAttribute('aria-label')||e.textContent||'').trim().slice(0,40)):''})()")


def dlg_text(page: Any) -> str:
    return page.eval("(document.querySelector('dialog[open]')||{innerText:''}).innerText")


def has_dialog(page: Any) -> bool:
    return bool(page.eval("!!document.querySelector('dialog[open]')"))


def click_text(page: Any, text: str, scope: str = "dialog[open]") -> None:
    """Click the visible button in ``scope`` whose label is exactly ``text``."""
    ok = page.eval(f"(()=>{{const b=[...document.querySelectorAll({scope!r}+' button')].find(x=>x.textContent.trim()==={text!r}&&!x.disabled&&x.getClientRects().length);if(!b)return false;b.click();return true}})()")
    assert ok, f"no enabled button {text!r} in {scope}: {dlg_text(page)[:200]!r}"


def step_title(page: Any) -> str:
    return page.eval("(document.querySelector('dialog[open] .wzs')||{textContent:''}).textContent")



class NoUsb:
    """A stand-in install service for page tests that are not about USB: the watch always says nothing is on the cable, so a real port or robot on the computer never changes a test."""

    def handle(self, method: str, rest: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        return (200, {"state": "none"}) if rest == "watch" else (404, {"error": "not found"})
