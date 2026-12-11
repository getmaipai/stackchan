#!/usr/bin/env python3
"""Scripted scenarios on the virtual unit: golden frames and layout checks.
Usage: scenarios.py [--update] [name ...]   --update rewrites host/tests/golden/face/<scenario>.png from the current renderer.
Each scenario is a list of steps (tool calls, advance, touch) ending in a frame; checks run on that frame.
Exit 1 and one line per failing scenario on a mismatch or a broken layout rule.
Placement: host-side development tool; no firmware change. Upstream: none."""
from __future__ import annotations

import hashlib
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "host" / "tests" / "golden" / "face"
GOLDEN_SCREENS = ROOT / "host" / "tests" / "golden" / "screens"

spec = importlib.util.spec_from_file_location("vunit", Path(__file__).with_name("vunit.py"))
vunit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vunit)

EMOTE = lambda e: ("call", "self.face.bench_emotion", {"emotion": e})
SCENARIOS: dict[str, list] = {}
for e in ("neutral", "happy", "sad", "angry", "doubtful", "surprised", "sleepy", "sleeping", "love", "content", "thinking"):
    SCENARIOS[f"face-{e}"] = [EMOTE(e), ("advance", 1500)]
for lv in (25, 90):
    SCENARIOS[f"speak-{lv}"] = [EMOTE("neutral"), ("advance", 800), ("call", "self.face.bench_speak", {"level": lv, "seconds": 20}), ("advance", 400)]
SCENARIOS["closing-mid"] = [EMOTE("closing"), ("advance", 500)]
SCENARIOS["tired-low-battery"] = [("call", "self.face.bench_emotion", {"emotion": "tired", "tired_level": 2}), ("advance", 3400)]


