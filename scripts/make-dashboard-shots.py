#!/usr/bin/env python3
# Intent: the docs screenshots of the new dashboard (Home with two robots, Home with a found robot, Home with no robot, Personalize, AI, Network, Control, System, the Time page, the Face, Colors and How it talks pages, search, the Away from home tab) at desktop and phone width, drawn by the real page against simulated robots, never by hand.
# Usage: host/.venv/bin/python scripts/make-dashboard-shots.py [welcome] [usb] [addwizard] [pair-wizard] [away-wizard] [leftcol] [installwiz] [...]   (needs Google Chrome; writes docs/images/dash-<page>-<size>.png; names limit the run to those pages, "welcome" is the empty Home in light and dark, "usb" is the empty Home with a robot on the cable and the install sheet, "addwizard" is the full-screen Add a robot wizard, "away-wizard" the Away wizard, "installwiz" the install wizard steps, run, error, Hello and Rebuild, "brain" the shared brain wizard with its three equal choices)
# Placement: docs tooling. Upstream: none.
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "host"))
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PAGES = {
    "home": "#home",
    "home-found": "#home",  # one robot and a unit that knocked and is not paired: a Found a robot card with one Pair button
    "home-unpaired": "#home",  # the robot holds no key yet: one blue Pair now in Get started, the hero keeps a quiet line
    "personalize": "#personalize",
    "ai": "#ai",
    "network": "#network",
    "control": "#control",
    "system": "#system",
    "time": "#system/time",
    "face": "#personalize/face",
    "colors": "#personalize/colors",
    "talks": "#personalize/talks",
    "start": "#personalize/start",
    "search": "?q=quiet#home",
    "away": "#more/network-away",  # an old address on purpose: it also shows that the old routes land on the Away tab of the Network page
}
# Extra stand-in settings for a page: the Away tab shows a robot with no key yet that can take the sealed key (the card says Not set up; the wizard shots below show the key screen).
# Two robots online with their own battery and face, so the Home page shows a hero and a small card.
TWO = {"den_online": True, "batteries": {"aa:bb:cc:00:10:01": 82, "aa:bb:cc:00:10:02": 41}, "faces": {"aa:bb:cc:00:10:01": {"color": "mint"}, "aa:bb:cc:00:10:02": {"color": "rose", "style": "round"}}}
EXTRA = {
    "away": {"sealed": True, "host_tailnet": lambda: "100.101.102.103"},
    "time": {"time_source": True},
    "home-found": {"den_online": False, "approved": ("aa:bb:cc:00:10:01",), "found": ("aa:bb:cc:dd:4f:2a",), "brain": "home"},
    "home-unpaired": {"den_online": False, "approved": ("aa:bb:cc:00:10:01",), "unit_paired": False, "paired": False, "brain": "home"},
}
SIZES = {"desktop": (1100, 820), "phone": (500, 1100)}
TALL = {"away": {"desktop": (1100, 760), "phone": (500, 900)}, "personalize": {"desktop": (1100, 1100), "phone": (500, 1100)}, "home": {"desktop": (1100, 1000), "phone": (500, 1300)}, "home-found": {"desktop": (1100, 800)}, "time": {"desktop": (1100, 1150), "phone": (500, 1300)}}  # the Away tab is one card now; the wizard is shot below


WIZARD = {"away-wizard-1": "Get a key from Tailscale", "away-wizard-2": "Paste the key here", "away-wizard-3": "Your computer\u2019s address", "away-wizard-4": "Done"}


