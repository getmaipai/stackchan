#!/usr/bin/env python3
"""Draws the artwork for the first-run "Add a robot" experience and the one-page review sheet.

Real renders (not drawn by hand): the robot's Big eyes face and its blink frames, the Wi-Fi setup screen and the
pairing-code screen come from the virtual unit's renderers (the unit's own drawing code); the phone picture of the
setup page is the real page text of patches P01 and TN03 loaded in a headless browser. Everything else (the robot
body, the step scenes, the icons) is original SVG in the dashboard's color tokens (docs-site/assets/site.css).

Usage: python3 scripts/firstrun-art.py [--sheet OUT.html]      (run with host/.venv/bin/python: it needs numpy)
Writes host/maipai_body/assets/firstrun/ and docs-site/assets/firstrun/ (same files) and PROVENANCE.md in both.
Needs the renderers built (scripts/virtual-unit/build-screens.sh) and Google Chrome for the setup-page picture.
Placement: host-side development tool; no firmware change. Upstream: none."""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTS = [ROOT / "host" / "maipai_body" / "assets" / "firstrun", ROOT / "docs-site" / "assets" / "firstrun"]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# the dashboard tokens (docs-site/assets/site.css)
LIGHT = dict(bg="#f7f8fa", fg="#1c2128", mut="#58626e", card="#fff", line="#dde1e6", acc="#1b63c4", accfg="#fff", code="#eef1f4", warn="#8a4b00")
DARK = dict(bg="#12161b", fg="#e4e8ec", mut="#a0aab5", card="#1a2027", line="#2c343d", acc="#6aa8ff", accfg="#0a1420", code="#232b34", warn="#f0b429")


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _read_png(data: bytes):
    """Decode an unfiltered 8-bit RGB PNG from the renderer into an array."""
    import struct
    import zlib

    import numpy as np

    w, h = struct.unpack(">II", data[16:24])
    raw = zlib.decompress(data[data.index(b"IDAT") + 4 : data.rindex(b"IEND") - 8])
    return np.frombuffer(b"".join(raw[y * (w * 3 + 1) + 1 : (y + 1) * (w * 3 + 1)] for y in range(h)), dtype=np.uint8).reshape(h, w, 3)