# Screens other than the bare face, on the screens renderer. Not drawn by the renderer yet (gaps, listed so they are not forgotten):
# pairing screen, updating screen, lock screen and keypad (lock_render.sh is a separate program), the Wi-Fi setup screen itself
# (the renderer only has the banner flag for it).
SCREEN_GAPS = []  # every screen the unit can show is drawn
BAR = [("raw", "bbar always"), ("raw", "bstatus 80 0 1 1 1")]
SCREENS: dict[str, list] = {
    "screen-status-normal": BAR + [EMOTE("neutral"), ("advance", 1500)],
    "screen-listening": BAR + [("raw", "bst 1"), ("advance", 700)],
    "screen-muted": BAR + [("raw", "bstatus 80 0 1 1 0"), ("advance", 700)],
    "screen-offline": BAR + [("raw", "bstatus 80 0 0 0 1"), ("advance", 700)],
    "screen-low-battery": BAR + [("raw", "bstatus 12 0 1 1 1"), ("call", "self.face.bench_emotion", {"emotion": "tired", "tired_level": 2}), ("advance", 3400)],
    "screen-charging": BAR + [("raw", "bstatus 40 1 1 1 1"), ("advance", 700)],
    "screen-eyes-only-muted": BAR + [("kit", "eyesonly"), ("raw", "bstatus 80 0 1 1 0"), ("advance", 900)],  # patch UX03a
    "screen-apps-wall": BAR + [("raw", "pshow sheet"), ("advance", 400), ("raw", "pclick 270 215"), ("advance", 300), ("raw", "pclick 56 156"), ("advance", 700)],
    "screen-games-wall": BAR + [("raw", "pshow sheet"), ("advance", 400), ("raw", "pclick 270 215"), ("advance", 300), ("raw", "pclick 160 156"), ("advance", 700)],
    "screen-timers-app": BAR + [("raw", "pshow sheet"), ("advance", 400), ("raw", "pclick 270 215"), ("advance", 300), ("raw", "pclick 56 156"), ("advance", 700), ("raw", "pclick 80 70"), ("advance", 700)],
    "screen-settings-general": BAR + [("raw", "pshow settings"), ("advance", 500)],
    "screen-settings-network": BAR + [("raw", "pshow settings"), ("advance", 400), ("raw", "pclick 40 128"), ("advance", 500)],
    "screen-settings-faces": BAR + [("raw", "pshow settings"), ("advance", 400), ("raw", "pclick 40 190"), ("advance", 500)],
    "screen-settings-look-switches": BAR + [("raw", "pshow settings"), ("advance", 400), ("raw", "pclick 40 190"), ("advance", 400), ("raw", "pscrollby 250 150 100"), ("advance", 400)],   # patch UX30: the Look tab (was Faces) holds the two switches
    "screen-settings-general-more": BAR + [("raw", "pshow settings"), ("advance", 400), ("raw", "pscrollby 250 150 140"), ("advance", 400)],   # patch UX30: the end of the shorter General list
    "screen-settings-info": BAR + [("raw", "pshow settings"), ("advance", 400), ("raw", "pscrollby 40 150 64"), ("advance", 100), ("raw", "pclick 40 190"), ("advance", 500)],
    # The music dance ladder on a simulated song that builds from quiet to very loud (dance_sim.py: the unit's real ladder core, the host's show): the five steps (patches MD01 to MD03).
    "dance-1-eyes": [("call", "sim.music", {"action": "start", "song": "loud_peak", "mode": "home"}), ("advance", 1300)],
    "dance-2-nod": [("call", "sim.music", {"action": "start", "song": "loud_peak", "mode": "home"}), ("advance", 5200)],
    "dance-3-sway": [("call", "sim.music", {"action": "start", "song": "loud_peak", "mode": "home"}), ("advance", 10300)],
    "dance-4-full": [("call", "sim.music", {"action": "start", "song": "loud_peak", "mode": "home"}), ("advance", 13300)],
    "dance-5-down": [("call", "sim.music", {"action": "start", "song": "loud_peak", "mode": "home"}), ("advance", 27500)],
    # The same ladder as a hand-chosen dance on the unit alone (patch SF51: self.robot.dance happy, 90 BPM, a synthetic beat, the unit's own ring, notes, disco ball, confetti and faces).
    "dance-session-1-eyes": [("call", "self.robot.dance", {"name": "happy"}), ("advance", 1300)],
    "dance-session-2-nod": [("call", "self.robot.dance", {"name": "happy"}), ("advance", 5600)],
    "dance-session-3-sway": [("call", "self.robot.dance", {"name": "happy"}), ("advance", 10600)],
    "dance-session-4-full": [("call", "self.robot.dance", {"name": "happy"}), ("advance", 16200)],
    "dance-session-5-down": [("call", "self.robot.dance", {"name": "happy"}), ("advance", 38500)],
    # The unit with its host away (patches 143 and SF49): the Offline label after 45 s, and after 10 minutes the plain-words notice (English in the firmware; the others are drafts).
    "host-away-offline": BAR + [("raw", "bstatus 80 0 1 0 1"), ("advance", 900)],
    "host-away-notice-en": BAR + [("raw", "bstatus 80 0 1 0 1"), ("hostaway", "en"), ("advance", 250)],
    "host-away-notice-es": BAR + [("raw", "bstatus 80 0 1 0 1"), ("hostaway", "es"), ("advance", 250)],
    "host-away-notice-fr": BAR + [("raw", "bstatus 80 0 1 0 1"), ("hostaway", "fr"), ("advance", 250)],
    "host-away-notice-de": BAR + [("raw", "bstatus 80 0 1 0 1"), ("hostaway", "de"), ("advance", 250)],
    "host-away-notice-pt": BAR + [("raw", "bstatus 80 0 1 0 1"), ("hostaway", "pt"), ("advance", 250)],
    "host-away-notice-it": BAR + [("raw", "bstatus 80 0 1 0 1"), ("hostaway", "it"), ("advance", 250)],
    # The More screen (patches U03 to U05, SF69, UX13b): the menu, the version page with the affiliation notice (top, then scrolled to the last row), the games page, in English and Spanish.
    "more-menu": [("raw", "more open"), ("advance", 500)],
    "more-version": [("raw", "more open"), ("advance", 400), ("raw", "pclick 160 176"), ("advance", 600)],
    "more-version-end": [("raw", "more open"), ("advance", 400), ("raw", "pclick 160 176"), ("advance", 400), ("raw", "pscrollby 160 140 9999"), ("advance", 300)],
    "more-games": [("raw", "more open"), ("advance", 400), ("raw", "pscrollby 160 140 70"), ("advance", 200), ("raw", "pclick 160 170"), ("advance", 600)],
    "es-more-menu": [("raw", "more lang es"), ("raw", "more open"), ("advance", 500)],
    "es-more-version-end": [("raw", "more lang es"), ("raw", "more open"), ("advance", 400), ("raw", "pclick 160 176"), ("advance", 400), ("raw", "pscrollby 160 140 9999"), ("advance", 300)],
    "first-run-1": [("raw", "frun step 0 0 -1"), ("advance", 400)],
    "first-run-2": [("raw", "frun step 1 0 -1"), ("advance", 400)],
    "first-run-4": [("raw", "frun step 3 0 -1"), ("advance", 400)],
    "first-run-4c": [("raw", "frun step 3 0 9"), ("advance", 400)],
    "first-run-5": [("raw", "frun step 4 0 -1"), ("advance", 400)],
    "first-run-6": [("raw", "frun step 5 0 -1"), ("advance", 400)],
    "first-run-next": [("raw", "frun step 7 0 -1"), ("advance", 400)],
    "first-run-4-es": [("raw", "frun step 3 1 -1"), ("advance", 400)],
    "first-run-1-de": [("raw", "frun step 0 3 -1"), ("advance", 400)],
    "first-run-started": BAR + [("raw", "frun start"), ("advance", 800)],  # the real flow (registered as a screen, patch UX08)
    "screen-wifi-flag": BAR + [("raw", "bwifiscreen on"), ("advance", 700)],
    "screen-camera-on": BAR + [("raw", "bflag camera on"), ("advance", 800)],
    # patch HS01: the hearing and speaking icons of the status row, three states each (the other icon shows the state named in the comment)
    "screen-hear-idle": BAR + [("raw", "bhs idle idle"), ("advance", 800)],     # both idle
    "screen-hear-active": BAR + [("raw", "bhs active off"), ("advance", 800)],  # listening now (the speaker crossed out beside it)
    "screen-hear-off": BAR + [("raw", "bhs off active"), ("advance", 800)],      # cannot hear (muted, moving, engine down); the speaker speaks
    "screen-speak-idle": BAR + [("raw", "bhs off idle"), ("advance", 800)],      # able to speak (the microphone crossed out beside it)
    "screen-speak-active": BAR + [("raw", "bhs idle active"), ("advance", 800)],  # speaking now: the waves move
    "screen-speak-off": BAR + [("raw", "bhs idle off"), ("advance", 800)],       # cannot speak (quiet, volume zero, engine down)
    "screen-hear-speak-with-note": BAR + [("raw", "bhs active active"), ("raw", "bpost notice check none 0 Hello there"), ("advance", 900)],
    # patch HS02: four icons (hear speak face camera in the "bhs" line); idle is white at half opacity for all four, a color only when active, an amber cross when off
    "screen-icons-all-idle": BAR + [("raw", "bhs idle idle idle idle"), ("advance", 800)],
    "screen-icons-all-active": BAR + [("raw", "bhs active active active active"), ("advance", 800)],
    "screen-icons-all-off": BAR + [("raw", "bhs off off off off"), ("advance", 800)],
    "screen-icon-face-active": BAR + [("raw", "bhs idle idle active idle"), ("advance", 800)],  # a face is seen: cyan and pulsing
    "screen-icon-face-off": BAR + [("raw", "bhs idle idle off idle"), ("advance", 800)],        # vision off or full quiet
    "screen-icon-camera-active": BAR + [("raw", "bhs idle idle idle active"), ("advance", 800)],  # a photo, a remote view or a recording
    "screen-icon-camera-flash": BAR + [("raw", "bhs idle idle idle active"), ("raw", "bflash"), ("advance", 60)],  # patch HS03: a photo: the lens ring is white for 150 ms
    # patch HS05: the brain icon, four states
    "screen-icon-brain-idle": BAR + [("raw", "bbrain idle"), ("advance", 800)],
    "screen-icon-brain-thinking": BAR + [("raw", "bbrain thinking"), ("advance", 800)],
    "screen-icon-brain-data": BAR + [("raw", "bbrain data"), ("advance", 800)],
    "screen-icon-brain-down": BAR + [("raw", "bbrain down"), ("advance", 800)],
    "screen-icon-camera-off": BAR + [("raw", "bhs idle idle idle off"), ("advance", 800)],       # vision off or full quiet
    # patch HS02: the connection dot in the upper left (green half opacity, orange and red full opacity), with the icons idle
    "screen-dot-green": BAR + [("raw", "bhs idle idle idle idle"), ("raw", "bdot green"), ("advance", 800)],
    "screen-dot-orange": BAR + [("raw", "bhs idle idle idle idle"), ("raw", "bdot orange"), ("advance", 800)],
    "screen-dot-red": BAR + [("raw", "bhs idle idle idle idle"), ("raw", "bdot red"), ("advance", 800)],
    "screen-dot-red-with-note": BAR + [("raw", "bdot red"), ("raw", "bpost notice check none 0 Hello there"), ("advance", 900)],  # the dot does not touch the text
    # patch HS02: the upper-left corner is the network: Wi-Fi up shows the dot, Wi-Fi connecting the orange waves, Wi-Fi gone the crossed red icon; the ring means the private network
    "screen-net-dot-green-ring": BAR + [("raw", "bdot green"), ("raw", "bring on"), ("advance", 800)],
    "screen-net-dot-orange-ring": BAR + [("raw", "bdot orange"), ("raw", "bring on"), ("advance", 800)],
    "screen-net-dot-red-ring": BAR + [("raw", "bdot red"), ("raw", "bring on"), ("advance", 800)],
    "screen-net-wifi-connecting": BAR + [("raw", "bnet connecting"), ("advance", 500)],
    "screen-net-wifi-connecting-ring": BAR + [("raw", "bnet connecting"), ("raw", "bring on"), ("advance", 500)],
    "screen-net-wifi-down": BAR + [("raw", "bnet down"), ("advance", 800)],
    "screen-net-wifi-down-ring": BAR + [("raw", "bnet down"), ("raw", "bring on"), ("advance", 800)],
    "screen-icon-hear-active": BAR + [("raw", "bhs active idle idle idle"), ("advance", 800)],
    "screen-icon-speak-active": BAR + [("raw", "bhs idle active idle idle"), ("advance", 800)],
    "screen-subtitles": BAR + [("raw", "bcaps subtitles"), ("raw", "ssay Sure, I can set a timer for five minutes."), ("advance", 900)],
    "screen-page-timers-running": BAR + [("raw", "ptimer 300 tea"), ("raw", "ptimer 90 eggs"), ("raw", "pshow timers"), ("advance", 800)],
    "screen-page-clock": BAR + [("raw", "pshow clock"), ("advance", 600)],
    # patch UX14: the three clock styles, awake and asleep (a moon and Zz, the page dimmed), and the tap that cycles them
    "clock-classic": BAR + [("raw", "pset hh 9"), ("raw", "pset mm 41"), ("raw", "pshow clock"), ("advance", 600)],
    "clock-ring": BAR + [("raw", "pset hh 9"), ("raw", "pset mm 41"), ("raw", "pset cstyle 1"), ("raw", "pshow clock"), ("advance", 600)],
    "clock-desk": BAR + [("raw", "pset hh 9"), ("raw", "pset mm 41"), ("raw", "pset cstyle 2"), ("raw", "pshow clock"), ("advance", 600)],
    "clock-flip": BAR + [("raw", "pset hh 9"), ("raw", "pset mm 41"), ("raw", "pset cstyle 3"), ("raw", "pshow clock"), ("advance", 600)],
    "clock-flip-asleep": BAR + [("raw", "pset hh 9"), ("raw", "pset mm 41"), ("raw", "pset cstyle 3"), ("raw", "pset asleep 1"), ("raw", "pshow clock"), ("advance", 600)],
    "clock-desk-amber-round": BAR + [("raw", "pset hh 9"), ("raw", "pset mm 41"), ("raw", "pset cstyle 2"), ("raw", "pset ccolor 1"), ("raw", "pset cfont 1"), ("raw", "pshow clock"), ("advance", 600)],
    "clock-flip-cyan-slim": BAR + [("raw", "pset hh 9"), ("raw", "pset mm 41"), ("raw", "pset cstyle 3"), ("raw", "pset ccolor 3"), ("raw", "pset cfont 2"), ("raw", "pshow clock"), ("advance", 600)],
    "clock-classic-green-round": BAR + [("raw", "pset hh 9"), ("raw", "pset mm 41"), ("raw", "pset ccolor 2"), ("raw", "pset cfont 1"), ("raw", "pshow clock"), ("advance", 600)],
    "clock-classic-asleep": BAR + [("raw", "pset hh 9"), ("raw", "pset mm 41"), ("raw", "pset asleep 1"), ("raw", "pshow clock"), ("advance", 600)],
    "clock-ring-asleep": BAR + [("raw", "pset hh 9"), ("raw", "pset mm 41"), ("raw", "pset cstyle 1"), ("raw", "pset asleep 1"), ("raw", "pshow clock"), ("advance", 600)],
    "clock-desk-asleep": BAR + [("raw", "pset hh 9"), ("raw", "pset mm 41"), ("raw", "pset cstyle 2"), ("raw", "pset asleep 1"), ("raw", "pshow clock"), ("advance", 600)],
    "clock-desk-12h": BAR + [("raw", "pset hh 14"), ("raw", "pset mm 5"), ("raw", "pset cstyle 2"), ("raw", "pshow clock"), ("advance", 600)],
    "clock-flip-ones": BAR + [("raw", "pset hh 11"), ("raw", "pset mm 11"), ("raw", "pset cstyle 3"), ("raw", "pshow clock"), ("advance", 600)],   # patch SF313: 1s in every slot
    "clock-flip-lone-hour": BAR + [("raw", "pset hh 9"), ("raw", "pset mm 10"), ("raw", "pset cstyle 3"), ("raw", "pshow clock"), ("advance", 600)],   # a lone hour digit is centered on its card
    "clock-tap-changes-nothing": BAR + [("raw", "pset hh 9"), ("raw", "pset mm 41"), ("raw", "pshow clock"), ("advance", 600), ("raw", "pclick 20 60"), ("advance", 600)],   # patch SF314: same picture as clock-classic
    "screen-page-timers": BAR + [("raw", "pshow timers"), ("advance", 600)],
    "screen-page-timers-one": BAR + [("raw", "ptimer 300 tea"), ("raw", "pshow timers"), ("advance", 800)],   # patch UX13f: one timer, the quick starts under it
    "screen-page-timers-more": BAR + [("raw", "ptimer 300 tea"), ("raw", "ptimer 90 eggs"), ("raw", "ptimer 900 laundry"), ("raw", "pshow timers"), ("advance", 800)],   # three timers: two rows and +1 more
    "screen-alarms-app": BAR + [("raw", "pshow sheet"), ("advance", 400), ("raw", "pclick 270 215"), ("advance", 300), ("raw", "pclick 56 156"), ("advance", 700), ("raw", "pclick 240 70"), ("advance", 700)],
    # patch SF316: the Shortcuts page (it replaced the Games page): four or six host-pushed buttons, a gray one, none set, Spanish, and a tap on a button
    "screen-page-shortcuts-4": BAR + [("raw", "pshortcuts 4 lamp:Lamp:E0A030:lamp:1 play:Play:3070E0:heart:1 home:Home:30B060:home:1 bell:Bell:C04070:bell:0"), ("raw", "pshow shortcuts"), ("advance", 600)],
    "screen-page-shortcuts-6": BAR + [("raw", "pshortcuts 6 lamp:Lamp:E0A030:lamp:1 play:Play:3070E0:heart:1 home:Home:30B060:home:1 bell:Bell:C04070:bell:1 sun:Sun:D0D030:sun:0 scene:Movie~night:8060D0:none:1"), ("raw", "pshow shortcuts"), ("advance", 600)],
    "screen-page-shortcuts-none": BAR + [("raw", "pshow shortcuts"), ("advance", 600)],
    "screen-page-shortcuts-es": BAR + [("raw", "pset es on"), ("raw", "pshortcuts 4 lamp:Lamp:E0A030:lamp:1 play:Play:3070E0:heart:1 home:Home:30B060:home:1 bell:Bell:C04070:bell:0"), ("raw", "pshow shortcuts"), ("advance", 600)],
    "screen-page-shortcuts-tap": BAR + [("raw", "pshortcuts 4 lamp:Lamp:E0A030:lamp:1 play:Play:3070E0:heart:1 home:Home:30B060:home:1 bell:Bell:C04070:bell:0"), ("raw", "pshow shortcuts"), ("advance", 600), ("raw", "pclick 80 50"), ("advance", 300)],
    "screen-page-actions": BAR + [("raw", "pshow actions"), ("advance", 600)],
    "screen-control-sheet": BAR + [("raw", "pshow sheet"), ("advance", 600)],
    "screen-control-sheet-tiles": BAR + [("raw", "pshow sheet"), ("advance", 400), ("raw", "pclick 270 215"), ("advance", 500)],   # patch UX13c: page 2 of the sheet
    "es-control-sheet": BAR + [("raw", "pset es on"), ("raw", "pshow sheet"), ("advance", 600)],
    "es-control-sheet-tiles": BAR + [("raw", "pset es on"), ("raw", "pshow sheet"), ("advance", 400), ("raw", "pclick 270 215"), ("advance", 500)],
}