def wizard_shots(tmp: Path) -> None:
    """The Away wizard open on each screen, drawn by the real page with the DevTools driver (a dialog is not in a plain screenshot of the address)."""
    import base64

    from maipai_body import settings_sim
    from maipai_bot_host.settings_server import SettingsServer
    from tests.chrome_cdp import ChromePage

    for size, (w, h) in (("desktop", (1100, 820)), ("phone", (500, 900))):
        backend, _ = settings_sim.build(tmp / f"wizard-{size}", language="en", recipes=True, kitchen_version="0.2.105", sealed=True, link_secure=False, host_tailnet=lambda: "100.101.102.103", travel={"peer_saved": False})
        server = SettingsServer(backend, "127.0.0.1", 0)
        server.start()
        try:
            with ChromePage(tmp / f"wiz-{size}", (w, h)) as page:
                page.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark"}])
                page.goto(f"http://127.0.0.1:{server.port}/settings?unit=aa:bb:cc:00:10:01#more/network-away")
                page.wait_for("document.querySelector('main .awc')")
                page.eval("[...document.querySelectorAll('main .awc button')].find(b=>b.textContent==='Set up').click()")
                for name, title in WIZARD.items():
                    page.wait_for(f"(document.querySelector('dialog[open] .wzs')||{{}}).textContent=={title!r}")
                    page.eval("new Promise(r=>setTimeout(r,400))")
                    out = ROOT / "docs" / "images" / f"dash-{name}-{size}.png"
                    out.write_bytes(base64.b64decode(page.call("Page.captureScreenshot", format="png")["data"]))
                    print(f"wrote {out.relative_to(ROOT)}")
                    if name == "away-wizard-2":
                        page.eval("document.querySelector('dialog[open] input[type=password]').value='tskey-auth-FAKETESTKEY0000000000';[...document.querySelectorAll('dialog[open] button')].find(b=>b.textContent==='Send to robot').click()")
                        page.wait_for("document.querySelector('dialog[open] input[type=password]').value===''")
                        page.eval("new Promise(r=>setTimeout(r,600))")
                    if name != "away-wizard-4":
                        page.eval("[...document.querySelectorAll('dialog[open] button')].find(b=>b.textContent==='Next').click()")
        finally:
            server.stop()


def pair_shots(tmp: Path) -> None:
    """Home with an unpaired robot, Pair now pressed: the pairing wizard open on the six digits (a dialog is not in a plain screenshot of the address)."""
    import base64

    from maipai_body import settings_sim
    from maipai_bot_host.settings_server import SettingsServer
    from tests.chrome_cdp import ChromePage

    for size, (w, h) in (("desktop", (1100, 820)), ("phone", (500, 900))):
        backend, _ = settings_sim.build(tmp / f"pair-{size}", language="en", kitchen_version="0.2.105", unit_paired=False, paired=False, brain="home")
        server = SettingsServer(backend, "127.0.0.1", 0)
        server.start()
        try:
            with ChromePage(tmp / f"pw-{size}", (w, h)) as page:
                page.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark"}])
                page.goto(f"http://127.0.0.1:{server.port}/settings#home")
                page.wait_for("document.querySelector('#view').dataset.home==='ready'")
                page.eval("document.querySelector('#view .step button.pri').click()")
                page.wait_for("document.querySelector('dialog[open] input[inputmode=numeric]')")
                page.eval("new Promise(r=>setTimeout(r,500))")
                out = ROOT / "docs" / "images" / f"dash-pair-wizard-{size}.png"
                out.write_bytes(base64.b64decode(page.call("Page.captureScreenshot", format="png")["data"]))
                print(f"wrote {out.relative_to(ROOT)}")
        finally:
            server.stop()


ADDWIZARD = {
    "addwizard-1-power": "Turn on your robot",
    "addwizard-2-hotspot": "Join its Wi-Fi",
    "addwizard-3-setup": "Open its setup page",
    "addwizard-4-address": "Type your computer's address",
    "addwizard-5-wait": "Waiting for your robot",
    "addwizard-6-pair": "Check the six digits",
    "addwizard-7-name": "Name your robot",
    "addwizard-8-hello": "Your robot is ready",
}
SCHEMES = {"desktop": ("light", (1100, 820)), "phone": ("dark", (430, 900))}  # each size is drawn in one theme here; the welcome screen is drawn in both themes at both sizes


def _shoot(page, name: str, pause: int = 400) -> None:
    import base64

    page.eval(f"new Promise(r=>setTimeout(r,{pause}))")
    out = ROOT / "docs" / "images" / f"dash-{name}.png"
    out.write_bytes(base64.b64decode(page.call("Page.captureScreenshot", format="png")["data"]))
    print(f"wrote {out.relative_to(ROOT)}")


