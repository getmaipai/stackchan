# Placement: host body (route 2 of the install wizard, docs/design/install-wizard.md: another computer installs over USB with ESP Web Tools)
"""``GET /install``: a plain page, outside the dashboard shell, with the ESP Web Tools install button for a computer that has the robot on a USB cable.

- ``/install``: the page. The release is checked first (``updater.load_release``: signature, every hash, chip, slot rule). If the check fails the page says why
  in plain words and shows no install button.
- ``/install/manifest.json``: the ESP Web Tools list (chip family ESP32-S3, each part with a path and an offset), made from the verified release only.
- ``/install/files/<name>``: one image, only for a name in that verified list. The name is matched whole against the list, so a path, a ``..`` or an encoded
  slash never reaches the disk.
- ``/install/vendor/<name>.js``: the ESP Web Tools files (Apache-2.0), served from the download folder (``fetch_assets.download_root()``) and only when the
  file matches its SHA-256 in ``flasher/esp-web-tools.PIN``. They are downloaded, never copied into the repository. Nothing loads from a CDN.
- ``POST /install/fetch`` (``fetch_route``, called by ``settings_page.route_post``): downloads the pinned files once, hash-checked (``fetch_assets``). The page
  offers it as a button when the files are not there; opening the page never downloads anything.

Every route needs a logged-in dashboard (the same login as the settings page). Strings are plain English: this page is static and has no language switch.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import threading
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import quote, unquote

from maipai_body import fetch_assets
from maipai_bot_host import qr
from maipai_body.bodies.stackchan import updater

if TYPE_CHECKING:
    from maipai_body.settings_page import SettingsBackend

PAGE = "/install"
MANIFEST = "/install/manifest.json"
FILES = "/install/files/"
VENDOR = "/install/vendor/"
VENDOR_FOLDER = fetch_assets.FOLDER
HTML = "text/html; charset=utf-8"
JSON = "application/json"
TEXT = "text/plain; charset=utf-8"
BROWSER_LINE = "This works in Chrome and Edge on a computer. Safari and Firefox cannot write to a robot over USB."
NO_FOLDER = (
    "No release folder is set. Put the path of a downloaded, signed release folder in robot.toml under [update] as source, restart the host, "
    "and open this page again."
)
_PLAIN_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
UNFETCHED_LINE = "The installer files are not downloaded yet."
FETCH_BUTTON = "Download the installer files"
FETCH_BUSY = "A download is already running. Wait a moment, then reload this page."
fetch_opener: fetch_assets.Opener | None = None  # tests put a fake network here; None means a real download with urllib
_FETCH_LOCK = threading.Lock()


class InstallRefused(Exception):
    """The release cannot be offered; ``str(error)`` says what went wrong and what to do."""


def vendor_dir() -> Path:
    """Where the downloaded ESP Web Tools files live: ``MAIPAI_DOWNLOAD_DIR/esp-web-tools``, else ``maipai_body/_download/esp-web-tools`` (git-ignored, not packed)."""
    return fetch_assets.download_root() / VENDOR_FOLDER


def _assets() -> tuple[fetch_assets.Pin | None, bool, str]:
    """(pin, files are downloaded and match the pin, plain problem text when the pin cannot be read)."""
    try:
        pin = fetch_assets.load_pin()
    except fetch_assets.FetchError as error:
        return None, False, str(error)
    return pin, fetch_assets.is_complete(pin, vendor_dir()), ""


def fetch_route(backend: SettingsBackend, body: dict, local_admin: object) -> tuple[int, dict]:
    """``POST /install/fetch``: download the pinned files once, with the hash check. The dashboard on this computer only (local administrator)."""
    if local_admin is not True:
        return 403, {"ok": False, "error": "Downloading the installer files is for this computer's dashboard. Open /settings on the host computer, then try again."}
    if not _FETCH_LOCK.acquire(blocking=False):
        return 409, {"ok": False, "error": FETCH_BUSY}
    try:
        result = fetch_assets.fetch(fetch_assets.load_pin(), vendor_dir(), opener=fetch_opener)
    except fetch_assets.FetchError as error:
        return 502, {"ok": False, "error": str(error)}
    finally:
        _FETCH_LOCK.release()
    return 200, {"ok": True, "downloaded": result.downloaded, "skipped": result.skipped}


def _verified(backend: SettingsBackend) -> updater.VerifiedRelease:
    folder = updater.read_source(backend.update_source)
    if folder is None:
        raise InstallRefused(NO_FOLDER)
    try:
        release = updater.load_release(folder, public_key=backend.public_key, preset=backend.preset, lang="en")
    except updater.UpdateRefused as error:
        raise InstallRefused(str(error)) from error
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise InstallRefused(
            f"The release in {folder} could not be read ({type(error).__name__}). Download the release again and put it in that folder."
        ) from error
    for part in release.parts:
        if not _PLAIN_NAME.match(str(part["path"])):
            raise InstallRefused(
                f"The release lists a file name that is not a plain name ({part['path']!r}). Download the release again from the project page."
            )
    return release


def manifest_for(release: updater.VerifiedRelease) -> dict:
    """The ESP Web Tools manifest: only the verified parts, each as a path relative to this manifest and an offset."""
    return {
        "name": "StackChan",
        "version": release.version,
        "builds": [
            {
                "chipFamily": "ESP32-S3",
                "parts": [{"path": f"files/{quote(str(part['path']))}", "offset": int(part["offset"])} for part in release.parts],
            }
        ],
    }


def _json(status: int, payload: object) -> tuple[int, str, bytes]:
    return status, JSON, json.dumps(payload).encode()


def _file(backend: SettingsBackend, name: str) -> tuple[int, str, bytes]:
    try:
        release = _verified(backend)
    except InstallRefused as error:
        return _json(409, {"error": str(error)})
    part = next((p for p in release.parts if p["path"] == name), None)
    if part is None:  # matched whole against the verified list: no path, no ".." and no other file of the folder
        return 404, TEXT, b"That file is not in the release list. Open the list at /install/manifest.json to see the file names."
    try:
        data = (release.folder / part["path"]).read_bytes()
    except OSError:
        return _json(409, {"error": f"{part['path']} could not be read. Download the release again."})
    if len(data) != part["size"] or hashlib.sha256(data).hexdigest() != part["sha256"]:
        return _json(409, {"error": f"{part['path']} does not match the signed list. Download the release again."})
    return 200, "application/octet-stream", data


def _vendor(name: str) -> tuple[int, str, bytes]:
    pin, _, _ = _assets()
    item = next((f for f in pin.files if f.name == name and f.kind == "file"), None) if pin else None
    folder = vendor_dir()
    if item is None or not name.endswith(".js") or not fetch_assets.is_file_ok(item, folder):  # only a pinned file that matches its hash is served
        return 404, TEXT, b"That file is not part of the install page, or the installer files are not downloaded. Open /install."
    return 200, "text/javascript; charset=utf-8", (folder / name).read_bytes()


def route(backend: SettingsBackend, path: str, local_admin: object) -> tuple[int, str, bytes]:
    """(status, content type, body) for a GET under /install. Only a logged-in dashboard may ask."""
    if not local_admin:
        return _json(403, {"error": "The install page is for this computer's dashboard, or a device logged in with the settings token. Open /settings first."})
    if path in (PAGE, PAGE + "/"):
        return 200, HTML, render(backend).encode("utf-8")
    if path == MANIFEST:
        try:
            return _json(200, manifest_for(_verified(backend)))
        except InstallRefused as error:
            return _json(409, {"error": str(error)})
    if path.startswith(FILES):
        return _file(backend, unquote(path[len(FILES) :]))
    if path.startswith(VENDOR):
        return _vendor(unquote(path[len(VENDOR) :]))
    return 404, TEXT, b"There is nothing at that address. Open /install."


_CSS = """
:root{color-scheme:light dark}
body{margin:0;font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;background:#f5f5f7;color:#1d1d1f}
main{max-width:640px;margin:0 auto;padding:24px 16px 48px}
h1{font-size:26px;margin:0 0 12px}h2{font-size:18px;margin:28px 0 8px}
.card{background:#fff;border-radius:14px;padding:16px;box-shadow:0 0 0 1px rgba(0,0,0,.08)}
.browser{font-weight:600}
.bad{background:#fdecea;color:#7a1710;border-radius:12px;padding:12px 14px;margin:12px 0}
.go{font-family:inherit;font-size:17px;font-weight:600;min-height:48px;padding:0 22px;border:0;border-radius:12px;background:#0a6cff;color:#fff;cursor:pointer}
.go:focus-visible,a:focus-visible{outline:3px solid #0a6cff;outline-offset:2px}
.qr{display:inline-block;padding:12px;border-radius:12px;background:#fff;color:#000;line-height:0;box-shadow:0 0 0 1px rgba(0,0,0,.15)}
.qr svg{display:block;width:100%;max-width:220px;height:auto}
.mut{color:#555}a{color:#0a58ca}
@media(prefers-color-scheme:dark){body{background:#111;color:#f2f2f2}.card{background:#1c1c1e;box-shadow:0 0 0 1px rgba(255,255,255,.12)}.mut{color:#aaa}a{color:#6cb0ff}.bad{background:#3b1410;color:#ffd7d2}}
"""


def _address_block(backend: SettingsBackend) -> str:
    info = backend.phone_link() if backend.phone_link else {"lan": False}
    if not info.get("lan"):
        return (
            "<h2>Another device</h2>"
            '<p class="mut">This page opens on this computer only. To open it from a phone or another computer, set lan = true under [settings] '
            "in robot.toml, restart the host, and open this page again.</p>"
        )
    base = f"{info['base']}{PAGE}"
    token = info.get("token")
    link = f"{base}?token={token}" if token else base
    code = ""
    if len(link) <= qr.MAX_TEXT:
        code = qr.svg(link, label="Open this install page on a phone")
    return (
        "<h2>Open this page on another device</h2>"
        f'<p>Scan the code with a phone camera, or type <strong>{html.escape(base)}</strong> on another computer on this network.</p>'
        f'<div class="qr">{code}</div>'
    )


_FETCH_SCRIPT = """
(function(){
var go=document.getElementById("fetch-go"),note=document.getElementById("fetch-status"),bad=document.getElementById("fetch-error");
function fail(text){bad.textContent=text;bad.hidden=false;note.textContent="";go.disabled=false}
go.addEventListener("click",function(){
go.disabled=true;bad.hidden=true;note.textContent="Downloading and checking the files. This takes a few seconds.";
fetch("/install/fetch",{method:"POST",headers:{"Content-Type":"application/json"},body:"{}",credentials:"same-origin"})
.then(function(r){return r.json().then(function(j){return{ok:r.ok,j:j}})})
.then(function(x){if(x.ok&&x.j.ok){location.reload()}else{fail(x.j.error||"The download failed. Check the internet connection, then try again.")}})
.catch(function(){fail("The download could not start. Check that the host is running and the internet connection works, then try again.")});
});
})();
"""


def _download_block(problem: str) -> str:
    """Shown while the installer files are missing or do not match the pin: one plain line and one button. Nothing downloads until the button is pressed."""
    pin_problem = f'<div class="bad" role="alert">{html.escape(problem)}</div>' if problem else ""
    return (
        '<div class="card">'
        f"<p><strong>{UNFETCHED_LINE}</strong> They are the ESP Web Tools install button. The host downloads them once from the internet and checks "
        "every file against a fixed checksum before it uses it. No install button shows until that is done.</p>"
        f'{pin_problem}<button type="button" class="go" id="fetch-go">{FETCH_BUTTON}</button>'
        '<p class="mut" id="fetch-status" role="status"></p>'
        '<div class="bad" role="alert" id="fetch-error" hidden></div></div>'
    )


def render(backend: SettingsBackend) -> str:
    """The page. A failed release check shows the reason and no install button; missing installer files show the download button. Only a verified release
    together with verified installer files shows the install button and loads the component."""
    try:
        release = _verified(backend)
        error = ""
    except InstallRefused as refused:
        release, error = None, str(refused)
    _, ready, problem = _assets()
    body = ["<h1>Put the firmware on your robot</h1>", f'<p class="browser">{html.escape(BROWSER_LINE)}</p>']
    if release is None:
        body.append(
            f'<div class="bad" role="alert"><strong>This release cannot be installed.</strong> {html.escape(error)}'
            " No install button shows until the release passes the check.</div>"
        )
    elif ready:
        body.append(
            f'<p>Version <strong>{html.escape(release.version)}</strong>. The signature and every file passed the check on this host.</p>'
            '<div class="card"><ol>'
            "<li>Plug the robot into this computer with a USB cable that carries data (some cables only charge).</li>"
            "<li>Press Install, then pick the robot in the list of ports. If the list is empty, try another cable or another USB port.</li>"
            "<li>Wait until it says the install is done. Do not unplug the robot before that.</li></ol>"
            '<esp-web-install-button manifest="/install/manifest.json">'
            '<button slot="activate" type="button" class="go">Install</button>'
            '<span slot="unsupported" class="bad">This browser cannot write to a robot. Open this page in Chrome or Edge on a computer.</span>'
            '<span slot="not-allowed" class="bad">This page needs a secure address (https or localhost) before the browser allows USB. Open it on the host computer at 127.0.0.1.</span>'
            "</esp-web-install-button></div>"
            "<h2>Wi-Fi</h2>"
            "<p>After the install, Improv Wi-Fi over the USB cable can set the Wi-Fi for you when the firmware supports it. If the page asks for Wi-Fi, "
            "pick your home network, type its password and press Connect. If it does not ask, or you press Skip, the robot opens its own setup page "
            'instead: follow the steps in the dashboard under Add a robot.</p>'
        )
    else:
        body.append(
            f"<p>Version <strong>{html.escape(release.version)}</strong>. The signature and every file passed the check on this host.</p>"
        )
    if not ready:
        body.append(_download_block(problem))
    body.append(_address_block(backend))
    body.append('<p><a href="/settings">Back to the dashboard</a></p>')
    if release is not None and ready:
        script = f'<script type="module" src="{VENDOR}install-button.js"></script>'
    elif not ready:
        script = f"<script>{_FETCH_SCRIPT}</script>"
    else:
        script = ""
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>Install the robot firmware</title><style>{_CSS}</style></head><body><main>" + "".join(body) + f"</main>{script}</body></html>"
    )