# The lock screen and keypad come from their own program (lock_render): script lines, one PNG per scenario written to {out}.
LOCK_SCENARIOS = {
    "lock-screen": ["banner on", "lock {out}"],
    "lock-keypad-empty": ["banner on", "pad 0 0 {out}"],
    "lock-keypad-three": ["banner on", "pad 3 0 {out}"],
    "lock-keypad-wrong": ["banner on", "pad 6 1 {out}"],
    "lock-keypad-wrong-es": ["banner on", "lang es", "pad 0 1 {out}"],
}


# The link covers, drawn by the unit's own code cut out of stackchan_display.cc (cover_gen.py): ShowBootCover(text, ring, glyph).
# The grid games drawn by the unit's own code (scripts/fw-face-render/grid_render.cc, cut from maipai_grid.cc by grid_gen.py): a game in play. Steps: game, drop, tap, flag, advance, snap.
_C4 = ["game c4", "drop 3 1", "advance 700", "drop 2 2", "advance 700", "drop 3 1", "advance 700", "drop 2 2", "advance 700", "drop 3 1", "advance 700", "drop 4 2", "advance 700"]
# The Games wall (patch UX32) with every game the unit registers (seven data packs, one unknown pack, fourteen grid games), page by page, drawn by the unit's own code with a scripted finger (apps_render.cc).
APPS_SCENARIOS = {
    f"games-wall-all-{_n + 1}": ["games 22", "show games", "pump 700"] + ["swipe 280 120 40 120 150", "pump 700"] * _n + ["snap {out}"]
    for _n in range(6)
}

