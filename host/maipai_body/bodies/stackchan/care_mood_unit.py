"""The care mood on a StackChan: pass Home's rule to the unit, and report the mood and its reason.

The rule (on or off, days with no care before the sad face, whether low care may show the sad face early, whether a conversation
counts as care) is a Home setting. The
shared ``maipai_bot_host.care_mood`` decides the mood record; this file is only the body's part: read the unit's care with
``self.mood.get``, hand the rule over, and say what the unit counted.

Two kinds of unit:

- A unit whose firmware has ``self.mood.rule`` (patch M02) applies the rule itself and counts the days with no pat. The host
  sends the rule when it changes or the unit comes back, and reads the count. From patch MC01 the unit also counts a
  conversation as care (it answers ``talks_today`` and ``last_care``): the host then sends the ``talk`` value too and puts
  the last care counted into the record.
- An older unit only knows its own fixed numbers. The host counts the days since it last saw a pat (kept in a small file, counted
  from the first reading when nothing is known), and where the unit's face differs from the rule it sets the face with
  ``self.mood.test``. That value is not saved by the unit and a pat still moves it, so the first pat still cheers the face up.
  After a rule change the host hands the face back first and reads the unit's own care again.
"""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable, Mapping
from datetime import date
from pathlib import Path
from typing import Any

from maipai_bot_host import care_mood

logger = logging.getLogger("maipai_body.bodies.stackchan.care_mood_unit")

# The unit says low, ok, high; the virtual unit and the newer ``face`` key say sad, plain, happy.
_FACE = {"low": "sad", "ok": "plain", "high": "happy", "sad": "sad", "plain": "plain", "happy": "happy"}
# The care value that shows each face on an older unit (its fixed edges are 30 and 70).
_CARE_FOR = {"sad": 10, "plain": 50, "happy": 85}


def _answer(raw: object) -> dict[str, Any]:
    """A tool answer as a dict: the unit sends JSON text, the fakes send a mapping."""
    if isinstance(raw, Mapping):
        return dict(raw)
    if isinstance(raw, (str, bytes)):
        try:
            parsed = json.loads(raw)
        except ValueError:
            return {}
        return dict(parsed) if isinstance(parsed, Mapping) else {}
    return {}


