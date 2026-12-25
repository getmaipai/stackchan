"""Configuration for the StackChan host."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from maipai_bot_host.config import (
    HomeConfig, LlmConfig as _SharedLlmConfig, RemoteConfig, StrictModel, UpdateConfig,
    build_brain as _shared_build_brain, example_config_path as _shared_example_config_path,
    load_config as _shared_load_config,
)

from maipai_body.unit_settings import _DEVICE as DEVICE_ID
from maipai_body.unit_settings import DAYS, SettingsError
from maipai_body.unit_settings import _clean as clean_settings


class LlmConfig(_SharedLlmConfig):
    """The shared brain settings with this bot's default persona (the character name is filled in at run time)."""

    persona: str = (
        "You are Cosmo, a helpful robot. Keep spoken replies concise. "
        "Speak plain words only: no markdown, no asterisks, no lists, no emoji. If you are not sure of a fact, say you are not sure."
    )


class VoiceConfig(StrictModel):
    speculative_reply: bool = False
    duplex: bool = False  # talk to Home over the two-way voice socket (bodies/stackchan/duplex_voice.py); off by default until local phrases work on that path (set true to try it)


class MemoryNotesConfig(StrictModel):
    """Local memory for several adults as plain per-person notes files (maipai_packages/memory_notes)."""

    enabled: bool = False
    people: list[str] = Field(default_factory=list)  # lowercase names of the adults who have notes
    default_person: str = ""  # whose notes a turn uses when nobody was identified
    folder: str | None = None  # default: the notes folder beside the pairing file


class HomeAssistantConfig(StrictModel):
    """Home Assistant voice and camera snapshots (maipai_packages/home_assistant)."""

    enabled: bool = False
    url: str = ""
    token_env: str = "STACKCHAN_HA_TOKEN"  # the NAME of the variable holding a long-lived access token, never the token
    trigger: str = "home assistant"  # a request that starts with these words goes to Home Assistant
    cameras: dict[str, str] = Field(default_factory=dict)  # spoken name -> camera entity, for example front door = "camera.front_door"
    allow_plain_http: bool = False  # an http:// address on your home network sends the token in clear text; off unless you accept that
    allow_unidentified: bool = False  # the robot recognizes nobody on its own: only when true may a turn with no named speaker use it
    speakers: list[str] = Field(default_factory=list)  # lowercase names allowed to use it; empty means any named speaker


class CodingCompanionConfig(StrictModel):
    """The coding companion (maipai_packages/coding_companion): the robot shows what a coding agent is doing."""

    enabled: bool = False
    show_request_text: bool = False  # off: the screen shows only "Needs you", "Working", "Finished"
    port: int = Field(default=8052, ge=1024, le=65535)  # on 127.0.0.1 only


class WakeWordMakerConfig(StrictModel):
    """Make your own wake word on this computer (maipai_packages/wake_word_maker): record, train, check, install."""

    enabled: bool = False
    folder: str | None = None  # default: the wakeword folder beside the pairing file


class PantryConfig(StrictModel):
    """Jokes, riddles, trivia and stories the host generates with your own model and keeps for the robot (maipai_packages/pantry)."""

    enabled: bool = False
    languages: list[str] = Field(default_factory=lambda: ["en"])
    daily_cap: int = 200  # model calls a day the pantry may use
    adult_humor: bool = False  # off: every record is for kids
    folder: str | None = None  # default: the pantry folder beside the pairing file


class InterpreterConfig(StrictModel):
    """Say a sentence, see its translation as captions (maipai_packages/interpreter). On here means the dashboard may switch it on; it starts off."""

    enabled: bool = False
    target_language: Literal["en", "es", "fr", "de", "pt", "it"] = "es"  # where the dashboard starts
class LanguageCoachConfig(StrictModel):
    """Lessons, flash cards and a quick quiz for Spanish, French, German, Portuguese and Italian (maipai_packages/language_coach). Works offline from its built-in phrases."""

    enabled: bool = False
    folder: str | None = None  # default: the language-coach folder beside the pairing file


class WebSearchConfig(StrictModel):
    """Web search for recent facts (Wikipedia for plain facts, Google or Bing News for recent news, then Yahoo and Brave in turn, then Startpage and DuckDuckGo; Wikipedia as a last resort), on for the built-in local brain unless disabled."""

    enabled: bool = True


class ChatMemoryConfig(StrictModel):
    """Remember small personal things said to the built-in model, in plain local notes (maipai_packages/memory_notes/chat_memory). On by default for the built-in model only."""

    enabled: bool = True


class SmarterUnderstandingConfig(StrictModel):
    """Work out what a spoken sentence needs (search, clock, math, chat, a command) with a small extra model that runs on this computer
    (brain/intent_router.py). On by default for the built-in model only; any failure falls back to the plain word patterns."""

    enabled: bool = True