def real_renders() -> dict[str, bytes]:
    """The unit's own drawing: face frames from the face renderer, the two cover screens from the cover renderer."""
    out: dict[str, bytes] = {}
    vunit = _load("vunit", "scripts/virtual-unit/vunit.py")
    with vunit.VirtualUnit() as u:
        u.set_kit_face("bigeyes")
        u.advance(8000)
        u.call("self.face.bench_emotion", {"emotion": "neutral"})
        u.advance(1500)
        out["face-bigeyes-neutral.png"] = u.snapshot()
        # the blink: the face closes by itself every few seconds; step 17 ms at a time and keep the frames that differ
        rest = int((_read_png(out["face-bigeyes-neutral.png"]).sum(axis=-1) > 200).sum())
        got: list[bytes] = []
        for _ in range(600):
            u.advance(17)
            png = u.snapshot_now()
            lit = int((_read_png(png).sum(axis=-1) > 200).sum())
            if lit != rest:
                got.append(png)
            elif got:
                break
        if len(got) < 3:
            raise SystemExit("firstrun-art: no blink seen on the face renderer in 10 s. Build it again with bash scripts/virtual-unit/build-face.sh.")
        mid = got[len(got) // 2]
        out["face-bigeyes-blink-1.png"] = got[0]
        out["face-bigeyes-blink-2.png"] = mid
        out["face-bigeyes-blink-3.png"] = got[-1]
        u.call("self.face.bench_emotion", {"emotion": "happy"})
        u.advance(1500)
        out["face-bigeyes-happy.png"] = u.snapshot()
    for name, lines in (("screen-hotspot.png", "show 2 1 Wi-Fi setup\\nstackchan-A1B2\\nhttp://192.168.4.1\\nCode: 123456"),
                        ("screen-pair-digits.png", "show 2 2 Type 123456\\non the host to pair")):
        with tempfile.TemporaryDirectory() as tmp:
            shot = Path(tmp) / "s.png"
            script = f"{lines}\nadvance 600\nsnap {shot}\n"
            subprocess.run([str(ROOT / ".runs" / "vu-screens" / "cover" / "cover_render")], input=script, text=True, check=True, capture_output=True)
            out[name] = shot.read_bytes()
    return out


def setup_page_html(dark: bool) -> str:
    """The real setup page (patches P01 + TN03), English strings, with the three fields lit for the picture."""
    page = ""
    for p in ("P01-portal-page", "TN03-travel-portal-fields"):
        text = (ROOT / "firmware" / "patches" / f"{p}.patch").read_text()
        if p.startswith("P01"):
            m = re.search(r'R"MPHTML\((.*?)\)MPHTML"', "\n".join(l[1:] for l in text.splitlines() if l.startswith("+")), re.S)
            page = m.group(1)
        else:   # the two extra fields are not shown in the picture (travel key and private address are optional), keep the page as P01 made it
            pass
    s = [l[1:] for l in (ROOT / "firmware" / "patches" / "P01-portal-page.patch").read_text().splitlines() if l.startswith("+")]
    i = s.index("static const char* const mp_strings[2][MP_S_COUNT] = {")
    strings = re.findall(r'^\s*"(.*)",$', "\n".join(s[i + 2:i + 17]), re.M)
    strings = [x.replace("\\'", "'") for x in strings][:15]
    page = page.replace("@T@", json.dumps(strings))
    page = re.sub(r"scan\(\);setInterval\(scan,6000\)", "", page)   # no network in the picture
    fill = ("document.getElementById('c').value='123456';document.getElementById('n').value='Home Wi-Fi';"
            "document.getElementById('p').value='correct horse';document.getElementById('h').value='192.0.2.10';"
            "var l=document.getElementById('l');l.textContent='';"
            "[['Home Wi-Fi','4','1'],['Garage','2','']].forEach(function(x){var b=document.createElement('button'),s=document.createElement('small');"
            "b.type='button';b.textContent=x[0];s.textContent=(x[2]?'\\u{1F512} ':'')+'\\u2587'.repeat(+x[1]);b.appendChild(s);l.appendChild(b)});")
    t = DARK if dark else LIGHT
    css = (":root{--bg:%(bg)s;--pn:%(card)s;--ink:%(fg)s;--mu:%(mut)s;--ln:%(line)s;--ac:%(acc)s;--bt:%(accfg)s}"
           "#n,#p,#h{box-shadow:0 0 0 3px %(acc)s;border-color:%(acc)s}" % t)
    return page.replace("</style>", css + "</style>").replace("</body>", f"<script>{fill}</script></body>") if "</body>" in page else page + f"<style>{css}</style><script>{fill}</script>"


def shoot_page(dark: bool) -> bytes:
    with tempfile.TemporaryDirectory() as tmp:
        html = Path(tmp) / "page.html"
        html.write_text(setup_page_html(dark))
        png = Path(tmp) / "page.png"
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--screenshot={png}", "--window-size=390,720",
                        "--force-device-scale-factor=2", f"file://{html}"], check=True, capture_output=True, timeout=60)
        return png.read_bytes()


# ---------- SVG drawing ----------
def data_uri(png: bytes, mime: str = "image/png") -> str:
    return f"data:{mime};base64," + base64.b64encode(png).decode()


def style_block(inline: bool) -> str:
    """Classes read page variables with the light tokens as fallback; standalone files add the dark tokens by media query."""
    names = ("bg", "fg", "mut", "card", "line", "acc", "accfg", "code", "warn")
    rules = (".bg{fill:var(--bg,%(bg)s)}.card{fill:var(--card,%(card)s)}.code{fill:var(--code,%(code)s)}.ln{stroke:var(--line,%(line)s)}"
             ".acc{fill:var(--acc,%(acc)s)}.accs{stroke:var(--acc,%(acc)s);fill:none}.accfg{fill:var(--accfg,%(accfg)s)}"
             ".fg{fill:var(--fg,%(fg)s)}.mut{fill:var(--mut,%(mut)s)}.muts{stroke:var(--mut,%(mut)s);fill:none}"
             ".t{font:600 15px system-ui,-apple-system,'Segoe UI',Roboto,sans-serif}.ts{font:500 12px system-ui,-apple-system,'Segoe UI',Roboto,sans-serif}"
             ".tb{font:700 15px system-ui,-apple-system,'Segoe UI',Roboto,sans-serif}.pd{display:none}") % LIGHT
    css = rules
    if not inline:
        dark = "".join(f"--{n}:{DARK[n]};" for n in names)
        css += f"@media (prefers-color-scheme:dark){{svg{{{dark}}}.pl{{display:none}}.pd{{display:inline}}}}"
    return f"<style>{css}</style>"


