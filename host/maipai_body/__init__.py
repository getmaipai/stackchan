"""MaiPai Bot's Python body: everything that touches hardware, one profile per supported body."""

from maipai_bot_host import identity as _identity

# The shared host framework (maipai-bot-host) never writes a bot's name; this package names itself once, here.
# The capability names this body declares (names: maipai_bot_host.capabilities.KNOWN): the one list; tests read it from here.
DECLARED_CAPABILITIES = frozenset({"camera", "canned_clips", "care_mood", "child_gate", "duplex_voice", "hand_gestures", "lan_advert", "host_address", "motion", "motion_policy", "network_page", "time_page", "power", "pulse", "reply_mood", "self_voice_guard", "shared_look", "speaker_lease", "state_report", "wake_physical", "wake_stare", "wake_word"})

_identity.configure(
    _identity.BotIdentity(
        command="stackchan",
        api_prefix="/api/stackchan",
        settings_port_env="MAIPAI_STACKCHAN_SETTINGS_PORT",
        settings_port_default=8051,
        extra_parts={"stackchan-face-heal": ("the face repair check", "face repair"), "stackchan-home-lines": ("the fetch of the lines Home recorded in the companion's voice", "recorded lines"), "stackchan-clip-watch": ("the watch that says Home is lost and back in the companion's voice", "lost and back lines")},
        product_name="StackChan",
        repo="getmaipai/stackchan",  # releases and the update command come from here
        dist_name="maipai-bot",  # the installed distribution (pyproject.toml), read for the host version
        brand_icon="/assets/brand/maipai-stackchan-icon-light.png",
        brand_title="MaiPai for StackChan",
        stock_brain=_identity.StockBrain(
            label="Stock",
            description="StackChan as shipped: the maker's service handles voice.",
            uses_cloud_service=True,
            needs_account=False,
        ),
        # What this body really does (names: maipai_bot_host.capabilities.KNOWN). Every unit has the camera, the head servos, the
        # battery tool, the on-unit wake word, the face tap that starts a turn and a mood from care (head pats).
        capabilities=DECLARED_CAPABILITIES,
        persona_text=lambda: "Keep spoken replies concise and use plain words. The robot name is shown in Settings > Personalize > Name. Never say you are Claude, ChatGPT or any other assistant. Never use the maker name as your own name or wake phrase.",
    )
)

from maipai_body.brain_adapter import configure as _configure_brain_services

_configure_brain_services()

import importlib as _importlib
import os as _os
from pathlib import Path as _RepoPath

from maipai_bot_host import seams as _seams

# The shared speech package asks this bot for what only it knows; each answer is read late, so nothing here imports the heavy modules.
_seams.set_pin_source(lambda asset_id, hint: _importlib.import_module("maipai_bot_host.link.assets").pinned_asset(asset_id, unavailable_hint=hint))
_seams.set_spec_resolver(lambda: _importlib.import_module("maipai_body.spec_pin").spec_root())
_seams.set_command_phrases(
    lambda: [phrases[0] for phrases in _importlib.import_module("maipai_bot_host.link.commands").COMMAND_PHRASES.values()]
)
_seams.set_setting_keys(lambda: _importlib.import_module("maipai_bot_host.settings_keys"))
_seams.set_network_facts(lambda: _importlib.import_module("maipai_body.network_facts").read())
_seams.set_time_facts(
    lambda unit: _importlib.import_module("maipai_body.time_facts").read(unit),
    lambda unit, source: _importlib.import_module("maipai_body.time_facts").save_source(unit, source),
    lambda unit, zone: _importlib.import_module("maipai_body.time_facts").save_zone(unit, zone),
)
_seams.set_settings_backend_factory(lambda: _importlib.import_module("maipai_body.settings_hooks").backend())
_seams.set_settings_body_limit(lambda path: _importlib.import_module("maipai_body.settings_hooks").body_limit(path))
_seams.set_settings_prepare_body(lambda path, body, ip: _importlib.import_module("maipai_body.settings_hooks").prepare_body(path, body, ip))
_seams.set_selftest_checks(lambda: _importlib.import_module("maipai_body.selftest.stackchan_wiring").registered_checks())
# The dashboard server's additions (pairing routes and page, page files, the launcher's body) and this bot's body table.
_seams.set_dashboard_hooks(_importlib.import_module("maipai_body.stackchan_dashboard").HOOKS)
_seams.set_left_top(lambda: _importlib.import_module("maipai_body.stackchan_dashboard").left_top_html())  # the robot picker above the search field on every page
_importlib.import_module("maipai_body.bodies.table")
_seams.set_repo_root(_RepoPath(__file__).resolve().parents[2])
# The data folder of the service, update and handover files and the service log.
_seams.set_data_dir(lambda: _RepoPath(_os.environ.get("MAIPAI_BOT_DATA_DIR") or _RepoPath.home() / ".local/share/maipai-bot"))
# What the managed service always sets, and the ports it copies from the starting environment.
_seams.set_service_env(
    {"MAIPAI_HUB_HOST": "1"},
    ["MAIPAI_XIAOZHI_PORT", "MAIPAI_STACKCHAN_AVATAR_PORT", "MAIPAI_STACKCHAN_SETTINGS_PORT", "MAIPAI_VISION_PORT"],
)
# An empty robot list on the health page says "not paired yet", the way a StackChan is set up.
_seams.set_health_pair_wording(True)
_seams.set_power_source(lambda: _importlib.import_module("maipai_body.bodies.stackchan.power_source").read())  # the shared power panel

from maipai_body import legal as _legal

# The short affiliation notice sits at the foot of every wrapped page; the shared dashboard shell reads it through this seam.
_seams.set_footer(_legal.FOOTER_CSS, _legal.footer_html)

# The settings page engine of the framework draws /settings from this table (read when a page is drawn, so nothing heavy is imported here).
_seams.set_settings_table(lambda: _importlib.import_module("maipai_body.settings_ui_table").table())

import json as _json
from pathlib import Path as _Path

from maipai_bot_host import i18n as _i18n

# Words true only for the StackChan unit (the ESP32-S3 release check, its picture caption, its stock brain), one set per language.
for _lang, _words in _json.loads((_Path(__file__).with_name("i18n_overlay.json")).read_text(encoding="utf-8")).items():
    _i18n.register_overlay(_lang, _words)
