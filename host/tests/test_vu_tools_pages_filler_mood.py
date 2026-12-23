import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "virtual-unit"))
from vunit import VirtualUnit


def test_pages_get_and_set():
    u = VirtualUnit()
    assert u.call("self.pages.get") == {
        "ok": True, "left": ["clock", "timers", "games"], "right": ["actions", "frame", "tiles"],
        "sheet_s": 10, "idle_s": 20,
        "actions": ["beep", "dance", "game", "hello"],
        "sheet_items": ["volume", "brightness", "mute", "quiet", "lock", "timers", "games", "wifi", "battery", "tailnet", "address"],
    }
    assert u.call("self.pages.set", {"json": '{"left":["clock"],"right":["games"],"sheet_s":12}'}) == {"ok": True}
    assert u.call("self.pages.get")["left"] == ["clock"]
    assert u.call("self.pages.get")["sheet_s"] == 12
    assert u.call("self.pages.set", {"json": '{"sheet_s":7,"actions":["beep","hello"],"sheet_items":["light","find","games"]}'}) == {"ok": True}
    assert u.call("self.pages.get")["sheet_s"] == 8
    assert u.call("self.pages.get")["actions"] == ["beep", "hello"]
    assert u.call("self.pages.get")["sheet_items"] == ["lock", "games"]
    assert u.call("self.pages.set", {"json": '{"left":["clock"],"right":["clock"]}'})["ok"] is False


def test_pages_status_shape_and_fake_clock():
    u = VirtualUnit()
    got = u.call("self.pages.status")
    assert got == {
        "ok": True, "version": 1, "open": False, "page": "face", "position": 0, "sheet": False,
        "tiles": 0, "tiles_age_s": 0,
        "pages": ["clock", "timers", "games", "actions", "frame", "tiles"],
        "actions": ["beep", "dance", "game", "hello"],
        "sheet_items": ["volume", "brightness", "mute", "quiet", "lock", "timers", "games", "wifi", "battery", "tailnet", "address"],
    }
    assert u.now_ms == 0


def test_filler_play_and_status():
    u = VirtualUnit()
    assert u.call("self.filler.status")["ok"] is True
    assert u.call("self.filler.play", {"mode": "tone"}) == {"ok": True, "played": True, "what": "tone"}
    assert u.call("self.filler.status")["played"] == 1
    assert u.call("self.filler.play", {"mode": "none"}) == {"ok": True, "played": False, "why": "mode_none"}
    u = VirtualUnit()
    u.call("self.filler.status")
    u.state["pages_filler_mood"]["played_this_turn"] = True
    assert u.call("self.filler.play", {"mode": "phrase"}) == {"ok": True, "played": False, "why": "already_played"}
    assert u.call("self.filler.play", {"mode": "invalid"})["ok"] is False


def test_mood_get_and_test_restore():
    u = VirtualUnit()
    assert u.call("self.mood.get") == {
        "ok": True, "care": 50, "level": "plain", "pets_today": 0, "talks_today": 0, "last_care": "none", "day": 0, "test": False,
        "days_since_care": 0, "face": "plain",
    }
    assert u.call("self.mood.test", {"care": 80}) == {"ok": True, "care": 80, "level": "happy"}
    assert u.call("self.mood.get")["test"] is True
    assert u.call("self.mood.test", {"care": -1}) == {"ok": True, "care": 50, "level": "plain"}


def test_mood_rule_decides_the_face_and_refuses_a_bad_value():
    u = VirtualUnit()
    assert u.call("self.mood.rule") == {"ok": True, "on": 1, "days": 7, "below_plain": 0, "talk": 1, "days_since_care": 0, "face": "plain"}
    state = u.state["pages_filler_mood"]
    state["care"] = state["saved_care"] = 14  # low care, three days with no pat
    state["days_no_care"] = 3
    assert u.call("self.mood.get")["face"] == "plain"
    assert u.call("self.mood.rule", {"below_plain": 1})["face"] == "sad"
    assert u.call("self.mood.rule", {"below_plain": 0, "days": 3})["face"] == "sad"
    assert u.call("self.mood.rule", {"on": 0})["face"] == "plain"
    assert u.call("self.mood.rule", {"days": 61})["ok"] is False
    assert u.call("self.mood.rule")["days"] == 3


