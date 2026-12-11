"""SF203 wires visible failure sources to the kit error frame."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
PATCH = ROOT / "firmware/patches/SF203-kit-error-source.patch"


def test_error_mapping_and_setter_are_wired_from_the_display():
    patch = PATCH.read_text()
    added = "\n".join(line[1:] for line in patch.splitlines() if line.startswith("+") and not line.startswith("+++"))
    assert "mkf_error_from_state(int device_state, int net_lost_ms, int host_lost_ms)" in added
    assert "mkf_error_from_state(state, net_lost_ms, host_lost_ms)" in added
    assert "maipai_kitface_set_error(" in added
    assert "mkf_error_from_state" in added
    assert "activation_error_status" in added
    assert "Lang::Strings::ERROR" in added
    assert not re.search(r"xTaskCreate(?:PinnedToCore)?WithCaps[\s\S]{0,1200}maipai_kitface_set_error\s*\(", added)


def test_error_source_table_is_in_c_core_suite():
    test = (ROOT / "host/tests/firmware/kitface_core_test.c").read_text()
    assert "error_cases[]" in test
    assert "mkf_error_from_state(" in test
