"""One PackageSpec per optional package in this folder, registered with the shared package registry (maipai_bot_host.packages).

Registering imports no package. `default_enabled` mirrors the defaults in `maipai_body.config.PackagesConfig`.
The runtime still imports each package where `maipai_body` switches it on; `config_lookup` is the callable a registry load would use.
"""

from __future__ import annotations

from maipai_bot_host.packages import PackageRegistry, PackageSpec, registry

SPECS: tuple[PackageSpec, ...] = (
    PackageSpec(
        "coding_companion",
        "maipai_packages.coding_companion",
        "Shows what a coding agent on this computer is doing.",
    ),
    PackageSpec(
        "home_assistant",
        "maipai_packages.home_assistant",
        "Home Assistant voice requests and camera snapshots.",
    ),
    PackageSpec(
        "interpreter",
        "maipai_packages.interpreter",
        "Shows and speaks a translation of what you say in the language you pick.",
    ),
    PackageSpec(
        "language_coach",
        "maipai_packages.language_coach",
        "Lessons, flash cards and a short quiz for five languages.",
    ),
    PackageSpec(
        "memory_notes",
        "maipai_packages.memory_notes",
        "Local memory for several adults as plain per-person notes files.",
        default_enabled=False,  # MemoryNotesConfig.enabled
    ),
    PackageSpec(
        "pantry",
        "maipai_packages.pantry",
        "Jokes, riddles, trivia and stories generated with your model and kept on a shelf.",
    ),
    PackageSpec(
        "wake_word_maker",
        "maipai_packages.wake_word_maker",
        "Record, train and install your own wake word on this computer.",
    ),
    PackageSpec(
        "web_search",
        "maipai_packages.web_search",
        "Web search for recent spoken questions.",
        default_enabled=True,  # WebSearchConfig.enabled: on for the built-in brain by owner decision
    ),
)


def register_all(target: PackageRegistry = registry) -> None:
    """Register every spec once; calling it again is harmless."""
    for spec in SPECS:
        if spec.name not in target.names():
            target.register(spec)


def config_lookup(config) -> callable:
    """Build the registry's config lookup from a loaded bot config: package name -> its `enabled` flag, or None when not set."""

    def lookup(name: str) -> bool | None:
        section = getattr(config.packages, name, None)
        value = getattr(section, "enabled", None)
        return None if value is None else bool(value)

    return lookup
