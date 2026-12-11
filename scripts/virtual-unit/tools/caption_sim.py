"""Virtual only (not a firmware tool): the caption in the banner row on the virtual unit, by the unit's own rules (patch N01, hal/maipai_banner_core.h).
sim.caption {action: "say", text} shows a caption (the hold is mb_caption_hold: about 55 ms a character, 2.6 to 12 s); {action: "end"} is the unit's empty text when the robot stops
talking: the row keeps the caption until it has shown MB_MIN_MS (1.5 s), then it goes; {action: "state"} says what shows now on the fake clock. No audio is needed: a caption-only reply
(tts start, the caption, tts stop) is the same call sequence.
Placement: host-side development tool. Upstream: hal/maipai_banner_core.h (mb_post, mb_clear_tag, mb_caption_hold)."""
from . import tool

MB_MIN_MS = 1500
MB_MAX_HOLD_MS = 12000


def caption_hold(chars: int) -> int:
    """mb_caption_hold: about 55 ms a character, at least 2.6 s, at most 12 s."""
    return max(2600, min(MB_MAX_HOLD_MS, 55 * chars))


def _state(u):
    return u.state.setdefault("caption_row", {"text": "", "shown_ms": 0, "until_ms": 0})


def _showing(u, st):
    return bool(st["text"]) and u.now_ms < st["until_ms"]


@tool("sim.caption")
def sim_caption(u, args):
    st = _state(u)
    action = args.get("action", "state")
    if action == "say":
        text = str(args.get("text", "")).replace("\n", " ")
        if not text.strip():
            return {"ok": False, "error": "text is empty: give the caption to show, or use action end"}
        hold = max(MB_MIN_MS, min(MB_MAX_HOLD_MS, caption_hold(len(text))))
        st.update(text=text, shown_ms=u.now_ms, until_ms=u.now_ms + hold)   # the newest caption wins and starts its own hold
    elif action == "end":
        if _showing(u, st):
            if u.now_ms - st["shown_ms"] >= MB_MIN_MS:
                st["text"] = ""
            else:
                st["until_ms"] = st["shown_ms"] + MB_MIN_MS   # cleared early: it ends by itself at the minimum time
    elif action != "state":
        return {"ok": False, "error": "action must be say, end or state: pick one of them"}
    showing = _showing(u, st)
    return {"ok": True, "showing": showing, "text": st["text"] if showing else "", "ms_left": max(0, st["until_ms"] - u.now_ms) if showing else 0}