def leftcol_shots(tmp: Path) -> None:
    """The left column (logo, robot selector, search, nav, language, sponsors) with no robot, one robot and three robots, the selector open (with a robot on the cable and a unit that knocked), and the search results panel, at 1280x720, 800x600 and phone width, drawn by the real page."""
    from maipai_body import settings_sim
    from maipai_bot_host.settings_server import SettingsServer
    from tests.chrome_cdp import ChromePage

    k, d, a = settings_sim.KITCHEN, settings_sim.DEN, settings_sim.ATTIC
    faces = {k: {"color": "mint"}, d: {"color": "rose", "style": "round"}, a: {"color": "sky", "style": "cat"}}
    cases = {
        "none": {"approved": ()},
        "one": {"approved": (k,), "faces": faces, "batteries": {k: 82}},
        "three": {"robots": 3, "faces": faces, "batteries": {k: 82, d: 41, a: 66}},
    }
    sizes = {"1280x720": (1280, 720), "800x600": (800, 600), "phone": (390, 800)}
    for case, extra in cases.items():
        backend, _ = settings_sim.build(tmp / f"leftcol-{case}", language="en", **extra)
        backend.install_service = settings_sim.SimInstall("new" if case == "three" else "none")
        if case == "three":
            backend.found_units = lambda: [{"device_id": "aa:bb:cc:dd:ee:09", "name": ""}]
        server = SettingsServer(backend, "127.0.0.1", 0)
        server.start()
        try:
            for size, (w, h) in sizes.items():
                for scheme in ("light", "dark") if (case == "three" and size == "1280x720") else ("light",):
                    suffix = "" if scheme == "light" else "-dark"
                    with ChromePage(tmp / f"leftcol-{case}-{size}-{scheme}", (w, h)) as page:
                        page.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": scheme}])
                        page.goto(f"http://127.0.0.1:{server.port}/settings#home")
                        page.wait_for("document.querySelector('#view').dataset.home==='ready'&&document.querySelector('#pick').dataset.ready==='1'")
                        _shoot(page, f"leftcol-{case}-{size}{suffix}", 900)
                        if case == "three":
                            page.eval("document.querySelector('#pick').click()")
                            page.wait_for("!document.querySelector('#menu').hidden&&document.querySelectorAll('#menu canvas').length>=3&&document.querySelectorAll('#menu [data-kind=new]').length>=2")
                            _shoot(page, f"leftcol-open-{size}{suffix}", 900)
                            page.eval("document.querySelector('#pick').click()")
                            page.eval("document.querySelector('#q').focus()")
                            page.call("Input.insertText", text="quiet")
                            page.wait_for("!document.querySelector('#hits').hidden&&document.querySelectorAll('#hits .r').length>0")
                            _shoot(page, f"leftcol-search-{size}{suffix}", 500)
        finally:
            server.stop()


def welcome_shots(tmp: Path) -> None:
    """The USB-first welcome of an empty Home (cable picture and waiting dot), drawn by the real page, in light and dark at desktop and phone width."""
    from maipai_body import settings_sim
    from maipai_bot_host.settings_server import SettingsServer
    from tests.chrome_cdp import ChromePage

    backend, _ = settings_sim.build(tmp / "welcome", language="en", approved=())
    backend.install_service = settings_sim.SimInstall("none")
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    try:
        for size, (w, h) in (("desktop", (1100, 1250)), ("phone", (430, 1900))):
            for scheme in ("light", "dark"):
                with ChromePage(tmp / f"welcome-{size}-{scheme}", (w, h)) as page:
                    page.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": scheme}])
                    page.goto(f"http://127.0.0.1:{server.port}/settings#home")
                    page.wait_for("document.querySelector('#view').dataset.home==='ready'")
                    page.wait_for("[...document.querySelectorAll('#view .usbart img')].every(i=>i.complete&&i.naturalWidth>0)")
                    _shoot(page, f"welcome-{scheme}-{size}")
    finally:
        server.stop()


