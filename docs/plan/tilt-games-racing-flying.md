# Tilt games: Racing and Flying

Playground track, 2026-11-19. The owner asked about the motion games. Both are built as header-only cores with one draw callback each, steered by the analog lean (SF107), on branch `ux/tilt-games` (patches `UX30-racing.patch` and `UX31-flying.patch`, not on ORDER; commit db37f456, also on `land-playground-16`). Nothing here has run on a unit, and nothing lands on ORDER until the firmware track's combined resource proof says there is headroom.

## Verdict

| Game | Verdict | Why |
|---|---|---|
| Racing | **REBUILD** (the Balance and Maze files are the pattern and the test; new text for the game) | fits the motion rule with room: mean 2,193 px, worst 7,922 px against 6,500 and 16,000 |
| Flying | **REBUILD** (same) | fits: mean 3,876 px, worst 7,312 px |
| Both | neither is forbidden by the budget | the earlier sketch (5,079 and 6,422 px mean) was pessimistic: the thin-strip drawing of dashes and rings measures lower |

## What was built

- **Racing** (`docs/design/racing.md`): three lanes seen from behind, the pale car follows the roll continuously (6 px a tick at most), amber cars to dodge come down and speed up with distance; touching one ends the game with the distance. A flat road made of rectangles: the dashes change only at their ends.
- **Flying** (`docs/design/flying.md`): the plane moves in x with the roll and in y with the pitch (forward lean moves it up, as in Balance); amber rings grow toward you from a point, at most three at once; pass through a ring's hole for a point, miss three and the game ends with the rings.
- **Silent-capable** (owner rule): each core only sets event flags (passed, speedup, hit; ring, miss, hit). Every event also has a cue on the glass (the road edges flash, the ring pulses, the plane turns red-orange), so nothing in play needs sound. The firmware track may map the flags to the tone table.
- **Games never move the head:** no head call anywhere in either core or screen.
- **Palette:** the Tilt family of `docs/design/games-look.md`: deep blue backdrop, pale blue surface, pale white for the player, amber for the unit's things and the goal.
- **No bitmaps:** rectangles, discs and rings only. Cards for the Games wall exist already (patch UX32).

## Measured on the renderer

| What | Racing | Flying |
|---|---|---|
| Dirty pixels per tick (the game's own rectangles), mean | 2,193 (1.6 ms) | 3,876 (2.8 ms) |
| Worst frame | 7,922 px (5.8 ms) | 7,312 px (5.4 ms) |
| Motion rule (6,500 mean, 16,000 worst) | met | met |
| Changed pixels outside the rectangles, 901 frames | 0 | 0 |
| Autopilot, 20 seeds, 150 s each | 20 of 20 survive, up to 2,401 m | 20 of 20 survive, up to 146 rings |
| Standing still (no lean), 20 seeds | 20 of 20 end, longest 19 s | 20 of 20 end, longest 12 s |
| State | 44 bytes in PSRAM (grid pattern) | 56 bytes |
| LVGL objects | 2 (3 with the grabber) | 2 (3) |
| Flash | about 2.8 KB (estimate) | about 3.5 KB (estimate) |

Milliseconds use 0.733 ms per 1,000 pixels (draw and flush through LVGL, bench b85).

## Against the budget

The firmware track's `docs/dev/resource-budget.md` does not exist yet, so the budget is the measured gate numbers of `docs/dev/gate-numbers.md` (bench b68): internal RAM free median 86,000 B against a gate of 40,000 B (46,000 B headroom), lowest 39,800 B against 24,000 B (15,800 B headroom), PSRAM about 1.8 MB headroom. Each game on screen adds about 6 LVGL objects' worth of internal RAM at most (two objects of 48 B plus their styles; well under 1 KB), 44 to 56 B of state in PSRAM and 2.8 to 3.5 KB of flash. That is under 7 percent of the internal headroom for the pair and about 0.003 percent of the PSRAM headroom, one game at a time. Tailscale and the other features are not in those gate numbers: the combined proof must be re-run with them on before this counts as fitting.

## What is not proven

- **Flash** is an estimate (host `-Os` size scaled by the ratio measured for Balance and Maze on the unit's compiler: 3,581 and 3,497 B on the host against 2.5 and 2.7 KB on the unit); measure with the unit's compiler.
- **Feel:** whether a forward lean moving the plane up feels right, and the steering speed of Racing, are bench questions.
- **Frame time on the unit:** the pixel numbers are exact for the renderer; the milliseconds are the bench constant times pixels.
- **Not wired:** registering the games, the tilt reading, the 33 ms tick, sounds, the best score and the game-over call belong to the firmware track.
- **Look:** both are flat, simple shapes. Racing is a top-down road, not a pseudo-3D view; the pseudo-3D road is the arcade-engine spike's showpiece (`docs/plan/arcade-engine-spike.md`), which needs a bench step first.
- The goldens are dropped by the gate while the patches are off ORDER; draw them with `MAIPAI_SCENARIO_PATCHES="UX30-racing.patch UX31-flying.patch"`.
