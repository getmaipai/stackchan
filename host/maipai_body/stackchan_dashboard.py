"""What StackChan adds to the shared dashboard server (``maipai_bot_host.dashboard``): its pairing routes and page, its page files, its settings
prefixes and how the command line launcher builds its body.

Registered in ``maipai_body/__init__.py`` with ``seams.set_dashboard_hooks``. Nothing heavy is imported here when the module loads.
"""

from __future__ import annotations

import argparse
from http import HTTPStatus
from pathlib import Path
from typing import Any

from maipai_bot_host.dashboard.hooks import DashboardBody, DashboardHooks

STATIC_DIR = Path(__file__).resolve().parent / "static"
PAIRING_PAGE = "/pairing"


def _store(handler: Any) -> Any:
    return handler.server.extras["pairing_store"]


def get_route(handler: Any, path: str) -> bool:
    """The root goes to the shared Home (one left column on every page); then the pairing answers of the old server: the code address says to POST, the pending list and the page."""
    if path == "/":
        handler.send_response(HTTPStatus.FOUND)
        handler.send_header("Location", "/settings/home")
        handler.send_header("Content-Length", "0")
        handler.end_headers()
        return True
    if path == "/api/stackchan/pairings/code":
        handler._error(
            HTTPStatus.METHOD_NOT_ALLOWED,
            "Start pairing with a POST from this computer, or run `stackchan pair`.",
        )
        return True
    if path == "/api/stackchan/pairings/pending":
        if not handler._local_admin():
            handler._error(
                HTTPStatus.FORBIDDEN,
                "Pairing requests are available only from this computer. Open the bot dashboard locally.",
            )
            return True
        handler._json(
            HTTPStatus.OK,
            [
                {"device_id": item.device_id, "client_id": item.client_id, "requested_at": item.requested_at}
                for item in _store(handler).pending()
            ],
        )
        return True
    if path == PAIRING_PAGE:
        handler._send(HTTPStatus.OK, pairing_page(), "text/html; charset=utf-8")
        return True
    return False


def post_route(handler: Any, path: str, body: dict[str, Any]) -> bool:
    """The pairing POSTs: a code, a redeem, and approve, refuse and revoke (this computer only)."""
    store = _store(handler)
    if path == "/api/stackchan/pairings/code":
        if not handler._local_admin():
            handler._error(HTTPStatus.FORBIDDEN, "Open this page on the host computer to start pairing.")
            return True
        handler._json(HTTPStatus.OK, {"code": store.create_pair_code()})
        return True
    if path == "/api/stackchan/pairings/redeem":
        token = store.redeem_pair_code(
            str(body.get("device_id", "")),
            str(body.get("client_id", "")),
            str(body.get("code", "")),
            source=str(handler.client_address[0]),
        )
        if token is None:
            handler._error(
                HTTPStatus.FORBIDDEN,
                "Pairing code is invalid, expired, used, or rate limited. Get a new code and retry.",
            )
            return True
        handler._json(HTTPStatus.OK, {"token": token})
        return True
    if path not in {
        "/api/stackchan/pairings/approve",
        "/api/stackchan/pairings/refuse",
        "/api/stackchan/pairings/revoke",
    }:
        return False
    if not handler._local_admin():
        handler._error(
            HTTPStatus.FORBIDDEN,
            "Pairing changes are available only from this computer. Open the bot dashboard locally.",
        )
        return True
    device_id = body.get("device_id")
    if not isinstance(device_id, str) or not device_id:
        handler._error(
            HTTPStatus.BAD_REQUEST,
            "A device_id is required. Copy the Device-Id from the pending pairing list and retry.",
        )
        return True
    if path.endswith("/approve"):
        client_id = body.get("client_id")
        if not isinstance(client_id, str) or not client_id:
            handler._error(
                HTTPStatus.BAD_REQUEST,
                "A client_id is required. Copy the Client-Id for this Device-Id from the pending pairing list, then retry.",
            )
            return True
        try:
            token_file = store.approve_to_file(device_id, client_id)
        except KeyError as error:
            handler._error(HTTPStatus.NOT_FOUND, str(error))
            return True
        except OSError:
            handler._error(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                "The private token file could not be saved. Check the Bot data directory permissions, "
                "then have the device reconnect and approve it again.",
            )
            return True
        handler._json(HTTPStatus.OK, {"device_id": device_id, "client_id": client_id, "token_file": str(token_file)})
        return True
    if path.endswith("/refuse"):
        client_id = body.get("client_id")
        if not isinstance(client_id, str) or not client_id:
            handler._error(HTTPStatus.BAD_REQUEST, "A client_id is required.")
            return True
        with store._lock:
            with store._file_lock():
                store._refresh()
                removed = store._pending.pop((device_id, client_id), None) is not None
                store._save()
        if not removed:
            handler._error(HTTPStatus.NOT_FOUND, "No matching pending request.")
            return True
        handler._json(HTTPStatus.OK, {"device_id": device_id, "client_id": client_id, "refused": True})
        return True
    handler._json(HTTPStatus.OK, {"device_id": device_id, "revoked": store.revoke(device_id)})
    return True


