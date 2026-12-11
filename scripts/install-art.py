#!/usr/bin/env python3
"""Draws the artwork for installing the firmware as the first step of "Add a robot", and its review sheet.

Original SVG in the same style as the first-run artwork (scripts/firstrun-art.py: dashboard color tokens, rounded, minimal; light and dark by media
query). The robot's face inside the pictures is the real Big eyes render from the first-run folder. Nothing is shown on a physical unit.
Usage: host/.venv/bin/python scripts/install-art.py [--sheet OUT.html]      (writes host/maipai_body/assets/install/ and docs-site/assets/install/)
PENDING: docs/design/provisioning.md is not written and the firmware has not defined the QR screen: robot-screen-qr.svg is a DRAFT drawn from the
notes in firmware-state.md (a Wi-Fi QR plus the setup code), and the QR pattern in the pictures is illustrative, not a scannable code.
Placement: host-side development tool; no firmware change. Upstream: none."""
from __future__ import annotations

import hashlib
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("fra", ROOT / "scripts" / "firstrun-art.py")
fra = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fra)
svg, robot, badge, pill, data_uri = fra.svg, fra.robot, fra.badge, fra.pill, fra.data_uri
OUTS = [ROOT / "host" / "maipai_body" / "assets" / "install", ROOT / "docs-site" / "assets" / "install"]
FACE = (ROOT / "host" / "maipai_body" / "assets" / "firstrun" / "face-bigeyes-neutral.png").read_bytes()


def laptop(x: float, y: float, s: float = 1.0, dim: bool = False, screen: str = "") -> str:
    op = ' opacity=".45"' if dim else ""
    return (f'<g transform="translate({x} {y}) scale({s})"{op}><rect x="0" y="0" width="120" height="78" rx="9" class="card ln" stroke-width="3"/>'
            f'<rect x="8" y="8" width="104" height="62" rx="4" class="code"/>{screen}'
            '<path d="M-12 84 H 132 L 124 96 H 4 Z" class="code ln" stroke-width="2.5" stroke-linejoin="round"/>'
            '<rect x="46" y="86" width="28" height="4" rx="2" class="mut" opacity=".5"/></g>')


def cable(d: str) -> str:
    return f'<path d="{d}" class="muts" stroke-width="6" stroke-linecap="round"/>'


def plug(x: float, y: float, rot: int = 0) -> str:
    return f'<g transform="translate({x} {y}) rotate({rot})"><rect x="-9" y="-6" width="18" height="12" rx="4" class="fg"/><rect x="-5" y="-2.5" width="10" height="5" rx="2.5" class="card"/></g>'


def robot_back(x: float, y: float, s: float, ring: bool = True, button: bool = False) -> str:
    """The robot seen from behind: plain head, base with the back USB-C socket (the one used for installing)."""
    r = ('<rect x="76" y="188" width="48" height="26" rx="13" class="accs" stroke-width="3" stroke-dasharray="5 5"/>' if ring else "")
    return (f'<g transform="translate({x} {y}) scale({s})"><ellipse cx="100" cy="222" rx="96" ry="9" fill="#000" opacity=".12"/>'
            '<rect x="34" y="176" width="132" height="38" rx="14" class="code ln" stroke-width="2.5"/>'
            '<rect x="86" y="148" width="28" height="32" rx="6" class="code ln" stroke-width="2.5"/>'
            '<rect x="-10" y="56" width="14" height="38" rx="7" class="code ln" stroke-width="2.5"/><rect x="196" y="56" width="14" height="38" rx="7" class="code ln" stroke-width="2.5"/>'
            '<rect x="0" y="0" width="200" height="150" rx="38" class="card ln" stroke-width="3"/>'
            '<rect x="70" y="60" width="60" height="6" rx="3" class="mut" opacity=".35"/><rect x="70" y="76" width="60" height="6" rx="3" class="mut" opacity=".35"/>'
            '<rect x="86" y="196" width="28" height="10" rx="5" class="fg"/>' + r
            + ('<rect x="64" y="132" width="52" height="16" rx="8" class="accs" stroke-width="3" stroke-dasharray="5 5"/><rect x="72" y="136" width="36" height="8" rx="4" class="acc"/><circle cx="130" cy="140" r="5" fill="#46BE6E"/>' if button else "") + '</g>')