def svg(w: int, h: int, body: str, title: str, inline: bool = False, bg: bool = True) -> str:
    panel = f'<rect class="bg" width="{w}" height="{h}" rx="20"/>' if bg else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {w} {h}" role="img" aria-label="{title}">'
            f'<title>{title}</title>{style_block(inline)}{panel}{body}</svg>')


def robot(x: float, y: float, s: float, screen: str | None, uid: str, glow: bool = False) -> str:
    """The robot: a rounded head with the screen, a short neck and a base. Original shapes. Head 200 by 150, screen 160 by 120."""
    img = (f'<image href="{screen}" x="20" y="15" width="160" height="120" clip-path="url(#sc{uid})"/>' if screen else "")
    halo = '<rect x="12" y="7" width="176" height="136" rx="26" class="accs" stroke-width="3" stroke-dasharray="6 6" opacity=".7"/>' if glow else ""
    return (f'<g transform="translate({x} {y}) scale({s})">'
            f'<defs><clipPath id="sc{uid}"><rect x="20" y="15" width="160" height="120" rx="16"/></clipPath></defs>'
            '<ellipse cx="100" cy="212" rx="96" ry="9" fill="#000" opacity=".12"/>'
            '<rect x="34" y="176" width="132" height="32" rx="14" class="code ln" stroke-width="2.5"/>'
            '<rect x="88" y="196" width="24" height="6" rx="3" class="mut" opacity=".55"/>'
            '<rect x="86" y="148" width="28" height="32" rx="6" class="code ln" stroke-width="2.5"/>'
            '<rect x="-10" y="56" width="14" height="38" rx="7" class="code ln" stroke-width="2.5"/>'
            '<rect x="196" y="56" width="14" height="38" rx="7" class="code ln" stroke-width="2.5"/>'
            '<rect x="0" y="0" width="200" height="150" rx="38" class="card ln" stroke-width="3"/>'
            '<rect x="20" y="15" width="160" height="120" rx="16" fill="#000"/>'
            f'{img}{halo}</g>')


def badge(n: int, x: float = 28, y: float = 28) -> str:
    return f'<circle cx="{x}" cy="{y}" r="16" class="acc"/><text x="{x}" y="{y + 5.5}" text-anchor="middle" class="tb accfg">{n}</text>'


def caption(w: int, h: int, text: str) -> str:
    return f'<text x="{w / 2}" y="{h - 22}" text-anchor="middle" class="t fg">{text}</text>'


def pill(x: float, y: float, w: float, text: str, strong: bool = False) -> str:
    cls = "acc" if strong else "card ln"
    tcls = "accfg" if strong else "fg"
    return (f'<rect x="{x}" y="{y}" width="{w}" height="28" rx="14" class="{cls}" stroke-width="1.5"/>'
            f'<text x="{x + w / 2}" y="{y + 19}" text-anchor="middle" class="ts {tcls}" style="font-weight:600">{text}</text>')


def scene_power(r: dict, inline: bool) -> str:
    W, H = 480, 360
    cable = ('<path d="M168 238 C 230 262 250 262 308 262" class="muts" stroke-width="6" stroke-linecap="round"/>'
             '<rect x="304" y="238" width="86" height="48" rx="12" class="code ln" stroke-width="2.5"/>'
             '<rect x="390" y="253" width="14" height="6" rx="3" class="mut"/><rect x="390" y="267" width="14" height="6" rx="3" class="mut"/>'
             '<path d="M347 252 l-9 14 h8 l-3 12 l12 -17 h-8 l4 -9z" class="acc"/>')
    return svg(W, H, badge(1) + robot(140, 40, 1.0, None, "p", glow=True) + cable
               + '<text x="240" y="318" text-anchor="middle" class="t fg">Plug it in. The screen lights up in about 20 seconds.</text>'
               + '<circle cx="240" cy="110" r="3" class="acc" opacity=".0"/>', "Step 1: plug the robot in to power it on", inline)


