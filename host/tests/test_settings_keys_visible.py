"""Every settings key the host reads has a dashboard control or a written reason it has none (settings_keys_hidden.json)."""

import json
import re
from pathlib import Path

from maipai_bot_host import settings_keys
from maipai_body import unit_prefs
from maipai_body.settings_ui_shell import js

HIDDEN = json.loads((Path(unit_prefs.__file__).parent / "settings_keys_hidden.json").read_text(encoding="utf-8"))
HIDDEN.pop("_about")


def _declared_keys() -> set[str]:
    source = Path(settings_keys.__file__).read_text(encoding="utf-8")
    return set(re.findall(r'^[A-Z_]+_KEY = "([a-z_.]+)"', source, re.M))


def _shown_keys() -> set[str]:
    page = js()
    return {robot for pref, robot in unit_prefs.ROBOT_KEYS.items() if pref in unit_prefs.HOST_PREFS and re.search(rf"\b{pref}\b", page)}


def test_every_declared_key_has_a_row_or_a_reason() -> None:
    declared, shown = _declared_keys(), _shown_keys()
    assert len(declared) >= 30, "the key reader found too few keys: did settings_keys.py change shape?"
    missing = sorted(declared - shown - set(HIDDEN))
    assert not missing, f"{missing} have no dashboard row. Add a control (unit_prefs.ROBOT_KEYS and the page script) or a reason in settings_keys_hidden.json."


def test_the_hidden_list_names_only_real_keys_and_none_that_have_a_row() -> None:
    declared, shown = _declared_keys(), _shown_keys()
    assert not sorted(set(HIDDEN) - declared), "settings_keys_hidden.json names a key that settings_keys.py no longer declares: remove the entry."
    assert not sorted(set(HIDDEN) & shown), "settings_keys_hidden.json lists a key that has a row now: remove the entry."
    assert all(reason.strip() for reason in HIDDEN.values())


def test_a_saved_value_reaches_the_host_under_the_key_it_reads() -> None:
    from maipai_body.unit_settings import UnitSettingsStore

    assert unit_prefs.robot_values({"speech_adaptive": False, "power_warn_at": 25, "name": "x"}) == {"robot.speech.adaptive": False, "robot.power.warn_at": 25}
    assert settings_keys.power_warn_at(unit_prefs.robot_values({"power_warn_at": 25})) == 25
    assert unit_prefs.clean({"rest_drowsy_after_s": 900.0}, ValueError) == {"rest_drowsy_after_s": 900}
    for bad in ({"rest_drowsy_after_s": 5}, {"speech_adaptive": "no"}, {"speech_rtf_high": 99}):
        try:
            unit_prefs.clean(bad, ValueError)
        except ValueError as error:
            assert "save again" in str(error) or "range" in str(error)
        else:
            raise AssertionError(bad)
    assert UnitSettingsStore  # the page saves through the same store
