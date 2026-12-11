# Results of 2026-11-25: touch ends a dance, build 12526

## The robot stayed dancing on a tap (build 12524)

The owner tapped the head and said "stop" during a dance and the dance went on. The lab host log showed no touch event at all after the dance began. The wake word and the speech path were fine: on the earlier run the same afternoon the wake word ended a dance (log: "dance ended (turn)").

Cause: the dance on the unit never looked at touch. A head touch reached anything only as a strip press (two samples at reading 2 or more), pushed to the host's queue, then read by the host's poll and its phantom filter. A tap while the screen was bright pushed nothing; the only touch event the glass pushed came from waking a dimmed screen (patch W01). The host's stop-on-touch could only act on an event that never came.

Fix, patch DS03 (`firmware/patches/DS03-touch-ends-a-dance.patch`, host side in `dance.py`):

- One strip sample at reading 2 or more, or a finger down on the glass, calls `maipai_dance_touch_stop` while a dance runs (session ladder, beat dance step or keyframe dance).
- The stop runs from a one-shot timer, so the glass hook, which runs inside the screen's input read, never takes the screen lock.
- The unit then queues one `head_touch` event with `strong`, `tap` and `dance_stop`. The host ends its own dance on it even inside the one second start grace, and its ladder does not start the unit again.
- A weak reading (1) never ends a dance: that is the strip's phantom noise.
- Echo cancellation is unchanged.

Tests: `host/tests/firmware/dance_touch_core_test.c` (the rules), `host/tests/test_dance_touch_stop.py` (the patch's hooks and the host's handling of `dance_stop`).

## Build 12526

Flashed over the air on 2026-11-25 with the T06 battery light, MS01, RR01, DS02 (nod inside the pitch range), L01R (wake with echo cancellation always on) and DS03. `self.diag.run` after the flash: `mem.internal` ok, largest free block 28,672 B (line 24,576 B); `ota.image` ok, release image; `boot.reset` ok, software restart from the update.

## Not proven

- Tap-to-stop on the real robot: tested by unit tests only. The owner's tap and a glass touch during a dance are the proof.
- Whether one firm strip sample is too sensitive while the servos move: a dance that ends by itself with nobody touching it is the sign (log line "a touch (strip) ends the dance" on the unit, "dance ended (touch)" on the host).
- The spoken "stop" without the wake word: the host's spoken stop phrases need a listen, and the robot does not listen during a dance unless the wake word is said first.
- The 12 hour soak on build 12526 is running; the judge is 0 boots, 0 panics, `wake_selftest` alive and `wake_seen` continuing. Its result does not gate this landing.