def scene_hotspot(r: dict, inline: bool) -> str:
    W, H = 480, 360
    body = badge(2) + robot(30, 56, 1.0, data_uri(r["screen-hotspot.png"]), "h")
    # screen is at x 50..210, y 71..191 on the canvas; name line at screen y 135, code line at 191 (of 240)
    ny, cy = 56 + 15 + 135 * .5, 56 + 15 + 191 * .5
    body += (f'<path d="M214 {ny} H 262" class="accs" stroke-width="2.5"/><circle cx="214" cy="{ny}" r="4" class="acc"/>'
             f'<path d="M214 {cy} H 262" class="accs" stroke-width="2.5"/><circle cx="214" cy="{cy}" r="4" class="acc"/>'
             + pill(262, ny - 14, 190, "Its Wi-Fi name", True) + pill(262, cy - 14, 190, "The six-digit code", True)
             + '<text x="360" y="212" text-anchor="middle" class="ts mut">Join that network on your phone or laptop.</text>')
    return svg(W, H, body + '<text x="240" y="318" text-anchor="middle" class="t fg">The robot shows its own Wi-Fi name and a code.</text>', "Step 2: the robot's screen shows its Wi-Fi name and code", inline)


def scene_setup_page(r: dict, inline: bool) -> str:
    W, H = 480, 360
    ph = ('<rect x="64" y="30" width="176" height="296" rx="26" class="code ln" stroke-width="3"/>'
          '<clipPath id="pg"><rect x="72" y="44" width="160" height="268" rx="14"/></clipPath>'
          f'<image class="pl" href="{data_uri(r["page-light.png"])}" x="72" y="44" width="160" height="{160 * 1440 / 780:.1f}" preserveAspectRatio="xMidYMin slice" clip-path="url(#pg)"/>'
          f'<image class="pd" href="{data_uri(r["page-dark.png"])}" x="72" y="44" width="160" height="{160 * 1440 / 780:.1f}" preserveAspectRatio="xMidYMin slice" clip-path="url(#pg)"/>'
          '<rect x="128" y="35" width="48" height="5" rx="2.5" class="mut" opacity=".5"/>')
    # the page is 390 by 720 css px; fields n, p, h sit at about y 300, 372, 444 of 720 -> canvas y 44 + y*0.4122
    k = 160 / 390
    ys = [44 + v * k for v in (318, 392, 466)]
    call = ""
    for yy, label in zip(ys, ("Wi-Fi name", "Wi-Fi password", "Home address")):
        call += f'<path d="M232 {yy:.0f} H 300" class="accs" stroke-width="2.5"/><circle cx="232" cy="{yy:.0f}" r="4" class="acc"/>' + pill(300, yy - 14, 150, label, True)
    return svg(W, H, badge(3) + ph + call + '<text x="372" y="262" text-anchor="middle" class="ts mut">The Home address is optional.</text>'
               + '<text x="240" y="346" text-anchor="middle" class="t fg">Fill in three boxes and press Save.</text>'.replace('y="346"', 'y="344"'),
               "Step 3: the robot's own setup page with the Wi-Fi name, password and Home address boxes marked", inline)


def scene_radar(r: dict, inline: bool) -> str:
    W, H = 480, 360
    cx, cy = 240, 178
    rings = "".join(f'<circle cx="{cx}" cy="{cy}" r="{rr}" class="accs" stroke-width="2" opacity="{op}"/>' for rr, op in ((44, .9), (88, .6), (132, .35)))
    sweep = f'<path d="M{cx} {cy} L{cx + 132} {cy} A132 132 0 0 0 {cx + 132 * 0.5:.0f} {cy - 132 * 0.866:.0f} Z" class="acc" opacity=".16"/>'
    dots = ('<circle cx="170" cy="120" r="6" class="mut" opacity=".6"/><circle cx="330" cy="236" r="6" class="mut" opacity=".6"/>'
            '<circle cx="300" cy="118" r="18" class="acc" opacity=".2"/><circle cx="300" cy="118" r="9" class="acc"/>')
    label = pill(200, 60, 200, "StackChan A1B2: found", True) + f'<path d="M300 92 V 100" class="accs" stroke-width="2"/>'
    me = f'<rect x="{cx - 14}" y="{cy - 8}" width="28" height="18" rx="4" class="fg"/><rect x="{cx - 20}" y="{cy + 12}" width="40" height="5" rx="2.5" class="fg"/>'
    return svg(W, H, badge(4) + rings + sweep + dots + label + me + caption(W, H + 4, "Find robot looks around your network and lists what it sees."), "Step 4: Find robot scans the network and lists the robot", inline)


