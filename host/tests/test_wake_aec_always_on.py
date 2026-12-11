"""Owner rule 2026-11-25: the echo canceller of the wake front end is never turned off.

The firmware source is replayed from firmware/patches/ORDER, so this reads the patches: L01R must follow L01 in ORDER, must set the
canceller on with input format R, and no patch after it may bring back `aec_init = false` or the unused-channel format N in the
audio engine. A build kind or config switch cannot undo it because L01R carries no switch.
"""

from __future__ import annotations

from pathlib import Path

PATCHES = Path(__file__).resolve().parents[2] / "firmware" / "patches"
ENGINE = "afe_audio_engine.cc"


def _order() -> list[str]:
    return [x.strip() for x in (PATCHES / "ORDER").read_text().splitlines() if x.strip() and not x.startswith("#")]


def _added(name: str) -> list[str]:
    """Added lines of the patch that belong to the audio engine file."""
    out, in_engine = [], False
    for line in (PATCHES / name).read_text().splitlines():
        if line.startswith("diff --git"):
            in_engine = ENGINE in line
        elif in_engine and line.startswith("+") and not line.startswith("+++"):
            out.append(line[1:])
    return out


def test_l01r_follows_l01_and_turns_the_canceller_on() -> None:
    order = _order()
    l01 = order.index("L01-wake-no-echo-reference.patch")
    l01r = order.index("L01R-wake-aec-always-on.patch")
    assert l01r > l01, "L01R must come after L01 in firmware/patches/ORDER so the echo canceller ends up on."
    added = "\n".join(_added("L01R-wake-aec-always-on.patch"))
    assert "afe_config->aec_init = true;" in added
    assert "input_format.push_back('R');" in added
    assert "#if" not in added, "L01R must not gate the canceller behind a switch: echo cancellation is never optional."


def test_no_later_patch_turns_the_canceller_off() -> None:
    order = _order()
    for name in order[order.index("L01R-wake-aec-always-on.patch") + 1 :]:
        for line in _added(name):
            squashed = line.replace(" ", "")
            assert "aec_init=false" not in squashed, f"{name} turns the echo canceller off. Owner rule 2026-11-25: it stays on; fix deafness another way."
            assert "push_back('N')" not in squashed, f"{name} declares the reference channel unused (format N), which turns the canceller off. It stays on."
            assert "false&&codec_->input_reference()" not in squashed, f"{name} disables the canceller. It stays on."
