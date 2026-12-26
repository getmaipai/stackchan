"""The release firmware image (kind nofont, decision 37) carries the 2026-12-24 patches and leaves the echo canceller to the bench kind.

Evidence for the split: docs/dev/hardware-fit.md, section "Which firmware the release carries". A change here needs that section changed with it.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ORDER = [l.strip() for l in (ROOT / "firmware/patches/ORDER").read_text().splitlines() if l.strip() and not l.startswith("#")]
BUILD = (ROOT / "scripts/fw-build.sh").read_text()
CONFIGS = ROOT / "firmware/configs"

# The patches added after the 0.3.2 image, in the order the release image applies them.
NEW_IN_RELEASE = [
    "MC01-mood-care-from-talk.patch",
    "SL01-sleep-face-on-the-unit.patch",
    "SR01-sound-reasons-and-full-once.patch",
    "LW01-host-opens-the-microphone.patch",
    "AV01-avatar-address-from-the-enrolled-host.patch",
    "C02-battery-status-names-the-cable.patch",
    "AC01-notice-card-replaces-and-names-its-kind.patch",
    "HP01-tool-table-in-psram.patch",  # the heap item: the tool table moves out of internal RAM
    "IS01-idle-stream-opus-voiced-bench.patch",  # compiled out of the release: CONFIG_MAIPAI_IDLE_STREAM is off
]


def _overlays(kind: str) -> list[str]:
    m = re.search(rf'^\s*{kind}\)\s*OVERLAYS="([^"]*)"', BUILD, re.M)
    assert m, f"fw-build.sh has no kind {kind}"
    return [x for x in m.group(1).split(";") if x]


def _text(names: list[str]) -> str:
    out = ""
    for n in names:
        p = CONFIGS / n
        if p.exists():
            out += p.read_text()
    return out


def test_release_order_ends_with_the_new_patches_in_order():
    tail = ORDER[-len(NEW_IN_RELEASE):]
    assert tail == NEW_IN_RELEASE, "the tail of firmware/patches/ORDER changed; change the release decision with it"
    assert len(ORDER) == len(set(ORDER)), "a patch is listed twice in ORDER"


def test_release_kind_has_no_echo_canceller_or_dev_overlay():
    text = _text(_overlays("nofont"))
    assert _overlays("nofont") == ["sdkconfig.nofont.defaults"]
    for option in ("CONFIG_MAIPAI_TALK_OVER", "CONFIG_MAIPAI_TALK_OVER_AEC", "CONFIG_MAIPAI_MIC3_GAIN_DB"):
        assert not re.search(rf"^{option}=", text, re.M), option
    core = (ROOT / "firmware/sdkconfig.core.defaults").read_text()
    assert not re.search(r"^CONFIG_MAIPAI_TALK_OVER", core, re.M)


def test_bench_kind_devaec_keeps_the_echo_canceller_and_is_never_released():
    ov = _overlays("devaec")
    text = _text(ov)
    assert "sdkconfig.talkover.defaults" in ov and "sdkconfig.aec.defaults" in ov
    assert "CONFIG_MAIPAI_TALK_OVER_AEC=y" in text and "CONFIG_MAIPAI_MIC3_GAIN_DB=12" in text
    # scripts/release.sh refuses a folder with this marker
    assert re.search(r'KIND" = devaec \].*DEV-KEY-BUILD', BUILD)


def test_release_kind_is_held_to_the_size_floor():
    assert re.search(r"case \"\$KIND\" in nofont\|", BUILD)


def test_tool_table_patch_restores_the_malloc_limit_and_is_scoped():
    body = (ROOT / "firmware/patches/HP01-tool-table-in-psram.patch").read_text()
    assert "heap_caps_malloc_extmem_enable(0)" in body
    assert "heap_caps_malloc_extmem_enable(CONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL)" in body  # the limit comes back, in a destructor, on every path
    assert "~ToolTableInPsram" in body


def test_idle_stream_is_a_bench_kind_only():
    assert "sdkconfig.idlestream.defaults" not in _overlays("nofont")
    assert not re.search(r"^CONFIG_MAIPAI_IDLE_STREAM=y", _text(_overlays("nofont")), re.M)
    ov = _overlays("devidle")
    assert "sdkconfig.idlestream.defaults" in ov
    assert "CONFIG_MAIPAI_IDLE_STREAM=y" in _text(ov)
    assert re.search(r'KIND" = devidle \].*DEV-KEY-BUILD', BUILD)  # scripts/release.sh refuses it
