# Flying

Rank 10 of `docs/plan/more-games.md`; input design in `docs/design/accelerometer-games.md`. Status: on branch `ux/tilt-games`, unproven (patch `firmware/patches/UX31-flying.patch` is not on ORDER; it waits for a bench plain-boot proof and for SF107, the analog tilt). Core, screen, goldens and tests are done here; the firmware track registers the game, reads the lean (`maipai_games_tilt_analog`), runs the 33 ms tick, plays the sounds and calls the game-over screen.

## How it plays

A small pale plane flies toward amber square rings that grow from a vanishing point in the middle of the glass. The plane follows the lean continuously: roll moves it right and left (a full lean is 120 px), a forward lean moves it up the glass (a full lean is 65 px, as forward rolls the ball up in Balance), at 6 px a tick on each axis at most. A ring grows slowly at first and fast at the end, and is full size after about 3 s; three are on the glass at once at most. When a ring is full size and the plane's center is within 28 px of the ring's center, the ring scores. A ring with the plane outside costs one of three chances; the third miss ends the game on **Game over** with the rings and the new-best mark (a score-only game, owner decision 33). The first ring comes after four ticks, then one every 1.2 s, down to one a second after 12 rings; the next ring is never more than 130 px sideways from the last, so the plane can get there. A unit standing flat keeps the plane in the middle and ends within about 12 s (the longest in the test is 12 s, with 6 rings at most).

## No sound needed

The core sets `fy_events` flags: ring, miss, hit (the third miss sets miss and hit). The firmware track may map each to a tone. Each also has a cue on the glass for six ticks: a scored ring pulses pale white and grows a little, a missed ring turns dim and its chance goes out (the pip shows amber while the cue plays), and the hit turns the plane red-orange. Nothing in play depends on sound.

## The numbers (measured)

| What | Value |
|---|---|
| Flash (estimate: host `-Os` size of core and screen, scaled by the ratio measured for Balance and Maze on the unit's compiler) | 3.5 KB |
| State | 56 bytes, in PSRAM in the grid pattern |
| LVGL objects | 2 (the root and one draw object), with the grabber 3 |
| Dirty area per tick (the game's own rectangles) | mean 3,876 px (2.8 ms of flush), worst 7,312 px (5.4 ms) |
| Changed pixels outside the rectangles it invalidates | 0 over 900 frames |

The motion rule (at most 6,500 px on average and 16,000 px at worst) holds. A ring is four thin rim strips (the rim is 2 to 6 px thick), so a growing ring changes a band round each strip and never a box; only the plane's box and a ring's strips are invalidated. The core's own autopilot (it flies to the ring that will be full size first) lasted 150 s on all 20 courses, up to 146 rings; standing still ended all 20.

## The screen

Dark blue sky over a lighter flat ground band, amber rings (far ones first, so a near ring is drawn over a far one), the pale white plane (wings, fuselage, tail and fin) drawn last, the rings chip at the bottom left (Rings and the number, Anillos in Spanish) and the three chances as pips at the bottom right, all in one draw callback. The chip text is 16 and 20 px. Frames: `host/tests/golden/screens/game-flying-*.png` (start, mid-run, a scored ring pulsing, Spanish, and the hit).

## Checks

`host/tests/firmware/flying_core_test.c`: flat holds the plane, right, left, forward and back move it the right way, a small lean moves it and a reading past full scale is clamped; the speed never passes 6 px a tick on either axis; the first ring comes after about four ticks, three are on the glass at most, each grows every tick from the vanishing point to full size; a ring with the plane in its hole scores with its event and cue and goes after the cue, a miss costs a chance, the third ends the game and a finished game stays finished; the hole's edge counts and one px past it does not; the same seed gives the same course; the autopilot plays on and standing still ends; the dirty rectangles cover the plane's old and new place and every ring strip that changed. The renderer checks the pixels (`scripts/virtual-unit/games_cost.py`, the Flying row).