def scene_pair(r: dict, inline: bool) -> str:
    W, H = 480, 360
    body = badge(5) + robot(24, 52, 0.9, data_uri(r["screen-pair-digits.png"]), "k")
    body += (pill(60, 240, 90, "Keep", True)
             + '<text x="105" y="290" text-anchor="middle" class="ts mut">Tap Keep on the robot</text>'
             + '<text x="105" y="305" text-anchor="middle" class="ts mut">within 60 seconds.</text>')
    # a browser window with the digits typed
    body += ('<rect x="262" y="70" width="190" height="130" rx="12" class="card ln" stroke-width="2.5"/>'
             '<path d="M262 96 H452" class="ln" stroke-width="2"/>'
             '<circle cx="278" cy="83" r="4" class="mut" opacity=".5"/><circle cx="292" cy="83" r="4" class="mut" opacity=".5"/><circle cx="306" cy="83" r="4" class="mut" opacity=".5"/>'
             '<rect x="278" y="116" width="158" height="34" rx="8" class="code accs" stroke-width="2.5"/>'
             '<text x="357" y="139" text-anchor="middle" class="tb fg" style="letter-spacing:.35em">123456</text>'
             '<rect x="326" y="162" width="64" height="26" rx="13" class="acc"/><text x="358" y="180" text-anchor="middle" class="ts accfg" style="font-weight:700">Pair</text>'
             '<text x="357" y="226" text-anchor="middle" class="ts mut">Type the same digits on the host.</text>')
    return svg(W, H, body + '<text x="240" y="330" text-anchor="middle" class="t fg">Match the digits, then keep the pairing.</text>', "Step 5: type the six digits from the robot's screen, then tap Keep on the robot", inline)


def scene_happy(r: dict, inline: bool) -> str:
    W, H = 480, 360
    def star(x: float, y: float, s: float) -> str:
        return f'<path d="M{x} {y - s} L{x + s * .3} {y - s * .3} L{x + s} {y} L{x + s * .3} {y + s * .3} L{x} {y + s} L{x - s * .3} {y + s * .3} L{x - s} {y} L{x - s * .3} {y - s * .3}Z" class="acc"/>'
    body = badge(6) + robot(140, 56, 1.0, data_uri(r["face-bigeyes-happy.png"]), "y")
    body += star(98, 96, 14) + star(398, 80, 10) + star(404, 190, 16) + star(80, 190, 8)
    body += ('<rect x="316" y="30" width="124" height="34" rx="17" class="card ln" stroke-width="2"/><path d="M346 64 l-8 12 l20 -12z" class="card ln" stroke-width="2"/>'
             '<rect x="344" y="62" width="12" height="4" class="card"/>'
             '<text x="378" y="52" text-anchor="middle" class="t fg">Hello!</text>')
    return svg(W, H, body + '<text x="240" y="324" text-anchor="middle" class="t fg">That is it. Say hi.</text>', "Step 6: the robot's first happy face", inline)


def hero(r: dict, dark: bool, slot: bool = False) -> str:
    W, H = 640, 480
    t = DARK if dark else LIGHT
    css = "".join(f"--{k}:{v};" for k, v in t.items())
    glow = f'<ellipse cx="320" cy="236" rx="250" ry="196" class="acc" opacity="{".08" if not dark else ".1"}"/>'
    body = glow + robot(135, 30, 1.85, None if slot else data_uri(r["face-bigeyes-neutral.png"]), "hero" + ("s" if slot else ""))
    s = svg(W, H, body, "The robot with its Big eyes face", inline=True)
    return s.replace("<style>", f'<style>svg{{{css}}}', 1) if True else s


def icon(kind: str, inline: bool = False) -> str:
    paths = {
        "power": '<path d="M32 10 V 30" class="accs" stroke-width="5" stroke-linecap="round"/><path d="M19 17 A 20 20 0 1 0 45 17" class="accs" stroke-width="5" stroke-linecap="round"/>',
        "wifi": ('<path d="M10 26 A 31 31 0 0 1 54 26" class="accs" stroke-width="5" stroke-linecap="round"/>'
                 '<path d="M18 35 A 20 20 0 0 1 46 35" class="accs" stroke-width="5" stroke-linecap="round"/>'
                 '<path d="M26 43 A 9 9 0 0 1 38 43" class="accs" stroke-width="5" stroke-linecap="round"/><circle cx="32" cy="52" r="3.5" class="acc"/>'),
        "pair": ('<rect x="8" y="22" width="30" height="24" rx="8" class="accs" stroke-width="5"/><rect x="26" y="18" width="30" height="24" rx="8" class="accs" stroke-width="5"/>'
                 '<path d="M30 30 l5 5 l9 -10" class="accs" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round" opacity="0"/>'),
    }
    title = {"power": "Power on", "wifi": "Join its Wi-Fi", "pair": "Pair"}[kind]
    return svg(64, 64, paths[kind], title, inline, bg=False)


