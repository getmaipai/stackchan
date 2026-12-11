# ruff: noqa: E501
"""The settings page shell (owner request 2026-11-19, docs/plan/settings-simplification.md; five items decided 2026-11-19, AI added as the sixth the same day): the left navigation is exactly
Home, Personalize, AI, Network, Control, System, a wide search field on top, a robot selector, and one column of grouped, rounded lists in the style of the Mac and
iOS Settings: Home is a dashboard of all robots (settings_ui_p_home.py), every other row shows its current value on the right and a chevron, at most 7 rows per
page (Personalize: at most 3 groups of at most 7 rows). Rarer settings sit behind one
Advanced row in System. The front pages are budgeted by ``FRONT`` below: ``scripts/dashboard-words-check.py`` fails when a page has too many rows or words, so
the page text lives here, in one place, and the script reads it. Old routes (the five pages before this change and every detail page) are listed in ``ROUTES``."""

from __future__ import annotations

import json

from maipai_bot_host.shell_style import AI_LABEL, CSS as SHELL_CSS, HOME_LABEL, NAV, PERSONALIZE_LABEL

# The line under the Language row of Personalize: the robot's language is not the dashboard's.
LANGUAGE_HINT = "What the robot speaks and shows. Not this screen's language."
# Front page text. A page has a title, at most one help sentence of 12 words or fewer, at most 7 rows (``rows`` are SET ids, in order; ``controls`` are their
# labels, 1 to 3 words), and at most 60 words in all. A row shows its current value on the right (from live state, with a plain fallback). ``groups`` names
# a titled group inside a page: the first group of Control is "Privacy & Safety", the product promise.
FRONT: dict[str, dict] = {
    "home": {
        "title": HOME_LABEL,
        "help": "",
        "rows": [],
        "controls": [],
        "text": ["Get started", "Pair your robot", "Pick your robot", "Connect to Wi-Fi", "Choose your AI", "Personalize your robot", "Try remote control", "Away from home", "Optional", "Add a robot", "Online", "Offline", "Battery", "Version", "Wi-Fi", "Remote control", "Personalize"],
    },
    "personalize": {
        "title": PERSONALIZE_LABEL,
        "help": "How your robot looks and sounds.",
        "grouped": True,
        "rows": ["start", "name", "face", "talks", "voice", "volume", "wakeword", "language", "brightness", "captions", "music", "quiet"],
        "controls": ["Start from", "Name", "Face", "How it talks", "Voice", "Volume", "Wake word", "Language", "Screen brightness", "Captions", "React to music", "Quiet"],
        "groups": [
            ["Who it is", ["start", "name", "face", "talks"]],
            ["How it sounds", ["voice", "volume", "wakeword", "language"]],
            ["How it acts", ["brightness", "captions", "music", "quiet"]],
        ],
        "text": ["Who it is", "How it sounds", "How it acts", LANGUAGE_HINT],
    },
    "ai": {
        "title": AI_LABEL,
        "help": "The way it talks is under Personalize.",
        "rows": ["brain", "model", "speech", "interpreter", "coach"],
        "controls": ["AI", "Model and address", "Speech", "Interpreter", "Language coach"],
        "text": [],
    },
    "network": {
        "title": "Network",
        "help": "",
        "rows": ["wifi", "away", "pair", "robots", "check"],
        "controls": ["Wi-Fi", "Away from home", "Pair a robot", "Paired robots", "Run a check"],
        "text": [],
    },
    "control": {
        "title": "Control",
        "help": "",
        "rows": ["mic", "camera", "lock", "remote", "games"],
        "controls": ["Microphone off", "Camera off", "Lock", "Remote control", "Games"],
        "groups": [["Privacy & Safety", ["mic", "camera", "lock"]]],
        "text": ["Privacy & Safety"],
    },
    "system": {
        "title": "System",
        "help": "",
        "rows": ["time", "updates", "status", "onrobot", "about", "support", "advanced"],
        "controls": ["Time", "Updates", "Status", "On my robot", "About", "Support the project", "Advanced"],
        "text": [],
    },
}
PAGES = tuple(FRONT)
# Pages that are reachable by address but are not in the menu, the search or FRONT: #recovery holds the old hotspot wizard and the /install page (docs/dev/recovery-paths.md).
HIDDEN_PAGES = ("recovery",)
# A server page that keeps its own URL and shows this navigation with the named item active (dashboard_shell.ACTIVE).
WRAPPED = {"/brain": "ai", "/health": "system", "/on-my-robot": "system", "/about": "system"}
# The route map: an old route (a page, or page/detail, as the address bar showed it) and the new place. "page/detail" is a page of the settings page; ":away" or
# ":wifi" after it picks a tab of the Network page; a leading "/" is a server page that keeps its URL. An old route that is not listed falls back to its old page's new home.
ROUTES: dict[str, str] = {
    "general": "home",
    "general/quiet": "personalize/quiet",
    "robot": "home",
    "brain": "ai",
    "system/brain": "ai",
    "safety": "control",
    "more": "system",
    "characters": "personalize",
    "personality": "personalize",
    "characters/look": "personalize/face",
    "characters/looks": "personalize/looks",
    "characters/voice": "personalize/voice",
    "characters/voice-more": "personalize/voice-more",
    "characters/wakeword": "personalize/wakeword",
    "characters/character-edit": "personalize/character-edit",
    "robot/look": "personalize/face",
    "robot/looks": "personalize/looks",
    "robot/voice": "personalize/voice",
    "robot/voice-more": "personalize/voice-more",
    "robot/wakeword": "personalize/wakeword",
    "robot/character-edit": "personalize/character-edit",
    "robot/remote": "control/remote",
    "robot/remote-head": "control/remote-head",
    "robot/remote-overlays": "control/remote-overlays",
    "robot/wifi": "network/wifi",
    "robot/pair": "network/pair",
    "safety/lock": "control/lock",
    "safety/lock-code": "control/lock-code",
    "safety/quiet": "personalize/quiet",
    "safety/access": "system/access",
    "safety/controllers": "system/controllers",
    "safety/activity": "system/activity",
    "more/behavior": "system/behavior",
    "more/behavior-alarms": "system/behavior-alarms",
    "more/behavior-clock": "system/behavior-clock",
    "more/behavior-look": "system/behavior-look",
    "more/behavior-pages": "system/behavior-pages",
    "more/behavior-people": "system/behavior-people",
    "more/behavior-person": "system/behavior-person",
    "more/behavior-react": "system/behavior-react",
    "more/behavior-timers": "system/behavior-timers",
    "more/games": "control/games",
    "more/games-content": "control/games-content",
    "more/games-scores": "control/games-scores",
    "more/games-talk": "control/games-talk",
    "more/interpreter": "ai/interpreter",
    "more/language-coach": "ai/language-coach",
    "more/language-coach-cards": "ai/language-coach-cards",
    "more/language-coach-lesson": "ai/language-coach-lesson",
    "more/language-coach-quiz": "ai/language-coach-quiz",
    "control/interpreter": "ai/interpreter",
    "control/language-coach": "ai/language-coach",
    "control/language-coach-cards": "ai/language-coach-cards",
    "control/language-coach-lesson": "ai/language-coach-lesson",
    "control/language-coach-quiz": "ai/language-coach-quiz",
    "more/network": "network",
    "more/network-away": "network/wifi:away",
    "more/network-robots": "network/robots",
    "more/packs": "system/packs",
    "more/packs-character": "system/packs-character",
    "more/packs-installed": "system/packs-installed",
    "more/packs-languages": "system/packs-languages",
    "more/packs-look": "system/packs-look",
    "more/packs-pictures": "system/packs-pictures",
    "more/packs-sounds": "system/packs-sounds",
    "more/system": "system/advanced",
    "more/system-details": "system/details",
    "more/system-reset": "system/reset",
    "more/system-update": "system/updates",
}
# The old page name on its own falls back to ROUTES[page]; a name that is not an old page falls back to Home. "home" is a page again (it was an old page of the dashboard before the
# five items), so it is not a key here; "general" is the name Home had until the robots dashboard and redirects to it.
# Get started: the steps, each one click from the checklist on Home. Only the required ones (pair, Wi-Fi, brain, personalize) are listed on Home and counted by the ring; "optional" steps keep their link for the pages that use it. "to" is a route ("page/detail", ":tab" after it picks a tab), a server page,
# or "picker" (the robot selector).
GET_STARTED = [
    {"id": "pair", "label": "Pair your robot", "to": "network/pair", "optional": False},
    {"id": "robot", "label": "Pick your robot", "to": "picker", "optional": True},
    {"id": "wifi", "label": "Connect to Wi-Fi", "to": "network/wifi", "optional": False},
    {"id": "brain", "label": "Choose your AI", "to": "ai", "optional": False},
    {"id": "look", "label": "Personalize your robot", "to": "personalize/start", "optional": False},
    {"id": "remote", "label": "Try remote control", "to": "control/remote", "optional": True},
    {"id": "away", "label": "Away from home", "to": "network/wifi:away", "optional": True},
]
# Where a setting lives, shown in gray under a search result (the page, then the row it sits in when that row is deeper); the names are joined with a >.
PATHS = {
    "home": [HOME_LABEL],
    "personalize": [PERSONALIZE_LABEL],
    "ai": [AI_LABEL],
    "network": ["Network"],
    "control": ["Control"],
    "system": ["System"],
    "advanced": ["System", "Advanced"],
    "quiet": ["Personalize", "Quiet"],
    "remote": ["Control", "Remote control"],
}
# Resolving an old route in the page and in the tests: the same rules in both places (tests/test_dashboard_routes.py runs this text in node and compares).
RESOLVE_JS = """function resolveRoute(page,detail){const key=page+(detail?'/'+detail:''),pages=NAV2.map(n=>n[0]).concat(HIDDEN);
 const pick=t=>{if(t.startsWith('/'))return{page:'',detail:'',tab:'',url:t};const[a,tab]=t.split(':'),[p,d]=a.split('/');return{page:p,detail:d||'',tab:tab||'',url:''}};
 if(ROUTES[key])return pick(ROUTES[key]);
 if(pages.includes(page))return{page,detail:detail||'',tab:'',url:''};
 if(ROUTES[page])return pick(ROUTES[page]);
 return{page:'home',detail:'',tab:'',url:''}}
"""


def resolve_route(page: str, detail: str = "") -> dict:
    """The same answer as ``resolveRoute`` in the page: where an address of the old or the new dashboard lands now."""
    key = page + ("/" + detail if detail else "")

    def pick(target: str) -> dict:
        if target.startswith("/"):
            return {"page": "", "detail": "", "tab": "", "url": target}
        path, _, tab = target.partition(":")
        p, _, d = path.partition("/")
        return {"page": p, "detail": d, "tab": tab, "url": ""}

    if key in ROUTES:
        return pick(ROUTES[key])
    if page in PAGES or page in HIDDEN_PAGES:
        return {"page": page, "detail": detail or "", "tab": "", "url": ""}
    if page in ROUTES:
        return pick(ROUTES[page])
    return {"page": "home", "detail": "", "tab": "", "url": ""}


BANNED = ("psk", "token", "namespace", "firmware", "codec", "jitter", "passphrase", "endpoint", "json")

