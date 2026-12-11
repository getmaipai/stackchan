"""The light-bar patterns of the setup and system screens (docs/design/unit-ui-lights.md): the one definition the sheet and the test read.
Placement: host-side development tool; no firmware change. Upstream: none. Nothing here has run on a unit.
Each pattern: screen, state, kind, color, period_ms (one cycle), peak (percent of the day cap), why. Kinds: pulse (rise and fall once a period),
steady, fill (the bars fill from the base up to `fill`, a fraction of the 6 lights; the pulse rides on it), double (two short pulses, once), sweep
(one light traveling up the bar, once), off. Colors are the colors of docs/user/lights-and-sounds.md; none is reused for another meaning."""
from __future__ import annotations

LIGHTS = 6                      # lights on each of the two bars; both bars show the same color at the same time
COLORS = {"cyan": "#19d3e8", "white": "#f4f6fa", "amber": "#ffb020", "violet": "#9b7bff"}   # violet: the ALTERNATIVE hue family only
DAY_CAP, NIGHT_CAP, QUIET_CAP = 60, 20, 0     # percent of the full brightness of a light; full quiet is off (the screen carries the meaning)
MAX_HZ = 3.0                    # nothing flashes faster than 3 times a second

PATTERNS = [
    # screen, state, kind, color, period_ms, peak, fill, why
    ("connect_computer", "waiting (no computer on USB)", "pulse", "cyan", 2000, 60, 0, "the robot needs you: the documented slow cyan pulse every 2 seconds"),
    ("connect_computer", "computer connected", "steady", "cyan", 0, 35, 0, "calm: the computer found it; the dashboard takes over"),
    ("connect_computer", "found (once)", "double", "cyan", 900, 60, 0, "two short pulses, once, then back to steady"),
    ("wifi_setup", "waiting for the phone", "pulse", "cyan", 2000, 60, 0, "the robot needs you: Wi-Fi setup is already cyan in the light table"),
    ("wifi_setup", "phone joined", "steady", "cyan", 0, 40, 0, "steady: it is your turn on the phone"),
    ("wifi_setup", "joined Wi-Fi (success)", "double", "cyan", 900, 60, 0, "two short pulses, once, then off; the rising chime already says good news"),
    ("wifi_setup", "join failed", "pulse", "amber", 10000, 60, 0, "look at the screen: one short amber pulse (the documented fault cue), then back to the waiting pulse; red is for security alerts only"),
    ("adopting", "step 1 of 4 (setting me up)", "fill", "white", 1000, 50, 0.25, "do not unplug: the documented white pulse each second, riding on a fill that grows with the steps"),
    ("adopting", "step 2 of 4 (joining Wi-Fi)", "fill", "white", 1000, 50, 0.5, "same, fill at half"),
    ("adopting", "step 3 of 4 (finding your computer)", "fill", "white", 1000, 50, 0.75, "same, fill at three quarters"),
    ("adopting", "step 4 of 4 (getting my face)", "fill", "white", 1000, 50, 1.0, "same, full"),
    ("adopting", "done (hello)", "sweep", "white", 600, 60, 0, "one white light travels up the bar, then off; the face says hello"),
    ("update", "progress", "fill", "white", 1000, 50, 0.5, "the documented white pulse while updating, with a fill that follows the percent"),
    ("update", "done", "sweep", "white", 600, 60, 0, "one white sweep, then off; the back-online chime plays"),
    ("update", "failed", "pulse", "amber", 10000, 60, 0, "look at the screen: one short amber pulse"),
    ("boot", "starting up", "off", "white", 0, 0, 0, "lights stay off: nothing needs you, and the light bars are off most of the time"),
    ("reset", "confirm", "off", "white", 0, 0, 0, "lights stay off: the screen and the 3 second hold carry it"),
]
KEYS = ("screen", "state", "kind", "color", "period_ms", "peak", "fill", "why")
ROWS = [dict(zip(KEYS, p)) for p in PATTERNS]


def hz(row: dict) -> float:
    """How often the light changes direction a second: a pulse is two edges a period; a double pulse is two pulses in its period; the rest are slow."""
    k, p = row["kind"], row["period_ms"]
    if k in ("off", "steady") or not p:
        return 0.0
    if k == "double":
        return 2 * 1000.0 / p        # two pulses in one period
    return 1000.0 / p                # one pulse a period (sweep: one pass)
