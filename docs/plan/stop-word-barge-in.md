# Stop while the robot talks (backlog)

Status: backlog, owner decision 2026-12-07. Bug: getmaipai/stackchan-work#1. Not started.

## What we know
Live test, 2026-12-07: saying "Stop." two seconds into a reply stopped the robot 0 of 3 times (the reply ran about 16 s each time). The host code, the stop-word model and the "Stop words" setting are in and working. The cause is the audio the robot sends while it speaks: its echo-cancellation reference channel is empty (`ref` about 1, `out` about equal to `mic`), so the uplink is the robot's own voice, boosted to rms 0.5 with about 14% of samples clipped. A spoken "Stop." is not audible in it.

## Options (pick one)
1. **Fix the unit's reference path (firmware).** Give the echo canceller the real playback signal while the unit speaks, then the uplink holds the person's voice. Needs a firmware patch, the memory gate, one flash under the robot lease, and the owner's go. Best fix: it also helps wake-word and follow-up hearing during playback.
2. **A stop word on the robot itself.** An on-device command word next to the two-hit wake barge-in. Needs a flash and a memory check (the wake detector is one at a time).
3. **A host-side canceller.** The host knows the reply audio it sends; subtract it from the uplink before spotting. No flash, but a new signal-processing piece, delay alignment, and a real-speaker test.

## Until then
Saying "Hi, Stack Chan" twice quickly still interrupts the robot (the older on-robot barge-in). The stop-word diagnostics (per-reply summary line, debug clips, `scripts/stop-replay.py`) are landed and stay on.

## Done when
`LIVE STOP RESULT: 3 of 3` twice in `docs/design/stop-words.md`, from a live run with the robot speaking at normal volume, and issue #1 closed.