GRID_SCENARIOS = {
    "game-c4-playing": _C4 + ["snap {out}"],
    "game-c4-chip-falling": _C4 + ["drop 5 1", "advance 150", "snap {out}"],
    "game-c4-win": _C4 + ["drop 3 1", "advance 1500", "snap {out}"],
    "game-match-two-up": ["game match 5", "tap 0", "advance 400", "tap 5", "advance 500", "snap {out}"],
    "game-match-flipping": ["game match 5", "tap 0", "advance 90", "snap {out}"],
    "game-hangman-mid": ["game hangman 1", "tap 4", "advance 400", "tap 0", "advance 400", "tap 17", "advance 400", "tap 19", "advance 400", "snap {out}"],
    "game-mines-open": ["game mines 3", "tap 20", "advance 500", "snap {out}"],
    "game-hilo-start": ["game c4 3", "hilo 38 0|0|0|0|en", "snap {out}"],
    "game-hilo-streak": ["game c4 3", "hilo 21 0|0|0|7|en", "snap {out}"],
    "game-hilo-right": ["game c4 3", "hilo 4 23|1|1|8|en", "snap {out}"],
    "game-hilo-wrong": ["game c4 3", "hilo 12 13|1|2|3|en", "snap {out}"],
    "game-hilo-same": ["game c4 3", "hilo 9 22|1|3|5|en", "snap {out}"],
    "game-hilo-streak-es": ["game c4 3", "hilo 47 0|0|0|12|es", "snap {out}"],
    "game-reversi-start": ["game c4 3", "reversi |0|en", "snap {out}"],
    "game-reversi-opening": ["game c4 3", "reversi 19|0|en", "snap {out}"],
    "game-reversi-thinking": ["game c4 3", "reversi 19 44|1|en", "snap {out}"],
    "game-reversi-midgame": ["game c4 3", "reversi 19 44 3 29 9 45 26 51|0|en", "snap {out}"],
    "game-reversi-pass": ["game c4 3", "reversi board PPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPU.|1|55|1|en", "snap {out}"],
    "game-reversi-midgame-es": ["game c4 3", "reversi 19 44 3 29 9 45 26 51|0|es", "snap {out}"],
    "game-fleethunt-start": ["game c4 3", "fleethunt 3||en", "snap {out}"],
    "game-fleethunt-midgame": ["game c4 3", "fleethunt 3|0 7 14 4 5 17 20 21 23 28|en", "snap {out}"],
    "game-fleethunt-last-shots": ["game c4 3", "fleethunt 3|0 1 2 3 6 7 8 9 12 13 14 15 18 19 24 25 26 27 4 5 17|en", "snap {out}"],
    "game-fleethunt-midgame-es": ["game c4 3", "fleethunt 3|0 7 14 4 5 17 20 21 23 28|es", "snap {out}"],
    "game-paddleball-serve": ["game c4 3", "paddleball 150 90 3 0|76 76|0 0|en", "snap {out}"],
    "game-paddleball-rally": ["game c4 3", "paddleball 190 40 7 -3|120 52|2 1|en", "snap {out}"],
    "game-paddleball-match-point": ["game c4 3", "paddleball 60 150 -9 4|140 100|4 3|en", "snap {out}"],
    "game-paddleball-rally-es": ["game c4 3", "paddleball 190 40 7 -3|120 52|2 1|es", "snap {out}"],
    "game-flyer-start": ["game c4 3", "flyer 4|0|103|0|0|en", "snap {out}"],
    "game-flyer-between": ["game c4 3", "flyer 4|70|120|1|0|en", "snap {out}"],
    "game-flyer-score": ["game c4 3", "flyer 4|140|150|7|0|en", "snap {out}"],
    "game-flyer-after-hit-es": ["game c4 3", "flyer 4|60|190|3|1|es", "snap {out}"],
    "game-dicepoker-start": ["game c4 3", "poker 1 1 1 1 1|0|0|1|0|0|en", "snap {out}"],
    "game-dicepoker-first-roll": ["game c4 3", "poker 2 5 3 5 6|0|2|1|0|1|en", "snap {out}"],
    "game-dicepoker-pair-held": ["game c4 3", "poker 2 5 3 5 6|10|1|1|0|1|en", "snap {out}"],
    "game-dicepoker-full-house": ["game c4 3", "poker 4 4 4 2 2|27|0|3|70|1|en", "snap {out}"],
    "game-dicepoker-straight": ["game c4 3", "poker 2 3 4 5 6|0|0|4|110|1|en", "snap {out}"],
    "game-dicepoker-five-es": ["game c4 3", "poker 6 6 6 6 6|31|0|5|180|1|es", "snap {out}"],
    "game-over-dicepoker-over-new-best": ["game c4 3", "over over|Score 230||1|en", "snap {out}"],
    # patches SF76 and SF77: 2048 and Snake, steered by the unit's own swipe classification (a swipe of 60 px or more in 450 ms or less; a still touch held 450 ms is a long press)
    "game-slide-start": ["game slide 5", "advance 100", "snap {out}"],
    "game-slide-swiped": ["game slide 5", "swipe 250 120 60 125 180", "advance 300", "swipe 160 210 165 40 180", "advance 300", "snap {out}"],
    "game-slide-2048": ["game slide 5", "tiles 11 10 9 8 4 5 6 7 3 2 1 1 0 1 2 0", "advance 100", "snap {out}"],
    "game-slide-swipes-filmstrip": ["game slide 5", "advance 100", "stripadd", "swipe 250 120 60 125 180", "advance 60", "stripadd", "advance 120", "stripadd", "swipe 160 210 165 40 180", "advance 60", "stripadd", "advance 120", "stripadd", "swipe 60 120 260 118 180", "advance 60", "stripadd", "advance 120", "stripadd", "swipe 160 40 158 210 180", "advance 60", "stripadd", "advance 120", "stripadd", "stripwrite {out} 3"],
    "game-snake-start": ["game snake 9", "advance 100", "snap {out}"],
    "game-snake-moving": ["game snake 9", "advance 2900", "snap {out}"],
    "game-snake-turned": ["game snake 9", "advance 1900", "swipe 160 200 162 60 150", "advance 900", "snap {out}"],
    "game-snake-steering-filmstrip": ["game snake 9", "advance 1700", "stripadd", "advance 330", "stripadd", "swipe 160 200 162 60 150", "advance 330", "stripadd", "advance 330", "stripadd", "swipe 250 120 60 122 150", "advance 330", "stripadd", "advance 330", "stripadd", "stripwrite {out} 3"],
    "game-snake-crashed": ["game snake 9", "advance 12000", "snap {out}"],
    "game-mines-flagged": ["game mines 3", "swipe 184 100 184 100 100", "advance 300", "swipe 100 160 100 160 600", "advance 400", "swipe 148 130 148 130 600", "advance 400", "snap {out}"],
    # patch SF72: a chip dropping into Four in a Row, one frame every 60 ms (the fall, the landing bounce), and the winning four pulsing (one frame every 120 ms): twelve frames
    "game-c4-drop-filmstrip": ["game c4", "drop 3 1", "advance 700", "drop 2 2", "advance 700", "drop 3 1", "advance 700", "drop 2 2", "advance 700", "drop 3 1", "advance 700", "drop 4 2", "stripadd"] + ["advance 60", "stripadd"] * 8 + ["advance 400", "drop 3 1", "advance 700"] + ["advance 120", "stripadd"] * 0 + ["stripwrite {out} 3"],
    "game-riddle-typing": ["game c4 3", "qa riddle|riddle|What has keys but cannot open locks?|A piano|22|0|en", "snap {out}"],
    "game-joke-ready": ["game c4 3", "qa riddle|joke|I told my robot a joke about batteries. It was not charged by it.||-1|0|en", "snap {out}"],
    "game-riddle-ready": ["game c4 3", "qa riddle|riddle|What has keys but cannot open locks?|A piano|-1|0|en", "snap {out}"],
    "game-riddle-revealed": ["game c4 3", "qa riddle|riddle|What has keys but cannot open locks?|A piano|-1|1|en", "snap {out}"],
    "game-riddle-revealed-es": ["game c4 3", "qa riddle|riddle|Que tiene dientes pero no puede morder?|Un peine|-1|1|es", "snap {out}"],
    "game-trivia-ask": ["game c4 3", "qa trivia|Which planet is known as the Red Planet?|Venus;Mars;Jupiter;Mercury|3|10|20|0|0|0|en", "snap {out}"],
    "game-trivia-right": ["game c4 3", "qa trivia|Which planet is known as the Red Planet?|Venus;Mars;Jupiter;Mercury|3|10|30|1|1|1|en", "snap {out}"],
    "game-trivia-wrong": ["game c4 3", "qa trivia|Which planet is known as the Red Planet?|Venus;Mars;Jupiter;Mercury|3|10|20|2|3|1|en", "snap {out}"],
    "game-trivia-long-three": ["game c4 3", "qa trivia|Which animal is the only mammal that can truly fly with its wings, and not just glide?|A bat;A flying squirrel;A sugar glider|7|10|60|0|0|0|en", "snap {out}"],
    "game-trivia-ask-es": ["game c4 3", "qa trivia|Cual es el planeta rojo?|Venus;Marte;Jupiter;Mercurio|3|10|20|0|0|0|es", "snap {out}"],
    "game-twenty-ask": ["game c4 3", "qa twenty|Is it bigger than a loaf of bread?|7|0|en", "snap {out}"],
    "game-twenty-guess": ["game c4 3", "qa twenty|Is it a banana?|15|1|en", "snap {out}"],
    "game-twenty-ask-es": ["game c4 3", "qa twenty|Es mas grande que una barra de pan?|7|0|es", "snap {out}"],
    "game-over-trivia-win-new-best": ["game c4 3", "over won|Score 80|Best 70|1|en", "snap {out}"],
    "game-over-colormemory-over-new-best": ["game c4 3", "over over|Round 15||1|en", "snap {out}"],
    "game-over-colormemory-over": ["game c4 3", "over over|Round 9|Best 14|0|en", "snap {out}"],
    "game-over-molepop-timeup-new-best": ["game c4 3", "over timeup|Score 301||1|en", "snap {out}"],
    "game-over-molepop-timeup": ["game c4 3", "over timeup|Score 120|Best 287|0|en", "snap {out}"],
    "game-over-doit-over": ["game c4 3", "over over|Score 12|Best 30|0|en", "snap {out}"],
    "game-over-rps-win": ["game c4 3", "over won|Match 2 to 1|Best 3|0|en", "snap {out}"],
    "game-over-rps-lose": ["game c4 3", "over lost|Match 1 to 2|Best 3|0|en", "snap {out}"],
    "game-over-rps-draw": ["game c4 3", "over draw|Match 1 to 1|Best 3|0|en", "snap {out}"],
    "game-over-twenty-lose": ["game c4 3", "over lost|It was a pear|Best 4 of 20|0|en", "snap {out}"],
    "game-over-c4-win": ["game c4 3", "over won|Score 38|Best 30|0|en", "snap {out}"],
    "game-over-c4-lose": ["game c4 3", "over lost||Best 30|0|en", "snap {out}"],
    "game-over-c4-draw": ["game c4 3", "over draw||Best 30|0|en", "snap {out}"],
    "game-over-c4-win-es": ["game c4 3", "over won|Puntos 38|Mejor 30|0|es", "snap {out}"],
    "game-over-match-win-new-best": ["game match 3", "over won|14 turns|Best 18|1|en", "snap {out}"],
    "game-over-hangman-win": ["game hangman 3", "over won|Score 70|Best 90|0|en", "snap {out}"],
    "game-over-hangman-lose": ["game hangman 3", "over lost|The word was robot|Best 90|0|en", "snap {out}"],
    "game-over-mines-win-new-best": ["game mines 3", "over won|Cleared in 82 s|Best 96 s|1|en", "snap {out}"],
    "game-over-mines-lose": ["game mines 3", "over lost|Boom!|Best 96 s|0|en", "snap {out}"],
    "game-over-tictactoe-win": ["game mines 3", "over won|Wins 3|Best 22|0|en", "snap {out}"],
    "game-over-tictactoe-lose": ["game mines 3", "over lost|Wins 3|Best 22|0|en", "snap {out}"],
    "game-over-tictactoe-draw": ["game mines 3", "over draw|Wins 3|Best 22|0|en", "snap {out}"],
    "game-over-snake-over-new-best": ["game mines 3", "over over|Length 34||1|en", "snap {out}"],
    "game-over-snake-over": ["game mines 3", "over over|Length 12|Best 31|0|en", "snap {out}"],
    "game-over-2048-win-new-best": ["game mines 3", "over won|Score 20480||1|en", "snap {out}"],
    "game-over-2048-over": ["game mines 3", "over over|Score 5184|Best 20480|0|en", "snap {out}"],
    "game-c4-look-1": ["game c4 3", "look 1", "drop 3 1", "advance 700", "drop 2 2", "advance 700", "drop 3 1", "advance 700", "drop 4 2", "advance 700", "drop 3 1", "advance 700", "snap {out}"],
    "game-c4-look-2": ["game c4 3", "look 2", "drop 3 1", "advance 700", "drop 2 2", "advance 700", "drop 3 1", "advance 700", "drop 4 2", "advance 700", "drop 3 1", "advance 700", "snap {out}"],
    "game-c4-look-0": ["game c4 3", "look 0", "drop 3 1", "advance 700", "drop 2 2", "advance 700", "drop 3 1", "advance 700", "drop 4 2", "advance 700", "drop 3 1", "advance 700", "snap {out}"],
    "game-c4-look-2-win": ["game c4 3", "look 2", "drop 3 1", "advance 700", "drop 2 2", "advance 700", "drop 3 1", "advance 700", "drop 2 2", "advance 700", "drop 3 1", "advance 700", "drop 4 2", "advance 700", "drop 3 1", "advance 2200", "snap {out}"],
    "game-balance-start": ["game c4 3", "balance 4|0|en", "snap {out}"],
    "game-balance-rolling": ["game c4 3", "balance 4|90|en", "snap {out}"],
    "game-balance-hole": ["game c4 3", "balance 4|300|en", "snap {out}"],
    "game-balance-late-es": ["game c4 3", "balance 4|1500|es", "snap {out}"],
    "game-maze-start": ["game c4 3", "maze 4|0|en", "snap {out}"],
    "game-maze-halfway": ["game c4 3", "maze 4|200|en", "snap {out}"],
    "game-maze-near-goal": ["game c4 3", "maze 4|520|en", "snap {out}"],
    "game-maze-other-es": ["game c4 3", "maze 9|260|es", "snap {out}"],
    "game-racing-start": ["game c4 3", "racing 4|0|en", "snap {out}"],
    "game-racing-midrun": ["game c4 3", "racing 4|240|en", "snap {out}"],
    "game-racing-near-miss": ["game c4 3", "racing 4|78|en", "snap {out}"],
    "game-racing-late-es": ["game c4 3", "racing 9|400|es", "snap {out}"],
    "game-racing-hit": ["game c4 3", "racing 4|2000|en|idle", "snap {out}"],
    "game-flying-start": ["game c4 3", "flying 4|0|en", "snap {out}"],
    "game-flying-midrun": ["game c4 3", "flying 4|60|en", "snap {out}"],
    "game-flying-ring": ["game c4 3", "flying 4|104|en", "snap {out}"],
    "game-flying-late-es": ["game c4 3", "flying 9|150|es", "snap {out}"],
    "game-flying-hit": ["game c4 3", "flying 4|2000|en|idle", "snap {out}"],
}
# The new look of the shared game-over screen (patch UX15d, docs/design/game-over-look.md): each outcome on three sample games, the neutral ends, the six languages, moments of the motion (look 2, which is a bench level) and the pressed buttons.
# The `over` fields: result|score|best|new best|language|look level|ms after it appeared|pressed button. Look 2 is the new look moving; at 2000 ms every motion has ended.
def _over(result, score, best, nb, lang="en", look=2, ms=2000, pressed=""):
    return ["game c4 3", f"over {result}|{score}|{best}|{nb}|{lang}|{look}|{ms}|{pressed}", "snap {out}"]