CSS = (
    SHELL_CSS
    + r"""
:root:root:root{--card:var(--grp);--card2:var(--grp2);--line:var(--sep);--muted:var(--mut);--accent:var(--ac);--on-accent:var(--on-ac);--r:14px}
.lt{font:700 34px/1.1 var(--font);letter-spacing:-.025em;margin:18px 0 6px}
.dt{display:flex;align-items:center;gap:6px;margin:12px 0 0}
.dt .back{display:inline-flex;align-items:center;gap:2px;min-height:44px;padding:0 10px 0 0;border:0;background:none;color:var(--ac);font:500 17px/1 var(--font);cursor:pointer}
.dt .back svg{width:22px;height:22px;stroke:currentColor;fill:none;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round}
.sub{color:var(--mut);font-size:17px;margin:0 0 20px}
.stl{display:flex;align-items:center;gap:10px;font-size:17px;margin:0 0 4px}
.stl .dotl{width:10px;height:10px;border-radius:50%;background:var(--mut)}.stl.on .dotl{background:var(--ok)}
.grp{margin:0 0 28px}
.gt{font:600 13px/1.2 var(--font);color:var(--mut);text-transform:uppercase;letter-spacing:.04em;margin:0 0 8px 16px}
.rows{background:var(--grp);border-radius:14px;overflow:hidden}
.r{position:relative;display:flex;align-items:center;gap:12px;min-height:52px;padding:8px 16px;width:100%;box-sizing:border-box;border:0;background:none;color:var(--fg);font:400 17px/1.25 var(--font);text-align:left}
.rows>.r+.r,.rows>.rw+.r,.rows>.r+.rw,.rows>.rw+.rw{box-shadow:0 -1px 0 var(--sep)}
.r.go{cursor:pointer;transition:background .15s}.r.go:hover{background:var(--hover)}
.r .ri{width:30px;height:30px;border-radius:8px;background:var(--ac);color:var(--on-ac);display:grid;place-items:center;flex:none}
.r .ri svg{width:18px;height:18px;stroke:currentColor;fill:none;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}
.r .rl{flex:1 1 auto;min-width:0;white-space:nowrap}
a.r{text-decoration:none;color:var(--fg)}
.r input.tx{flex:0 1 55%}
.r .rv{color:var(--mut);flex:none}
.r .chev{width:18px;height:18px;stroke:var(--mut);fill:none;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round;flex:none;opacity:.7}
.r.sl{display:grid;gap:8px;padding:12px 16px}.r.sl .rtop{display:flex;justify-content:space-between;gap:12px}
.r.sl input[type=range]{width:100%;margin:0;accent-color:var(--ac);height:28px}
.r.col2{display:grid;gap:10px;padding:12px 16px}
.rw .rh{padding:0 16px 12px;color:var(--mut);font-size:14px;line-height:1.35}
.info{flex:none;width:24px;height:24px;border-radius:50%;border:0;background:var(--hover);color:var(--mut);font:600 13px/1 var(--font);cursor:pointer}
.sw2{position:relative;flex:none;width:51px;height:31px;border-radius:999px;border:0;background:#78788033;cursor:pointer;transition:background .2s;padding:0}
.sw2::after{content:"";position:absolute;top:2px;left:2px;width:27px;height:27px;border-radius:50%;background:#fff;box-shadow:0 2px 4px rgba(0,0,0,.3);transition:transform .2s}
.sw2[aria-checked=true]{background:var(--ok)}.sw2[aria-checked=true]::after{transform:translateX(20px)}
.sg{display:flex;gap:2px;padding:2px;border-radius:9px;background:var(--hover)}
.sg button{flex:1 1 0;min-height:32px;border:0;border-radius:7px;background:none;color:var(--fg);font:500 14px/1 var(--font);cursor:pointer;padding:0 10px;transition:background .15s}
.sg button[aria-checked=true],.sg button[aria-selected=true]{background:var(--pill);box-shadow:0 1px 3px rgba(0,0,0,.25)}
.nt{margin:12px 0 20px}.nt+.stl,.grp+.stl{margin:0 0 14px}
.a2 .col:has(.facecols){max-width:1240px}.facecols .tiles,.facecols .tiles4{grid-template-columns:repeat(auto-fill,minmax(120px,1fr))}.facecols{display:grid;grid-template-columns:minmax(0,1fr) minmax(240px,320px);gap:20px;align-items:start}@media(max-width:900px){.facecols{grid-template-columns:1fr}}.lvpanel{border:1px solid var(--sep,var(--line));border-radius:14px;padding:14px;position:sticky;top:12px}.lvpanel h3{margin:0 0 4px;font-size:1rem}.lvhelp,.lvnote{margin:0 0 10px;font-size:.85rem;opacity:.75}.lvrow{display:flex;gap:10px;align-items:flex-start;padding:8px;border-radius:10px;cursor:pointer}.lvrow.on{background:color-mix(in srgb,var(--ac,#4aa3ff) 16%,transparent)}.lvrow small{display:block;opacity:.75;margin-top:2px}.lvtx b{font-weight:600}.lvbadge{display:block;font-size:.72rem;opacity:.75;margin-top:2px}
.tiles4{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:0 0 28px}
.big{display:flex;flex-direction:column;align-items:flex-start;gap:14px;min-height:104px;padding:16px;border:0;border-radius:18px;background:var(--grp);color:var(--fg);font:600 17px/1.2 var(--font);text-align:left;cursor:pointer;transition:transform .15s,background .15s}
.big:hover{background:color-mix(in srgb,var(--grp) 92%,var(--ac))}.big:active{transform:scale(.98)}
.big .ri{width:36px;height:36px;border-radius:10px}.big .ri svg{width:20px;height:20px}
.big .ri{background:var(--ac);color:var(--on-ac);display:grid;place-items:center}.big .ri svg{stroke:currentColor;fill:none;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}
.big[aria-pressed=true]{background:var(--ac);color:var(--on-ac)}.big[aria-pressed=true] .ri{background:var(--on-ac);color:var(--ac)}
.meter2{height:8px;border-radius:99px;background:var(--hover);overflow:hidden;width:140px}.meter2 i{display:block;height:100%;background:var(--ok);border-radius:99px;transition:width .3s}
.step{display:flex;align-items:center;gap:12px;min-height:48px;padding:6px 16px}
.step.pn{flex-wrap:wrap;padding:10px 16px}.step.pn .pnb{flex:1 1 100%;padding-left:34px;display:flex;flex-direction:column;gap:8px;align-items:flex-start}.pnb .r{gap:8px;padding:0;min-height:0}
.step .pb{margin-left:auto;flex:none}.step .pl{flex:1 1 100%;margin:0;padding-left:34px}
.step .tick{width:22px;height:22px;border-radius:50%;border:2px solid var(--sep);flex:none;display:grid;place-items:center;font-size:13px;color:var(--on-ac)}
.step.done .tick{background:var(--ok);border-color:var(--ok)}.step.done .rl{color:var(--mut)}
.prof{display:flex;align-items:center;gap:16px;padding:16px;margin:0 0 24px;border-radius:14px;background:var(--grp)}
.prof .ring,.prof .av{width:64px;height:64px;flex:none}
.prof .av{border-radius:50%;background:var(--ac);color:var(--on-ac);display:grid;place-items:center}.prof .av svg{width:32px;height:32px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.ring .rg0,.ring .rg1{fill:none;stroke-width:6}.ring .rg0{stroke:var(--sep)}.ring .rg1{stroke:var(--ac);stroke-linecap:round;transition:stroke-dashoffset .4s}
.ring .rgt{fill:var(--fg);font:600 15px var(--font)}
.prof .pi{min-width:0}.prof .pn{font:600 22px/1.2 var(--font);overflow-wrap:anywhere}
.prof .ps{display:flex;align-items:center;gap:6px;color:var(--mut);font-size:15px;line-height:1.5}
.prof .dotl{width:10px;height:10px;border-radius:50%;background:var(--mut);flex:none}.prof .dotl.on{background:var(--ok)}
.lt+.grp,.lt+.sub+.grp{margin-top:18px}
.rpath{padding:0 16px 10px;margin-top:-6px}
.r .rv{max-width:50%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.more{margin:0 0 28px}.more>summary{list-style:none;cursor:pointer;min-height:44px;display:flex;align-items:center;gap:8px;color:var(--ac);font:500 17px/1 var(--font);padding:0 16px}
.more>summary::-webkit-details-marker{display:none}.more[open]>summary{margin-bottom:12px}
.ok2{display:flex;gap:10px;align-items:center;padding:14px 16px;border-radius:14px;background:color-mix(in srgb,var(--ok) 14%,var(--grp));color:var(--fg);margin:0 0 12px}
.ok2 svg{width:22px;height:22px;flex:none;stroke:var(--ok);fill:none;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round}
.next{margin:0 0 28px}
.empty2{padding:28px 16px;text-align:center;color:var(--mut)}.offg{opacity:.45}.offn{margin:0 0 12px}
.face-send{width:min(92vw,420px);text-align:center;border:1px solid var(--sep);border-radius:18px;background:var(--grp);color:var(--fg);padding:24px;box-shadow:0 18px 56px rgba(0,0,0,.28)}.face-send::backdrop{background:rgba(0,0,0,.55)}.face-send img{display:block;width:min(100%,240px);height:auto;margin:0 auto 16px;border-radius:14px;background:#000}.face-send h2{font-size:1.2rem;margin:0 0 10px}.face-send p{color:var(--mut);margin:0 0 18px}.face-send .btns{justify-content:center}.face-send-spin{width:22px;height:22px;border:3px solid var(--sep);border-top-color:var(--ac);border-radius:50%;animation:face-send-spin .8s linear infinite;margin:0 auto 12px}@keyframes face-send-spin{to{transform:rotate(360deg)}}.face-send{height:min(440px,90vh);box-sizing:border-box;overflow:hidden;overscroll-behavior:contain}.face-send[open]{display:flex;flex-direction:column;align-items:center}.face-send img{flex:none;width:240px;max-width:100%;aspect-ratio:4/3;object-fit:cover}.face-send h2{flex:none;width:100%;height:2.7em;overflow:hidden;display:flex;align-items:center;justify-content:center}.face-send p{flex:1 1 auto;width:100%;min-height:0;overflow:hidden}.face-send-spin{flex:none}html:has(dialog.face-send[open]),body:has(dialog.face-send[open]),body:has(dialog.face-send[open]) .pane{overflow:hidden}@media(prefers-reduced-motion:reduce){.face-send-spin{animation:none}}
.ask2{margin:0 0 16px}.sk2{height:120px;border-radius:14px;margin:0 0 10px;background:linear-gradient(90deg,var(--grp) 25%,var(--hover) 50%,var(--grp) 75%);background-size:200% 100%;animation:sk2 1.4s ease-in-out infinite}
@keyframes sk2{to{background-position:-200% 0}}@media (prefers-reduced-motion:reduce){.sk2{animation:none}}
.legacy .panel{display:block;animation:none}.legacy h1.title{display:none}
.legacy .grid,.legacy .two{grid-template-columns:minmax(0,1fr)!important}
.legacy .card{border-radius:14px;box-shadow:none;border:0}
#hits .grp:first-child{margin-top:14px}
.pv2{border-radius:18px;overflow:hidden;background:#000;margin:0 auto 20px;max-width:340px;line-height:0}.pv2 canvas{width:100%;height:auto;aspect-ratio:4/3;display:block}
input.tx{border:0;background:none;color:var(--fg);font:400 17px/1.2 var(--font);text-align:right;min-width:0;flex:1 1 auto;outline:0}
.legacy .card.fold>h3{display:flex;align-items:center;justify-content:space-between;gap:8px;min-height:44px;margin:0;cursor:pointer}
.legacy .card.fold>h3::after{content:"";flex:none;width:8px;height:8px;margin-right:4px;border-right:2px solid var(--mut);border-bottom:2px solid var(--mut);transform:rotate(45deg);transition:transform .15s}
.legacy .card.fold.open>h3::after{transform:rotate(-135deg)}
.legacy .card.fold:not(.open)>*:not(h3){display:none}
.legacy .card.dup>h3:first-child{display:none}
.legacy details.sec{border-top:1px solid var(--sep);margin:0}
.legacy details.sec>summary{cursor:pointer;min-height:44px;display:flex;align-items:center;justify-content:space-between;font-weight:600}
.legacy details.sec>summary::after{content:"";width:8px;height:8px;margin-right:4px;border-right:2px solid var(--mut);border-bottom:2px solid var(--mut);transform:rotate(45deg)}
.legacy details.sec[open]>summary::after{transform:rotate(-135deg)}
.legacy details.sec[open]>summary{margin-bottom:8px}
.wraprows .r .rl{white-space:normal;overflow-wrap:anywhere}
@media(min-width:861px){.legacy .rx:not(.h) label.f{font-size:0;gap:0}.legacy .rx:not(.h) label.f>*{font-size:.88rem;font-weight:600}}
"""
)

