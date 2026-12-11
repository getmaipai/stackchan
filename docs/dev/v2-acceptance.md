# Judging the robot's V2 animation by script

The check compares robot captures with the playground's V2 frame for the same look, pose and part offsets, so the first firmware animation build can be accepted or rejected without looking at it. It takes about a second per frame.

## What you need

- Robot captures, 320 by 240 PNG files (`self.screen.capture`), one per sampled moment.
- A sequence file naming, for each capture, the frame the robot was showing and where each part was:

```json
{"recipe": "atlas",
 "frames": [{"capture": "f001.png", "frame": "neutral",
             "offsets": {"eyeL": {"dx": 3, "dy": -1, "sx": 1.0, "sy": 0.6}, "mouth": {"dx": 2, "dy": 1}}}]}
```

`frame` is a firmware frame name (neutral, listening, thinking, sleepy, speaking, muted, quiet and so on). You can give `poses` (14 numbers), an `emotion` or a palette `variant` instead. A part that is not listed is not moved.

## Run it

```bash
python3 scripts/virtual-unit/v2_accept.py --sequence seq.json --captures DIR
```

Each frame is composed from the part layers (the pictures the playground animates, cut from the firmware parts core) and compared with the capture inside each part's box, where the part is and where it was. The check passes when, for every part, the share of pixels that differ by more than 24 in any channel stays under 3 percent, and the whole picture stays under 1.5 percent. `--tolerance` and `--background` change the limits. A frame can carry its own `tolerances` per part.

It prints one line per frame with the worst part, then the count of frames that pass. The exit code is 0 when all pass, 1 when one fails, and 2 when it cannot run (for example the renderer is not built or a capture is missing); the message says what to do.

`--self-test` composes a frame, checks it against the plain picture, and checks that a part moved by 7 pixels is caught.

## Limits

Rotation is not compared (the robot has no part rotation yet). A frame captured while a part is moving needs the offsets the firmware reports at that instant, or the check will blame the part for the difference.