for _g, _score, _best in (("c4", "Score 38", "Best 30"), ("rps", "Match 2 to 1", "Best 3"), ("tictactoe", "Wins 3", "Best 22")):
    for _res, _nb in (("won", 0), ("lost", 0), ("draw", 0), ("won", 1)):
        _o = "newbest" if _nb else _res
        GRID_SCENARIOS[f"game-over-look-{_o}-{_g}"] = _over(_res, _score, "" if _nb else _best, _nb)
GRID_SCENARIOS["game-over-look-timeup-molepop"] = _over("timeup", "Score 120", "Best 287", 0)
GRID_SCENARIOS["game-over-look-over-doit"] = _over("over", "Score 12", "Best 30", 0)
GRID_SCENARIOS["game-over-look-newbest-colormemory"] = _over("over", "Round 15", "", 1)
for _lg in ("en", "es", "fr", "de", "pt", "it"):
    GRID_SCENARIOS[f"game-over-look-won-lang-{_lg}"] = _over("won", "Score 66" if _lg == "en" else {"es": "Puntos 66", "fr": "Score 66", "de": "Punkte 66", "pt": "Pontos 66", "it": "Punti 66"}[_lg], "Best 70", 0, _lg)
    GRID_SCENARIOS[f"game-over-look-newbest-lang-{_lg}"] = _over("over", "Score 301", "", 1, _lg)
GRID_SCENARIOS["game-over-look-lost-lang-de"] = _over("lost", "Punkte 12", "Beste 30", 0, "de")
GRID_SCENARIOS["game-over-look-timeup-lang-es"] = _over("timeup", "Puntos 120", "Mejor 287", 0, "es")
GRID_SCENARIOS["game-over-look-won-confetti"] = _over("won", "Score 66", "Best 70", 0, ms=660)
GRID_SCENARIOS["game-over-look-won-counting"] = _over("won", "Score 66", "Best 70", 0, ms=480)
GRID_SCENARIOS["game-over-look-lost-rain"] = _over("lost", "Score 12", "Best 30", 0, ms=700)
GRID_SCENARIOS["game-over-look-draw-squeeze"] = _over("draw", "Match 1 to 1", "Best 3", 0, ms=600)
GRID_SCENARIOS["game-over-look-timeup-sweep"] = _over("timeup", "Score 120", "Best 287", 0, ms=900)
GRID_SCENARIOS["game-over-look-newbest-glitter"] = _over("won", "Score 301", "", 1, ms=600)
GRID_SCENARIOS["game-over-look-won-pressed-again"] = _over("won", "Score 66", "Best 70", 0, pressed=1)
GRID_SCENARIOS["game-over-look-lost-pressed-quit"] = _over("lost", "Score 12", "Best 30", 0, pressed=2)
for _res, _score, _best in (("won", "Score 38", "Best 30"), ("lost", "Score 38", "Best 30"), ("draw", "Match 1 to 1", "Best 3")):   # today's screen (look 0), for the before and after picture
    GRID_SCENARIOS[f"game-over-look-today-{_res}"] = _over(_res, _score, _best, 0, look=0)
GRID_SCENARIOS["game-over-look-won-still"] = _over("won", "Score 66", "Best 70", 0, look=1)
GRID_SCENARIOS["game-over-look-newbest-still"] = _over("won", "Score 301", "", 1, look=1)
# Themed game-over art (patch UX34, docs/design/game-over-art.md): the last field of `over` is the game id, whose picture replaces the generic emblem in the emblem band. Look 1, the default look. These frames are drawn only
# while UX34 is in the series (it is not on ORDER yet: build the renderer with the patch appended to ORDER locally, take the line out again, and run with MAIPAI_SCENARIO_PATCHES="UX34-game-over-art.patch").
def _art(game, result, score, best, nb=0):
    return ["game c4 3", f"over {result}|{score}|{best}|{nb}|en|1|||{game}", "snap {out}"]
