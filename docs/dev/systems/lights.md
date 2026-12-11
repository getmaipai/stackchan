# Lights

System `lights`, layer 1 (Foundation). Owner: firmware track. State on StackChan: designed.

The ring shows state when the screen cannot. One writer for the 12 pixels, and a claim table so a lower claim never covers the privacy or listening cue.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_L1_FOUNDATION` |
| Loads | always |
| Memory and CPU budget | internal 1 KB, dma 0 KB, psram 0 KB, flash 10 KB, cpu 2% (cap) |
| Capabilities | light_ring |

Never:

- let a lower slot cover the privacy or listening cue
- blink faster than 3 Hz
- drive a pixel from outside this system

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| 12 pixel ring (`lights.ring`) | driver | built | `self.robot.set_led_colors` | none | `host/tests/test_stackchan_leds.py`, `host/tests/test_ui_lights_core.py` |
| Claim table (`lights.claims`) | service | designed | none | none | `host/tests/test_ui_lights.py` |
| Ring look service (`lights.host_service`) | adapter | built | none | none | `host/tests/test_stackchan_light_service.py`, `host/tests/test_stackchan_light_wiring.py` |
| Ring color renderer and indicator (`lights.host_renderer`) | adapter | built | none | none | `host/tests/test_stackchan_ring.py`, `host/tests/test_stackchan_ring_indicator.py` |

Design notes: `docs/design/foundation/ARCHITECTURE.md`, `docs/design/unit-ui-lights.md`.