def usb_shots(tmp: Path) -> None:
    """The empty Home with nothing on the cable and with a robot on the cable (new, known, unreadable) and (the wizard has its own shots, see ``installwiz_shots``) at 800x600 and phone width, drawn by the real page with the stand-in USB watch (``settings_sim.SimInstall``)."""
    from maipai_body import settings_sim
    from maipai_bot_host.settings_server import SettingsServer
    from tests.chrome_cdp import ChromePage

    for state in ("none", "new", "known", "unreadable"):
        backend, _ = settings_sim.build(tmp / f"usb-{state}", language="en", approved=())
        backend.install_service = settings_sim.SimInstall(state)
        server = SettingsServer(backend, "127.0.0.1", 0)
        server.start()
        try:
            for size, (w, h) in (("800x600", (800, 600)), ("phone", (390, 800))):
                with ChromePage(tmp / f"usb-{state}-{size}", (w, h)) as page:
                    page.goto(f"http://127.0.0.1:{server.port}/settings#home")
                    page.wait_for("document.querySelector('#view .usbcard')" if state != "none" else "document.querySelector('#view .uwait')&&[...document.querySelectorAll('#view .usbart img')].every(i=>i.complete&&i.naturalWidth>0)")
                    _shoot(page, f"usb-{state}-{size}", 600)
        finally:
            server.stop()


def installwiz_shots(tmp: Path) -> None:
    """The install wizard (``settings_ui_p_installwiz.py``): each of the eight steps for a new robot, the run, an error with its picture, Hello, and the Rebuild of a known robot, at 800x600 and phone width, drawn by the real page with the stand-in install service and brain."""
    import json

    from maipai_body import settings_sim
    from maipai_bot_host.settings_server import SettingsServer
    from tests.chrome_cdp import ChromePage

    def fill(page, name, value):
        page.wait_for(f"document.querySelector('dialog.full[open] input[name={name}]')")
        page.eval(f"(()=>{{const i=document.querySelector('dialog.full[open] input[name={name}]');i.value={json.dumps(value)};i.dispatchEvent(new Event('input',{{bubbles:true}}))}})()")

    def nxt(page):
        page.eval("document.querySelector('dialog.full[open] [data-primary]').click()")

    def at(page, title):
        page.wait_for(f"(document.querySelector('dialog.full[open] .wzs')||{{textContent:''}}).textContent==={json.dumps(title)}")

    def start(tmpdir: Path, state: str, size, sim=None):
        backend, _ = settings_sim.build(tmpdir / "data", language="en", approved=())
        backend.host_lookup = lambda: dict(settings_sim.SIM_HOST)
        backend.brain_setup = settings_sim.SimBrain()
        backend.install_service = sim or settings_sim.SimInstall(state)
        server = SettingsServer(backend, "127.0.0.1", 0)
        server.start()
        page = ChromePage(tmpdir / "profile", size)
        page.goto(f"http://127.0.0.1:{server.port}/settings#home")
        page.wait_for("document.querySelector('#view').dataset.home==='ready'")
        page.eval("USBPOLL_MS=80;IWJOB_MS=60;0")
        page.wait_for("document.querySelector('#view .usbcard .ucb')")
        page.eval("document.querySelector('#view .usbcard .ucb').click()")
        page.wait_for("document.querySelector('dialog.full[open] .wzs')&&document.querySelector('dialog.full[open] .wzs').textContent.length>0")
        return server, page

    for size, dims in (("800x600", (800, 600)), ("phone", (390, 800))):
        sim = settings_sim.SimInstall("new")
        server, page = start(tmp / f"iw-new-{size}", "new", dims, sim)
        try:
            fill(page, "name", "Buddy")
            _shoot(page, f"installwiz-1-name-{size}", 300)
            nxt(page)
            at(page, "Pick a character")
            page.eval("document.querySelector('dialog.full[open] .wzchar[data-id=bruno]').click()")
            _shoot(page, f"installwiz-2-character-{size}", 900)
            nxt(page)
            at(page, "Home Wi-Fi")
            fill(page, "ssid", "Home Net")
            fill(page, "password", "correct horse battery")
            _shoot(page, f"installwiz-3-wifi-{size}", 300)
            nxt(page)
            at(page, "Choose a brain")
            _shoot(page, f"installwiz-4-brain-{size}", 300)
            page.eval("[...document.querySelectorAll('dialog.full[open] button')].find(b=>b.textContent==='Choose later').click()")
            at(page, "Away from home")
            _shoot(page, f"installwiz-5-away-{size}", 300)
            page.eval("document.querySelector('dialog.full[open] .iwskip').click()")
            at(page, "Before you start")
            _shoot(page, f"installwiz-6-privacy-{size}", 300)
            nxt(page)
            at(page, "Review")
            _shoot(page, f"installwiz-7-review-{size}", 300)
            nxt(page)
            at(page, "Install")
            page.wait_for("document.querySelector('dialog.full[open] .iwport').textContent.includes('on the cable')")
            _shoot(page, f"installwiz-8-install-{size}", 300)
            sim.script = [{"stage": "Erasing", "percent": 12, "done": True, "error": {"message": "No robot port was found.", "fix": "Plug the robot into this computer with a USB-C data cable (a charge-only cable shows no port), then press Refresh."}}]
            nxt(page)
            page.wait_for("document.querySelector('dialog.full[open] .iwerr')&&document.querySelector('dialog.full[open] .iwpic img')&&document.querySelector('dialog.full[open] .iwpic img').complete")
            _shoot(page, f"installwiz-error-{size}", 400)
            sim.script = [{"stage": "Writing software", "percent": 60, "done": False}]
            nxt(page)
            page.wait_for("document.querySelector('dialog.full[open] .iwstage')&&document.querySelector('dialog.full[open] .iwstage').textContent.includes('60%')")
            _shoot(page, f"installwiz-run-{size}", 300)
            page.eval("document.querySelector('dialog.full[open] .iwcancel').click()")
            page.wait_for("document.querySelector('dialog.full[open] .iwmsg')")
            sim.script = None
            nxt(page)
            page.wait_for("document.querySelector('dialog.full[open] [data-primary]').textContent==='Done'", timeout=30)
            _shoot(page, f"installwiz-hello-{size}", 900)
        finally:
            page.close()
            server.stop()
        server, page = start(tmp / f"iw-known-{size}", "known", dims)
        try:
            at(page, "Home Wi-Fi")
            fill(page, "password", "correct horse battery")
            _shoot(page, f"installwiz-rebuild-{size}", 300)
        finally:
            page.close()
            server.stop()


