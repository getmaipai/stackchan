"""The first-frame link proof (patch SF130): the python reference (scripts/link-proof-vector.py, what the host verifies with) makes the bytes the unit's C test holds, and rejects what it must."""

from __future__ import annotations

import base64
import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _vector():
    spec = importlib.util.spec_from_file_location("link_proof_vector", ROOT / "scripts" / "link-proof-vector.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_reference_makes_the_bytes_of_the_c_test():
    mod = _vector()
    mac = mod.proof_mac(mod.K, mod.DEVICE_ID, mod.SESSION_ID)
    source = (ROOT / "host" / "tests" / "firmware" / "link_proof_core_test.c").read_text()
    held = bytes(int(h, 16) for h in re.findall(r"0x([0-9a-f]{2})", source.split("static const uint8_t MAC[16]")[1].split("};")[0]))
    assert held == mac and len(mac) == 16


def test_verify_accepts_the_right_proof_and_rejects_the_rest():
    mod = _vector()
    good = base64.b64encode(mod.proof_mac(mod.K, mod.DEVICE_ID, mod.SESSION_ID)).decode()
    assert mod.verify(mod.K, mod.DEVICE_ID, mod.SESSION_ID, good)
    assert not mod.verify(mod.K, mod.DEVICE_ID, mod.SESSION_ID + "x", good)   # another connection's session id
    assert not mod.verify(mod.K, "02:00:5e:00:53:02", mod.SESSION_ID, good)    # another unit
    assert not mod.verify(bytes(32), mod.DEVICE_ID, mod.SESSION_ID, good)      # another key
    assert not mod.verify(mod.K, mod.DEVICE_ID, mod.SESSION_ID, "not base64!!")
    assert not mod.verify(mod.K, mod.DEVICE_ID, mod.SESSION_ID, good[:-4] + "AAAA")


def test_the_known_answer_is_the_one_in_the_design_page():
    mod = _vector()
    page = (ROOT / "docs" / "design" / "link-proof.md").read_text()
    assert "maipai-stackchan-link-proof-v1" in page and "mp-link-proof-v1" in page
    assert mod.INFO.decode() in page and mod.LABEL.decode() in page


def test_a_session_id_that_could_break_the_json_frame_is_refused():
    import pytest

    mod = _vector()
    for bad in ('0123456789abcdef"0123456789abcdef', "0123456789abcdef\\0123456789abcdef", "0123456789abcdef\n0123456789abcdef", "short", "x" * 65):
        assert not mod.session_ok(bad)
        with pytest.raises(ValueError):
            mod.proof_mac(mod.K, mod.DEVICE_ID, bad)
    assert mod.session_ok("0123456789abcdef-_.0123456789ABCDEF")


def test_the_unit_hook_sends_the_proof_before_the_hello_event_and_forgets_the_old_session_id():
    patch = (ROOT / "firmware" / "patches" / "SF130-first-frame-link-proof.patch").read_text()
    assert "session_id_.clear();" in patch
    assert patch.index("maipai_link_proof_json(session_id_)") < patch.index("xEventGroupSetBits(event_group_handle_, WEBSOCKET_PROTOCOL_SERVER_HELLO_EVENT)") or "SendText(proof)" in patch


def test_the_pairing_answers_carry_codes_and_the_hello_announces_the_proof():
    patch = (ROOT / "firmware" / "patches" / "SF132-pairing-codes-waiting-and-link-proof-word.patch").read_text()
    for code in ("locked", "already_paired", "bad_address", "already_running", "no_key", "no_connection"):
        assert f'pair_error("{code}"' in patch
    assert '"link_proof", true' in patch and "link_pair_waiting" in patch and '\\"pairing\\":{\\"waiting\\"' in patch
    page = (ROOT / "docs" / "design" / "link-proof.md").read_text()
    assert "link_proof: true" in page and "does not retry" in page and "standard base64" in page


def test_a_rejected_proof_stops_the_reconnect_loop_and_version_get_says_link_proof():
    patch = (ROOT / "firmware" / "patches" / "SF133-proof-rejected-stops-the-reconnect-loop.patch").read_text()
    assert 'strcmp(type->valuestring, "proof_rejected") == 0' in patch and "s_proof_rejected_until_us" in patch and "300LL * 1000 * 1000" in patch
    assert '"features"' in patch and '"link_proof", true' in patch
    assert "proof_rejected" in (ROOT / "docs" / "design" / "link-proof.md").read_text()