SCENES = [("step-1-power-on", scene_power, "Power on: plug the robot in"),
          ("step-2-hotspot-screen", scene_hotspot, "Join its Wi-Fi: the robot's screen shows its name and code"),
          ("step-3-setup-page", scene_setup_page, "The robot's setup page: Wi-Fi name, password, Home address"),
          ("step-4-find-robot", scene_radar, "Find robot: the radar"),
          ("step-5-pair-digits", scene_pair, "Pair: six digits, then Keep"),
          ("step-6-happy", scene_happy, "The first happy moment")]
NOTES = {
    "face-bigeyes-neutral.png": "Real renderer output: the Big eyes face, neutral, 320 by 240.",
    "face-bigeyes-blink-1.png": "Real renderer output: the face closing (frame 1 of 3 of a blink).",
    "face-bigeyes-blink-2.png": "Real renderer output: the face at its most closed (frame 2 of 3).",
    "face-bigeyes-blink-3.png": "Real renderer output: the face opening again (frame 3 of 3).",
    "face-bigeyes-happy.png": "Real renderer output: the happy emotion on the Big eyes face.",
    "screen-hotspot.png": "Real renderer output (the unit's own Wi-Fi setup cover): hotspot name and address, placeholder code.",
    "screen-pair-digits.png": "Real renderer output of the unit's cover screen, carrying the words the unit shows when it pairs (placeholder digits). The unit's own pairing line is a message, not a separate screen; the cover is the nearest real drawing.",
    "page-light.png": "The real setup page (patches P01 and TN03) in a headless browser, light tokens, three fields marked.",
    "page-dark.png": "The same page with the dark tokens.",
}


def build_all() -> dict[str, bytes]:
    r = real_renders()
    r["page-light.png"] = shoot_page(False)
    r["page-dark.png"] = shoot_page(True)
    files: dict[str, bytes] = dict(r)
    for name, fn, _ in SCENES:
        files[f"{name}.svg"] = fn(r, False).encode()
    for k in ("power", "wifi", "pair"):
        files[f"icon-{k}.svg"] = icon(k).encode()
    files["hero-light.svg"] = hero(r, False).encode()
    files["hero-dark.svg"] = hero(r, True).encode()
    files["hero-body-light.svg"] = hero(r, False, slot=True).encode()
    files["hero-body-dark.svg"] = hero(r, True, slot=True).encode()
    for name in ("hero-light", "hero-dark"):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "h.svg"
            p.write_bytes(files[f"{name}.svg"])
            png = Path(tmp) / "h.png"
            subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--screenshot={png}", "--window-size=640,480",
                            "--force-device-scale-factor=1.5", f"file://{p}"], check=True, capture_output=True, timeout=60)
            files[f"{name}.png"] = png.read_bytes()
    files["hero-blink.css"] = HERO_CSS.encode()
    return files


HERO_CSS = """/* Blink for the hero picture. Stack the three screen frames over hero-body-light.svg (or -dark) and play this.
   The body file has an empty black screen at x 20..180, y 15..135 of a 200 by 150 head (the percent offsets below match it at the hero's scale of 1.85). */
.hero{position:relative;width:640px;max-width:100%;aspect-ratio:4/3}
.hero>img,.hero .eyes img{position:absolute}
.hero>img{inset:0;width:100%;height:100%}
.hero .eyes{position:absolute;left:26.9%;top:12%;width:46.25%;aspect-ratio:4/3}
.hero .eyes img{inset:0;width:100%;height:100%;border-radius:6%}
.hero .eyes .b1,.hero .eyes .b2,.hero .eyes .b3{opacity:0;animation:blink 5s infinite}
.hero .eyes .b1{animation-name:blink1}.hero .eyes .b2{animation-name:blink2}.hero .eyes .b3{animation-name:blink3}
@keyframes blink1{0%,92%,96.6%,100%{opacity:0}93%,96%{opacity:1}}
@keyframes blink2{0%,93%,96%,100%{opacity:0}94%,95.4%{opacity:1}}
@keyframes blink3{0%,95.4%,98%,100%{opacity:0}96%,97%{opacity:1}}
@media (prefers-reduced-motion:reduce){.hero .eyes img.b1,.hero .eyes img.b2,.hero .eyes img.b3{animation:none}}
"""


