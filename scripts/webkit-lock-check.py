#!/usr/bin/env python3
"""Prove the left menu locks when no robot is added, in WebKit (the Safari engine).

  .runs/webkit-venv/bin/python scripts/webkit-lock-check.py --url http://127.0.0.1:PORT --expect locked|open
`locked` is the host with no robot (settings_sim --empty); `open` is a host with one robot. Prints one JSON object per check, exits 1 on any failure.
Placement: docs and test tooling. Upstream: none."""

from __future__ import annotations

import json
import sys

LOCKED = ["personalize", "ai", "network", "control", "system"]
OPEN = ["home"]


def main() -> int:
    from playwright.sync_api import sync_playwright

    base = sys.argv[sys.argv.index("--url") + 1].rstrip("/")
    expect = sys.argv[sys.argv.index("--expect") + 1]
    results: list[dict] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        results.append({"check": name, "ok": bool(ok), "detail": detail})

    with sync_playwright() as pw:
        browser = pw.webkit.launch()
        for width, label in ((1100, "desktop"), (390, "phone")):
            page = browser.new_page(viewport={"width": width, "height": 800})
            page.goto(f"{base}/settings#home")
            page.wait_for_timeout(1800)
            bar = ".side" if width > 700 else ".bottom"
            for ident in LOCKED + OPEN:
                st = page.evaluate("(id)=>{const a=document.querySelector('%s [data-nav=\"'+id+'\"]');return {dis:a.getAttribute('aria-disabled'),tab:a.getAttribute('tabindex'),title:a.title||'',lock:!!a.querySelector('.nlk')}}" % bar, ident)
                want_locked = expect == "locked" and ident in LOCKED
                ok = (st["dis"] == "true" and st["tab"] == "-1" and st["lock"] and "first robot" in st["title"]) if want_locked else (st["dis"] is None and not st["lock"])
                check(f"{label}: {ident} is {'locked' if want_locked else 'open'}", ok, str(st))
            if width < 700:
                continue
            if expect == "locked":
                page.click(".side [data-nav=personalize]", force=True)
                page.wait_for_timeout(500)
                check("clicking a locked item stays on Home and says why", page.evaluate("location.hash") == "#home" and "unlock" in page.inner_text("body"), page.evaluate("location.hash"))
                for target in LOCKED:
                    page.goto(f"{base}/settings#{target}")
                    page.reload()
                    page.wait_for_timeout(1500)
                    check(f"reaching #{target} by address goes to Home with the welcome card", page.evaluate("location.hash") == "#home" and "Plug your robot into this computer" in page.inner_text("body"), page.evaluate("location.hash"))
                page.fill("#q", "face")
                page.wait_for_timeout(1200)
                hits = page.evaluate("[...document.querySelectorAll('#hits .lk')].map(x=>x.textContent)")
                check("search shows locked items with the reason and a fix button", bool(hits) and all("Plug in a robot" in x for x in hits), str(hits)[:200])
            else:
                page.goto(f"{base}/settings#personalize")
                page.reload()
                page.wait_for_timeout(1500)
                check("with a robot #personalize opens", page.evaluate("location.hash") == "#personalize")
        if expect == "locked":
            for w, h, label in ((800, 600, "800x600"), (1280, 720, "1280x720"), (390, 700, "phone")):
                page = browser.new_page(viewport={"width": w, "height": h})
                page.goto(f"{base}/settings#home")
                page.wait_for_timeout(1800)
                m = page.evaluate("(()=>{const r=s=>{const e=document.querySelector(s);return e?e.getBoundingClientRect():null};const t=r('#view .hetitle'),b=r('#view .uwait'),hero=r('#view .usbart');return {top:t&&t.top,btn:b&&b.bottom,hero:hero&&hero.bottom,logo:document.querySelectorAll('#view img.wlogo').length,h1:[...document.querySelectorAll('#view h1')].filter(x=>x.getClientRects().length&&x.offsetWidth>2).length,room:window.innerHeight-(document.querySelector('.bottom').offsetParent?60:0)}})()")
                ok = m["top"] is not None and m["top"] < (200 if w < 700 else 140) and m["btn"] <= m["room"] and m["hero"] <= m["room"] and m["logo"] == 0 and m["h1"] == 0
                check(f"welcome at {label}: headline at the top, cable picture and the waiting line visible without scrolling, no page title or logo", ok, str(m))
        browser.close()
    for r in results:
        print(json.dumps(r))
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
