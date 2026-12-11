"""The unit's C core tests, compiled against the headers exactly as the whole of ``firmware/patches/ORDER`` leaves them.

These replace the wrappers that read the old base's patch folder: a test here fails when the header the unit runs is wrong."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from firmware_order_cores import cores_dir

HERE = Path(__file__).resolve().parent
needs_cc = pytest.mark.skipif(shutil.which("cc") is None, reason="no C compiler on this machine")

# Tests that take no arguments and print their own verdict through the exit code.
# Legacy sounds_core_test.c and tailnet_core_test.c call functions the final headers no longer have.
# These final-header tests cover their current interfaces.
PLAIN = [
    "accel_analog_core_test.c",
    "reversi_core_test.c",
    "hilo_core_test.c",
    "brain_notice_core_test.c",
    "dicepoker_core_test.c",
    "lock_gate_core_test.c",
    "link_proof_core_test.c",
    "timesrc_core_test.c",
    "hostfind_core_test.c",
    "captive_core_test.c",
    "setupqr_core_test.c",
    "setupstate_core_test.c",
    "portal_final_core_test.c",
    "prov_core_test.c",
    "prov_kit_core_test.c",
    "improv_core_test.c",
    "music_judge_core_test.c",
    "parts_core_test.c",
    "kit_core_test.c",
    "kitlayer_core_test.c",
    "kitmotion_core_test.c",
    "drift_core_test.c",
    "drift_registry_test.c",
    "otahandle_core_test.c",
    "kitface_core_test.c",
    "kitcompose_core_test.c",
    "kitfirst_core_test.c",
    "kitfallback_core_test.c",
    "facepurge_core_test.c",
    "rle16_core_test.c",
    "capture_core_test.c",
    "logring_core_test.c",
    "snap_core_test.c",
    "wifiscan_core_test.c",
    "seal_core_test.c",
    "image_kind_core_test.c",
    "game_sound_core_test.c",
    "lines_core_test.c",
    "ota_version_core_test.c",
    "qa_state_core_test.c",
    "hosted_core_test.c",
    "pantry_core_test.c",
    "assets_core_test.c",
    "mumble_render_core_test.c",
    "touch_core_test.c",
    "timers_core_test.c",
    "tailnet_travel_test.c",
    "music_core_test.c",
    "music_mood_test.c",
    "beat_test.c",
    "dance_cap_core_test.c",
    "mic3_core_test.c",
    "barge_core_test.c",
    "linkkey_core_test.c",
    "linkurl_core_test.c",
    "pairx_core_test.c",
    "updatefloor_core_test.c",
    "boottone_core_test.c",
    "grid_core_test.c",
    "grid_games2_test.c",
    "grid_anim_test.c",
    "grid_input_test.c",
    "core_guards_test.c",
    "power_core_test.c",
    "reconnect_core_test.c",
    "diag_core_test.c",
    "diag_bundle_test.c",
    "netpath_core_test.c",
    "reaction_core_test.c",
    "super_core_test.c",
    "ir_core_test.c",
    "dance_synth_test.c",
    "quiet_schedule_core_test.c",
    "servo_clock_core_test.c",
    "sounds_core_final_test.c",
    "earcon_core_test.c",
    "tailnet_core_final_test.c",
    "crash_core_test.c",
    "cover_core_test.c",
    "movesrc_core_test.c",
    "resetdiag_core_test.c",
]


@needs_cc
@pytest.mark.parametrize("name", PLAIN)
def test_core_test_passes_on_the_final_headers(name, tmp_path, tmp_path_factory):
    source = HERE / "firmware" / name
    if not source.exists():
        pytest.skip(f"{name} is not in host/tests/firmware")
    binary = tmp_path / name.replace(".c", "")
    build = subprocess.run(
        ["cc", "-std=gnu99", "-Wall", "-Wextra", "-Werror", f"-I{cores_dir(tmp_path_factory)}", str(source), "-o", str(binary), "-lm"],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr[-2000:]
    run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=120)
    assert run.returncode == 0, (run.stdout + run.stderr)[-2000:]