def qr(x: float, y: float, cell: float, n: int = 21) -> str:
    """An illustrative QR-like pattern (finder squares and fixed pseudo-random modules). Not a scannable code."""
    out = [f'<rect x="{x - cell}" y="{y - cell}" width="{(n + 2) * cell}" height="{(n + 2) * cell}" rx="{cell}" fill="#fff"/>']
    def finder(fx: int, fy: int) -> str:
        return (f'<rect x="{x + fx * cell}" y="{y + fy * cell}" width="{7 * cell}" height="{7 * cell}" fill="#000"/>'
                f'<rect x="{x + (fx + 1) * cell}" y="{y + (fy + 1) * cell}" width="{5 * cell}" height="{5 * cell}" fill="#fff"/>'
                f'<rect x="{x + (fx + 2) * cell}" y="{y + (fy + 2) * cell}" width="{3 * cell}" height="{3 * cell}" fill="#000"/>')
    out += [finder(0, 0), finder(n - 7, 0), finder(0, n - 7)]
    v = 1234567
    for j in range(n):
        for i in range(n):
            if (i < 8 and j < 8) or (i >= n - 8 and j < 8) or (i < 8 and j >= n - 8):
                continue
            v = (v * 1103515245 + 12345) & 0x7FFFFFFF
            if (v >> 16) & 1:
                out.append(f'<rect x="{x + i * cell}" y="{y + j * cell}" width="{cell}" height="{cell}" fill="#000"/>')
    return "".join(out)


def title(w: int, h: int, text: str, sub: str = "") -> str:
    s = f'<text x="{w / 2}" y="{h - 40 if sub else h - 22}" text-anchor="middle" class="t fg">{text}</text>'
    if sub:
        s += f'<text x="{w / 2}" y="{h - 20}" text-anchor="middle" class="ts mut">{sub}</text>'
    return s


def lock(x: float, y: float, s: float = 1.0) -> str:
    return (f'<g transform="translate({x} {y}) scale({s})"><path d="M-9 -4 V-11 a9 9 0 0 1 18 0 V-4" class="accs" stroke-width="4"/>'
            '<rect x="-14" y="-5" width="28" height="22" rx="6" class="acc"/><circle cx="0" cy="6" r="3" class="accfg"/></g>')


# ---- the route cards (320 by 220) ----
def card_this(inl: bool) -> str:
    W, H = 320, 220
    return svg(W, H, laptop(30, 50, 0.9) + cable("M138 112 C 160 150 170 150 196 150") + plug(200, 150, 90)
               + robot(206, 56, 0.4, data_uri(FACE), "ra") + title(W, H, "Plug into this computer", "Install from this browser."), "Route: plug the robot into this computer", inl)


def card_other(inl: bool) -> str:
    W, H = 320, 220
    arrow = '<path d="M112 78 H 164" class="accs" stroke-width="3.5" stroke-linecap="round" stroke-dasharray="1 8"/><path d="M158 70 l10 8 l-10 8" class="accs" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>'
    return svg(W, H, laptop(14, 48, 0.62, dim=True) + arrow + laptop(176, 48, 0.62) + cable("M236 108 C 236 128 250 130 262 130") + plug(266, 130, 90)
               + robot(240, 100, 0.26, data_uri(FACE), "rb") + title(W, H, "Plug into another computer", "Open this page there."), "Route: plug the robot into a different computer", inl)


def card_done(inl: bool) -> str:
    W, H = 320, 220
    ok = '<circle cx="196" cy="62" r="18" class="acc"/><path d="M187 62 l7 7 l12 -14" class="accfg" fill="none" stroke="currentColor" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round" style="color:var(--accfg,#fff)"/>'
    return svg(W, H, robot(100, 20, 0.5, data_uri(FACE), "rc") + ok + title(W, H, "Already installed", "Go straight to Wi-Fi."), "Route: the robot already has the software", inl)


# ---- the steps (480 by 360) ----
def scene_cable(inl: bool) -> str:
    W, H = 480, 360
    body = (badge(1) + robot_back(60, 40, 0.9) + cable("M186 224 C 240 292 300 284 340 232") + plug(178, 224, 90)
            + laptop(340, 150, 1.05) + plug(340, 232, 0)
            + pill(16, 262, 160, "The socket on the back", True) + '<path d="M96 262 L 140 232" class="accs" stroke-width="2.5"/>')
    return svg(W, H, body + title(W, H, "Use the USB-C socket on the back of the base.", "A data cable, not a charge-only one."), "Plug a USB-C data cable into the socket on the back of the base", inl)


