"""Face configuration, clock, notes, and thinking tools."""
import json
import re

from tools import tool


DEFAULT_CONFIG = {
    "colour": "none", "captions": True, "tod": True,
    "tod_hours": [6, 12, 18, 22], "thinking_tone": True, "lang": "en",
    "clock24": False, "clock_style": "digits", "clock_idle_s": 0,
    "caption_size": "medium", "background": "none", "emotion_tint": True,
}


def _face(u):
    return u.state.setdefault("face2", {"config": dict(DEFAULT_CONFIG), "music_notes": 0,
                                          "notes_until_ms": 0, "clock_until_ms": 0,
                                          "thinking_until_ms": 0, "thinking": False})


def _config_result(config):
    return {"ok": True, **config, "features": ["config", "captions", "tod", "clock", "timers", "packs", "decor", "langs6", "looks", "background", "tint", "recipes"]}   # "recipes": the unit reads installed style recipes (patch UXF01)


def _config_error(reason):
    return {"ok": False, "error": reason}


@tool("self.face.show_clock")
def show_clock(u, args):
    seconds = int(args.get("seconds", 30))
    face = _face(u)
    if seconds < 0 or seconds > 3600:
        return {"ok": False, "error": "seconds must be from 0 to 3600: choose a supported duration"}
    if seconds == 0:
        face["clock_until_ms"] = 0
        return {"ok": True}
    if not face.get("time_set", False):
        return {"ok": False, "error": "the clock is not set yet: wait for the unit to get the time, then ask again"}
    if face.get("privacy_bits", 0) or face.get("timers_ringing", False):
        return {"ok": False, "error": "the clock does not cover a mute, vision-off or quiet look or a ringing timer: end that first"}
    face["clock_until_ms"] = u.now_ms + seconds * 1000
    return {"ok": True}


@tool("self.face.thinking")
def thinking(u, args):
    face = _face(u)
    on = args.get("on", True)
    face["thinking"] = on
    face["thinking_until_ms"] = u.now_ms + 45000 if on else 0
    return {"ok": True}