def test_the_host_care_mood_drives_the_virtual_unit_through_the_rule_tool():
    from maipai_bot_host import care_mood

    from maipai_body.bodies.stackchan.care_mood_unit import CareMoodUnit

    u = VirtualUnit()
    mood = CareMoodUnit(lambda name, args: u.call(name, args))
    mood.apply_settings({care_mood.KEY_DAYS: 4})
    u.call("self.mood.get")
    u.state["pages_filler_mood"]["days_no_care"] = 5
    assert mood.poll() == {"level": "sad", "reason": "no_care_days", "sad_after_days": 4, "last_care": "none", "days_since_care": 5}
    assert u.call("self.mood.get")["face"] == "sad" and u.call("self.mood.rule")["days"] == 4


def test_a_conversation_counts_as_care_and_ends_the_sad_face():
    from tools.pages_filler_mood import talk_counts_as_care

    u = VirtualUnit()
    u.call("self.mood.get")
    state = u.state["pages_filler_mood"]
    state["days_no_care"] = 9  # nobody patted its head for nine days
    assert u.call("self.mood.get")["face"] == "sad"
    assert talk_counts_as_care(u) is True
    got = u.call("self.mood.get")
    assert (got["face"], got["last_care"], got["talks_today"], got["days_since_care"], got["care"]) == ("plain", "talk", 1, 0, 54)
    for _ in range(10):
        talk_counts_as_care(u)
    assert u.call("self.mood.get")["talks_today"] == 6  # the day's limit
    assert u.call("self.mood.rule", {"talk": 0})["talk"] == 0
    state["talks_today"] = 0
    assert talk_counts_as_care(u) is False
    assert u.call("self.mood.rule", {"talk": 2})["ok"] is False


def test_the_unit_falls_asleep_by_itself_and_wakes_on_activity():
    from tools.pages_filler_mood import rest_activity, rest_quiet

    u = VirtualUnit()
    assert u.call("self.rest.get") == {"ok": True, "after_s": 300, "asleep": False, "by": "none", "quiet_s": 0}
    assert rest_quiet(u, 299)["asleep"] is False
    assert rest_quiet(u, 1) == {"ok": True, "after_s": 300, "asleep": True, "by": "unit", "quiet_s": 300}
    rest_activity(u)
    assert u.call("self.rest.get")["asleep"] is False
    assert u.call("self.rest.set", {"after_s": 0})["after_s"] == 0
    assert rest_quiet(u, 5000)["asleep"] is False  # 0 means never
    assert u.call("self.rest.set", {"after_s": 10})["ok"] is False
    assert u.call("self.rest.set", {"after_s": 30})["after_s"] == 30


def test_the_unit_says_why_it_made_a_sound_and_opens_the_microphone_for_a_host():
    u = VirtualUnit()
    assert u.call("self.audio.last_sounds") == {"ok": True, "sounds": []}
    assert u.call("self.audio.play_sound", {"name": "success", "test": True}) == {"ok": True}
    assert u.call("self.audio.last_sounds")["sounds"][0] == {"name": "success", "why": "tool", "result": "played", "ago_s": 0, "at": 0}
    assert u.call("self.audio.listen") == {"ok": True, "state": "listening"}
    newest = u.call("self.audio.last_sounds")["sounds"][0]
    assert (newest["name"], newest["why"]) == ("popup", "listening")
    assert u.call("self.audio.listen")["reason"] == "busy"
    u.state["audio"]["listening"] = False
    u.state["audio"]["privacy"]["muted"] = 1
    refused = u.call("self.audio.listen")
    assert refused["ok"] is False and refused["reason"] == "muted" and "Unmute" in refused["error"]
    for _ in range(12):
        u.call("self.audio.play_sound", {"name": "popup", "test": True})
    assert len(u.call("self.audio.last_sounds")["sounds"]) == 8