def scene_boot(inl: bool) -> str:
    """The robot from the side: the small reset button with its green light on, a finger holding it."""
    W, H = 480, 360
    robot_side = ('<g transform="translate(70 44)"><ellipse cx="110" cy="250" rx="100" ry="9" fill="#000" opacity=".12"/>'
                  '<rect x="30" y="206" width="160" height="40" rx="14" class="code ln" stroke-width="2.5"/>'
                  '<rect x="96" y="178" width="28" height="32" rx="6" class="code ln" stroke-width="2.5"/>'
                  '<rect x="20" y="20" width="180" height="160" rx="40" class="card ln" stroke-width="3"/>'
                  '<rect x="48" y="52" width="124" height="86" rx="14" fill="#000" opacity=".9"/>'
                  '<rect x="56" y="196" width="108" height="6" rx="3" class="mut" opacity=".35"/>'
                  # the small reset button on the side, under the head, with its green light on
                  '<rect x="186" y="150" width="26" height="14" rx="7" class="acc"/>'
                  '<circle cx="199" cy="176" r="12" fill="#46BE6E" opacity=".25"/><circle cx="199" cy="176" r="5" fill="#46BE6E"/></g>')
    finger = ('<g><path d="M410 232 C 380 232 340 222 318 206 L 300 188 C 292 180 298 170 308 172 L 330 178" fill="none" class="muts" stroke-width="0"/>'
              '<rect x="296" y="178" width="120" height="34" rx="17" class="card ln" stroke-width="2.5" transform="rotate(-18 296 195)"/>'
              '<circle cx="300" cy="193" r="17" class="card ln" stroke-width="2.5" transform="rotate(-18 296 195)"/>'
              '<rect x="296" y="186" width="8" height="12" rx="4" class="code" transform="rotate(-18 296 195)"/></g>')
    secs = "".join(f'<circle cx="{150 + i * 34}" cy="40" r="13" class="acc"/><text x="{150 + i * 34}" y="45" text-anchor="middle" class="ts accfg" style="font-weight:700">{i + 1}</text>' for i in range(3))
    body = (badge(2) + robot_side + finger + secs + '<text x="262" y="45" class="ts fg" style="font-weight:600">about 3 seconds</text>'
            + pill(284, 118, 140, "Small reset button", True) + '<path d="M354 146 L 290 188" class="accs" stroke-width="2.5"/>'
            + '<text x="240" y="300" text-anchor="middle" class="ts fg" style="font-weight:600">Press and hold the small reset button on the robot for about 3 seconds,</text>'
            + '<text x="240" y="320" text-anchor="middle" class="ts fg" style="font-weight:600">until its green light comes on.</text>')
    return svg(W, H, body, "Press and hold the small reset button on the robot for about 3 seconds, until its green light comes on.", inl)


def scene_flash(inl: bool) -> str:
    W, H = 480, 360
    bar = ('<rect x="60" y="238" width="360" height="22" rx="11" class="code ln" stroke-width="2"/>'
           '<rect x="60" y="238" width="224" height="22" rx="11" class="acc"/>'
           '<text x="420" y="284" text-anchor="end" class="tb fg">62%</text><text x="60" y="284" class="ts mut">Installing. Keep the cable plugged in.</text>')
    packets = "".join(f'<circle cx="{200 + i * 22}" cy="160" r="{3 + (i % 3)}" class="acc" opacity="{.35 + .13 * (i % 5)}"/>' for i in range(5))
    return svg(W, H, badge(3) + laptop(48, 96, 0.95) + cable("M162 150 H 330") + packets + robot(330, 56, 0.7, None, "fl") + bar
               + title(W, H, "Installing the software.", "Do not unplug or close this window."), "The software is being installed: a progress bar at sixty-two percent", inl)


def scene_wifi(inl: bool) -> str:
    W, H = 480, 360
    form = ('<rect x="70" y="40" width="250" height="220" rx="16" class="card ln" stroke-width="3"/>'
            '<text x="92" y="74" class="t fg">Your Wi-Fi</text>'
            '<text x="92" y="106" class="ts mut">Network name</text><rect x="92" y="112" width="206" height="32" rx="8" class="code accs" stroke-width="2.5"/><text x="104" y="133" class="ts fg">Home Wi-Fi</text>'
            '<text x="92" y="170" class="ts mut">Password</text><rect x="92" y="176" width="206" height="32" rx="8" class="code ln" stroke-width="2"/><text x="104" y="199" class="tb fg">• • • • • • • •</text>'
            '<rect x="92" y="220" width="90" height="28" rx="14" class="acc"/><text x="137" y="239" text-anchor="middle" class="ts accfg" style="font-weight:700">Save</text>')
    note = lock(372, 100, 1.6) + pill(330, 134, 126, "Stays on this", True) + pill(330, 168, 126, "computer", True)
    return svg(W, H, badge(4) + form + note + title(W, H, "Type the Wi-Fi name and password.", "It goes to the robot over the cable."), "Type the Wi-Fi name and password; they stay on this computer", inl)