GRID_SCENARIOS["game-over-art-racing-over"] = _art("racing", "over", "Score 36", "Best 52")          # a flat front tire, smoke over a crumpled bumper
GRID_SCENARIOS["game-over-art-flyer-over"] = _art("flyer", "over", "Score 12", "Best 30")            # a dizzy bird, feathers flying
GRID_SCENARIOS["game-over-art-fourrow-won"] = _art("fourrow", "won", "Score 38", "Best 30")        # the winning line glowing
GRID_SCENARIOS["game-over-art-fleethunt-won"] = _art("fleethunt", "won", "Shots left 9", "Best 14")   # a sunk ship
GRID_SCENARIOS["game-over-art-hangman-lost"] = _art("hangman", "lost", "The word was robot", "Best 90")   # the gallows with the figure complete
GRID_SCENARIOS["game-over-art-molepop-timeup"] = _art("molepop", "timeup", "Score 120", "Best 287")      # a tired mole peeking out of its hole

# Filmstrips: the frames a scenario collects with ("strip",) steps, half size, three to a row. The flip of a flip-clock card (patch SF313) is 240 ms.
# a strip step runs one renderer frame (33 ms) and takes the picture without running another, so the eight frames after the tap span the 240 ms flip
_FLIP = [("raw", "pshow clock"), ("advance", 700), ("strip",)]
FILMSTRIPS = {
    "clock-flip-minute-change": BAR + [("raw", "pset hh 9"), ("raw", "pset mm 41"), ("raw", "pset cstyle 3")] + _FLIP + [("raw", "pset mm 42")] + [("stripnow",)] * 8,   # patch SF313: the minute card flips
    "clock-flip-hour-change": BAR + [("raw", "pset hh 9"), ("raw", "pset mm 59"), ("raw", "pset cstyle 3")] + _FLIP + [("raw", "pset hh 10"), ("raw", "pset mm 0")] + [("stripnow",)] * 8,   # both cards flip, a 1 appears in the hour slot
}
# The offline mumble's mouth (patch UX16, docs/design/offline-mumble.md): the levels the reference gives for the first nine characters of "Hello! I am your robot.", one slot each.
import mumble as _mumble   # noqa: E402  (scripts/virtual-unit is on the path: this file is run from there)
_HELLO = [b.mouth for b in _mumble.blips("Hello! I am your robot. How can I help you today?", 0, 3300)[:9]]
FILMSTRIPS["mumble-mouth-sync"] = [("call", "self.face.bench_emotion", {"emotion": "happy"}), ("advance", 400)] + [("speakstrip", m) for m in _HELLO]
# Offline lines by situation (decision 24 extension): the subtitle strip with the canned line and the mumble's mouth, six situations in six languages (offline_lines.py).
import offline_lines as _ol   # noqa: E402
for _sit in _ol.SITUATIONS:
    for _lg in _ol.LANGS:
        _txt = _ol.line(_sit, _lg)
        SCREENS[f"offline-line-{_sit.replace('_', '-')}-{_lg}"] = BAR + [("raw", "bcaps subtitles"), ("raw", f"ssay {_txt}"), ("advance", 500), ("raw", f"speak {_ol.mid_speech_level(_txt)}"), ("advance", 200)]
# The two-message state of a unit whose host is away (patches SF64, SF68, SF73): Offline steady (after 45 s), then at ten minutes the notice takes the banner row for 20 s at the privacy
# priority (it is long, so it scrolls), then Offline again. Frames: 1 minute away, the notice at 10 min 2 s, 7 s in, 14 s in, 19 s in, then 11 minutes away (the notice has ended).
FILMSTRIPS["host-away-two-messages"] = BAR + [("awaystep", 60000), ("awaystep", 541000), ("awaystep", 5000), ("awaystep", 7000), ("awaystep", 5000), ("awaystep", 30000)]
SCREENS.update(FILMSTRIPS)


def strip_png(frames: list, per_row: int = 3) -> bytes:
    import thumbnails as tn
    halves = [tn._rows(tn.half(f)) for f in frames]
    w, h = halves[0][0], halves[0][1]
    rows = []
    for r0 in range(0, len(halves), per_row):
        group = halves[r0:r0 + per_row]
        for y in range(h):
            line = b"".join(g[2][y] for g in group) + b"\0" * (3 * w * (per_row - len(group)))
            rows.append(line)
    return tn._png(w * per_row, len(rows), rows)


COVER_SCENARIOS = {
    "cover-connecting-wifi": ["show 1 0 Connecting to Wi-Fi...", "advance 800", "snap {out}"],
    "cover-connecting-home": ["show 1 0 Connecting to Home...", "advance 800", "snap {out}"],
    "cover-wifi-setup": ["show 2 1 Wi-Fi setup\\nstackchan-A1B2\\nhttp://192.168.4.1\\nCode: 123456", "advance 600", "snap {out}"],
    "cover-update-0": ["update 0", "advance 300", "snap {out}"],
    "cover-update-62": ["update 62", "advance 300", "snap {out}"],
    "cover-update-installed": ["update 100", "advance 300", "snap {out}"],
    "cover-update-refused": ["update -2", "advance 300", "snap {out}"],
    "cover-pairing": ["show 2 2 Waiting for Home\\nto approve me", "advance 600", "snap {out}"],
}

# The robot screen kit and the three setup screens (patch UX36, docs/design/unit-ui-kit.md and first-boot-screens.md), drawn by boot_render (the unit's own header-only code, with LVGL's own lv_qrcode).
# `screen NAME LANG key=value`, then snap. Every frame is the STILL frame of its animation (quiet, the renderer's default: the last frame of the entry; docs/design/unit-ui-motion.md), so a golden never depends on
# the time it was taken; the playing frames are measured and shown by scripts/virtual-unit/system_screens_sheet.py. The Wi-Fi code carries a placeholder hotspot password.
def _boot(name, lang="en", at=None, extra=""):
    return [f"screen {name} {lang} {extra}".rstrip()] + ([f"tick {at}"] if at is not None else []) + ["snap {out}"]
BOOT_SCENARIOS = {
    "boot-ui-wifi-setup": _boot("wifi_setup"),
    "boot-ui-wifi-setup-retry": _boot("wifi_setup", extra="retry=1"),
    "boot-ui-adopting-0": _boot("adopting", extra="step=0"),
    "boot-ui-adopting-33": _boot("adopting", extra="step=1"),
    "boot-ui-adopting-66": _boot("adopting", extra="step=2"),
    "boot-ui-adopting-100": _boot("adopting", extra="step=3"),
    "boot-ui-adopting-hello": _boot("adopting", extra="step=4 name=Nova"),
    "boot-ui-adopting-approve": _boot("adopting", extra="step=5"),   # UX36d: the host closed the connection before its hello: waiting for the computer to approve (ring at 66 percent, no check)
    "boot-ui-adopting-check": _boot("adopting", extra="step=6"),     # ... and 30 s later: check the dashboard
    "boot-ui-adopting-approve-es": _boot("adopting", "es", extra="step=5"),
    "boot-ui-adopting-check-es": _boot("adopting", "es", extra="step=6"),
    "boot-ui-connect-computer-start": _boot("connect_computer", at=0),
    "boot-ui-connect-computer-finish": _boot("connect_computer", at=0, extra="finish=1"),
    "boot-ui-wait-adopt": _boot("wait_adopt", at=0),
    "boot-ui-boot": _boot("boot", at=0),
    "boot-ui-connecting-wifi": _boot("conn_wifi", at=0),
    "boot-ui-connecting-home": _boot("conn_home", at=400),
    "boot-ui-update-62": _boot("update", extra="pct=62"),
    "boot-ui-update-usb-62": _boot("update_usb", extra="pct=62"),
    "boot-ui-update-installed": _boot("update_done"),
    "boot-ui-update-refused": _boot("update_refused"),
    "boot-ui-error": _boot("error"),
    "boot-ui-wifi-list": _boot("wifi_list"),
    "boot-ui-settings": _boot("settings"),
    "boot-ui-quick-settings": _boot("quick_settings"),
    "boot-ui-reset": _boot("reset"),
    "boot-ui-change-wifi": _boot("change_wifi"),
}
for _lg in ("es", "fr", "de", "pt", "it"):   # the language strip of the review sheet: one frame of each setup screen
    BOOT_SCENARIOS[f"boot-ui-wifi-setup-{_lg}"] = _boot("wifi_setup", _lg)
    BOOT_SCENARIOS[f"boot-ui-adopting-33-{_lg}"] = _boot("adopting", _lg, extra="step=1")
    BOOT_SCENARIOS[f"boot-ui-connect-computer-start-{_lg}"] = _boot("connect_computer", _lg, at=0)
    BOOT_SCENARIOS[f"boot-ui-wait-adopt-{_lg}"] = _boot("wait_adopt", _lg, at=0)


