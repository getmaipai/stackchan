# Kit poses: the faces the robot can show

The robot's face is the assembled kit character and nothing else (plan SF181). Every character draws the same twelve frames. A frame is a choice of one pose on each shelf; a part holds up to 16 poses and a missing pose falls back to pose 0 (neutral), so a half-made part never shows a blank.

## The twelve frames
| # | Frame | When it shows |
|---|---|---|
| 0 | neutral | idle |
| 1 | happy | a happy emotion, a joke, a pat |
| 2 | thinking | the robot is working on an answer |
| 3 | surprised | a surprise, a shake |
| 4 | sleepy | tired, night, low battery |
| 5 | speaking | while the robot talks |
| 6 | listening | while it listens |
| 7 | muted | mute is on |
| 8 | camera_off | the camera switch is off |
| 9 | quiet | full quiet is on |
| 10 | error | something failed |
| 11 | blink | a blink (the eyes closed, everything else as neutral) |

The robot numbers its frames in this order: neutral 0, happy 1, thinking 2, sleepy 3, speaking 4, listening 5, surprised 6, muted 7, camera_off 8, quiet 9, error 10, blink 11. The table above keeps the order of the playground. Each frame is found by its name, and a host test (`test_kit_frame_rows.py`) checks that the robot's row for every name equals the row below.

## Pose numbers on each shelf
Poses 0 to 4 are the five states the kit already ships (neutral, happy, thinking, surprised, sleepy) on every shelf; the mood offsets of hats and tops live in those poses. New poses:
| Shelf | 5 | 6 | 7 | 12 |
|---|---|---|---|---|
| eyes | closed (blink, camera off) | wide (listening) | worried (error) | |
| brows | (none, uses 0) | raised for listening (uses pose 3) | sad (muted) | |
| mouth | flat (muted, error) | speaking (open, mid) | | small (listening) |
| props | quiet bars | error mark | | |
Other shelves use pose 0 in the new frames.

## Pose per shelf for each frame (eyes / brows / mouth / props, others 0 unless the state says so)
neutral 0/0/0/0; happy 1 on every shelf; thinking 2 on every shelf; surprised 3 on every shelf; sleepy 4 on every shelf; speaking 0/0/6/0; listening 6/3/12/0; muted 0/7/5/0; camera_off 5/0/0/0; quiet 4/4/4/5 (eyes, brows, mouth sleepy, props quiet bars); error 7/2/5/6; blink 5/0/0/0.

## Big eyes
The default face draws the old Big eyes look on the same twelve frames. Where a shared pose serves two frames, the old face wins for the frame it showed:
- listening has no change from neutral (the old face showed none): eyes pose 6 draws the neutral eyes and mouth pose 12 the neutral mouth, so the listening frame equals the neutral one.
- muted shows the neutral eyes and the flat 32 by 5 mouth bar; camera off and blink share the closed arcs (width 63, 9 px line); quiet is the sleepy half-lid eyes (the old face showed the sleeping arcs) with the shared pause bars.
- speaking uses mouth pose 6 (a 35 by 18 pill, the old 50 percent level); pose 13 is the 38 by 25 open pill and pose 14 the round dot of the surprised face. Pose 12 is the neutral smile, so the small speech level looks closed.
- error is the worried eyes, the flat mouth bar and the shared alert mark.
- brows are drawn by the eye poses 2, 3, 13 and 14, the frowns by the eye poses 13 (red) and 14 (blue); brows pose 6, 7 and mouth pose 15 stay empty on this face.

## Rules
1. Part ids never move or get reused (the playground's id test). New poses are appended to a part's pose list, in the order above; a part without them keeps working (pose 0).
2. A frame is composed once per recipe (about 0.5 s each on the unit, neutral first, the rest in the background) and kept in PSRAM (153,600 bytes each, 1.84 MB for twelve).
3. Blink and gaze later move to an eye layer; the blink frame is the interim.
4. The base kit in the app image carries all twelve for its default character.