class RecentChatsConfig(StrictModel):
    """Keep a private local copy of the last 50 built-in model turns for review."""

    enabled: bool = False


class PackagesConfig(StrictModel):
    """Optional local packages. They cost nothing while off; web search is on by default by owner decision."""

    memory_notes: MemoryNotesConfig = Field(default_factory=MemoryNotesConfig)
    home_assistant: HomeAssistantConfig = Field(default_factory=HomeAssistantConfig)
    coding_companion: CodingCompanionConfig = Field(default_factory=CodingCompanionConfig)
    wake_word_maker: WakeWordMakerConfig = Field(default_factory=WakeWordMakerConfig)
    pantry: PantryConfig = Field(default_factory=PantryConfig)
    interpreter: InterpreterConfig = Field(default_factory=InterpreterConfig)
    language_coach: LanguageCoachConfig = Field(default_factory=LanguageCoachConfig)
    web_search: WebSearchConfig = Field(default_factory=WebSearchConfig)
    recent_chats: RecentChatsConfig = Field(default_factory=RecentChatsConfig)
    chat_memory: ChatMemoryConfig = Field(default_factory=ChatMemoryConfig)
    smarter_understanding: SmarterUnderstandingConfig = Field(default_factory=SmarterUnderstandingConfig)


class SettingsPageConfig(StrictModel):
    """lan = true lets a phone on your Wi-Fi open the settings page, with the settings token."""

    lan: bool = False


class DiscoveryConfig(StrictModel):
    """advertise = true (default): the host announces itself on the home network (mDNS service _maipai-stackchan._tcp, only on the LAN interfaces) so a robot
    that can search finds it. The multicast stays on the home network. Set false to send nothing."""

    advertise: bool = True


class LinkConfig(StrictModel):
    """The plain robot link. require_proof = true (default) makes a robot that sends the first-frame proof prove it holds the pairing key (decision 39).
    Set it to false only for a transition, while a robot's firmware is being updated."""

    require_proof: bool = True


class UnitLlm(StrictModel):
    url: str = ""
    model: str = ""
    api_key_env: str | None = None


class UnitAlarm(StrictModel):
    time: str
    days: list[str] = Field(default_factory=lambda: list(DAYS))
    label: str = ""


class UnitConfig(StrictModel):
    """One robot's own settings: `[units.kitchen]`, found by its `device_id` (its Device-Id).

    Anything left out inherits the top-level value. The values are checked by the same rules the
    settings page uses (`unit_settings`), so a bad value is refused with the same plain message.
    """

    device_id: str
    name: str | None = None
    persona: str | None = None
    volume_cap: int | None = None
    speech_speed: float | None = None
    speech_pitch: float | None = None
    speech_voice: str | None = None
    muted: bool | None = None
    llm: UnitLlm | None = None
    alarm: list[UnitAlarm] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_values(self):
        if not DEVICE_ID.match(self.device_id):
            raise ValueError(
                f"device_id {self.device_id!r} is not a unit address. Copy the Device-Id from "
                "`stackchan units` (like aa:bb:cc:dd:ee:ff)."
            )
        try:
            clean_settings(self.settings(), from_owner_file=True)
        except SettingsError as error:
            raise ValueError(str(error)) from error
        return self

    def settings(self) -> dict[str, object]:
        """The unit's overrides in the shape `unit_settings` stores (only what was set)."""
        out: dict[str, object] = {}
        for key in ("name", "persona", "volume_cap", "muted", "speech_speed", "speech_pitch", "speech_voice"):
            if getattr(self, key) is not None:
                out[key] = getattr(self, key)
        if self.llm is not None:
            out["llm"] = {
                "url": self.llm.url,
                "model": self.llm.model,
                "api_key_env": self.llm.api_key_env or "",
            }
        if self.alarm:
            out["alarms"] = [a.model_dump() for a in self.alarm]
        return out


class LocalStackConfig(StrictModel):
    """The minimal local stack (brain_setup): written by the Brain page, read by the host to start the model server."""

    enabled: bool = False
    choice: Literal["tiny", "small", "medium", "large", "legacy_small", "legacy_better", "better"] = "tiny"


