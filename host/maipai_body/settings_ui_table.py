# ruff: noqa: E501
"""The settings page table of this bot: what the shared engine (``maipai_bot_host.settings_ui``) draws the dashboard from (owner request 2026-11-19, docs/plan/settings-simplification.md;
five items decided 2026-11-19, AI added as the sixth the same day): the left navigation is exactly Home, Personalize, AI, Network, Control, System, a wide search field on top, a robot
selector, and one column of grouped, rounded lists in the style of the Mac and iOS Settings: Home is a dashboard of all robots (settings_ui_p_home.py), every other row shows its current
value on the right and a chevron, at most 7 rows per page (Personalize: at most 3 groups of at most 7 rows). Rarer settings sit behind one Advanced row in System. The front pages are
budgeted by ``FRONT`` below: ``scripts/dashboard-words-check.py`` (``settings_ui.budget.check_budget`` of the framework) fails when a page has too many rows or words, so the page text
lives here, in one place, and the check reads it. Old routes (the five pages before this change and every detail page) are listed in ``ROUTES``.

``table()`` is the ``SettingsTable`` the package registers with ``seams.set_settings_table``: the pages above, the routes, the wrapped server pages, the paths and the Get started steps,
plus the page modules in order (the old card panels, the unit layer, this bot's own pages, then the shared ones the bot opts into). The robot's own script is ``settings_ui_unit.py``."""

from __future__ import annotations

import functools
import importlib
from typing import Any

from maipai_bot_host import settings_ui as engine
from maipai_bot_host.settings_ui import shell as engine_shell
from maipai_bot_host.settings_ui.table import SettingsTable

from maipai_bot_host.shell_style import AI_LABEL, HOME_LABEL, PERSONALIZE_LABEL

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
        "rows": ["wifi", "away", "pair", "netrobots", "netcheck"],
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
BANNED = ("psk", "token", "namespace", "firmware", "codec", "jitter", "passphrase", "endpoint", "json")


class _Late:
    """A page module that is imported when its style or script is first read, so building the table (a wrapped server page asks it for ``wrapped``) loads no page code."""

    def __init__(self, name: str) -> None:
        self._name = name

    def _load(self) -> Any:
        return importlib.import_module(self._name)

    @property
    def CSS(self) -> str:
        return str(getattr(self._load(), "CSS", ""))

    @property
    def JS(self) -> str:
        return str(self._load().JS)


# The old card panels, the unit layer, then this bot's own pages in the order they always loaded; then the shared pages (system before the pages that call pkgLock, brainwiz before aipaths).
OWN_MODULES = (
    "settings_ui",
    "settings_ui_unit",
    "settings_ui_p_addrobot",
    "settings_ui_p_ai",
    "settings_ui_p_behavior",
    "settings_ui_p_characters",
    "settings_ui_p_games",
    "settings_ui_p_home",
    "settings_ui_p_installwiz",
    "settings_ui_p_leftcol",
    "settings_ui_p_lock",
    "settings_ui_p_network",
    "settings_ui_p_packs",
    "settings_ui_p_personalize",
    "settings_ui_p_remote",
    "settings_ui_p_system",
    "settings_ui_p_usb",
    "settings_ui_p_voice",
    "settings_ui_p_wifi",
)
SHARED_MODULES = ("qr", "system", "dashlang", "web_search", "interpreter", "language_coach", "brainwiz", "aipaths", "network", "time", "voice", "minichip")


@functools.cache
def table() -> SettingsTable:
    """The page table the settings engine draws from (registered in ``maipai_body/__init__.py``)."""
    return SettingsTable(
        front=FRONT,
        routes=ROUTES,
        hidden_pages=HIDDEN_PAGES,
        wrapped=WRAPPED,
        page_modules=(*(_Late(f"maipai_body.{name}") for name in OWN_MODULES), *engine.shared(*SHARED_MODULES)),
        extra_js=importlib.import_module("maipai_body.picture_faces_page").PICTURES_JS,  # the picture-face panel, after every module (it holds ``__LANG__``)
        paths=PATHS,
        get_started=tuple(GET_STARTED),
    )


def css(lang: str = "en") -> str:
    """The whole page style, as the page gets it."""
    return engine.assemble(table(), lang)[0]


def js(lang: str = "en") -> str:
    """The whole page script, as the page gets it (a test reads it; ``__CARDMAP__`` is filled by ``settings_page.render_page``)."""
    return engine.assemble(table(), lang)[1]


def resolve_route(page: str, detail: str = "") -> dict[str, str]:
    """Where an address of the old or the new dashboard lands now (the engine's rules applied to this bot's table)."""
    return engine_shell.resolve_route(table(), page, detail)


RESOLVE_JS = engine_shell.RESOLVE_JS


def __getattr__(name: str) -> str:
    """``JS`` and ``CSS`` of this module are the whole page script and style (read late, for tests and tools); anything else is an error."""
    if name == "JS":
        return js()
    if name == "CSS":
        return css()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