def brain_shots(tmp: Path) -> None:
    """The shared brain wizard on its first screen (three equal choices, none picked) and on the Home screen with a good test answer, at desktop and phone width, drawn by the real page with a stand-in brain."""
    import types

    from maipai_body import settings_sim
    from maipai_bot_host.settings_server import SettingsServer
    from tests.chrome_cdp import ChromePage

    class Brain:
        def view(self):
            return {"mode": "none", "route": "custom", "stock_proven": False, "home_url": "", "llm_url": "", "model": "", "stt_url": "", "tts_url": "", "api_key_env": ""}

        def test(self, kind, url, model="", api_key=""):
            return {"ok": True, "message": "The model server answered."}

    for size, (w, h) in (("desktop", (1100, 820)), ("phone", (430, 900))):
        backend, _ = settings_sim.build(tmp / f"brain-{size}", language="en")
        backend.brain_setup = types.SimpleNamespace(view=Brain().view, test=Brain().test, apply=lambda mode, body: {"ok": True, "message": "Saved."})
        server = SettingsServer(backend, "127.0.0.1", 0)
        server.start()
        try:
            with ChromePage(tmp / f"bw-{size}", (w, h)) as page:
                page.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "light" if size == "desktop" else "dark"}])
                page.goto(f"http://127.0.0.1:{server.port}/settings#home")
                page.wait_for("document.querySelector('#view').dataset.home==='ready'&&typeof brainWizard==='function'")
                page.eval("brainWizard({}).then(w=>{window.__w=w;return 1})")
                page.wait_for("document.querySelector('dialog[open] .brpick')")
                _shoot(page, f"brain-1-choose-{size}")
                page.eval("document.querySelector('dialog[open] .brpick[data-route=home]').click()")
                page.eval("[...document.querySelectorAll('dialog[open] button')].find(b=>b.textContent.trim()==='Next').click()")
                page.wait_for("document.querySelector('dialog[open] input[name=home_url]')")
                page.eval("(()=>{const i=document.querySelector('dialog[open] input[name=home_url]');i.value='http://192.0.2.10:8000';i.dispatchEvent(new Event('input',{bubbles:true}))})()")
                page.eval("document.querySelector('dialog[open] button[data-test=home]').click()")
                page.wait_for("document.querySelector('dialog[open] .wzres[data-state=ok]')")
                _shoot(page, f"brain-2-home-{size}")
        finally:
            server.stop()