def _count(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


class CareMoodUnit:
    """One unit's care mood. ``poll`` is safe to call every minute; ``apply_settings`` takes a Home settings push."""

    def __init__(
        self,
        call_tool: Callable[[str, dict], object],
        store: Path | None = None,
        *,
        today: Callable[[], date] = date.today,
    ) -> None:
        self._call_tool = call_tool
        self._store = store
        self._today = today
        self._lock = threading.Lock()
        self._rule = care_mood.Rule()
        self._sent: care_mood.Rule | None = None  # the rule the unit last confirmed
        self._pets_seen: int | None = None
        self._recheck = False  # the rule changed: look at the unit's own care again before holding a face
        self._record: dict[str, Any] | None = None
        self._memory_last: date | None = None  # the day of the last pat when there is no file

    @property
    def rule(self) -> care_mood.Rule:
        return self._rule

    def apply_settings(self, values: Mapping[str, Any] | None) -> None:
        """A settings push from Home. Only a push that carries a mood key changes the rule."""
        if not isinstance(values, Mapping):
            return
        if not any(key in values for key in (care_mood.KEY_ON, care_mood.KEY_DAYS, care_mood.KEY_BELOW_PLAIN, care_mood.KEY_TALK)):
            return
        # A push carries only the values Home stored; a key it leaves out keeps what this body already holds.
        merged = {
            care_mood.KEY_ON: self._rule.enabled,
            care_mood.KEY_DAYS: self._rule.sad_after_days,
            care_mood.KEY_BELOW_PLAIN: self._rule.below_plain,
            care_mood.KEY_TALK: self._rule.care_from_talk,
        }
        merged.update({key: values[key] for key in merged if key in values})
        rule = care_mood.Rule.from_settings(merged)
        with self._lock:
            if rule != self._rule:
                logger.info(
                    "care mood rule from Home: %s, sad after %d days with no care, early sad face %s, a conversation %s",
                    "on" if rule.enabled else "off",
                    rule.sad_after_days,
                    "allowed" if rule.below_plain else "not allowed",
                    "counts as care" if rule.care_from_talk else "does not count as care",
                )
                self._recheck = True
            self._rule = rule

    def unit_connected(self) -> None:
        """The unit came back: it may have restarted, so the rule is sent again at the next poll."""
        with self._lock:
            self._sent = None
            self._pets_seen = None

    def record(self) -> dict[str, Any] | None:
        """The last mood record, or None before the first good reading."""
        with self._lock:
            return dict(self._record) if self._record is not None else None

    def poll(self) -> dict[str, Any] | None:
        """Read the unit, make it follow the rule, and return the mood record (None when the unit did not answer)."""
        with self._lock:
            rule = self._rule
            got = _answer(self._call_tool("self.mood.get", {}))
            if got.get("ok") is not True:
                return None
            if _count(got.get("days_since_care")) is not None and "face" in got:
                record = self._follow_on_unit(rule, got)
            else:
                record = self._follow_from_host(rule, got)
            self._record = record
            return dict(record)

    # A unit with the rule tool (firmware patch M02) ---------------------------------------------------------------

    def _follow_on_unit(self, rule: care_mood.Rule, got: dict[str, Any]) -> dict[str, Any]:
        days = _count(got.get("days_since_care"))
        counts_talk = "talks_today" in got  # firmware patch MC01: only such a unit knows the talk value
        if self._sent != rule:
            values = {"on": int(rule.enabled), "days": rule.sad_after_days, "below_plain": int(rule.below_plain)}
            if counts_talk:
                values["talk"] = int(rule.care_from_talk)
            answer = _answer(self._call_tool("self.mood.rule", values))
            if answer.get("ok") is True:
                self._sent = rule
                days = _count(answer.get("days_since_care")) if "days_since_care" in answer else days
            else:
                logger.warning("the unit did not take the care mood rule; it keeps its saved rule until the next try")
        level = _FACE.get(str(got.get("level")), "plain")
        last_care = got.get("last_care") if counts_talk and isinstance(got.get("last_care"), str) else None
        return care_mood.state(rule, days, cared_well=level == "happy", care_low=level == "sad", last_care=last_care)

    # An older unit: the host counts the days and sets the face ------------------------------------------------------

    def _follow_from_host(self, rule: care_mood.Rule, got: dict[str, Any]) -> dict[str, Any]:
        today = self._today()
        held = got.get("test") is True
        if held and self._recheck:
            # A face this host set hides the unit's own care. After a rule change, hand the face back and read again,
            # so the new rule is judged on what the unit really counted.
            self._set_face(-1)
            fresh = _answer(self._call_tool("self.mood.get", {}))
            if fresh.get("ok") is True:
                got, held = fresh, fresh.get("test") is True
        self._recheck = False
        pets = _count(got.get("pets_today")) or 0
        last = self._load_last_care()
        # A pat shows as a rise in today's count; on the first reading a count above zero means a pat today, unless the
        # count is frozen under a face this host set earlier.
        patted = pets > self._pets_seen if self._pets_seen is not None else (pets > 0 and not held)
        self._pets_seen = pets
        if patted or last is None:
            last = today
            self._save_last_care(last)
        days = max(0, (today - last).days)
        shown = _FACE.get(str(got.get("level")), "plain")
        record = care_mood.state(rule, days, cared_well=shown == "happy", care_low=shown == "sad")
        if record["level"] != shown:
            self._set_face(_CARE_FOR[record["level"]])
        return record

    def _set_face(self, care: int) -> None:
        answer = _answer(self._call_tool("self.mood.test", {"care": care}))
        if answer.get("ok") is not True:
            logger.warning("the unit did not take the care mood face; trying again at the next reading")

    def _load_last_care(self) -> date | None:
        if self._store is None:
            return self._memory_last
        try:
            return date.fromisoformat(json.loads(self._store.read_text())["last_care"])
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _save_last_care(self, day: date) -> None:
        self._memory_last = day
        if self._store is None:
            return
        try:
            self._store.parent.mkdir(parents=True, exist_ok=True)
            self._store.write_text(json.dumps({"last_care": day.isoformat()}))
        except OSError:
            logger.warning("could not save the day of the last pat in %s; the count restarts with the host", self._store)

