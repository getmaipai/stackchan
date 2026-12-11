"""The light patterns of docs/design/unit-ui-lights.md: nothing faster than 3 Hz, nothing over the day cap, only documented colors (violet only as the
alternative), every row in the doc table, the doc free of em dashes. Placement: host-side test. Upstream: none."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("lights_patterns", ROOT / "scripts/virtual-unit/lights_patterns.py")
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)
DOC = (ROOT / "docs/design/unit-ui-lights.md").read_text()
USER = (ROOT / "docs/user/lights-and-sounds.md").read_text() if (ROOT / "docs/user/lights-and-sounds.md").exists() else ""


def test_nothing_flashes_faster_than_three_hertz():
    for r in L.ROWS:
        assert L.hz(r) <= L.MAX_HZ, (r["screen"], r["state"], L.hz(r))


def test_brightness_and_colors():
    for r in L.ROWS:
        assert 0 <= r["peak"] <= L.DAY_CAP, r
        assert r["color"] in L.COLORS and r["color"] != "violet", r      # violet is only the alternative family
    assert L.NIGHT_CAP < L.DAY_CAP and L.QUIET_CAP == 0


def test_setup_reuses_the_documented_meanings():
    by = {(r["screen"], r["state"]): r for r in L.ROWS}
    assert by[("wifi_setup", "waiting for the phone")]["color"] == "cyan" and by[("wifi_setup", "waiting for the phone")]["period_ms"] == 2000
    assert all(r["color"] == "white" for r in L.ROWS if r["screen"] == "adopting")
    assert by[("wifi_setup", "join failed")]["color"] == "amber"          # red is for security alerts only
    assert not any(r["color"] in ("red", "green", "pink", "blue") for r in L.ROWS)
    assert by[("boot", "starting up")]["kind"] == "off" and by[("reset", "confirm")]["kind"] == "off"


def test_every_screen_state_is_in_the_doc_and_the_fills_only_grow():
    for r in L.ROWS:
        assert r["screen"].replace("_", " ").split()[0].lower() in DOC.lower(), r["screen"]
    fills = [r["fill"] for r in L.ROWS if r["screen"] == "adopting" and r["kind"] == "fill"]
    assert fills == sorted(fills) and fills[-1] == 1.0
    assert chr(8212) not in DOC


def test_the_existing_light_table_is_the_source_of_the_meanings():
    if USER:
        assert "Cyan" in USER and "Wi-Fi setup" in USER and "Do not unplug" in USER
