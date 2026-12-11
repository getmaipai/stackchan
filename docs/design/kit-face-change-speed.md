# Kit face change: fast and never refused (patch SF260)

## What was slow
A pick of a kit face composed 39 whole frames before anything showed, one task at the idle priority, and refused any new pick while it ran
(`The robot is still composing the last face`). The older face was cleared at the start, so the built-in face showed for the whole wait.
Measured on the bench robot (build before SF260): 300 to 1,650 ms per frame, 46 s in all.

## What it does now
- The compose task runs at idle priority plus 3. On the bench robot a frame takes 250 to 730 ms (it is drawing work in PSRAM, so priority alone cannot make it
  faster), 12 to 14 s for all 39 frames.
- Order: neutral, speaking, listening, thinking, happy, muted, camera off, quiet, surprised, sleepy, error, blink, then the emotion frames.
- The new neutral replaces every older frame and the older layer view in one step on the display task (`swap_in_first`). It shows 1.1 s after the pick
  (`first_ms` in `self.character.status`). A frame that is not composed yet falls back to the new neutral, never to the older face.
- `self.character.set` is never refused for composing. The newest request replaces an older pending one, the running compose stops at its next frame boundary
  (also during the layer build), and the newest starts. Logic and tests: `maipai_kitcompose_core.h`, `host/tests/firmware/kitcompose_core_test.c`.
- Status adds `first_shown`, `first_ms` and `superseded`. The host treats `composing` with `first_shown: true` as shown (`faces.py`).

## Not covered
The muted, camera-off and quiet faces compose after the happy one, so for the first seconds after a pick those states show the neutral.