def scene_qr(inl: bool) -> str:
    W, H = 480, 360
    scr = (f'<rect x="20" y="15" width="160" height="120" rx="16" fill="#000"/>' + qr(60, 28, 3.6))
    phone = ('<rect x="262" y="40" width="130" height="236" rx="24" class="code ln" stroke-width="3"/><rect x="270" y="58" width="114" height="200" rx="12" fill="#000" opacity=".85"/>'
             '<path d="M286 96 v-14 h14 M368 96 v-14 h-14 M286 214 v14 h14 M368 214 v14 h-14" class="accs" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>'
             '<rect x="304" y="130" width="46" height="46" fill="#fff" opacity=".9"/><rect x="298" y="124" width="58" height="58" fill="none" stroke="currentColor" stroke-width="0"/>'
             '<rect x="310" y="136" width="14" height="14" fill="#000"/><rect x="330" y="136" width="14" height="14" fill="#000"/><rect x="310" y="156" width="14" height="14" fill="#000"/>'
             '<rect x="317" y="46" width="28" height="5" rx="2.5" class="mut" opacity=".5"/>')
    body = (badge(5) + '<g transform="translate(30 70) scale(1)">' + robot(0, 0, 1.0, None, "qr").replace('<rect x="20" y="15" width="160" height="120" rx="16" fill="#000"/>', scr, 1) + '</g>'
            + phone + '<path d="M236 130 H 262" class="accs" stroke-width="3" stroke-dasharray="2 7" stroke-linecap="round"/>')
    return svg(W, H, body + title(W, H, "Point your phone at the robot's screen.", "It joins the robot's Wi-Fi and opens the setup page."), "Scan the QR code on the robot's screen with your phone to join its Wi-Fi", inl)


def robot_screen_qr(inl: bool) -> str:
    """DRAFT of the robot's own screen (320 by 240) while setup is open: a Wi-Fi QR and the setup code. The firmware has not defined this screen."""
    W, H = 320, 240
    t = 'font:600 17px system-ui,sans-serif;fill:#fff'
    body = (qr(26, 36, 6.2) + f'<text x="176" y="70" style="{t}">Scan to set up</text><text x="176" y="100" style="font:500 14px system-ui,sans-serif;fill:#cfd6dd">stackchan-A1B2</text>'
            f'<text x="176" y="146" style="font:500 13px system-ui,sans-serif;fill:#cfd6dd">Setup code</text><text x="176" y="176" style="font:700 26px ui-monospace,Menlo,monospace;fill:#fff;letter-spacing:.08em">123456</text>'
            '<text x="26" y="228" style="font:500 12px system-ui,sans-serif;fill:#9aa5b1">Or type http://192.168.4.1</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="Draft of the robot screen: a QR code, the Wi-Fi name and the setup code"><title>Draft of the robot screen: a QR code, the Wi-Fi name and the setup code</title>'
            f'<rect width="{W}" height="{H}" fill="#000"/>{body}</svg>')


# ---- errors (480 by 360) ----
def err_badge(x: float, y: float) -> str:
    return (f'<g transform="translate({x} {y})"><path d="M0 -20 L20 14 L-20 14 Z" class="acc" stroke-linejoin="round" stroke="var(--acc,#1b63c4)" stroke-width="6"/>'
            '<rect x="-2" y="-8" width="4" height="12" rx="2" class="accfg"/><circle cx="0" cy="9" r="2.4" class="accfg"/></g>')


def err_nocable(inl: bool) -> str:
    W, H = 480, 360
    body = (laptop(40, 90, 1.0) + cable("M132 186 C 160 220 190 224 214 224") + plug(222, 224, 90) + robot(300, 60, 0.7, None, "e1")
            + '<path d="M246 224 H 290" class="muts" stroke-width="3" stroke-dasharray="3 9" stroke-linecap="round"/>' + err_badge(240, 170))
    return svg(W, H, body + title(W, H, "No robot found.", "Plug the cable into both ends, then try a different cable or port."), "Error: no robot found, the cable is not connected", inl)


