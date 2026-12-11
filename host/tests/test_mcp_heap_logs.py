from pathlib import Path
import re


def test_mcp_heap_registration_logs():
    root = Path(__file__).resolve().parents[2]
    patch = (root / "firmware/patches/SF179-log-heap-around-tool-registrations.patch").read_text()
    calls = re.findall(r'^\+\s*log_mcp_heap\("([^"]+)"\);', patch, re.MULTILINE)
    assert calls == ["start", "picface tools", "kit tools", "capture tools", "all tools"]
    helper = patch[patch.index("+static void log_mcp_heap"):]
    for name in ("heap_caps_get_free_size", "heap_caps_get_minimum_free_size", "heap_caps_get_largest_free_block"):
        assert name in helper