JS = r"""
/* ---- the new shell (settings_ui_shell.py) ---- */
const NAV2=__NAV__,HIDDEN=__HIDDEN__,FRONT=__FRONT__,ROUTES=__ROUTES__,GSTART=__GSTART__,PATHS=__PATHS__;
__RESOLVE__
const SVG=(d,cls)=>{const s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('viewBox','0 0 24 24');s.setAttribute('aria-hidden','true');if(cls)s.setAttribute('class',cls);const p=document.createElementNS('http://www.w3.org/2000/svg','path');p.setAttribute('d',d);s.append(p);return s};
const IC={brain:'M9 4a3 3 0 00-3 3 3 3 0 00-2 5 3 3 0 002 5 3 3 0 003 3h1V4zM15 4a3 3 0 013 3 3 3 0 012 5 3 3 0 01-2 5 3 3 0 01-3 3h-1V4z',chev:'M9 6l6 6-6 6',back:'M15 6l-6 6 6 6',search:'M11 4a7 7 0 100 14 7 7 0 000-14zM21 21l-5-5',wifi:'M2 9a15 15 0 0120 0M5 13a10 10 0 0114 0M8.5 16.5a5 5 0 017 0M12 20h.01',face:'M12 3a9 9 0 100 18 9 9 0 000-18zM9 10v2M15 10v2M9 15c1.5 1.4 4.5 1.4 6 0',
 remote:'M12 2v4M12 18v4M2 12h4M18 12h4M12 8l-3 3 3 3 3-3z',moon:'M20 14A8 8 0 0110 4a8 8 0 1010 10z',vol:'M4 9v6h4l5 4V5L8 9zM16 9a4 4 0 010 6',sun:'M12 8a4 4 0 100 8 4 4 0 000-8zM12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M5 19l1.5-1.5M17.5 6.5L19 5',
 mic:'M12 3a3 3 0 013 3v6a3 3 0 01-6 0V6a3 3 0 013-3zM5 11a7 7 0 0014 0M12 18v3',cam:'M3 7h4l2-3h6l2 3h4v13H3zM12 17a4 4 0 100-8 4 4 0 000 8z',lock:'M7 11V8a5 5 0 0110 0v3M6 11h12v9H6z',key:'M15 7a4 4 0 11-3.5 6L4 20.5V17h3v-3h3l1.5-1.5A4 4 0 0115 7z',
 talk:'M4 5h16v11H9l-5 4z',box:'M4 7l8-4 8 4v10l-8 4-8-4zM4 7l8 4 8-4M12 11v10',game:'M6 9h12a3 3 0 013 3v3a3 3 0 01-5 2l-1-1H9l-1 1a3 3 0 01-5-2v-3a3 3 0 013-3zM8 11v3M6.5 12.5h3',info:'M12 3a9 9 0 100 18 9 9 0 000-18zM12 11v5M12 8h.01',gear:'M12 8a4 4 0 100 8 4 4 0 000-8zM3 12h2M19 12h2M12 3v2M12 19v2',plus:'M12 5v14M5 12h14',check:'M5 12l5 5 9-10',people:'M9 11a3 3 0 100-6 3 3 0 000 6zM3 19a6 6 0 0112 0M17 11a3 3 0 100-6M21 19a5 5 0 00-4-5'};
const LEG={home:['home',''],remote:['control','remote'],look:['personalize','face'],voice:['personalize','voice'],network:['network',''],behavior:['system','behavior'],play:['control','games'],system:['system','advanced'],packs:['system','packs'],security:['control','lock']};
function nav(page,detail){const t='#'+page+(detail?'/'+detail:'');if(location.hash!==t)location.hash=t;else render()}
function go(g){const m=LEG[g];if(m)nav(m[0],m[1])}
function applyAccent(){document.documentElement.style.removeProperty('--accent');if(UNIT)document.documentElement.style.setProperty('--chipc',accentFor(UNIT))}
function drawChips(){drawPick()}
/* an address of the old dashboard (Home, Robot, Brain, Safety, More) or of the new one lands on its new place; the address bar is rewritten to the new place */
function loc(){const raw=(location.hash||'#home').slice(1),[a,b]=raw.split('/'),r=resolveRoute(a,b||'');
 if(r.url){location.replace(r.url);return{page:'home',detail:''}}
 const t=r.page+(r.detail?'/'+r.detail:'');if(location.hash&&raw!==t){if(r.tab)setNetTab(r.tab);history.replaceState(null,'','#'+t)}
 return{page:r.page,detail:r.detail}}
/* rows */
function chev(){return SVG(IC.chev,'chev')}
function rowEl(o){const ctl=o.control&&!(o.control instanceof Node)?h('span',{style:'display:flex;gap:8px;align-items:center;flex:1 1 auto;justify-content:flex-end'},...o.control):o.control;o=Object.assign({},o,{control:ctl});const tag=o.go?'button':'div';
 const el=h(tag,{class:'r'+(o.go?' go':''),type:o.go?'button':null,onclick:o.go||null,'aria-label':o.go?o.label:null},
  o.icon?h('span',{class:'ri'},SVG(IC[o.icon]||o.icon)):null,h('span',{class:'rl'},o.label),o.value!=null&&o.value!==''?h('span',{class:'rv'},o.value):null,o.control||null,o.go||o.chev?chev():null);
 if(!o.help||o.go)return el;const hp=h('div',{class:'rh',hidden:true},o.help);const i=h('button',{type:'button',class:'info','aria-label':T('More about')+' '+o.label,onclick:()=>{hp.hidden=!hp.hidden}},'i');el.insertBefore(i,o.control||null);
 return h('div',{class:'rw'},el,hp)}
function swRow(label,on,fn,o){o=o||{};let v=!!on;const b=h('button',{type:'button',role:'switch',class:'sw2','aria-checked':String(v),'aria-label':label,disabled:!!o.off,onclick:async()=>{const nv=!v;b.setAttribute('aria-checked',String(nv));const ok=await fn(nv);if(ok===false)b.setAttribute('aria-checked',String(v));else v=nv}});
 return rowEl({label,icon:o.icon,control:b,help:o.help})}
function slRow(label,min,max,step,val,fmt,done,o){o=o||{};const out=h('span',{class:'rv'},fmt(val));const inp=h('input',{type:'range',min,max,step,value:val,'aria-label':label,oninput:()=>{out.textContent=fmt(+inp.value)},onchange:()=>done(+inp.value)});
 return h('div',{class:'r sl'},h('div',{class:'rtop'},h('span',{class:'rl'},o.icon?[h('span',{class:'ri',style:'display:inline-grid;margin-right:12px;vertical-align:middle'},SVG(IC[o.icon])),label]:label),out),inp)}
function sgEl(label,items,val,fn,tabs){const g=h('div',{class:'sg',role:tabs?'tablist':'radiogroup','aria-label':label}),at=tabs?'aria-selected':'aria-checked';const draw=()=>g.querySelectorAll('button').forEach(b=>b.setAttribute(at,String(b.dataset.v===String(val))));
 for(const it of items)g.append(h('button',{type:'button',role:tabs?'tab':'radio','data-v':it.v,onclick:async()=>{const old=val;val=it.v;draw();const ok=await fn(it.v);if(ok===false){val=old;draw()}}},it.t));draw();return g}
function sgRow(label,items,val,fn){return h('div',{class:'r col2'},h('span',{class:'rl'},label),sgEl(label,items,val,fn))}
function grp(title,...rows){return h('section',{class:'grp'},title?h('h2',{class:'gt'},title):null,h('div',{class:'rows'},...rows.filter(Boolean)))}
function moreFold(...rows){return h('details',{class:'more'},h('summary',{},T('More settings')),grp(null,...rows))}
function statLine(u,o){const on=!!u.online;return h('p',{class:'stl'+(on?' on':'')},h('span',{class:'dotl'}),u.name+' '+(on?T('is online'):T('is offline')))}
/* data for the rows (one read, shared by the pages and the search). The base read is the robot's overview and its face view; a row that needs more names it in x (b brain, ch characters, tv away from home, ps the pairing truth, ra remote access and the parent view, fw the unit's version, ww wake word, lk lock, gm games, ia interpreter, ws web search, cc language coach, tm time source) and the page reads those with it. An answer that does not come leaves null, and the row shows a plain fallback. */
const CXD={x:{}};
const XLOAD={b:()=>api('/api/stackchan/brain'),vo:()=>api('/api/stackchan/voices'),ch:id=>api(chUrl(id,'')),tv:id=>api(unitPath(id,'travel')),ps:id=>api(unitPath(id,'pairing')),ra:()=>api('/api/stackchan/remote-access'),fw:id=>api(unitPath(id,'firmware')),ww:()=>api('/api/stackchan/wakeword'),lk:id=>api(unitPath(id,'lock')),gm:id=>api(unitPath(id,'games')),ia:()=>api('/api/stackchan/interpreter'),ws:()=>api('/api/stackchan/web-search'),tm:id=>api(unitPath(id,'time')),cc:()=>typeof coachState==='function'?coachState():null};
async function cx(force,want){const id=UNIT.device_id;
 if(force||CXD.id!==id||CXD.t<Date.now()-4000){const[ov,fv]=await Promise.all([api(unitPath(id,'overview')),faceView(id)]);Object.assign(CXD,{id,t:Date.now(),o:ov.ok?ov.d:{reachable:false},v:fv.values||{},fv,baseError:!ov.ok||!!fv.error,x:{}})}
 await Promise.all((want||[]).filter(k=>XLOAD[k]&&!(k in CXD.x)).map(async k=>{try{const r=await XLOAD[k](id);CXD.x[k]=r&&r.ok!==false?(r.d!==undefined?r.d:r):null}catch(e){CXD.x[k]=null}}));return CXD}
const NOC={o:{},v:{},fv:{},x:{}};
const dev=body=>save(unitPath(UNIT.device_id,'device'),body);
const svd=c=>c.o.saved||{};
const onOff=b=>b?T('On'):T('Off');
const gray='border:0;background:none;color:var(--mut);font:inherit;text-align:right;max-width:60%;min-width:0;-webkit-appearance:none;appearance:none';
/* a row that opens a page: the label, its current value in gray on the right (a plain fallback when the value is not known), and a chevron */
const vrow=(label,icon,value,go,fb)=>rowEl({label,icon,value:value==null||value===''?(fb==null?'':fb):value,go});
function quietVal(c){const s=svd(c);if(s.quiet_now)return T('On now');const q=s.quiet_schedule;return q&&q.enabled?q.from+' - '+q.to:T('Off')}
const pickWord=(key,x)=>!x?null:(S[key+x]||pretty(x));
const routeTo=to=>{if(to==='picker'){(()=>{const m=document.getElementById('main');if(m)m.scrollTo({top:0})})();pickMenu();return}if(to.startsWith('/')){location.href=to;return}const[a,tab]=to.split(':'),[p,d]=a.split('/');if(tab)setNetTab(tab);nav(p,d||'')};
const tapTo=to=>()=>routeTo(to);
/* the setting list: one entry per row, used by the pages and by search (plain words and synonyms). page is the front page the row sits on; at names a deeper place when the row is not on the front page. */
const SET=[
 {id:'home',page:'home',label:'Home',words:'home general robots dashboard overview all robots hero battery online selected',row:()=>vrow(T('Home'),'face','',()=>nav('home',''))},
 {id:'dashlang',page:'home',label:'Dashboard language',words:'language dashboard screen settings words english spanish french german translate flag',row:()=>vrow(T('Dashboard language'),'talk',dashLangNow().native,()=>{nav('home','');setTimeout(()=>{const b=[...document.querySelectorAll('.dl')].find(x=>x.offsetParent);if(b)b.click()},400)})},
 {id:'language',page:'personalize',label:'Language',words:'language robot english spanish french german words screen speak talk shows',row:c=>{const id=UNIT.device_id,vals=c.v||{},ls=(c.fv&&c.fv.choices&&c.fv.choices.lang)||LANGS_ALL,sel=h('select',{'aria-label':T('Language'),style:gray,onchange:async e=>{const old=vals.lang,r=await save(facePath(id),{screen_lang:e.target.value});if(r.ok)vals.lang=e.target.value;else e.target.value=old}});
  if(!vals.lang)sel.append(h('option',{value:'',selected:true},T('Not set')));for(const l of ls)sel.append(h('option',{value:l,selected:l===vals.lang},S['settings.lang.'+l]||l));return h('div',{class:'rw'},rowEl({label:T('Language'),icon:'talk',control:sel,chev:true}),h('div',{class:'rh'},T(__HINT__)))}},
 {id:'brain',page:'ai',label:'AI',words:'brain ai model llm stock hosted own server home maipai openai ollama think route vendor',x:['b'],row:c=>{const b=c.x.b,m=b&&b.mode;BRAINSET=!!m&&m!=='none';return vrow(T('AI'),'brain',b?(b.route==='stock'?T('Stock'):({home:T('MaiPai Home AI'),own:T('Your own model'),local:T('MaiPai Mini AI')})[m]):'',()=>{if(typeof brainWizard==='function')brainWizard({after:()=>render()});else location.href='/brain'},T('Not set'))}},
 {id:'model',page:'ai',label:'Model and address',words:'model address url llm language model own server ollama name test connection',x:['b'],row:c=>{const b=c.x.b;return vrow(T('Model and address'),'gear',b&&b.model?b.model:(b&&b.llm_url?String(b.llm_url).replace(/^https?:\/\//,''):''),()=>{AIP.sel='own';nav('ai','')},T('Not set'))}},
 {id:'speech',page:'ai',label:'Speech',words:'speech voice listening speaking engine stt tts speech to text text to speech talk hear',x:['b'],row:c=>{const b=c.x.b;return vrow(T('Speech'),'mic',b?(b.route==='stock'?T('Stock'):b.mode==='home'?T('MaiPai Home AI'):b.mode==='local'?T('MaiPai Mini AI'):String(b.tts_url||'').replace(/^https?:\/\//,'')):'',()=>nav('ai','speech'),T('Not set'))}},
 {id:'time',page:'system',label:'Time',words:'time clock zone time zone time server ntp sntp sync date hour source',x:['tm'],row:c=>{const t=c.x.tm;return UNIT?vrow(T('Time'),'gear',t&&t.source?(t.source==='host'?T('This computer'):t.source):'',()=>nav('system','time'),T('This computer')):null}},
 {id:'quiet',page:'personalize',label:'Quiet',words:'quiet silent sleep mute hush night mode schedule bedtime hours do not disturb focus',row:c=>vrow(T('Quiet'),'moon',quietVal(c),()=>nav('personalize','quiet'),T('Off'))},
 {id:'quietnow',page:'personalize',at:'quiet',label:'Quiet now',words:'quiet now silent mute hush do not disturb',row:c=>swRow(T('Quiet now'),svd(c).quiet_now,async on=>(await dev({quiet_now:on})).ok,{icon:'moon',help:T('Holds until you turn it off. Alarms and timers you set still ring.')})},
 {id:'volume',page:'personalize',label:'Volume',words:'sound loud louder quieter speaker audio',row:c=>{const sv=svd(c),hint=h('p',{class:'rh volhint',role:'status'}),muted=sv.muted===true;
   const show=x=>{hint.textContent=x===0?T('Volume is 0: the robot will not be heard.'):(muted?T('This robot is saved as muted: it may not answer.'):'');hint.hidden=!hint.textContent};
   const el=slRow(T('Volume'),0,100,5,sv.volume??70,x=>x+'%',async x=>{const r=await dev({volume:x});show(x);return r},{icon:'vol'});show(sv.volume??70);
   const inp=el.querySelector('input[type=range]');if(inp)inp.addEventListener('input',()=>show(+inp.value));
   return h('div',{class:'vrow'},el,hint)}},
 {id:'brightness',page:'personalize',label:'Screen brightness',words:'dim bright light display screen',row:c=>slRow(T('Screen brightness'),10,100,5,svd(c).brightness??100,x=>x+'%',x=>dev({brightness:x}),{icon:'sun'})},
 {id:'music',page:'personalize',label:'React to music',words:'music dance react eyes move moving talking noise meeting still sway nod',row:c=>swRow(T('React to music'),!!((c.o.saved||{}).dance_to_music),async on=>{const r=await dev({dance_to_music:on});if(r.ok){if(!c.o.saved)c.o.saved={};c.o.saved.dance_to_music=on;if(r.d&&r.d.status)toast(T('pol.dance.status.'+r.d.status))}return r.ok},{icon:'talk',help:T('Off keeps the robot still when it hears talking or room noise.')})},
 {id:'captions',page:'personalize',label:'Captions',words:'captions subtitles words text screen show',row:c=>swRow(T('Captions'),!!c.v.captions,async on=>{const r=await save(facePath(UNIT.device_id),{captions:on});if(r.ok)c.v.captions=on;return r.ok},{icon:'talk'})},
 {id:'start',page:'personalize',label:'Start from',words:'character characters persona personality identity personalize pick copy edit ready made voice together',x:['ch'],row:c=>{const a=c.x.ch&&(c.x.ch.characters||[]).find(k=>k.active);return vrow(T('Start from'),'box',a?a.name:'',()=>nav('personalize','start'),c.x.ch?T(T('Plain')):T('Not set'))}},
 {id:'name',page:'personalize',label:'Name',words:'name call rename robot identity personalize',row:()=>{const u=UNIT,nm=h('input',{class:'tx',type:'text',value:u.name,maxlength:40,'aria-label':T('Name'),style:'color:var(--mut)',onchange:async e=>{const r=await unitSet(u.device_id,{name:e.target.value});if(r.ok){u.name=e.target.value;drawPick()}else e.target.value=u.name}});return rowEl({label:T('Name'),icon:'people',control:nm,chev:true})}},
 {id:'face',page:'personalize',label:'Face',words:'face eyes look appearance character personalize',row:c=>vrow(T('Face'),'face',c.fv&&c.fv.look?c.fv.look.label:'',()=>nav('personalize','face'),'')},
 {id:'clock',page:'personalize',label:'Clock look',words:'clock time digits style color font flip desk ring classic idle personalize',row:()=>vrow(T('Clock look'),'M12 3a9 9 0 100 18 9 9 0 000-18zM12 7v5l3 2','',()=>nav('personalize','clock'),'')},
 {id:'shortcuts',page:'personalize',label:'Shortcuts',words:'shortcuts buttons stream deck grid swipe page lights game dance home assistant personalize',row:()=>vrow(T('pg.sc.title'),'check','',()=>nav('personalize','shortcuts'),'')},
 {id:'voice',page:'personalize',label:'Voice',words:'voice speed pitch speaking talk faster slower wait noise listen personalize',x:['vo'],row:c=>{const d=c.x&&c.x.vo;let nm='';if(d&&Array.isArray(d.voices)){const cur=UNIT.speech_voice||d.default||'';const v=d.voices.find(x=>x.id===cur)||d.voices.find(x=>x.id===d.default);nm=v&&v.name&&v.id!==''?v.name:''}const sp=UNIT.speech_speed||1,spd=sp===1?'':sp.toFixed(2)+'x';return vrow(T('Voice'),'mic',nm?(spd?nm+' \u00b7 '+spd:nm):(sp===1?T('Normal'):sp.toFixed(2)+'x'),()=>nav('personalize','voice'),T('Normal'))}},
 {id:'talks',page:'personalize',label:'How it talks',words:'persona personality character identity prompt style talk talks words personalize',x:['ch'],row:c=>{const ch=c.x.ch;if(!ch||ch.route!=='own')return null;return vrow(T('How it talks'),'talk',(UNIT.persona||'').trim(),()=>nav('personalize','talks'),T(T('Plain')))}},
 {id:'wakeword',page:'personalize',label:'Wake word',words:'wake word phrase hey name call listen personalize',x:['ww'],row:c=>{const w=c.x.ww;return w&&w.enabled?vrow(T('Wake word'),'mic',w.installed?w.installed.word:'',()=>nav('personalize','wakeword'),T('Off')):null}},
 {id:'wifi',page:'network',label:'Wi-Fi',words:'wifi network internet connect connection offline router',row:()=>vrow('Wi-Fi','wifi',UNIT.online?T('Connected'):(UNIT.wifi==='set'?T('Not connected yet'):T('Not set')),()=>goNet('wifi'),T('Not set'))},
 {id:'away',page:'network',label:'Away from home',words:'away tailscale private network travel trip remote outside vpn',x:['tv'],row:c=>{const t=c.x.tv;return vrow(T('Away from home'),'remote',t&&t.available?(t.enabled?T('On'):(t.ready_to_use?T('Off'):T('Not set'))):'',()=>goNet('away'),T('Off'))}},
 {id:'pair',page:'network',label:'Pair a robot',words:'pair add new robot code connect paired',x:['ps'],row:c=>vrow(T('Pair a robot'),'plus',c.x.ps?c.x.ps.status:'',()=>nav('network','pair'))},
 {id:'robots',page:'network',label:'Paired robots',words:'paired robots list home hub address id',row:()=>vrow(T('Paired robots'),'people',String(UNITS.length),()=>nav('network','robots'),'0')},
 {id:'check',page:'network',label:'Run a check',words:'check test connection network problem fix',row:()=>vrow(T('Run a check'),'check','',()=>nav('network','check'))},
 {id:'mic',page:'control',label:'Microphone off',words:'mute microphone mic listening privacy',row:c=>swRow(T('Microphone off'),c.o.privacy?c.o.privacy.mute:UNIT.muted,async on=>(await dev({mute:on})).ok,{icon:'mic',help:T('The robot stops listening, even for its wake word.')})},
 {id:'camera',page:'control',label:'Camera off',words:'camera vision privacy see watch photo',row:c=>swRow(T('Camera off'),c.o.privacy?c.o.privacy.vision_off:false,async on=>(await dev({vision_off:on})).ok,{icon:'cam',off:!c.o.privacy,help:T('The robot cannot see anything while this is on.')})},
 {id:'lock',page:'control',label:'Lock',words:'passcode code pin lock screen kids parent',x:['lk'],row:c=>vrow(T('Lock'),'lock',c.x.lk&&c.x.lk.has_code!=null?onOff(c.x.lk.has_code===true):'',()=>nav('control','lock'),T('Off'))},
 {id:'remote',page:'control',label:'Remote control',words:'remote drive move say talk speak look around control browser dance find my robot beacon photo',row:()=>vrow(T('Remote control'),'remote',UNIT.online?T('Online'):T('Offline'),()=>nav('control','remote'),T('Offline'))},
 {id:'find',page:'control',at:'remote',label:'Find my robot',words:'find my robot lost where beacon sound locate remote',row:()=>vrow(T('Find my robot'),'remote','',()=>nav('control','remote'))},
 {id:'games',page:'control',label:'Games',words:'game play scores jokes riddles trivia fun',x:['gm'],row:c=>vrow(T('Games'),'game',c.x.gm&&c.x.gm.games?String(c.x.gm.games.length):'',()=>nav('control','games'),UNIT.online?'':T('Offline'))},
 {id:'updates',page:'system',label:'Updates',words:'update upgrade version new release install check',row:()=>vrow(T('Updates'),'plus',UNIT&&UNIT.firmware_version?UNIT.firmware_version:'',()=>UNIT?nav('system','updates'):nav('network','pair'),S['settings.firmware.unknown'])},
 {id:'status',page:'system',label:'Status',words:'status health problem working ok check',row:()=>vrow(T('Status'),'check',UNIT?(UNIT.online?T('Online'):T('Offline')):'',()=>{location.href='/health'},T('Offline'))},
 {id:'onrobot',page:'system',label:'On my robot',words:'installed packs on robot what is on my robot',row:()=>vrow(T('On my robot'),'box','',()=>{location.href='/on-my-robot'})},
 {id:'about',page:'system',label:'About',words:'about license legal version support credits',row:()=>vrow(T('About'),'info',HOSTV,()=>{location.href='/about'})},
 {id:'support',page:'system',label:'Support the project',words:'support sponsor donate github sponsors help project',row:()=>rowEl({label:T('Support the project'),icon:'people',go:()=>window.open('https://github.com/sponsors/JesseWebDotCom','_blank','noopener,noreferrer')})},
 {id:'advanced',page:'system',label:'Advanced',words:'advanced more rare settings',row:()=>vrow(T('Advanced'),'gear','',()=>nav('system','advanced'))},
 /* rarer settings: found by search, and listed under System, Advanced */
 {id:'packs',page:'system',at:'advanced',label:'Packs library',words:'packs languages look packs character pack pictures sounds overlays download library',row:()=>vrow(T('Packs library'),'box','',()=>nav('system','packs'))},
 {id:'behavior',page:'system',at:'advanced',label:'Behavior',words:'behavior head movement idle turn faces timers alarms clock people reactions dance',row:()=>vrow(T('Behavior'),'gear','',()=>nav('system','behavior'))},
 {id:'reset',page:'system',at:'advanced',label:'Reset',words:'reset restore factory erase start over',row:()=>vrow(T('Reset'),'lock','',()=>nav('system','reset'))},
 {id:'details',page:'system',at:'advanced',label:'Diagnostics',words:'diagnostics details memory storage version tag host',row:()=>vrow(T('Diagnostics'),'info','',()=>nav('system','details'))},
 {id:'access',page:'system',at:'advanced',label:'Remote access',words:'who can control paired controllers access phone safety policy activity log',row:()=>vrow(T('Remote access'),'key','',()=>nav('system','access'))},
 {id:'family',page:'system',at:'advanced',label:'Family',words:'family parent parents child kids safety view activity phone code controlled',x:['ra'],row:c=>vrow(T('Family'),'people',c.x.ra&&c.x.ra.enabled!=null?onOff(c.x.ra.enabled===true):'',()=>nav('system','family'),T('Off'))},
 {id:'link',page:'system',at:'advanced',label:'Encrypted link',words:'encrypted link secure tls safety policy private connection',row:()=>vrow(T('Encrypted link'),'lock','',()=>nav('system','link'))},
];
const rowOf=(id,c)=>{const e=SET.find(s=>s.id===id);return e?e.row(c):null};
const needs=ids=>[...new Set(ids.flatMap(i=>{const e=SET.find(s=>s.id===i);return e&&e.x?e.x:[]}))];
const pathOf=e=>(PATHS[e.at||e.page]||[]).map(T).join(' > ');
/* search: the field is in the left column (settings_ui_p_leftcol.py); results are the rows themselves, with the page each one lives on in gray under it, in a panel over the main pane */
let SQ='';
function score(e,q){const l=e.label.toLowerCase(),w=(l+' '+e.words+' '+(PATHS[e.at||e.page]||[]).join(' ')).toLowerCase();let s=0;for(const t of q.split(/\s+/).filter(Boolean)){if(l.startsWith(t))s+=4;else if(l.includes(t))s+=3;else if(w.split(/[\s,]+/).some(x=>x.startsWith(t)))s+=2;else if(w.includes(t))s+=1;else return 0}return s}
async function showHits(q){SQ=q;const hits=$('#hits');if(!hits)return;if(q.length<2){lcHitsClose(false);return}
 const found=SET.map(e=>[score(e,q.toLowerCase()),e]).filter(x=>x[0]>0).sort((a,b)=>b[0]-a[0]).slice(0,8).map(x=>x[1]);
 hits.replaceChildren();lcHitsOpen();
 if(!found.length){hits.append(h('p',{class:'empty2'},T('No setting matches that')));return}
 const c=UNIT?await cx(false,needs(found.map(e=>e.id))):NOC;if(q!==SQ)return;
 const live=found.map(e=>{const r=UNIT?e.row(c):(LOCKNAV.has(e.page)&&!UNITS.length?lockedRow(lockFor('robot',()=>nav('home'),{label:e.label})):null);return r?h('div',{class:'rw'},r,h('div',{class:'rh rpath'},pathOf(e))):null});
 hits.replaceChildren(grp(T('Settings'),...live))}
/* chrome: the left column (logo, robot selector, search, nav, language, sponsors) and the main pane; the selector and the search are settings_ui_p_leftcol.py */
function drawPick(){applyLocks()}
function pickMenu(){lcToggle()}
function pick(id){UNIT=UNITS.find(u=>u.device_id===id)||UNITS[0];try{sessionStorage.setItem('unit',UNIT.device_id)}catch(e){}applyAccent();drawPick();BUILT={};BUILDP={};FIND=null;for(const g of GROUPS){const p=panels[g];if(p)p.querySelectorAll(':scope>:not(h1)').forEach(n=>n.remove())}CXD.id='';render()}
function shell(){document.body.classList.add('a2');
 const side=h('nav',{class:'side','aria-label':T('Sections')},h('a',{class:'brand',href:'#home'},h('img',{class:'lt',src:'/assets/brand/maipai-stackchan-icon-light.png',alt:'',width:30,height:30}),h('img',{class:'dk',src:'/assets/brand/maipai-stackchan-icon-light.png',alt:'',width:30,height:30}),'MaiPai for StackChan'),
  lcBlock(),
  h('div',{class:'nv'},NAV2.map(n=>h('a',{href:n[2],'data-nav':n[0],onclick:e=>{if(n[2].startsWith('/settings#')){e.preventDefault();if(navLocked(n[0])){toast(T('Plug in your first robot to unlock this'));return}nav(n[0],'')}}},SVG(n[3]),T(n[1])))),
  h('div',{class:'foot'},dashLangPicker('side'),T('Support this project: '),h('a',{href:'https://github.com/sponsors/JesseWebDotCom',target:'_blank',rel:'noopener noreferrer'},'GitHub Sponsors'),'.'));
 const bottom=h('nav',{class:'bottom','aria-label':T('Sections')},NAV2.map(n=>h('a',{href:n[2],'data-nav':n[0],onclick:e=>{if(n[2].startsWith('/settings#')){e.preventDefault();if(navLocked(n[0])){toast(T('Plug in your first robot to unlock this'));return}nav(n[0],'')}}},SVG(n[3]),T(n[1]))));
 const pane=h('main',{class:'pane',id:'main',tabindex:-1},h('div',{class:'col'},h('div',{id:'view'}),h('div',{class:'foot2'},T('Support this project: '),h('a',{href:'https://github.com/sponsors/JesseWebDotCom',target:'_blank',rel:'noopener noreferrer'},'GitHub Sponsors'),'.'),h('div',{id:'toasts',class:'toasts',role:'status','aria-live':'polite'})));
 document.body.append(h('a',{class:'skip',href:'#main'},T('skip')),h('div',{class:'app'},side,pane),bottom,h('div',{id:'store',hidden:true}));
 lcPlace();
 try{pane.focus({preventScroll:true})}catch(e){}
 for(const g of GROUPS){const p=h('section',{class:'panel on',id:'p-'+g},h('h1',{class:'title'},S['settings.ui.'+NAMEKEY[g]]));panels[g]=p;$('#store').append(p)}
 const q=new URLSearchParams(location.search).get('q');if(q){$('#q').value=q;setTimeout(()=>showHits(q.trim()),400)}}
const LOCKNAV=new Set(['personalize','ai','network','control','system']);
function navLocked(id){return LOCKNAV.has(id)&&!UNITS.length}
function applyLocks(){document.querySelectorAll('[data-nav]').forEach(a=>{const L=navLocked(a.dataset.nav);a.classList.toggle('nl',L);
 if(L){a.setAttribute('aria-disabled','true');a.title=T('Plug in your first robot first.');a.tabIndex=-1;if(!a.querySelector('.nlk'))a.append(h('span',{class:'nlk'},SVG(IC.lock)))}
 else{a.removeAttribute('aria-disabled');a.removeAttribute('title');a.removeAttribute('tabindex');const k=a.querySelector('.nlk');if(k)k.remove()}});if(typeof lcDraw==='function')lcDraw()}
function setNav(page){document.querySelectorAll('[data-nav]').forEach(a=>{if(a.dataset.nav===page)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')})}
/* pages */
const add=(el,...a)=>el.append(...a.flat(9).filter(x=>x!=null&&x!==false));
const lt=(t,sub)=>[h('h1',{class:'lt'},t),sub?h('p',{class:'sub'},sub):null];
function detailHead(title,page){return[h('div',{class:'dt'},h('button',{type:'button',class:'back',onclick:()=>nav(page,'')},SVG(IC.back),T(FRONT[page].title))),h('h1',{class:'lt'},title)]}
function need(){return h('div',{class:'rows'},h('p',{class:'empty2'},T('Add your first robot to begin.')),h('div',{class:'r go',onclick:()=>nav('network','pair')},h('span',{class:'rl'},T('Pair your robot')),chev()))}
const PAGE2={
 home:v=>homePage(v),
 personalize:v=>frontPage(v,'personalize'),
 ai:v=>frontPage(v,'ai'),
 network:v=>frontPage(v,'network'),
 control:v=>frontPage(v,'control'),
 system:v=>frontPage(v,'system'),
 recovery:v=>recoveryPage(v)
};
/* the rows of a front page, in the order of FRONT, in rounded groups (a titled group first when the page names one) */
function grpsFor(page,c){const f=FRONT[page],gs=f.groups||[],used=new Set(gs.flatMap(g=>g[1])),out=[];
 for(const[t,ids]of gs){const rows=ids.map(i=>rowOf(i,c)).filter(Boolean);if(rows.length)out.push(grp(T(t),...rows))}
 const rest=f.rows.filter(i=>!used.has(i)).map(i=>rowOf(i,c)).filter(Boolean);if(rest.length)out.push(grp(null,...rest));return out}
function frontLoading(p,page){const f=FRONT[page];p.querySelectorAll(':scope>:not(h1)').forEach(n=>n.remove());add(p,...lt(T(f.title),f.help?T(f.help):''));for(const[g]of f.groups||[])add(p,grp(T(g),h('p',{class:'sub',role:'status','aria-live':'polite'},T('Asking your robot...'))))}
async function frontPage(v,page){const f=FRONT[page];v.querySelectorAll(':scope>:not(h1)').forEach(n=>n.remove());add(v,...lt(T(f.title),f.help?T(f.help):''));
 if(!UNIT&&page!=='system'&&page!=='ai'){add(v,need());return}
 if(!UNIT)for(const k of needs(f.rows).filter(k=>['b','ia','cc'].includes(k)&&!(k in NOC.x))){try{const r=await XLOAD[k]();NOC.x[k]=r&&r.ok!==false?(r.d!==undefined?r.d:r):null}catch(e){NOC.x[k]=null}}
 const c=UNIT?await cx(false,needs(f.rows)):NOC;if(c.baseError)add(v,h('p',{class:'sub',role:'alert'},T('Your robot did not answer. Showing what was last known. Try again.')));add(v,...grpsFor(page,c))}
/* Get started: the required steps (GSTART), each one click away; one open step shows alone. The card and its ring go away when every required step is done. "Paired" means the six-digit key pairing. */
function PICKED(){try{return!!sessionStorage.getItem('unit')}catch(e){return false}}
function REMOTED(){try{return localStorage.getItem('remoted.'+UNIT.device_id)==='1'}catch(e){return false}}
/* the pairing truth (lane pairtruth): the tick is true only when the robot says it holds a pairing key and this computer holds the same one; an old token record on this computer proves nothing */
function startState(c){const t=c.x.tv,b=c.x.b,awayOn=!!(t&&t.available);
 const ps=c.x.ps,done={pair:!!(ps&&ps.state==='paired'),robot:!!UNIT&&(UNITS.length<2||PICKED()),wifi:UNIT.wifi==='set'||!!UNIT.online,brain:!!(b&&b.mode&&b.mode!=='none'),look:LOOKED(),remote:REMOTED(),away:!awayOn||!!t.ready_to_use};
 const req=GSTART.filter(s=>!s.optional);return{done,ps,total:req.length,got:req.filter(s=>done[s.id]).length,left:req.filter(s=>!done[s.id])}}
function ringEl(got,total){const NS='http://www.w3.org/2000/svg',el=(tag,a)=>{const n=document.createElementNS(NS,tag);for(const k in a)n.setAttribute(k,a[k]);return n},R=26,C=2*Math.PI*R;
 const s=el('svg',{viewBox:'0 0 64 64',class:'ring',role:'img','aria-label':T('Get started')+' '+got+'/'+total});
 s.append(el('circle',{cx:32,cy:32,r:R,class:'rg0'}),el('circle',{cx:32,cy:32,r:R,class:'rg1','stroke-dasharray':C.toFixed(1),'stroke-dashoffset':(C*(1-got/total)).toFixed(1),transform:'rotate(-90 32 32)'}));
 const tx=el('text',{x:32,y:37,'text-anchor':'middle',class:'rgt'});tx.textContent=got+'/'+total;s.append(tx);return s}
function startCard(st){const done=st.done,list=st.left.length===1?st.left:GSTART.filter(s=>!s.optional);
 const rows=list.map(s=>{const d=!!done[s.id],ps=st.ps;
  if(s.id==='pair'&&!d&&ps&&UNIT){
   if(ps.state==='unknown')return h('div',{class:'step'},h('span',{class:'tick'}),h('span',{class:'rl'},T(s.label)),h('span',{class:'rv'},ps.line));
   if(ps.button)return h('div',{class:'step pn'},h('span',{class:'tick'}),h('span',{class:'rl'},T(s.label)),h('button',{type:'button',class:'btn pri pb',onclick:e=>pairWizard(UNIT,()=>render(),e.currentTarget)},ps.button),ps.line?h('p',{class:'sub pl'},ps.line):null)}
  return h(d?'div':'button',{class:'step'+(d?' done':' go r'),type:d?null:'button',onclick:d?null:tapTo(s.to)},h('span',{class:'tick'},d?SVG(IC.check):null),h('span',{class:'rl'},T(s.label)),d?null:chev())});
 return grp(T('Get started'),...rows)}
/* Pair now: the same box in Get started, the Away tab and the Network pairing page. The words come from the server (ps: the explaining line, the button, the digit instructions, the Keep and timeout lines).
   The button asks the robot to start the exchange (the answer has no digits: the robot shows six digits on its own screen); the digit field takes them. After a good approval the page says to tap Keep on the robot
   and shows Waiting, polling the pairing state every 3 s, until the result (a tick) or 330 s. Forget pairing asks first, then erases the key on the robot and on this computer. */
const PAIRNOTE={};
/* the countdown line of the six-digit prompt: whole minutes while there are 2 or more, then plain words */
function pairLeft(s){return s<=0?'':s>=120?T('About {n} minutes left.').replace('{n}',Math.round(s/60)):s>=60?T('Less than 2 minutes left.'):T('Less than a minute left.')}
function pairNowBox(u,ps,after,o){o=o||{};const id=u.device_id,box=h('div',{class:'pnb'});let timer=0;
  const reread=()=>{delete CXD.x.ps;CXD.t=0;if(after)after();else render()};
  const stop=()=>{if(timer){clearInterval(timer);timer=0}};
  const say=(...lines)=>box.replaceChildren(...lines.map(t=>h('p',{class:'sub',role:'status'},t)));
  const forgetBtn=()=>h('button',{class:'btn bad',type:'button',onclick:async()=>{if(!await ask(ps.forget_ask,ps.forget_button))return;
   const r=await api(unitPath(id,'pair-forget'),{});if(!r.ok){toast((r.d&&r.d.error)||T('net_error'),'bad');return}
   PAIRNOTE[id]=r.d.message;toast(r.d.message);reread()}},ps.forget_button);
  const tooLong=()=>{stop();box.replaceChildren(h('p',{class:'sub',role:'status'},ps.too_long),btn);watch()};
  const waiting=t0=>{say(ps.after_approve,ps.waiting+' ...');stop();
   timer=setInterval(async()=>{if(!document.body.contains(box)){stop();return}
    const r=await api(unitPath(id,'pairing'));
    if(r.ok&&r.d.tick){stop();PAIRNOTE[id]='';toast(T('pair.paired'));reread();return}
    if(Date.now()-t0>ps.total_s*1000||(r.ok&&!r.d.running))tooLong()},3000)};
  /* the six digits are on the robot: ask for them at once and count down from the seconds the robot reports (330 at the start); at zero say the too-slow line */
  const digits=(t0,left)=>{stop();const end=Date.now()+left*1000,line=h('p',{class:'sub',role:'status'}),
    tick=()=>{const s=Math.ceil((end-Date.now())/1000);if(s<=0){tooLong();return}line.textContent=T('Type the six digits shown on the robot.')+' '+pairLeft(s)};
   const inp=h('input',{class:'tx',type:'text',inputmode:'numeric',maxlength:6,autocomplete:'one-time-code',placeholder:'000000','aria-label':T('Type the six digits shown on the robot.')});
   box.replaceChildren(line,h('div',{class:'r'},inp,h('button',{class:'btn',type:'button',onclick:async()=>{
    const x=await api('/api/stackchan/pairings/code-entry',{device_id:id,code:inp.value.trim()});
    if(!x.ok){toast((x.d&&x.d.error)||T('pair.error'),'bad');return}
    waiting(t0)}},T('pair.approve'))));tick();
   timer=setInterval(()=>{if(!document.body.contains(box)){stop();return}tick()},1000);inp.focus()};
  /* the robot's own event (link_pair_waiting) reaches this page through the pairing state: while the box is idle it looks every 3 s and shows the prompt as soon as the robot says it waits */
  const watch=()=>{if(!ps.button)return;stop();
   timer=setInterval(async()=>{if(!document.body.contains(box)){stop();return}
    const r=await api(unitPath(id,'pairing'));if(r.ok&&r.d.unit_waiting&&r.d.expires_s>0&&!r.d.tick)digits(Date.now(),r.d.expires_s)},3000)};
  /* o.auto starts the exchange as the box opens (the pairing wizard) and says a refusal inside the box; o.wizard makes the button open the pairing wizard instead of starting here (the Network pair page) */
  const start=async()=>{btn.disabled=true;const t0=Date.now(),r=await api(unitPath(id,'pair-start'),{});btn.disabled=false;
   if(!r.ok){const m=(r.d&&r.d.error)||T('net_error');if(o.auto)box.replaceChildren(h('p',{class:'sub',role:'alert'},m),btn);else toast(m,'bad');
    if(r.d&&r.d.code==='has_key'&&!box.querySelector('.fg'))box.append(h('div',{class:'r fg'},forgetBtn()));return}
   PAIRNOTE[id]='';digits(t0,ps.total_s)};
  const btn=h('button',{class:'btn',type:'button',onclick:()=>{if(o.wizard)pairWizard(u,after,btn);else start()}},ps.button);
  const note=ps.notice||PAIRNOTE[id];if(ps.notice)PAIRNOTE[id]=ps.notice;
  box.append(...[note?h('p',{class:'sub'},note):(ps.line?h('p',{class:'sub'},ps.line):null),btn,ps.can_forget?h('div',{class:'r fg'},forgetBtn()):null].filter(Boolean));
  if(ps.unit_waiting&&ps.expires_s>0)digits(Date.now(),ps.expires_s);else if(o.auto){say(T('Asking your robot...'));start()}else watch();return box}
let BRAINSET=null;
/* the Network page: two tabs, the last one chosen is kept in this browser; a link that names a tab opens that tab */
const NETTABS=[['wifi','Wi-Fi'],['away','Away from home']];
const NETTAB={away:null};
let RG=0;
function netTab(){try{const t=localStorage.getItem('nettab');if(NETTABS.some(x=>x[0]===t))return t}catch(e){}return'wifi'}
function setNetTab(t){try{localStorage.setItem('nettab',t)}catch(e){}}
function goNet(t,swap){setNetTab(t);if(swap){location.replace('#network/wifi');return}nav('network','wifi')}
function netTabs(cur){return h('div',{class:'nt'},sgEl(T('Network'),NETTABS.map(x=>({v:x[0],t:T(x[1])})),cur,k=>{setNetTab(k);render();return true},true))}
function LOOKED(){try{return localStorage.getItem('looked.'+UNIT.device_id)==='1'}catch(e){return false}}
/* ---- ask the robot (fwexpect) ---- */
/* Calls that reach the robot get a 4 second limit. The last answer is kept in memory per path, so a page opens with the last known state at once, marked, while the fresh call runs. */
let ASK_MS=4000;const LASTK={},ASKING={};
async function apiT(path,body){const ac=new AbortController(),tm=setTimeout(()=>ac.abort(),ASK_MS);
 try{const url=body===undefined?path+(path.includes('?')?'&':'?')+'lang='+LANG:path;
  const r=await fetch(url,Object.assign({signal:ac.signal},body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.assign({},BASE,body))}));
  let d={};try{d=await r.json()}catch(e){}return{ok:r.ok,d,status:r.status}}
 catch(e){return{ok:false,timeout:ac.signal.aborted,d:{error:T('net_error')}}}finally{clearTimeout(tm)}}
function askUnit(path){if(ASKING[path])return ASKING[path];
 const p=(async()=>{const r=await apiT(path);if(r.ok){LASTK[path]=r.d;return{ok:true,d:r.d}}
  return LASTK[path]!==undefined?{ok:true,d:LASTK[path],stale:true,timeout:!!r.timeout}:{ok:false,d:r.d,timeout:!!r.timeout}})();
 ASKING[path]=p;p.then(()=>{delete ASKING[path]},()=>{delete ASKING[path]});return p}
function askLine(m){return h('div',{class:'ask2',role:'status','aria-live':'polite'},h('div',{class:'sk2','aria-hidden':'true'}),h('p',{class:'rh'},m))}
async function askRobot(box,paths,draw){
 const keys=Object.keys(paths),last={};let seen=true;
 for(const k of keys){if(LASTK[paths[k]]===undefined)seen=false;else last[k]={ok:true,d:LASTK[paths[k]],stale:true}}
 if(seen){const body=h('div');draw(body,last);box.replaceChildren(h('p',{class:'rh',role:'status','aria-live':'polite'},T('Asking your robot...')+' '+T('Showing the last known state.')),body)}
 else box.replaceChildren(askLine(T('Asking your robot...')));
 const got=await Promise.all(keys.map(k=>askUnit(paths[k]))),res={};keys.forEach((k,i)=>{res[k]=got[i]});
 const body=h('div');draw(body,res);
 box.replaceChildren(...(got.some(r=>r.timeout||r.stale)?[h('p',{class:'rh',role:'status'},T('Your robot did not answer. Showing what was last known. Try again.')),h('button',{class:'btn',type:'button',onclick:()=>askRobot(box,paths,draw)},T('Try again'))]:[]),body)}
const OWNASK=new Set(['personalize/start','personalize/face']);
/* ---- end ask the robot ---- */
/* detail views */
/* the old cards inside the new frame: the first card of each tab stays open, the others are one tap-to-open title row each (nothing is removed) */
function foldCards(p){const cards=[...p.querySelectorAll('section.card')].filter(c=>!c.parentElement.closest('section.card')&&!c.dataset.adv&&!c.dataset.fold),seen=new Set();
 for(const c of cards){const t=c.querySelector(':scope>h3'),k=p._ownTab?p._ownTab.get(c):0;if(!t)continue;if(!seen.has(k)){seen.add(k);continue}
  c.dataset.fold='1';c.classList.add('fold');t.setAttribute('role','button');t.tabIndex=0;t.setAttribute('aria-expanded','false');
  const tog=()=>t.setAttribute('aria-expanded',String(c.classList.toggle('open')));t.addEventListener('click',tog);t.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();tog()}})}}
/* one long card: the text under the title goes behind About this, and each heading with its content becomes a closed section */
function foldHeads(c){c.classList.add('dup');const desc=c.querySelector(':scope>p.hint');
 for(const hd of [...c.children].filter((k,i)=>i>0&&k.tagName==='H3')){const body=[];let n=hd.nextElementSibling;while(n&&n.tagName!=='H3'&&!n.matches('p.hint,.btns')){body.push(n);n=n.nextElementSibling}
  hd.replaceWith(h('details',{class:'sec'},h('summary',{},hd.textContent),...body))}
 if(desc)desc.replaceWith(h('details',{class:'sec'},h('summary',{},T('About this')),desc.cloneNode(true)))}
function legacyView(g,title,page){return async v=>{add(v,...detailHead(title,page));const p=panels[g];const box=h('div',{class:'legacy'});add(v,box);box.append(p);
  if(!BUILT[g]&&UNIT){BUILT[g]=true;BUILDP[g]=Promise.resolve(BUILDERS[g](p,UNIT)).then(()=>layoutPanel(g)).catch(e=>{toast(T('net_error'),'bad');console.error(e)})}await BUILDP[g];foldCards(p)}}
function lookDraw(v,r){
 const req=Promise.all([api('/api/stackchan/kit-faces'),faceView(UNIT.device_id),api('/api/stackchan/kit-support/'+encodeURIComponent(UNIT.device_id))]);req.then(([x,fv,ks])=>{if(!x.ok){add(v,h('p',{class:'empty2'},x.d.error||T('net_error')));return}
 const data=x.d,rows=h('div',{class:'tiles',role:'radiogroup','aria-label':T('Choose a face')}),id=UNIT.device_id,tiles=[];
 let current=(fv&&fv.look&&fv.look.recipe)||data.default||'bigeyes';
 let sending=false;
 const markCurrent=recipe=>tiles.forEach(t=>t.setAttribute('aria-checked',String(t.dataset.recipe===recipe||t.dataset.character&&recipe.indexOf(t.dataset.character+'-L')===0)));
 const sendImg=h('img',{alt:'',width:240,height:180}),sendTitle=h('h2',{'id':'face-send-title'}),sendSpin=h('div',{class:'face-send-spin','aria-hidden':'true'}),sendText=h('p',{'aria-live':'polite'});
 const sendDialog=h('dialog',{class:'face-send',role:'dialog','aria-live':'polite','aria-labelledby':'face-send-title'},sendImg,sendTitle,sendSpin,sendText);sendDialog.addEventListener('click',e=>{if(e.target===sendDialog)sendDialog.close()});sendDialog.addEventListener('close',()=>{if(sendDialog._returnFocus&&sendDialog._returnFocus.isConnected)sendDialog._returnFocus.focus({preventScroll:true})});
 const showSending=(recipe,entry,tile,pending,message)=>{const name=entry.name.replace(/(^|\s)\S/g,c=>c.toUpperCase());sendDialog._returnFocus=tile;sendImg.src=kitSrc(recipe,'neutral');sendTitle.textContent=(pending?T('face.drawing_title'):T('face.sending_title')).replace('{name}',name);sendText.textContent=message||T('face.sending');if(!sendDialog.open)sendDialog.showModal()};
 let tok=0;
 const settle=async(recipe,previous)=>{const mine=++tok,w=await waitForFace(api,id,recipe,{canceled:()=>mine!==tok});if(w.result==='canceled')return;if(sendDialog.open)sendDialog.close();
  if(w.result==='ready'){current=w.recipe||recipe;markCurrent(current);paintLevels();toast(T('Saved'))}
  else if(w.result==='failed'){current=previous;markCurrent(previous);paintLevels();toast(w.error||T('net_error'),'bad')}
  else toast(T('face.still_drawing'))};
 const tabOfFace=id=>{const f=(data.faces||[]).find(x=>x.id===id||(x.character&&String(id).indexOf(x.character+'-L')===0));return f?(data.tabs||[]).find(x=>x.id===f.tab):null};
 const saveRecipe=async(recipe,tile,entry)=>{if(sending)return false;sending=true;tok++;const previous=current;if(tile){markCurrent(recipe);const nt=tabOfFace(recipe),ot=tabOfFace(previous);showSending(recipe,entry||data.faces.find(x=>x.id===recipe)||{name:recipe},tile,false,nt&&ot&&nt.pack!==ot.pack?T('face.pack_installing').replace('{tab}',T(nt.label)):T('face.sending'))}tiles.forEach(t=>t.disabled=true);const z=await api('/api/stackchan/faces/'+encodeURIComponent(id)+'/recipe',{recipe});tiles.forEach(t=>t.disabled=false);sending=false;if(!z.ok){if(tile)markCurrent(previous);if(sendDialog.open)sendDialog.close();toast(z.d.error||T('net_error'),'bad');return false}current=recipe;if(z.d.pending){showSending(recipe,entry||data.faces.find(x=>x.id===recipe)||{name:recipe},tile,true,z.d.message||T('face.sending'));settle(recipe,previous)}else{if(sendDialog.open)sendDialog.close();toast(z.d.message||T('Saved'))}return true};

 const LV=[3,2,1,0],LVN={3:T('Full look'),2:T('Simple'),1:T('Basic'),0:T('Plain')},LVF={3:5,2:4,1:3,0:2},LVD={3:T('face.lvl3'),2:T('face.lvl2'),1:T('face.lvl1'),0:T('face.lvl0')};
 const lvOf=r=>{const m=/-L(\d)$/.exec(r||'');return m?+m[1]:null};
 let level=lvOf(current)!=null?lvOf(current):3;
 const panel=h('aside',{class:'lvpanel','aria-label':T('face.lvl_title')}),badges=[];
 const curChar=()=>{const t=tiles.find(x=>x.dataset.character&&current.indexOf(x.dataset.character+'-L')===0||x.dataset.recipe===current&&x.dataset.character);return t||null};
 const paintLevels=()=>{panel.replaceChildren(h('h3',null,T('face.lvl_title')),h('p',{class:'lvhelp'},T('face.lvl_help')));const cc=curChar();
  for(const n of LV){const r=h('input',{type:'radio',name:'face-detail-level',value:String(n),checked:level===n,onchange:()=>pickLevel(n)});panel.append(h('label',{class:'lvrow'+(level===n?' on':'')},r,h('span',{class:'lvtx'},h('b',null,LVN[n]+' · '+LVF[n]+' '+T('face.lvl_features')),h('small',null,LVD[n]))))}
  panel.append(h('p',{class:'lvnote'},cc?T('face.lvl_now').replace('{name}',cc.title).replace('{level}',LVN[lvOf(current)!=null?lvOf(current):3]):T('face.lvl_calm')));
  for(const b of badges){const own=b.t.dataset.character&&current.indexOf(b.t.dataset.character+'-L')===0||b.t.dataset.recipe===current;b.s.textContent=own&&lvOf(current)!=null?LVN[lvOf(current)]:own?LVN[3]:LVN[level]}};
 const pickLevel=async n=>{const old=level;level=n;paintLevels();const cc=curChar();if(cc){const ok=await saveRecipe(cc.dataset.character.toLowerCase()+'-L'+n,cc,data.faces.find(x=>x.id===cc.dataset.recipe)||{name:cc.dataset.character});if(!ok){level=old;paintLevels()}else paintLevels()}};
 for(const f of data.faces||[]){const title=f.name.replace(/(^|\s)\S/g,c=>c.toUpperCase()),own=f.id===current||(f.character&&current.indexOf(f.character+'-L')===0),
  img=h('img',{src:kitSrc(f.id,'neutral'),alt:'',width:160,height:120,loading:'lazy',style:'width:100%;height:auto;border-radius:10px;background:#000;display:block'}),
  b=h('button',{type:'button',role:'radio',class:'tile','aria-checked':String(own),title,onclick:async()=>{if(sending)return;if(f.kind==='character'){const prev=level;const ok=await saveRecipe(f.character.toLowerCase()+'-L'+level,b,f);if(ok)paintLevels()}else{const ok=await saveRecipe(f.id,b,f);if(ok)paintLevels()}}},img,title);b.title=title;b.dataset.recipe=f.id;if(f.character)b.dataset.character=f.character;tiles.push(b);rows.append(b)}
 for(const t of tiles)if(t.dataset.character){const sp=h('span',{class:'lvbadge'});t.append(sp);badges.push({t,s:sp})}
 paintLevels();
 const tabs=data.tabs||[];let tabId=(tabs.find(x=>x.id===((data.faces||[]).find(f=>f.id===current||(f.character&&current.indexOf(f.character+'-L')===0))||{}).tab)||tabs[0]||{}).id;
 const tabBar=h('div',{class:'subtabs facetabs',role:'tablist','aria-label':T('Face groups'),hidden:tabs.length<2});
 const showTab=id=>{tabId=id;for(const b of tabBar.children)b.setAttribute('aria-selected',String(b.dataset.tab===id));tiles.forEach(t=>{t.hidden=tabs.length>1&&t.dataset.tab!==id})};
 for(const x of tabs)tabBar.append(h('button',{type:'button',role:'tab','data-tab':x.id,onclick:()=>showTab(x.id)},T(x.label)));
 tiles.forEach(t=>{t.dataset.tab=((data.faces||[]).find(f=>f.id===t.dataset.recipe)||{}).tab||''});showTab(tabId);
 add(v,grp(null,h('p',{class:'rl'},T('Choose a face')),tabBar,h('div',{class:'facecols'},rows,panel),...(ks.ok&&ks.d.supported===false?[h('p',{class:'rh',role:'status'},ks.d.message)]:[])),sendDialog);});
}
const DETAIL={
 'personalize/face':async v=>{add(v,...detailHead(T('Face'),'personalize'));if(!UNIT){add(v,need());return}const id=UNIT.device_id,box=h('div',{class:'lookbox'});add(v,box);
  lookDraw(box,{})},
 'personalize/looks':legacyView('look',T('Every look setting'),'personalize'),
 'control/remote':legacyView('remote',T('Remote control'),'control'),
 'network/wifi':async v=>{const cur=netTab(),gen=RG;add(v,...detailHead(T(cur==='away'?'Away from home':'Wi-Fi'),'network'),netTabs(cur));
 if(!UNIT){add(v,need());return}
 if(cur==='away'){if(NETTAB.away)await NETTAB.away(v,UNIT,gen);return}
 const c=await cx();const nt=await api(unitPath(UNIT.device_id,'network-test'),{});const steps=nt.ok&&nt.d.steps?nt.d.steps:[];const wl=steps.find(s=>/wifi/i.test(s.step||''));
  const ok=UNIT.wifi==='set'||UNIT.online;
  add(v,ok?h('div',{class:'ok2'},SVG(IC.check),T('Connected to Wi-Fi')+(wl?': '+wl.line.replace(/^Wi-Fi:\s*/i,''):'')):h('div',{class:'ok2',style:'background:color-mix(in srgb,var(--warn) 16%,var(--grp))'},T('Not connected yet')),
   grp(null,rowEl({label:T('Status'),value:S['settings.wifi.'+UNIT.wifi]||''}),rowEl({label:T('Run a check'),icon:'wifi',go:async()=>{toast(T('Checking')+'...');const r=await api(unitPath(UNIT.device_id,'network-test'),{});toast((r.d.summary||r.d.error||'').toString())}})),
   h('p',{class:'sub'},T('Join a new network on the robot: open its Wi-Fi settings and pick your network.')),
   h('div',{class:'next'},grp(T('Next'),rowEl({label:T('Choose your AI'),icon:'brain',go:()=>nav('ai','')}))))},
 'network/pair':async v=>{add(v,...detailHead(T('Pair your robot'),'network'));
  if(UNIT){const pr=await api(unitPath(UNIT.device_id,'pairing')),ps=pr.ok?pr.d:null;
   if(ps)add(v,grp(null,rowEl({label:T('Status'),value:ps.status,icon:'check'})),ps.button?h('div',{class:'step pn'},pairNowBox(UNIT,ps,null,{wizard:true})):(ps.line&&!ps.tick?h('p',{class:'sub'},ps.line):null))}
  add(v,h('p',{class:'sub'},T('pair.help')));
  const code=h('div',{class:'ok2',hidden:true,style:'font-size:34px;letter-spacing:.3em;font-weight:700;justify-content:center'}),wait=h('div');
  add(v,grp(null,rowEl({label:T('pair.button'),icon:'plus',go:async()=>{const r=await api('/api/stackchan/pairings/code',{});if(r.ok&&r.d.code){code.textContent=r.d.code;code.hidden=false;toast(T('pair.minutes'))}else toast(T('pair.error'),'bad')}})),code,wait);
  const shown=new Set();const poll=async()=>{const r=await api('/api/stackchan/pairings/waiting');const w=r.ok&&r.d.waiting?r.d.waiting:[];
   if(w.join()!==[...shown].join()){shown.clear();w.forEach(d=>shown.add(d));wait.replaceChildren(...(w.length?[grp(T('pair.waiting'),...w.map(d=>{const inp=h('input',{class:'tx',type:'text',inputmode:'numeric',maxlength:6,autocomplete:'one-time-code',placeholder:'000000','aria-label':T('pair.waiting')+' '+d});
     return rowEl({label:d,control:[inp,h('button',{class:'info',style:'width:auto;padding:0 12px;height:30px;color:var(--ac)',type:'button',onclick:async()=>{const x=await api('/api/stackchan/pairings/code-entry',{device_id:d,code:inp.value});toast(x.ok?T('pair.paired'):(x.d.error||T('pair.error')),x.ok?'':'bad');if(x.ok){location.hash='#home';location.reload()}}},T('pair.approve'))]})}))]:[]))}
   if(document.body.contains(wait)&&loc().detail==='pair')setTimeout(poll,2000)};poll()},
 'control/lock':legacyView('security',T('Lock'),'control'),
 'personalize/quiet':async v=>{add(v,...detailHead(T('Quiet'),'personalize'));const c=await cx();const sv=c.o.saved||{};const q=Object.assign({enabled:false,from:'22:00',to:'07:00',days:[0,1,2,3,4,5,6]},sv.quiet_schedule||{});
  const persist=async()=>(await dev({quiet_schedule:q})).ok;const dn=['Sun','Mon','Tue','Wed','Thu','Fri','Sat'];
  const tm=k=>h('input',{type:'time',value:q[k],style:'border:0;background:none;color:var(--fg);font:inherit',onchange:e=>{q[k]=e.target.value||q[k];persist()}});
  const days=h('div',{class:'sg',role:'group'});dn.forEach((n,i)=>days.append(h('button',{type:'button','aria-checked':String(q.days.includes(i)),onclick:e=>{const on=!q.days.includes(i);q.days=on?[...q.days,i].sort():q.days.filter(d=>d!==i);e.currentTarget.setAttribute('aria-checked',String(on));persist()}},T(n))));
  add(v,grp(null,rowOf('quietnow',c),swRow(T('Quiet on a schedule'),q.enabled,async on=>{q.enabled=on;return persist()},{icon:'moon',help:T('Sounds stay quiet in these hours. Alarms and timers still ring.')}),rowEl({label:T('From'),control:tm('from')}),rowEl({label:T('To'),control:tm('to')}),h('div',{class:'r col2'},h('span',{class:'rl'},T('Days')),days)))},
 'system/access':legacyView('remote',T('Remote access'),'system'),
 'system/family':async v=>{add(v,...detailHead(T('Family'),'system'));if(!UNIT){add(v,need());return}
  const c=await famCards(UNIT);add(v,h('div',{class:'legacy'},c.fam,c.phone))},
 'system/behavior':legacyView('behavior',T('Behavior'),'system'),
 'system/packs':legacyView('packs',T('Packs'),'system'),
 'control/games':legacyView('play',T('Games'),'control'),
 'system/advanced':legacyView('system',T('System'),'system'),
};
function legacyHolder(g){return h('div',{})}
/* Personalize needs the robot: while it is offline every group is dimmed and inert, with the one reason above them (Back and the page head stay live) */
function offlineGrey(v,page){if(page!=='personalize'||!UNIT||UNIT.online)return;const gs=[...v.querySelectorAll('.grp')];if(!gs.length)return;gs.forEach(g=>{g.setAttribute('inert','');g.classList.add('offg')});v.insertBefore(h('p',{class:'sub offn',role:'status'},T('rem.offline')),gs[0])}
async function render(){RG++;const{page,detail}=loc();applyLocks();if(LOCKNAV.has(page)&&!UNITS.length&&!(page==='network'&&detail==='pair')){toast(T('Plug in your first robot to unlock this'));location.replace('#home');return}setNav(page);const v=$('#view');if(!v)return;
 for(const g of GROUPS){const p=panels[g];if(p&&p.parentElement!==$('#store'))$('#store').append(p)}
 v.replaceChildren();document.body.classList.toggle('detail',!!detail);
 const def=detail?DETAIL[page+'/'+detail]:PAGE2[page];(()=>{const m=document.getElementById('main');if(m)m.scrollTo({top:0})})();
 try{if(!def)nav(page,'');else{const ld=detail&&!OWNASK.has(page+'/'+detail)&&detail!=='pair'?askLine(T('Asking your robot...')):null,run=def(v);if(ld)v.append(ld);try{await run}finally{if(ld)ld.remove()}offlineGrey(v,page)}}catch(e){console.error(e);add(v,h('p',{class:'empty2'},T('net_error')))}}
async function main(){await dashInit();shell();const r=await api('/api/stackchan/settings');
 if(!r.ok){toast(r.d.error||T('net_error'),'bad');return}
 UNITS=r.d.units;HOST=r.d.host_address;HOSTV=r.d.host_version||'';
 let keep=null;try{keep=sessionStorage.getItem('unit')}catch(e){}
 const want=new URLSearchParams(location.search).get('unit');
 UNIT=UNITS.find(u=>u.device_id===want)||UNITS.find(u=>u.device_id===keep)||UNITS.find(u=>u.device_id===r.d.default_unit)||UNITS[0]||null;
 applyAccent();LC.ready=true;drawPick();addEventListener('hashchange',render);render()}
"""