def err_busy(inl: bool) -> str:
    W, H = 480, 360
    win = ('<rect x="280" y="70" width="150" height="104" rx="12" class="card ln" stroke-width="2.5"/><path d="M280 96 H430" class="ln" stroke-width="2"/>'
           '<circle cx="296" cy="83" r="4" class="mut" opacity=".5"/><text x="355" y="140" text-anchor="middle" class="ts fg" style="font-weight:700">Another app</text>'
           '<text x="355" y="158" text-anchor="middle" class="ts mut">is using the robot</text>')
    body = laptop(60, 90, 1.0) + cable("M132 186 C 170 206 200 206 230 190") + plug(236, 188, 0) + win + err_badge(240, 120)
    return svg(W, H, body + title(W, H, "The port is busy.", "Close other apps that use the robot, then try again."), "Error: the port is busy, another app is using the robot", inl)


def err_driver(inl: bool) -> str:
    W, H = 480, 360
    chip = ('<rect x="304" y="96" width="72" height="72" rx="14" class="card ln" stroke-width="3"/><rect x="322" y="114" width="36" height="36" rx="8" class="code ln" stroke-width="2.5"/>'
            + "".join(f'<rect x="{x}" y="86" width="5" height="10" rx="2" class="mut"/><rect x="{x}" y="168" width="5" height="10" rx="2" class="mut"/>' for x in (318, 335, 352))
            + "".join(f'<rect x="294" y="{y}" width="10" height="5" rx="2" class="mut"/><rect x="376" y="{y}" width="10" height="5" rx="2" class="mut"/>' for y in (112, 128, 144)))
    body = laptop(60, 100, 1.0, screen="") + cable("M190 188 H 296") + chip + err_badge(340, 62)
    return svg(W, H, body + title(W, H, "This computer needs a driver.", "Install the USB serial driver for the robot, then unplug and plug in again."), "Error: this computer needs a USB serial driver", inl)


def scene_qr_card(inl: bool) -> str:
    """The setup page address as a QR card on a computer screen, with a phone scanning it."""
    W, H = 480, 360
    scr = ('<rect x="8" y="8" width="104" height="62" rx="4" class="code"/>')
    comp = laptop(40, 70, 1.5) + '<g transform="translate(0 0)">' + qr(88, 88, 4.2, 21).replace('fill="#fff"', 'fill="#fff"') + '</g>'
    phone = ('<rect x="318" y="60" width="104" height="196" rx="22" class="code ln" stroke-width="3"/><rect x="326" y="76" width="88" height="164" rx="10" fill="#000" opacity=".85"/>'
             '<path d="M340 118 v-12 h12 M400 118 v-12 h-12 M340 190 v12 h12 M400 190 v12 h-12" class="accs" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>'
             '<rect x="352" y="130" width="36" height="36" fill="#fff" opacity=".9"/><rect x="357" y="135" width="10" height="10" fill="#000"/><rect x="373" y="135" width="10" height="10" fill="#000"/><rect x="357" y="151" width="10" height="10" fill="#000"/>')
    return svg(W, H, comp + phone + '<path d="M300 150 H 318" class="accs" stroke-width="3" stroke-dasharray="2 7" stroke-linecap="round"/>'
               + title(W, H, "Scan the card with your phone.", "It opens the robot's setup page."), "A QR code card on a computer screen with a phone scanning it to open the setup page", inl)


SCENES = [
    ("route-this-computer", card_this, "Route card: plug into this computer"),
    ("route-another-computer", card_other, "Route card: plug into another computer"),
    ("route-already-installed", card_done, "Route card: already installed"),
    ("step-1-cable-and-port", scene_cable, "Step 1: USB-C cable in the back socket"),
    ("step-2-hold-reset", scene_boot, "Step 2 (if it does not show up): press and hold the small reset button for about 3 seconds, until its green light comes on"),
    ("step-3-flashing", scene_flash, "Step 3: installing, with a progress bar"),
    ("step-4-wifi-and-lock", scene_wifi, "Step 4: Wi-Fi name and password, stays on this computer"),
    ("step-5-qr-join", scene_qr, "Step 5: phone scans the robot's screen QR"),
    ("qr-card-on-computer", scene_qr_card, "QR card on a computer screen with a phone scanning it"),
    ("robot-screen-qr-draft", robot_screen_qr, "DRAFT: the robot's own screen with the QR (firmware has not defined it)"),
    ("error-no-cable", err_nocable, "Error: cable not found"),
    ("error-port-busy", err_busy, "Error: port busy"),
    ("error-driver", err_driver, "Error: driver missing"),
]


