"""The shipped firmware kind keeps the corruption checks that name the owner of a bad block (patch Z04), and a crash dump stays until the host acks it."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NOFONT = (ROOT / "firmware" / "configs" / "sdkconfig.nofont.defaults").read_text()
Z04 = (ROOT / "firmware" / "patches" / "Z04-core-dump-kept-until-the-host-acks.patch").read_text()


def test_shipped_kind_has_no_heap_poisoning_and_keeps_the_stack_watchpoint():
    """Poisoning costs about 8 bytes per live block: the shipped kind must keep the 24,576 byte largest-block line without it."""
    lines = {line.strip() for line in NOFONT.splitlines() if not line.lstrip().startswith("#")}
    assert not any(line.startswith("CONFIG_HEAP_POISONING_") and line != "CONFIG_HEAP_POISONING_DISABLED=y" for line in lines)
    assert "CONFIG_FREERTOS_WATCHPOINT_END_OF_STACK=y" in lines


def test_the_debug_kind_has_the_poisoning():
    debug = (ROOT / "firmware" / "configs" / "sdkconfig.devdebug.defaults").read_text()
    assert "CONFIG_HEAP_POISONING_COMPREHENSIVE=y" in debug


def test_the_dump_is_no_longer_erased_at_boot_and_the_ack_tool_exists():
    assert "-        esp_core_dump_image_erase();" in Z04
    assert "self.system.crash_ack" in Z04
    app = (ROOT / "host" / "maipai_body" / "app.py").read_text()
    assert "self.system.crash_ack" in app