def addwizard_shots(tmp: Path) -> None:
    """The full-screen Add a robot wizard on each screen on a host with no robot, drawn by the real page: a unit knocks (the found list), the six digits 123456 approve it."""
    from maipai_body import settings_sim
    from maipai_body.bodies.stackchan.xiaozhi.link_exchange import ExchangeError
    from maipai_bot_host.settings_server import SettingsServer
    from tests.chrome_cdp import ChromePage

    unit = "aa:bb:cc:00:10:01"
    for size, (scheme, (w, h)) in SCHEMES.items():
        backend, _ = settings_sim.build(tmp / f"addwizard-{size}", language="en", approved=())
        state: dict = {"found": [], "approved": {}}

        class Exchange:
            def waiting_exchanges(self) -> list[str]:
                return list(state["found"])

            def approve_exchange(self, device_id: str, code: str, source: str = "", reserved: bool = True) -> None:
                if device_id not in state["found"] or code != "123456":
                    raise ExchangeError("The code did not match. Nothing was paired.")
                state["found"].remove(device_id)
                state["approved"][device_id] = {}

        backend.devices = lambda: dict(state["approved"])
        backend.found_units = lambda: [{"device_id": d, "name": ""} for d in state["found"]]
        backend.pair_exchange = Exchange()
        server = SettingsServer(backend, "127.0.0.1", 0)
        server.start()

        def click(page, label: str) -> None:
            page.eval(f"[...document.querySelectorAll('dialog[open] button')].find(b=>b.textContent.trim()==={label!r}&&!b.disabled).click()")

        def shoot(page, name: str, pause: int = 400) -> None:
            _shoot(page, f"{name}-{scheme}-{size}", pause)

        try:
            with ChromePage(tmp / f"addwizard-profile-{size}", (w, h)) as page:
                page.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": scheme}])
                page.goto(f"http://127.0.0.1:{server.port}/settings#home")
                page.wait_for("document.querySelector('#view').dataset.home==='ready'")
                page.eval("ADDPOLL_MS=300;ADDHELP_S=2;0")
                page.eval("addRobot({fresh:true});0")  # the hotspot wizard is behind #recovery now; the welcome has no button for it
                for name, title in ADDWIZARD.items():
                    page.wait_for(f"(document.querySelector('dialog[open] .wzs')||{{}}).textContent=={title!r}")
                    if name == "addwizard-4-address":
                        page.eval("window.__clip=0;navigator.clipboard.writeText=()=>Promise.resolve();0")
                    if name == "addwizard-5-wait":
                        shoot(page, name, 700)
                        page.wait_for("document.querySelector('dialog[open] .wzhelp:not([hidden])')")
                        shoot(page, "addwizard-5b-help")
                        state["found"].append(unit)
                        page.wait_for("document.querySelector('dialog[open] .radar.found')")
                        shoot(page, "addwizard-5c-found", 700)
                        click(page, "Next")
                        continue
                    if name == "addwizard-6-pair":
                        shoot(page, name)
                        page.eval("(()=>{const i=document.querySelector('dialog[open] input.wzbig');i.value='123456';i.dispatchEvent(new Event('input',{bubbles:true}))})()")
                        page.eval("window.__pr=api;window.__hold=true;api=async(p,b)=>(window.__hold&&/pairing$/.test(p))?{ok:true,d:{tick:false}}:window.__pr(p,b);0")
                        click(page, "Approve")
                        page.wait_for("document.querySelector('dialog[open] .cring[role=timer]')")
                        page.eval("new Promise(r=>setTimeout(r,2600))")
                        shoot(page, "addwizard-6b-ring", 100)
                        page.eval("window.__hold=false;0")
                        continue
                    if name == "addwizard-7-name":
                        page.wait_for("document.querySelectorAll('dialog[open] .wzchars button').length>0")
                        page.eval("(()=>{const i=document.querySelector('dialog[open] input.wzbig');i.value='Pixel';i.dispatchEvent(new Event('input',{bubbles:true}))})()")
                    shoot(page, name, 900 if name == "addwizard-8-hello" else 400)
                    if name != "addwizard-8-hello":
                        click(page, "Next")
        finally:
            server.stop()