def css() -> str:
    from maipai_body import settings_ui_p_addrobot, settings_ui_p_aipaths, settings_ui_p_dashlang, settings_ui_p_home, settings_ui_p_leftcol, settings_ui_p_usb, settings_ui_p_voice, settings_ui_p_wifi, settings_ui_wizard

    return CSS + settings_ui_p_home.CSS + settings_ui_p_dashlang.CSS + settings_ui_wizard.CSS + settings_ui_p_addrobot.CSS + settings_ui_p_usb.CSS + settings_ui_p_wifi.CSS + settings_ui_p_leftcol.CSS + settings_ui_p_aipaths.CSS + settings_ui_p_voice.CSS


def page_modules() -> list[str]:
    """The JavaScript of every moved page: each ``settings_ui_p_<name>.py`` next to this file holds a ``JS`` string that sets ``DETAIL['<page>/<name>']``
    with the kit above. Found by file name, so moving a page never edits a shared file."""
    import importlib
    import pkgutil
    from pathlib import Path

    from maipai_bot_host import settings_ui_p_qr  # the shared QR helper lives in the framework; it sorts in under its old name

    found = {"settings_ui_p_qr": settings_ui_p_qr.js()}
    for info in pkgutil.iter_modules([str(Path(__file__).parent)]):
        if info.name.startswith("settings_ui_p_"):
            found[info.name] = importlib.import_module(f"maipai_body.{info.name}").JS
    return [found[name] for name in sorted(found)]


def js() -> str:
    from maipai_body import settings_ui_wizard

    return (
        JS.replace("__RESOLVE__", RESOLVE_JS)
        .replace("__NAV__", json.dumps([list(n) for n in NAV]))
        .replace("__HIDDEN__", json.dumps(list(HIDDEN_PAGES)))
        .replace("__FRONT__", json.dumps(FRONT))
        .replace("__ROUTES__", json.dumps(ROUTES))
        .replace("__GSTART__", json.dumps(GET_STARTED))
        .replace("__PATHS__", json.dumps(PATHS))
        .replace("__HINT__", json.dumps(LANGUAGE_HINT))
        + settings_ui_wizard.JS  # the shared wizard, sheet, confirm and lockedRow, before the pages that call them
        + "\n".join(page_modules())
    )