class RobotConfig(StrictModel):
    brain: Literal["llm", "home", "standalone"] = "llm"
    brain_route: Literal["stock", "custom"] = "custom"  # written by the AI page and the unit's route event (brain_route.py)
    units: dict[str, UnitConfig] = Field(default_factory=dict)
    llm: LlmConfig = Field(default_factory=LlmConfig)
    home: HomeConfig = Field(default_factory=HomeConfig)
    voice: VoiceConfig = Field(default_factory=VoiceConfig)
    packages: PackagesConfig = Field(default_factory=PackagesConfig)
    settings: SettingsPageConfig = Field(default_factory=SettingsPageConfig)
    discovery: DiscoveryConfig = Field(default_factory=DiscoveryConfig)
    remote: RemoteConfig = Field(default_factory=RemoteConfig)
    link: LinkConfig = Field(default_factory=LinkConfig)
    update: UpdateConfig = Field(default_factory=UpdateConfig)
    local_stack: LocalStackConfig = Field(default_factory=LocalStackConfig)

    @model_validator(mode="after")
    def check_unit_ids_differ(self):
        seen: dict[str, str] = {}
        for name, unit in self.units.items():
            key = unit.device_id.lower().replace("-", ":")
            if key in seen:
                raise ValueError(
                    f"[units.{seen[key]}] and [units.{name}] use the same device_id. "
                    "Give each unit its own Device-Id."
                )
            seen[key] = name
        return self

    @model_validator(mode="before")
    @classmethod
    def normalize_brain_alias(cls, value):
        if isinstance(value, dict) and value.get("brain") == "standalone":
            value = dict(value)
            value["brain"] = "llm"
        return value


def build_brain(config: RobotConfig, **home_dependencies):
    """Create the shared brain, then attach this body's optional packages."""
    from maipai_bot_host import services

    if config.brain == "home":
        home_dependencies.setdefault("push_state", services.get("push_state"))
        return _shared_build_brain(config, **home_dependencies)
    brain = _shared_build_brain(
        config,
        load_config=load_config,
        push_state=services.get("push_state"),
        **home_dependencies,
    )
    notes = config.packages.memory_notes
    if notes.enabled:
        from maipai_body.bodies.stackchan.xiaozhi.pairing import default_pairing_path
        from maipai_packages.memory_notes import Notes, NotesStore

        folder = Path(notes.folder) if notes.folder else default_pairing_path().parent / "notes"
        brain.memory = Notes(NotesStore(folder), notes.people, notes.default_person)
        brain.handlers.append(brain.memory)
    if config.packages.interpreter.enabled:
        from maipai_packages.interpreter import configure

        from maipai_body.bodies.stackchan import captions

        brain.handlers.insert(0, configure(config, captions, example_config_path).handler())
    coding = config.packages.coding_companion
    if coding.enabled:
        from maipai_packages.coding_companion import shared_status
        from maipai_packages.coding_companion.handler import CodingStatusHandler

        shared_status().show_request_text = coding.show_request_text
        brain.handlers.append(CodingStatusHandler(shared_status()))
    ha = config.packages.home_assistant
    if ha.enabled:
        from maipai_bot_host import child_gate
        from maipai_packages.home_assistant import HomeAssistant
        from maipai_packages.home_assistant.client import image_question

        brain.handlers.append(
            HomeAssistant(
                ha.url,
                token_env=ha.token_env,
                trigger=ha.trigger,
                cameras=ha.cameras,
                language=config.home.language,
                allow_plain_http=ha.allow_plain_http,
                allow_unidentified=ha.allow_unidentified,
                speakers=ha.speakers,
                child_present=child_gate.any_present,
                ask_model=image_question(config.llm.url, config.llm.model, config.llm.api_key_env) if config.llm.url else None,
            )
        )
    return brain


def example_config_path() -> Path:
    return _shared_example_config_path()


def example_template_path() -> Path:
    """robot.example.toml: inside the installed package, or beside it in a checkout."""
    here = Path(__file__).resolve()
    for candidate in (here.parent / "robot.example.toml", here.parents[1] / "robot.example.toml"):
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("robot.example.toml is missing from this install; reinstall the host")


def load_config(path: str | Path | None = None) -> RobotConfig:
    return _shared_load_config(
        path or example_config_path(),
        config_type=RobotConfig,
        template_path=example_template_path(),
        error_handler=_config_error,
    )


def _config_error(exc: Exception, config_path: Path) -> str:
    if hasattr(exc, "errors"):
        first = exc.errors()[0]
        loc = first.get("loc", ())
        if loc and loc[0] == "units":
            return _unit_error(first, loc, config_path)
        if not loc and "device_id" in str(first.get("msg", "")):
            message = str(first["msg"]).removeprefix("Value error, ")
            return f"{message} Fix it in {config_path}."
        key = ".".join(str(part) for part in loc) or "configuration"
        return f"Unknown or invalid key {key}. Correct or remove this key in {config_path}."
    return f"Could not read {config_path}. Fix its TOML syntax and try again."


def _unit_error(error: dict, loc: tuple, config_path: Path) -> str:
    name = loc[1] if len(loc) > 1 else "?"
    message = str(error.get("msg", "")).removeprefix("Value error, ")
    if error.get("type") == "extra_forbidden":
        message = f"{loc[-1]} is not a unit setting"
    elif error.get("type") == "missing":
        message = f"{loc[-1]} is missing"
    if not message.rstrip().endswith("."):
        message += "."
    return (
        f"[units.{name}] in {config_path} is not valid: {message} "
        "Correct or remove it, then run the command again."
    )
