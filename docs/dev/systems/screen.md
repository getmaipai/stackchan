# Display and touch

System `screen`, layer 1 (Foundation). Owner: firmware track. State on StackChan: built.

The one task that draws. Draws covers and a still face itself, so setup, update and safe mode show with layer 4 off. Reports touch.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_L1_FOUNDATION` |
| Loads | always |
| Memory and CPU budget | internal 13 KB, dma 4 KB, psram 160 KB, flash 60 KB, cpu 15% (cap) |
| Capabilities | screen |

Never:

- let another task touch the screen bus or the UI library
- keep a bus transaction on a stack that returns first
- hold a second full-screen buffer

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Screen task, bus and draw buffer (`screen.owner`) | driver | built | `self.screen.get_level` | none | `host/tests/test_stackchan_screen_wake.py`, `host/tests/test_stackchan_brightness.py`, `host/tests/test_screen_audit.py` |
| Raw touch points (`screen.touch`) | driver | built | `self.screen.bench_touch` | `touch_down`, `touch_up`, `touch_path` | `host/tests/test_touch_wiring.py`, `host/tests/test_touch_hint.py` |
| Covers: boot, adoption, update, notice (`screen.covers`) | service | built | `self.system.show_cover` | none | `host/tests/test_boot_ui.py` |
| Banner row (`screen.banner`) | service | built | none | none | `host/tests/test_banner_preview_parity.py`, `host/tests/test_vu_tools_banner_screen.py` |
| Degraded part line on the robot screen (`screen.degraded_notice`) | adapter | built | none | none | `host/tests/test_degraded_banner.py` |
| Body-neutral display router (`screen.router`) | service | built | none | none | `host/tests/test_display_router.py` |
| Fonts, palette and type ladder (`screen.fonts`) | asset | built | none | none | `host/tests/test_text_font_glyph_coverage.py` |
| Dev screen capture (`screen.capture`) | service | built | `self.screen.capture_begin`, `self.screen.capture_piece`, `self.screen.capture_end` | none | `host/tests/test_screen_capture.py`, `host/tests/test_dev_capture_off_in_release.py` |
| Dev frame recorder (`screen.record`) | service | built | `self.screen.record_begin`, `self.screen.record_piece`, `self.screen.record_end`, `self.screen.record_status` | none | `host/tests/test_screen_record.py` |

Design notes: `docs/design/foundation/ARCHITECTURE.md`, `docs/design/screen-style.md`.

