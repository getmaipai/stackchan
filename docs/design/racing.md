# Racing

Rank 9 of `docs/plan/more-games.md`; input design in `docs/design/accelerometer-games.md`. Status: on branch `ux/tilt-games`, unproven (patch `firmware/patches/UX30-racing.patch` is not on ORDER; it waits for a bench plain-boot proof and for SF107, the analog tilt). Core, screen, goldens and tests are done here; the firmware track registers the game, reads the lean (`maipai_games_tilt_analog`), runs the 33 ms tick, plays the sounds and calls the game-over screen.

## How it plays

A road of three lanes seen from behind. The pale car at the bottom follows the roll of the unit continuously: a full lean puts it on the center of the outer lane, and it slides between lane centers at 6 px a tick at most (a third of the way to the lean each tick, so a small lean moves it too). The pitch is ignored. Amber cars come down the road, one at a time, never twice in the same lane in a row and always 200 px of road apart or more, so a two lane move fits between two of them. The road starts at 4 px a tick and speeds up with the distance to 10 px a tick (every 16 px of road is a meter). Touching a car ends the game on **Game over** with the distance in meters and the new-best mark (a score-only game, owner decision 33). A unit standing flat keeps the car in the middle lane and is hit within about 20 s (the longest in the test is 19 s).

## No sound needed

The core sets `rc_events` flags: passed, speedup, hit. The firmware track may map each to a tone from the tone table. Each also has a cue on the glass: the road's two edges flash for six ticks (pale white for a car passed, amber for a speed up, red-orange for the hit) and the car turns red-orange on the hit. Nothing in play depends on sound.

## The numbers (measured)

| What | Value |
|---|---|
| Flash (estimate: host `-Os` size of core and screen, scaled by the ratio measured for Balance and Maze on the unit's compiler) | 2.8 KB |
| State | 44 bytes, in PSRAM in the grid pattern |
| LVGL objects | 2 (the root and one draw object), with the grabber 3 |
| Dirty area per tick (the game's own rectangles) | mean 2,193 px (1.6 ms of flush), worst 7,922 px (5.8 ms) |
| Changed pixels outside the rectangles it invalidates | 0 over 900 frames |

The motion rule (at most 6,500 px on average and 16,000 px at worst) holds with room to spare. The road is flat rectangles: the lane dashes change only at their two ends (a strip as tall as the road moved, at most 10 rows), a car to dodge changes only its first and last rows, the player's car changes its own box, the road edges change only when a flash starts or stops, and the distance number only when the meters change. The core's own autopilot (it picks the lane with the most room that it can reach in time) lasted 150 s on all 20 courses, up to 2,401 m; standing still ended all 20.

## The screen

Deep blue backdrop, a pale blue road with two edges and two lines of dashes, amber cars, the pale white car (a body, four wheels, a rear window), and the distance chip at the left of the road (Distance and the meters, Distancia in Spanish), all in one draw callback. The chip text is 16 and 20 px. Frames: `host/tests/golden/screens/game-racing-*.png` (start, mid-run, a car beside the player's lane, Spanish, and the hit).

## Checks

`host/tests/firmware/racing_core_test.c`: flat holds the car in the middle lane, right and left slide it the right way, the pitch changes nothing, a full lean stops on the outer lane's center and a reading past full scale is clamped; the sideways speed never passes 6 px a tick, also when the lean flips end to end; the first car comes after about a second, cars are 200 px apart, never in the same lane twice in a row; the road speeds up with the distance and stops at 10 px a tick; a car that leaves the bottom scores a dodge with its event and cue, a car on the player's car ends the game, a car in another lane does not, and a finished game stays finished; the same seed gives the same course; the autopilot plays on and standing still ends; the dirty rectangles cover the car's old and new place, the cars' changed rows and every changed row of the dashes. The renderer repeats the last check on the pixels (`scripts/virtual-unit/games_cost.py`, the Racing row).