def provenance(files: dict[str, bytes]) -> str:
    lines = ["# First-run artwork provenance", "",
             "Original art made for this project by `scripts/firstrun-art.py` (one script, run again to refresh: `host/.venv/bin/python scripts/firstrun-art.py`).",
             "No third-party art. The robot body, scenes and icons are original SVG shapes in the dashboard color tokens (`docs-site/assets/site.css`).",
             "The face, blink and robot-screen PNGs are real output of the virtual unit's renderers (the unit's own drawing code). The setup-page PNGs are the",
             "real setup page text of patches P01 and TN03 in a headless browser. Both folders (`host/maipai_body/assets/firstrun/`, `docs-site/assets/firstrun/`)",
             "hold the same files; `host/tests/test_firstrun_art.py` checks the hashes below.", "",
             "License: AGPL-3.0, as the repository. The robot drawing is not the maker's art and carries no maker marks.", "", "What each file is:", ""]
    for n in sorted(files):
        if n in NOTES:
            lines.append(f"- `{n}`: {NOTES[n]}")
    for name, _, title in SCENES:
        lines.append(f"- `{name}.svg`: {title}. Drawn art; the robot screen inside it is a real render.")
    lines += ["- `icon-power.svg`, `icon-wifi.svg`, `icon-pair.svg`: Power on, Join its Wi-Fi, Pair (64 by 64, accent color).",
              "- `hero-light.svg/png`, `hero-dark.svg/png`: the robot with the Big eyes face on a light and a dark panel.",
              "- `hero-body-light.svg`, `hero-body-dark.svg`: the same robot with an empty screen; `hero-blink.css` stacks the three blink frames on it.",
              "- Drawn, not rendered: the Keep button and the browser window in step 5 (the renderer does not draw them); the robot body.", "",
              "sha256 lines:", "", "```"]
    for n in sorted(files):
        lines.append(f"{hashlib.sha256(files[n]).hexdigest()}  {n}")
    lines.append("```")
    return "\n".join(lines) + "\n"


