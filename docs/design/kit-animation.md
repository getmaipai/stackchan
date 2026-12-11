# Kit animation: what moves, how it is drawn, who owns it

The kit face must at least match what the stock avatar did (blink, lip sync, gaze, emotion, thinking, listening, privacy looks) and then go beyond it. Order of delivery, set by the owner: BLINK first, then the speaking mouth, then gaze. Measured constants: a flush costs about 0.733 ms per 1,000 pixels (a full 320 by 240 frame about 56 ms, a 100 by 70 box about 5 ms); a composed face costs about 0.5 s to draw from shapes, so no shape drawing happens while the face animates.

## Three tiers
1. Frame switch (today): the whole face is replaced by another stored frame (expression, listening, thinking, privacy). Cost: decode about 2 ms plus a full flush, so about 15 per second at most. Used for state changes.
2. Region copy (the animation tier): frames that differ from neutral only in a small box (the eyes, the brows, the mouth) are stored whole; at compose time the unit measures each frame's differing rectangle against neutral (a "dirty box") and an animation step copies only that box into the display buffer and invalidates only that box. Cost: row-wise decode of a box (0.2 to 0.5 ms) plus a box flush (3 to 8 ms), so 30 to 60 steps per second. Blink, lip sync and brow moves are tier 2.
3. Layer moves (later): an eye layer with transparency drawn over a base without eyes, moved by a few pixels for gaze and saccades. Needs the base-without-eyes frame and eye sprites with an alpha bit; cost about 1 ms plus a box flush per step.

## Storage (the PSRAM gate holds)
Frames are stored run-length compressed row by row with a row offset table (flat color art compresses well: expected 5 to 15 KB per frame, about 0.1 to 0.2 MB for 16 frames); the display keeps one raw 153,600 byte buffer that tier 2 edits in place, plus one spare for a whole-frame switch. Total about 0.45 MB, below the old five raw frames (0.77 MB).

## What animates
| Thing | How | Assets per character | Owner of the timing |
|---|---|---|---|
| Blink | eyes pose 11 (closed) and a half-lid pose (eyes 12, new); close 80 ms, hold 60 ms, open 100 ms; every 2 to 6 s at random, 15% double blink | eyes pose 12 | unit, local |
| Speaking mouth | mouth levels from the loudness of the voice being played: closed (0), small, mid (pose 6), wide, round; level steps at 40 to 60 ms | mouth poses 12, 13, 14 (small, wide, round) | unit, local (the playback level), host only says speaking or not |
| Brows | raise and furrow as poses per emotion; a half-raise pose for transitions; left and right independent needs the pair split into two parts (later) | brows pose 5 (half raise) | host picks the emotion, unit draws |
| Gaze, saccades, follow the face | tier 3: eye layer offset up to 6 px; a saccade every 1.5 to 4 s in two 60 ms steps; follow-the-face from the camera's face position when vision is on | an eye-less base frame and alpha eye sprites | unit, local; the host may set a target (self.face.gaze x, y) |
| Emotion transitions | an optional 150 to 300 ms blend between two frames (about 15 ms of CPU per step and a full flush each, about 4 steps) | none | unit |
| Reactions | tap = surprised 0.4 s, shake = surprised, pet = happy 1.5 s: pose requests with a timer and a priority below privacy and error | none | unit, local |
| Idle motion | breathing and head sway are the servos (no screen cost); no whole-image bob (a full flush per step is too dear) | none | unit |
| Thinking, listening, speaking, privacy | frames 2, 5, 4 and 7 to 9 (kit-poses.md) | as in kit-poses.md | host sends the state, unit chooses the frame |
Pupil dilation and lid droop beyond the sleepy poses are not planned for the first version.

## Pack size cost
Three new eye or mouth poses plus a half-raise brow pose add about 1 to 2 KB per part that has them; for the whole kit under 10 KB.

## Slices and hours (Codex Luna per slice)
A1 compressed frames with row offsets, the raw display buffer and the dirty boxes (S1c): 6 h. A2 blink (the timing core exists in maipai_kitface_core.h; region copy, half-lid, double blink): 8 h. A3 the speaking mouth from the playback level (a level meter on the decoded audio, four levels, region copy): 8 h. A4 emotion blend: 4 h. A5 gaze and saccades with the eye layer and the face-follow input: 14 h. A6 reactions as pose requests: 4 h. First animated demo on the robot: blink plus the speaking mouth, about 22 h with A1.