def build() -> dict[str, bytes]:
    return {f"{n}.svg": fn(False).encode() for n, fn, _ in SCENES}


def provenance(files: dict[str, bytes]) -> str:
    L = ["# Install-flow artwork provenance", "",
         "Original SVG made for this project by `scripts/install-art.py` (reuses the helpers and tokens of `scripts/firstrun-art.py`). No third-party art.",
         "Same files in `host/maipai_body/assets/install/` and `docs-site/assets/install/`; `host/tests/test_install_art.py` checks the hashes below.",
         "License: AGPL-3.0, as the repository. Light and dark: each file switches by `prefers-color-scheme`.", "",
         "Facts the pictures rest on (check them on the bench before the words go final):",
         "- The back USB-C socket carries data and power (bench evidence 2026-11-18, `scripts/virtual-unit/hw.py` notes). The side socket also works; the pictures show the back one.",
         "- Download mode: press and hold the small reset button, a flush pill-shaped key under the controller, for about 3 seconds until the green light comes on (owner statement 2026-11-20; `docs/plan/view-requests.md`). The robot has no boot button. Quick settings > Reset (hold 3 s on the screen) is a different thing, and Change Wi-Fi is a row in Settings > Wi-Fi. This sentence must be verified with a photo of the real robot (docs/design/install-wizard.md); the owner confirms at the first real flash. The drawing position is illustrative.",
         "- The QR join, the progress percent and the error wording are DRAFTS: `docs/design/provisioning.md` does not exist yet.", "",
         "Drawn, not rendered: everything. The face inside the robot in the route cards is the real Big eyes render from `assets/firstrun/`.",
         "The QR patterns are illustrative and are NOT scannable. `robot-screen-qr-draft.svg` is a draft of the robot's screen; re-render it from the virtual unit once the firmware defines the screen.", "",
         "Files:", ""]
    for n, _, t in SCENES:
        L.append(f"- `{n}.svg`: {t}.")
    L += ["", "sha256 lines:", "", "```"] + [f"{hashlib.sha256(files[n]).hexdigest()}  {n}" for n in sorted(files)] + ["```"]
    return "\n".join(L) + "\n"


def sheet(files: dict[str, bytes]) -> str:
    tk = lambda t: "".join(f"--{k}:{v};" for k, v in t.items())
    figs = "".join(f'<figure class="card">{fn(True)}<figcaption>{t}</figcaption></figure>' for n, fn, t in SCENES)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Install artwork review</title><style>
:root{{{tk(fra.LIGHT)}color-scheme:light}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{{tk(fra.DARK)}color-scheme:dark}}}}
:root[data-theme=dark]{{{tk(fra.DARK)}color-scheme:dark}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 system-ui,-apple-system,sans-serif;padding:16px}}main{{max-width:1100px;margin:auto}}
h1{{font-size:1.5rem}}h2{{font-size:1.1rem;margin:2rem 0 .5rem;border-bottom:1px solid var(--line);padding-bottom:6px}}p{{color:var(--mut);max-width:70ch}}
button{{font:inherit;color:var(--fg);background:var(--card);border:1px solid var(--line);border-radius:8px;padding:6px 12px;cursor:pointer}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px}}
figure.card{{margin:0;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px}}figure.card svg{{width:100%;height:auto;display:block;border-radius:8px}}figcaption{{font-size:.875rem;margin-top:6px}}
</style></head><body><main><h1>Install artwork: the first step of Add a robot</h1>
<p>Three routes, five steps, three errors and a draft of the robot's own QR screen. Same style as the first-run artwork. Nothing here has been shown on a physical unit. <button id="t" type="button">Switch light and dark</button></p>
<h2>Everything</h2><div class="grid">{figs}</div>
<h2>What is a draft</h2><p>The QR patterns are illustrative and not scannable. The robot's QR screen, the progress percent and the error words are drafts until docs/design/provisioning.md and the firmware define them. The reset hold (about 3 seconds, until the green light) is the owner's statement, not measured by us.</p>
<script>document.getElementById('t').onclick=function(){{var r=document.documentElement,d=r.dataset.theme==='dark'||(!r.dataset.theme&&matchMedia('(prefers-color-scheme:dark)').matches);r.dataset.theme=d?'light':'dark'}}</script></main></body></html>"""


def main() -> None:
    files = build()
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
        dest.write_text(sheet(files))
    print("install-art: wrote", len(files), "files")


if __name__ == "__main__":
    main()
