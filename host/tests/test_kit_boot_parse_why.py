"""SF225: mk_parse_recipe writes its reason through the last pointer, so no caller may pass nullptr (SF213 did and panicked at boot)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "host/tests/firmware"


def test_no_caller_in_the_patches_passes_a_null_reason_pointer():
    for patch in sorted((ROOT / "firmware/patches").glob("*.patch")):
        added = "\n".join(l[1:] for l in patch.read_text().splitlines() if l.startswith("+") and not l.startswith("+++"))
        assert "mk_parse_recipe(ids.c_str(), pal.c_str(), recipe, nullptr)" not in added or patch.name.startswith("SF213"), patch.name
    fix = (ROOT / "firmware/patches/SF225-kit-boot-parse-null-why.patch").read_text()
    assert "&why) != 0) return false;" in fix and "const char* why" in fix


def test_the_core_accepts_a_null_reason_pointer_and_dev_restart_tool_is_gated():
    p = (ROOT / "firmware/patches/SF226-restart-tool-and-null-safe-parse.patch").read_text()
    assert "if (why == NULL) why = &why_sink;" in p
    assert 'mcp.AddTool("self.system.restart"' in p and "maipai_remote_gate(" in p and "kDeviceStateIdle" in p