def sheet(files: dict[str, bytes], r_real: dict[str, bytes]) -> str:
    def uri(n: str) -> str:
        return data_uri(files[n])
    inl = {name: fn(files, True) for name, fn, _ in SCENES}
    icons = {k: icon(k, True) for k in ("power", "wifi", "pair")}
    tk = lambda t: "".join(f"--{k}:{v};" for k, v in t.items())
    steps = "".join(f'<figure class="card">{inl[name]}<figcaption>{title}</figcaption></figure>' for name, _, title in SCENES)
    ic = "".join(f'<figure class="card ic">{icons[k]}<figcaption>{t}</figcaption></figure>' for k, t in (("power", "Power on"), ("wifi", "Join its Wi-Fi"), ("pair", "Pair")))
    real = "".join(f'<figure class="card"><img src="{uri(n)}" width="320" height="240" alt="{NOTES[n]}"><figcaption>{n}<br><small>{NOTES[n]}</small></figcaption></figure>'
                   for n in ("face-bigeyes-neutral.png", "face-bigeyes-blink-1.png", "face-bigeyes-blink-2.png", "face-bigeyes-blink-3.png",
                             "face-bigeyes-happy.png", "screen-hotspot.png", "screen-pair-digits.png"))
    pages = "".join(f'<figure class="card"><img src="{uri(n)}" height="420" alt="{NOTES[n]}"><figcaption>{n}<br><small>{NOTES[n]}</small></figcaption></figure>' for n in ("page-light.png", "page-dark.png"))
    hero_light = f'<div class="hero"><img src="{data_uri(files["hero-body-light.svg"], "image/svg+xml")}" alt=""><div class="eyes"><img class="b0" src="{uri("face-bigeyes-neutral.png")}" alt="">' \
                 f'<img class="b1" src="{uri("face-bigeyes-blink-1.png")}" alt=""><img class="b2" src="{uri("face-bigeyes-blink-2.png")}" alt=""><img class="b3" src="{uri("face-bigeyes-blink-3.png")}" alt=""></div></div>'
    hero_dark = hero_light.replace("hero-body-light", "hero-body-dark")
    hero_dark = f'<div class="hero"><img src="{data_uri(files["hero-body-dark.svg"], "image/svg+xml")}" alt=""><div class="eyes"><img class="b0" src="{uri("face-bigeyes-neutral.png")}" alt="">' \
                f'<img class="b1" src="{uri("face-bigeyes-blink-1.png")}" alt=""><img class="b2" src="{uri("face-bigeyes-blink-2.png")}" alt=""><img class="b3" src="{uri("face-bigeyes-blink-3.png")}" alt=""></div></div>'
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>First-run artwork review</title><style>
:root{{{tk(LIGHT)}color-scheme:light}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{{tk(DARK)}color-scheme:dark}}}}
:root[data-theme=dark]{{{tk(DARK)}color-scheme:dark}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 system-ui,-apple-system,sans-serif;padding:16px}}
main{{max-width:1100px;margin:auto}}h1{{font-size:1.5rem}}h2{{font-size:1.1rem;margin:2rem 0 .5rem;border-bottom:1px solid var(--line);padding-bottom:6px}}
p{{color:var(--mut);max-width:70ch}}small{{color:var(--mut)}}
button{{font:inherit;color:var(--fg);background:var(--card);border:1px solid var(--line);border-radius:8px;padding:6px 12px;cursor:pointer}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px}}
figure.card{{margin:0;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px}}
figure.card svg,figure.card img{{width:100%;height:auto;display:block;border-radius:8px}}figcaption{{font-size:.875rem;margin-top:6px}}
figure.ic svg{{width:72px;margin:0 auto}}figure.ic{{text-align:center}}
.heroes{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]) .pl{{display:none}}:root:not([data-theme=light]) .pd{{display:inline}}}}
:root[data-theme=dark] .pl{{display:none}}:root[data-theme=dark] .pd{{display:inline}}
.panel{{border-radius:16px;padding:12px;border:1px solid var(--line)}}.panel.l{{background:#f7f8fa}}.panel.d{{background:#12161b}}
{HERO_CSS}
</style></head><body><main>
<h1>First-run artwork: Add a robot</h1>
<p>Everything for the app track in one page. Drawn in the dashboard colors, rounded and minimal. Faces and robot screens are real output of the virtual unit's renderers; the setup page is the real page text. Nothing here has been shown on a physical unit. <button id="t" type="button">Switch light and dark</button></p>
<h2>Hero: Big eyes, with a blink</h2>
<p>Two backgrounds, so you can judge both. The blink is three real frames on a still body, run by <code>hero-blink.css</code> (off for people who ask for less motion).</p>
<div class="heroes"><div class="panel l">{hero_light}</div><div class="panel d">{hero_dark}</div></div>
<h2>Six steps</h2><div class="grid">{steps}</div>
<h2>Icons</h2><div class="grid" style="grid-template-columns:repeat(auto-fill,minmax(140px,1fr))">{ic}</div>
<h2>Real renders used inside the scenes</h2><div class="grid">{real}</div>
<h2>The real setup page (phone width)</h2><div class="grid" style="grid-template-columns:repeat(auto-fill,minmax(260px,1fr))">{pages}</div>
<h2>What is drawn and what is real</h2>
<p>Real: the faces, the blink frames, the Wi-Fi setup screen, the pairing words screen, the setup page. Drawn: the robot body, the cable and plug, the phone and browser frames, the radar, the Keep button, the sparkles. The unit's pairing line is a message, not its own screen, so step 5 uses the unit's cover screen with the same words.</p>
<script>document.getElementById('t').onclick=function(){{var r=document.documentElement,d=r.dataset.theme==='dark'||(!r.dataset.theme&&matchMedia('(prefers-color-scheme:dark)').matches);r.dataset.theme=d?'light':'dark'}}</script>
</main></body></html>"""


def main() -> None:
    files = build_all()
    for out in OUTS:
        out.mkdir(parents=True, exist_ok=True)
        for old in out.iterdir():
            if old.is_file() and old.name not in files and old.name != "PROVENANCE.md":
                old.unlink()
        for n, b in files.items():
            (out / n).write_bytes(b)
        (out / "PROVENANCE.md").write_text(provenance(files))
    if "--sheet" in sys.argv:
        dest = Path(sys.argv[sys.argv.index("--sheet") + 1])
        dest.write_text(sheet(files, files))
        print("sheet", dest)
    print("firstrun-art: wrote", len(files), "files to", ", ".join(str(o.relative_to(ROOT)) for o in OUTS))


if __name__ == "__main__":
    main()