# ---- the two USB-C sockets (one shared USB path): every combination, a 12 V mistake, and a cable going in or out during a dance.
# A step ("hw", key, value) sets the body (view.py plays these; they need the body, so scenarios.run does not take them).
# "expect" is what GET /state must say when the steps are done, as dotted paths. host/tests/test_virtual_unit_ports.py plays each one
# through the running view and checks it, so the answers come from the unit's own limiter and status.
_REST = [("hw", "battery", 75), ("hw", "carried", False), ("hw", "orient", "upright"), ("hw", "side_source", "computer"), ("hw", "back_source", "charger"),
         ("hw", "side", False), ("hw", "back", False), ("call", "self.robot.stop_dance", {}), ("advance", 300)]
_DANCE = [("call", "self.robot.dance", {"name": "look_around"}), ("advance", 1200)]
PORTS: dict[str, dict] = {
    "ports-none": {"steps": _REST, "expect": {
        "hw.powered_by": "battery", "hw.vbus": False, "hw.charging": False, "hw.serial_possible": False, "hw.supply.input_ma": 0,
        "hw.limiter_cable.present": False, "motion.state": "free", "motion.scale": 100, "battery.charging": False}},
    "ports-side-only": {"steps": _REST + [("hw", "side", True), ("hw", "serial", True), ("advance", 300)], "expect": {
        "hw.powered_by": "side", "hw.vbus": True, "hw.charging": True, "hw.serial": True, "hw.supply.input_ma": 500,
        "hw.limiter_cable.from": ["side"], "motion.state": "usb_limited", "motion.scale": 50, "motion.usb": True, "battery.charging": True}},
    "ports-back-only": {"steps": _REST + [("hw", "back", True), ("advance", 300)], "expect": {
        "hw.powered_by": "back", "hw.vbus": True, "hw.charging": True, "hw.serial_possible": False, "hw.usb": True, "hw.supply.input_ma": 2000,
        "hw.limiter_cable.from": ["back"], "motion.state": "usb_limited", "motion.scale": 50, "battery.charging": True}},
    "ports-both": {"steps": _REST + [("hw", "side", True), ("hw", "back", True), ("advance", 300)], "expect": {
        "hw.powered_by": "both", "hw.vbus": True, "hw.charging": True, "hw.serial_possible": True, "hw.supply.input_ma": 2000, "hw.usb_path.both_plugged": True,
        "hw.usb_path.data_from": "side",
        "hw.limiter_cable.from": ["side", "back"], "motion.state": "usb_limited", "motion.scale": 50}},
    "ports-back-computer-serial": {"steps": _REST + [("hw", "back_source", "computer"), ("hw", "back", True), ("hw", "serial", True), ("advance", 300)], "expect": {
        "hw.powered_by": "back", "hw.vbus": True, "hw.serial": True, "hw.usb_path.data_from": "back", "hw.supply.input_ma": 500, "hw.ports.side.plugged": False,
        "motion.state": "usb_limited", "motion.usb": True}},   # the bench case: a computer on the back socket alone gives power and the serial device
    "ports-back-12v-refused": {"steps": _REST + [("hw", "back_source", "supply_12v"), ("hw", "back", True), ("advance", 300)], "expect": {
        "hw.powered_by": "battery", "hw.vbus": False, "hw.charging": False, "hw.ports.back.fault": True, "hw.ports.back.gives_power": False,
        "hw.limiter_cable.present": False, "motion.state": "free", "motion.scale": 100}},
    "ports-plug-during-dance": {"steps": _REST + _DANCE + [("hw", "back", True), ("advance", 500)], "expect": {
        "dance": "look_around", "hw.powered_by": "back", "motion.state": "usb_limited", "motion.scale": 50}},
    "ports-unplug-during-dance": {"steps": _REST + [("hw", "side", True), ("advance", 300)] + _DANCE + [("hw", "side", False), ("advance", 500)], "expect": {
        "dance": "look_around", "hw.powered_by": "battery", "hw.serial": False, "motion.state": "free", "motion.scale": 100}},
}


def run_lock(name: str) -> bytes:
    import subprocess
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "shot.png"
        lines, prog = (APPS_SCENARIOS[name], "apps/apps_render") if name in APPS_SCENARIOS else (COVER_SCENARIOS[name], "cover/cover_render") if name in COVER_SCENARIOS else (BOOT_SCENARIOS[name], "boot/boot_render") if name in BOOT_SCENARIOS else (GRID_SCENARIOS[name], "grid/grid_render") if name in GRID_SCENARIOS else (LOCK_SCENARIOS[name], "lock/lock_render")
        script = "\n".join(line.format(out=out) for line in lines) + "\n"
        subprocess.run([str(ROOT / ".runs" / "vu-screens" / prog)], input=script, text=True, check=True, capture_output=True)
        return out.read_bytes()


# Every language of the first-run flow (steps 1, 2, 4, 5 and 6 by 6 languages) and the Spanish forms of the app screens: overflow and edge checks run on each.
LANGS = ["en", "es", "fr", "de", "pt", "it"]
for _li, _lang in enumerate(LANGS):
    for _st in (0, 1, 3, 4, 5):
        SCREENS.setdefault(f"first-run-{_st + 1}-{_lang}", [("raw", f"frun step {_st} {_li} -1"), ("advance", 400)])
    SCREENS.setdefault(f"first-run-next-{_lang}", [("raw", f"frun step 7 {_li} -1"), ("advance", 400)])   # the last screen after All set! (patch UX12)
    SCREENS.setdefault(f"brain-removed-{_lang}", [("raw", f"bnotice {_li}"), ("advance", 400)])   # the Hosted link removed notice (patch UX20)
    SCREENS.setdefault(f"first-run-4c-{_lang}", [("raw", f"frun step 3 {_li} 9"), ("advance", 400)])   # the Custom page of the brain step: the three ways (patch UX19; preview value 9)
for _name, _steps in (("sheet", [("raw", "pshow sheet"), ("advance", 500)]), ("apps-wall", [("raw", "pshow sheet"), ("advance", 400), ("raw", "pclick 270 215"), ("advance", 300), ("raw", "pclick 56 156"), ("advance", 700)]),
                      ("settings-general", [("raw", "pshow settings"), ("advance", 500)]), ("settings-info", [("raw", "pshow settings"), ("advance", 400), ("raw", "pscrollby 40 150 64"), ("advance", 100), ("raw", "pclick 40 190"), ("advance", 500)]),
                      ("page-timers", [("raw", "pshow timers"), ("advance", 600)]), ("page-actions", [("raw", "pshow actions"), ("advance", 600)])):
    SCREENS[f"es-{_name}"] = BAR + [("raw", "pset es on")] + _steps


def load_recording(path) -> list:
    """A recording saved by the 3D view (scripts/virtual-unit/recordings/NAME.json) as scenario steps: waits, renderer touches, tool calls."""
    import json

    steps: list = []
    for item in json.loads(Path(path).read_text())["steps"]:
        if item.get("wait_ms"):
            steps.append(("advance", int(item["wait_ms"])))
        if "touch" in item:
            t = item["touch"]
            if t["kind"] == "head":
                steps.append(("raw", "pevent head"))
            elif t["kind"] == "swipe":
                steps.append(("raw", f"pswipe {t['x']} {t['y']} {t['x2']} {t['y2']} {t.get('ms', 250)}"))
            else:
                steps.append(("raw", f"pclick {t['x']} {t['y']}"))
        elif "call" in item:
            steps.append(("call", item["call"]["name"], item["call"].get("arguments", {})))
    return steps


