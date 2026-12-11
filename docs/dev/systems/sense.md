# Body sense

System `sense`, layer 3 (Body). Owner: firmware track. State on StackChan: reserved.

Reads the IMU and the head touch and says what happened to the body: tilted, lifted, carried, shaken, touched. It reports; others decide the reaction.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_L3_BODY` |
| Loads | always |
| Memory and CPU budget | internal 4 KB, dma 0 KB, psram 8 KB, flash 30 KB, cpu 3% (cap) |
| Capabilities | imu, head_touch |

Never:

- decide a reaction (subscribers do)
- use the compass for heading
- hand out a reading without its age and the head pose at capture

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| IMU reader and shake (`sense.imu`) | driver | built | none | `shake` | `host/tests/test_firmware_c_cores_final.py` |
| Orientation band (`sense.orient`) | service | built | `self.motion.calibrate_level` | `orientation` | `host/tests/test_stackchan_orientation.py` |
| Pickup, carried and set-down (`sense.pickup`) | service | built | none | `lifted`, `carried`, `set_down` | `host/tests/test_pickup_events_host.py`, `host/tests/test_motion_state_carry.py` |
| Head touch reader and filter (`sense.head_touch`) | driver | built | none | `head_touch` | `host/tests/test_stackchan_head_touch_filter.py`, `host/tests/test_touch_wiring.py` |
| Double knock from the IMU (`sense.knock`) | adapter | designed | none | none | `host/tests/test_knock.py` |
| Extra sensor source slot (`sense.source2`) | driver | reserved | none | none | none yet |

Design notes: `docs/design/foundation/ARCHITECTURE.md`, `docs/design/accelerometer-games.md`.

