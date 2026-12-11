#!/usr/bin/env python3
"""Prove the dashboard is an app shell in WebKit (the Safari engine): the page never scrolls, the nav stays put, only the main pane scrolls.

Run with a Python that has Playwright and its WebKit build (host/tests/test_dashboard_webkit.py finds .runs/webkit-venv or MAIPAI_WEBKIT_PYTHON):
  .runs/webkit-venv/bin/python scripts/webkit-shell-check.py --url http://127.0.0.1:PORT [--screenshots DIR]
(the page is served by the host's own Python: host/.venv/bin/python -m maipai_body.settings_sim --port PORT --wizard-demo)
Prints one JSON object per check and exits 1 when any check fails. Placement: docs and test tooling. Upstream: none."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    from playwright.sync_api import sync_playwright

    base = sys.argv[sys.argv.index("--url") + 1].rstrip("/")
    shots = None
    if "--screenshots" in sys.argv:
        shots = Path(sys.argv[sys.argv.index("--screenshots") + 1])
        shots.mkdir(parents=True, exist_ok=True)
    results: list[dict] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        results.append({"check": name, "ok": bool(ok), "detail": detail})

    if True:
        if True:
            with sync_playwright() as pw:
                browser = pw.webkit.launch()
                for label, size in (("desktop", {"width": 1100, "height": 700}), ("phone", {"width": 390, "height": 700})):
                    page = browser.new_page(viewport=size)
                    page.goto(f"{base}/settings#home")
                    page.wait_for_selector("#view[data-home=ready], #view h1", timeout=15000)
                    page.wait_for_timeout(800)
                    # make the page long, so the main pane has something to scroll
                    page.evaluate("(()=>{const s=document.createElement('div');s.style.height='3000px';s.id='spacer';document.querySelector('#view').appendChild(s)})()")
                    before = page.evaluate("(()=>{const n=document.querySelector('.side'),b=document.querySelector('.bottom');const r=e=>e&&e.getBoundingClientRect();const a=r(n),c=r(b),p=r(document.querySelector('#pick')),q=r(document.querySelector('#q'));return {side:a&&[a.top,a.left,a.width,a.height],bottom:c&&[c.top,c.height],pick:p&&[p.top,p.left,p.width,p.height],q:q&&[q.top,q.left,q.width,q.height]}})()")
                    page.evaluate("document.querySelector('#main').scrollTo(0, 900)")
                    page.wait_for_timeout(300)
                    after = page.evaluate("(()=>{const n=document.querySelector('.side'),b=document.querySelector('.bottom');const r=e=>e&&e.getBoundingClientRect();const a=r(n),c=r(b),p=r(document.querySelector('#pick')),q=r(document.querySelector('#q'));return {side:a&&[a.top,a.left,a.width,a.height],bottom:c&&[c.top,c.height],pick:p&&[p.top,p.left,p.width,p.height],q:q&&[q.top,q.left,q.width,q.height],mainTop:document.querySelector('#main').scrollTop,winY:window.scrollY,docH:document.documentElement.scrollHeight,vh:innerHeight}})()")
                    check(f"{label}: the main pane scrolled", after["mainTop"] >= 800, str(after["mainTop"]))
                    check(f"{label}: the window itself never scrolls", after["winY"] == 0 and after["docH"] <= after["vh"] + 1, f"scrollY {after['winY']}, document {after['docH']} vs window {after['vh']}")
                    if label == "desktop":
                        check("desktop: the nav did not move while the main pane scrolled", before["side"] == after["side"] and after["side"][0] == 0, f"{before['side']} -> {after['side']}")
                        inside = page.evaluate("[...document.querySelectorAll('#pick,#q')].every(e=>!!e.closest('.side'))&&!document.querySelector('#main #pick,#main #q,#main .bar')")
                        check("desktop: the robot selector and the search field are inside the left column, not in the main pane", inside)
                        check("desktop: the selector and the search field did not move while the main pane scrolled", before["pick"] == after["pick"] and before["q"] == after["q"] and after["pick"] is not None, f"{before['pick']} {before['q']} -> {after['pick']} {after['q']}")
                        page.evaluate("document.querySelector('#main').scrollTo(0, 900)")
                        page.wait_for_timeout(300)
                        page.click("#pick")
                        page.wait_for_timeout(300)
                        popup = page.evaluate("(()=>{const m=document.querySelector('#menu'),b=document.querySelector('#pick').getBoundingClientRect(),r=m.getBoundingClientRect();return{open:!m.hidden,pos:getComputedStyle(m).position,under:Math.round(r.top-b.bottom),winY:window.scrollY,inView:r.bottom<=innerHeight&&r.right<=innerWidth,top:document.querySelector('#main').scrollTop}})()")
                        check("desktop: the selector opens as a fixed list under its button without moving the page", popup["open"] and popup["pos"] == "fixed" and 0 <= popup["under"] <= 12 and popup["winY"] == 0 and popup["inView"] and popup["top"] >= 800, str(popup))
                        page.keyboard.press("Escape")
                        page.fill("#q", "wifi")
                        page.wait_for_timeout(700)
                        hits = page.evaluate("(()=>{const p=document.querySelector('#hits'),r=p.getBoundingClientRect(),s=document.querySelector('.side').getBoundingClientRect();return{open:!p.hidden,pos:getComputedStyle(p).position,left:r.left>=s.right,inView:r.bottom<=innerHeight&&r.right<=innerWidth,winY:window.scrollY,top:document.querySelector('#main').scrollTop}})()")
                        check("desktop: the search results float over the main pane without moving the page", hits["open"] and hits["pos"] == "fixed" and hits["left"] and hits["inView"] and hits["winY"] == 0 and hits["top"] >= 800, str(hits))
                        page.keyboard.press("Escape")
                        page.evaluate("document.querySelector('#main').scrollTo(0, 0)")
                        page.keyboard.press("Meta+k")
                        page.wait_for_timeout(200)
                        check("desktop: Cmd+K focuses the search field", page.evaluate("document.activeElement&&document.activeElement.id")=="q")
                        page.evaluate("document.activeElement.blur()")
                        # a real mouse wheel over the page content scrolls the main pane, and the nav and the window stay put
                        page.evaluate("document.querySelector('#main').scrollTo(0, 0)")
                        page.mouse.move(600, 400)
                        page.mouse.wheel(0, 900)
                        page.wait_for_timeout(500)
                        wheel = page.evaluate("({top:document.querySelector('#main').scrollTop,winY:window.scrollY,nav:document.querySelector('.side').getBoundingClientRect().top})")
                        check("desktop: the mouse wheel scrolls the main pane only", wheel["top"] > 300 and wheel["winY"] == 0 and wheel["nav"] == 0, str(wheel))
                        # wheel over the nav does not scroll the main pane
                        page.evaluate("document.querySelector('#main').scrollTo(0, 500)")
                        page.mouse.move(100, 300)
                        page.mouse.wheel(0, 400)
                        page.wait_for_timeout(300)
                        top = page.evaluate("document.querySelector('#main').scrollTop")
                        check("desktop: the wheel over the nav does not scroll the main pane", abs(top - 500) <= 1, str(top))
                        # keyboard: the main pane takes Space and PageDown without a click
                        page.evaluate("document.querySelector('#main').scrollTo(0, 0)")
                        page.evaluate("document.activeElement && document.activeElement.blur()")
                        page.evaluate("document.querySelector('#main').focus()")
                        page.keyboard.press("PageDown")
                        page.wait_for_timeout(400)
                        top = page.evaluate("document.querySelector('#main').scrollTop")
                        check("desktop: PageDown scrolls the main pane", top > 100, str(top))
                        if shots:
                            page.screenshot(path=str(shots / "webkit-desktop.png"))
                    else:
                        top = page.evaluate("(()=>{const y=s=>document.querySelector(s).getBoundingClientRect().top;return{inPane:!!document.querySelector('#main #lc #pick')&&!!document.querySelector('#main #lc #q'),inBar:!!document.querySelector('.bottom #pick,.bottom #q'),order:[y('#lc'),y('#pick'),y('#q')]}})()")
                        check("phone: the robot selector and the search field sit at the top of the page, inside the pane, not in the bottom bar", top["inPane"] and not top["inBar"] and top["order"] == sorted(top["order"]), str(top))
                        page.evaluate("document.querySelector('#main').scrollTo(0, 0)")
                        page.click("#q")
                        page.fill("#q", "wifi")
                        page.wait_for_timeout(600)
                        pv = page.evaluate("({winY:window.scrollY,docH:document.documentElement.scrollHeight,vh:innerHeight,bottom:document.querySelector('.bottom').getBoundingClientRect().bottom})")
                        check("phone: typing in the search field does not scroll or resize the window", pv["winY"] == 0 and pv["docH"] <= pv["vh"] + 1 and abs(pv["bottom"] - pv["vh"]) <= 1, str(pv))
                        page.keyboard.press("Escape")
                        check("phone: the bottom bar stays at the bottom of the window", after["bottom"] is not None and abs(after["bottom"][0] + after["bottom"][1] - after["vh"]) <= 1, str(after["bottom"]))
                        check("phone: the bottom bar did not move", before["bottom"] == after["bottom"], f"{before['bottom']} -> {after['bottom']}")
                        if shots:
                            page.screenshot(path=str(shots / "webkit-phone.png"))
                    page.close()
                # a dialog (the Away setup wizard) does not break the scroll lock
                page = browser.new_page(viewport={"width": 1100, "height": 700})
                page.goto(f"{base}/settings#network/wifi")
                page.evaluate("try{localStorage.setItem('nettab','away')}catch(e){}")
                page.reload()
                page.wait_for_timeout(2000)
                page.evaluate("document.querySelector('#main').scrollTo(0, 0)")
                opened = page.evaluate("(()=>{const b=[...document.querySelectorAll('button')].find(x=>x.textContent.trim()==='Set up');if(b){b.click();return true}return false})()")
                page.wait_for_timeout(600)
                state = page.evaluate("({dlg:!!document.querySelector('dialog[open]'),winY:window.scrollY,top:document.querySelector('.side').getBoundingClientRect().top})")
                check("a dialog opens over the shell without moving the page", opened and state["dlg"] and state["winY"] == 0 and state["top"] == 0, str(state))
                page.keyboard.press("Escape")
                page.wait_for_timeout(400)
                check("Escape closes the dialog and the shell is still locked", page.evaluate("!document.querySelector('dialog[open]') && window.scrollY===0"))
                browser.close()
    for r in results:
        print(json.dumps(r))
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