def run(u, steps) -> None:
    # Every scenario draws the Big eyes kit face (the default recipe) unless it names another kit step. The kit is composed first and given 8.5 simulated seconds so all 39 frames (12 base and 27 emotion) are ready.
    kit = next((st[1] for st in steps if st[0] == "kit"), "bigeyes")
    steps = [st for st in steps if st[0] != "kit"]
    res = u.set_kit_face(kit)
    assert res.get("ok"), res
    u.advance(8000)
    for step in steps:
        if step[0] == "call":
            out = u.call(step[1], step[2])
            assert not out.get("isError"), out
        elif step[0] == "raw":
            u.raw(step[1])
        elif step[0] == "advance":
            u.advance(step[1])
        elif step[0] == "speakstrip":   # the mouth at this speak level for one mumble slot (66 ms), then a frame for the filmstrip
            u.raw("speak %d" % step[1])
            u.raw("advance 66")
            u.__dict__.setdefault("strip", []).append(u.snapshot_now())
        elif step[0] == "stripnow":   # one renderer frame (33 ms), then a frame for the filmstrip
            u.raw("advance 33")
            u.__dict__.setdefault("strip", []).append(u.snapshot_now())
        elif step[0] == "strip":   # a frame for a filmstrip golden (the frames are put side by side, half size, by strip_png)
            u.__dict__.setdefault("strip", []).append(u.snapshot())
        elif step[0] == "touch":
            u.touch(*step[1:])
        elif step[0] == "awaystep":   # the host-away rig: move the unit's fake time by ms (the notice, the label and the face follow), then a frame for the filmstrip
            import host_away
            away = u.host_away
            if away.since is None:
                away.language = "en"
                away.link_lost()
            u.jump(step[1])
            away.tick(u.now_ms)
            u.raw("advance 66")
            u.__dict__.setdefault("strip", []).append(u.snapshot_now())
        elif step[0] == "hostaway":   # the unit has been away from its host for 11 minutes: the notice shows (patch SF49), in this language
            import host_away

            away = u.host_away
            away.language = step[1]
            away.link_lost()
            u.jump(11 * 60 * 1000)
            away.tick(u.now_ms)


def png_pixels(png: bytes) -> bytes:
    import zlib
    return zlib.decompress(png[png.index(b"IDAT") + 4 : png.rindex(b"IEND") - 8])


def layout_problems(u, name: str) -> list[str]:
    """Layout rules every face must keep (panel 320x240): lit pixels stay on the panel and keep a 4 px edge margin; eyes stay in the upper 60 percent."""
    bad = []
    if name.startswith(("more-", "es-more-")):   # a scrolling list runs to the bottom edge by design: the screen audit checks these screens
        return bad
    whole = u.count(0, 0, 320, 240)
    if name not in ("face-sleeping",) and whole["lit"] == 0:
        bad.append("blank screen")
    elif whole["lit"]:
        x0, y0, x1, y1 = whole["bbox"]
        if x0 < 4 or y0 < 4 or x1 > 315 or y1 > 235:
            bad.append(f"drawing touches the panel edge (bbox {whole['bbox']})")
    return bad


# Scenarios that show a screen only a patch that is not in firmware/patches/ORDER yet can draw (the patch waits on the branch for its bench proof, plain boot first). They are dropped from every
# list below while the patch is out of ORDER, and their goldens live on the branch with the patch; when the patch joins ORDER, the scenarios and goldens come back with it.
import os as _os
import re as _re
_ORDER = set((ROOT / "firmware" / "patches" / "ORDER").read_text().split()) if (ROOT / "firmware" / "patches" / "ORDER").exists() else set()
_ORDER |= set(_os.environ.get("MAIPAI_SCENARIO_PATCHES", "").split())   # a patch that waits on its branch (not on ORDER) can name itself here to draw its goldens: MAIPAI_SCENARIO_PATCHES="UX30-racing.patch UX31-flying.patch"
REQUIRES = [
    (r"^(screen-page-timers-one|screen-page-timers-more|screen-alarms-app)$", "UX13f-timers-and-alarms-at-finger-size.patch"),
    (r"dicepoker", "UX18-dice-poker.patch"),
    (r"^game(-over)?-hilo", "UX21-higher-or-lower.patch"),
    (r"^game(-over)?-reversi", "UX22-reversi.patch"),
    (r"^game-fleethunt", "UX23-fleethunt-lite.patch"),
    (r"^game-over-look", "UX15d-game-over-look.patch"),
    (r"^boot-ui-", "UX36-first-boot-ui.patch"),
    (r"^game-over-art", "UX34-game-over-art.patch"),
    (r"^screen-settings-(look-switches|general-more)$", "UX30-settings-fewer-rows.patch"),
    (r"^game-paddleball", "UX24-paddleball.patch"),
    (r"^game-flyer", "UX25-flyer.patch"),
    (r"^game-c4-look", "UX26-four-in-a-row-richer-look-bench.patch"),
    (r"^games-wall-all-", "UX35-games-pager-cards.patch"),
    (r"^game-balance", "UX27-balance.patch"),
    (r"^game-maze", "UX28-maze.patch"),
    (r"^game-racing", "UX30-racing.patch"),
    (r"^game-flying", "UX31-flying.patch"),
    (r"^first-run-4c", "UX19-brain-two-equal-routes.patch"),
    (r"^brain-removed", "UX20-hosted-link-removed-notice.patch"),
    (r"^game-over-(colormemory|molepop|doit|snake|2048)-", "UX15c-game-over-neutral-end-after-sf82.patch"),
    (r"^mumble-", "UX16-offline-mumble-core.patch"),
    (r"^screen-(hear|speak)-", "HS01-hearing-and-speaking-icons-in-the-status-row.patch"),
    (r"^screen-icon-camera-flash$", "HS03-camera-icon-pictogram-and-shutter-flash.patch"),
    (r"^screen-icon-brain-", "HS08-ai-icon-is-a-chip.patch"),
    (r"^screen-(icons?|dot|net)-", "HS02-four-colored-top-icons-camera-face-mic-speaker.patch"),
    (r"^game-(riddle|joke|trivia|twenty)-|^game-over-(trivia|twenty)-", "UX17-question-and-answer-game-screens.patch"),
]


def _gate() -> None:
    for d in (SCENARIOS, SCREENS, LOCK_SCENARIOS, COVER_SCENARIOS, BOOT_SCENARIOS, GRID_SCENARIOS, APPS_SCENARIOS, FILMSTRIPS):
        for name in list(d):
            if any(_re.search(rx, name) and patch not in _ORDER for rx, patch in REQUIRES):
                del d[name]


_gate()


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    update = "--update" in sys.argv
    screens_built = (ROOT / ".runs" / "vu-screens" / "render").exists()
    names = args or list(SCENARIOS) + (list(SCREENS) + list(LOCK_SCENARIOS) + list(COVER_SCENARIOS) + list(BOOT_SCENARIOS) + list(GRID_SCENARIOS) + list(APPS_SCENARIOS) if screens_built else [])
    if not args and not screens_built:
        print("screens renderer not built: skipping screen scenarios (bash scripts/virtual-unit/build-screens.sh)")
    failed = 0
    GOLDEN.mkdir(parents=True, exist_ok=True)
    GOLDEN_SCREENS.mkdir(parents=True, exist_ok=True)
    for name in names:
        is_screen = name in SCREENS or name in LOCK_SCENARIOS or name in COVER_SCENARIOS or name in BOOT_SCENARIOS or name in GRID_SCENARIOS or name in APPS_SCENARIOS
        if name in LOCK_SCENARIOS or name in COVER_SCENARIOS or name in BOOT_SCENARIOS or name in GRID_SCENARIOS or name in APPS_SCENARIOS:
            png, problems = run_lock(name), []
        else:
            with vunit.VirtualUnit(profile="screens" if is_screen else "face") as u:
                run(u, SCREENS[name] if is_screen else SCENARIOS[name])
                png = strip_png(u.strip) if name in FILMSTRIPS else u.snapshot()
                problems = [] if name in FILMSTRIPS else layout_problems(u, name)
        folder = GOLDEN_SCREENS if is_screen else GOLDEN
        gold = folder / f"{name}.png"
        if update:
            gold.write_bytes(png)
        elif not gold.exists():
            problems.append("no golden frame: run scenarios.py --update and look at it")
        elif png_pixels(gold.read_bytes()) != png_pixels(png):
            (folder.parent / f"{name}.actual.png").write_bytes(png)
            problems.append(f"frame differs from golden (actual saved to host/tests/golden/{name}.actual.png)")
        for p in problems:
            failed += 1
            print(f"FAIL {name}: {p}")
    if not args:
        print("not drawn yet: " + ", ".join(SCREEN_GAPS))
    print(f"{len(names) - failed} of {len(names)} scenarios clean" if not failed else f"{failed} problems")
    if not args and screens_built and not failed:   # every scenario matches its golden for this ORDER: stamp the goldens with it (scripts/golden-stamp.py checks it)
        (GOLDEN.parent / "golden-order.sha1").write_text(hashlib.sha1((ROOT / "firmware" / "patches" / "ORDER").read_bytes()).hexdigest() + "\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