def main() -> int:
    from maipai_body import settings_sim
    from maipai_bot_host.settings_server import SettingsServer

    plain_build = settings_sim.build

    def quiet_build(*args, **kwargs):
        """Every picture is drawn with the USB watch saying nothing is on the cable (a robot plugged into this computer must never show in a picture); the shots that are about USB set their own."""
        backend, units = plain_build(*args, **kwargs)
        backend.install_service = settings_sim.SimInstall("none")
        return backend, units

    settings_sim.build = quiet_build
    only = set(sys.argv[1:])  # names of pages to redraw (home-unpaired, pair-wizard, away-wizard); none means all
    with tempfile.TemporaryDirectory() as tmp:
        for page, frag in PAGES.items():
            if only and page not in only:
                continue
            (Path(tmp) / page).mkdir()
            backend, _ = settings_sim.build(Path(tmp) / page, language="en", recipes=True, kitchen_version="0.2.105", **{**TWO, **EXTRA.get(page, {})})
            if page == "ai":  # a robot.toml with an own model, so the Brain, Model and Speech rows show their values
                from maipai_bot_host.brain_setup.controller import BrainSetup
                from maipai_bot_host.brain_setup.installer import Installer

                config = Path(tmp) / "robot.toml"
                config.write_text('[llm]\nurl = "http://192.0.2.10:8080"\nmodel = "llama-small"\nstt_url = "http://192.0.2.10:9000"\ntts_url = "http://192.0.2.10:9001"\n', encoding="utf-8")
                backend.brain_setup = BrainSetup(config, Path(tmp) / "stack", installer=Installer(Path(tmp) / "stack", platform_id="linux-x64", free_disk=lambda p: 10**12, memory=lambda: 16000))
            server = SettingsServer(backend, "127.0.0.1", 0)
            server.start()
            try:
                for size, (w, h) in TALL.get(page, SIZES).items():
                    out = ROOT / "docs" / "images" / f"dash-{page}-{size}.png"
                    url = f"http://127.0.0.1:{server.port}/settings{frag}"
                    cmd = [CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={Path(tmp) / (page + size)}", f"--window-size={w},{h}", "--virtual-time-budget=6000", "--force-dark-mode", f"--screenshot={out}", url]
                    subprocess.run(cmd, check=True, capture_output=True, timeout=60)
                    print(f"wrote {out.relative_to(ROOT)}")
            finally:
                server.stop()
        if not only or "away-wizard" in only:
            wizard_shots(Path(tmp))
        if not only or "pair-wizard" in only:
            pair_shots(Path(tmp))
        if not only or "welcome" in only:
            welcome_shots(Path(tmp))
        if not only or "leftcol" in only:
            leftcol_shots(Path(tmp))
        if not only or "usb" in only:
            usb_shots(Path(tmp))
        if not only or "addwizard" in only:
            addwizard_shots(Path(tmp))
        if not only or "installwiz" in only:
            installwiz_shots(Path(tmp))
        if not only or "brain" in only:
            brain_shots(Path(tmp))
    return 0


if __name__ == "__main__":
    sys.exit(main())
