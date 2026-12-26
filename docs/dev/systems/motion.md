# Motion

System `motion`, layer 3 (Body). Owner: firmware track. State on StackChan: reserved.

The one door to anything that moves.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_L3_BODY` |
| Loads | always |
| Memory and CPU budget | internal 4 KB, dma 0 KB, psram 0 KB, flash 50 KB, cpu 5% (cap) |
| Capabilities | head_pan_tilt |

Never:

- let a file outside its folder write a servo
- mix two sources in one step
- pass a tilt outside the safe range

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Gates and arbiter (`motion.arbiter`) | service | designed | `self.robot.set_head_angles`, `self.motion.status`, `self.bench.door_test` | `motion_refused` | `host/tests/test_motion_state.py`, `host/tests/test_motion_state_hold.py` |
| Limiter (`motion.limiter`) | service | built | `self.motion.set` | none | `host/tests/test_motion_limit_usb_env.py`, `host/tests/test_motion_state_carry.py` |
| Servo driver and clock (`motion.servo`) | driver | built | `self.robot.get_head_angles`, `self.bench.head_read`, `self.bench.servo_rate`, `self.bench.set_head` | none | `host/tests/test_stackchan_no_motion_kit.py` |
| Second actuator slot (`motion.actuator2`) | driver | reserved | none | none | none yet |

Design notes: `docs/design/foundation/10-movement-system.md`.