def pairing_page() -> bytes:
    page = [
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width'>",
        "<title>StackChan pairing</title><style>table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:6px 8px}</style></head>",
        "<body><main><h1>StackChan pairing</h1>",
        "<p>Requests from this computer only. Approval saves a private token file.</p>",
        "<table><thead><tr><th>Device-Id</th><th>Client-Id</th><th>First seen</th>",
        "<th>Action</th></tr></thead><tbody id='rows'></tbody></table>",
        "<p id='status' role='status'></p><script>",
        "async function load(){",
        "const r=await fetch('/api/stackchan/pairings/pending');",
        "if(!r.ok){document.querySelector('#status').textContent=",
        "'Open this page on the Bot computer.';return}",
        "const rows=await r.json(),body=document.querySelector('#rows');",
        "body.replaceChildren();for(const item of rows){",
        "const tr=document.createElement('tr');",
        "for(const value of [item.device_id,item.client_id,",
        "new Date(item.requested_at*1000).toLocaleString()]){",
        "const td=document.createElement('td');td.textContent=value;tr.append(td)}",
        "const td=document.createElement('td');",
        "for(const [label,action] of [['Approve','approve'],['Refuse','refuse']]){",
        "const b=document.createElement('button');b.textContent=label;",
        "b.onclick=async()=>{const response=await fetch(",
        "'/api/stackchan/pairings/'+action,{method:'POST',",
        "headers:{'Content-Type':'application/json'},",
        "body:JSON.stringify({device_id:item.device_id,client_id:item.client_id})});",
        "const data=await response.json();",
        "document.querySelector('#status').textContent=response.ok?",
        "(action==='approve'?'Approved. Private token file: '+data.token_file:",
        "'Request refused.'):data.error;load()};td.append(b)}",
        "tr.append(td);body.append(tr)}}load();setInterval(load,3000);",
        "</script></main></body></html>",
    ]
    from maipai_bot_host import dashboard_shell

    return dashboard_shell.apply("\n".join(page), "settings").encode()  # the one left column, search and phone bar, like every page


def left_top_html() -> str:
    """The robot picker above the search field on every page the shared shell draws (``seams.set_left_top``): the paired robots, nothing for
    one robot or none. The settings page draws its own richer selector over this one (``settings_ui_p_leftcol``); both keep the choice in
    ``sessionStorage['unit']``."""
    try:
        from maipai_bot_host.shell_style import unit_picker_html

        from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore

        devices = PairingStore().paired_devices()
        units = [{"id": did, "name": str(rec.get("name") or f"StackChan {did[-5:]}")} for did, rec in sorted(devices.items())]
        return unit_picker_html(units, label="Robot")
    except Exception:  # a pairing file that cannot be read must not break a page; the page simply has no picker
        return ""


def make_extras() -> dict[str, Any]:
    from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore

    return {"pairing_store": PairingStore()}


def make_settings(extras: dict[str, Any]) -> Any:
    from maipai_body.settings_page import SettingsBackend

    return SettingsBackend(devices=extras["pairing_store"].paired_devices)


def body_factory(args: argparse.Namespace) -> DashboardBody:
    """The command line launcher's body: the Reachy profile (the fake replay or the daemon client) with this bot's settings page and pairing store."""
    from maipai_body import expression as _expression  # noqa: F401  (registers the expression hooks the engine reads)
    from maipai_body.bodies.reachy_mini.profile import REACHY_MINI_PROFILE as profile
    from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore, default_pairing_path

    if args.fake:
        from maipai_body.bodies.reachy_mini.fake import FakeReachyMiniClient

        client: Any = FakeReachyMiniClient(profile)
    else:
        from maipai_body.bodies.reachy_mini.client import ReachyMiniClient

        client = ReachyMiniClient(profile, host=args.daemon_host, port=args.daemon_port)

    from maipai_body.config import load_config
    from maipai_body.settings_page import SettingsBackend
    from maipai_body.unit_settings import UnitSettingsStore
    from maipai_body.units import LayeredStore

    config = load_config()
    store = PairingStore(default_pairing_path())
    settings = SettingsBackend(
        devices=store.paired_devices,
        store=LayeredStore(UnitSettingsStore(), config.units),
        host_address=f"{args.host}:{args.port}",
        update_source=config.update.source,
        public_key=config.update.trusted_key,
        preset=config.update.preset,
        language=config.home.language,
    )
    return DashboardBody(client=client, profile=profile, settings=settings, extras={"pairing_store": store})


HOOKS = DashboardHooks(
    static_dir=STATIC_DIR,
    settings_prefixes=("/api/stackchan/faces/", "/api/stackchan/unit/", "/api/stackchan/people"),
    nav_links=(("StackChan pairing", PAIRING_PAGE),),
    get_route=get_route,
    post_route=post_route,
    make_extras=make_extras,
    make_settings=make_settings,
    body_factory=body_factory,
)
