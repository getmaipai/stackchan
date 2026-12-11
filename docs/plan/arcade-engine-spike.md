# Arcade engine spike: verdict

Playground track, 2026-11-19. Question from the owner: can a few games reach showpiece quality (smooth scrolling, sprites, particles, even a first-person view) if it costs little memory? This page answers in numbers. The tables, with every assumption marked, are in `docs/plan/arcade-engine-spike-data.md`; the prototypes are in `scripts/arcade-spike/` (original code and art only, drawn from functions; build with `bash scripts/arcade-spike/build.sh`). Nothing here has run on a unit.

## Answer in one paragraph

A direct-framebuffer engine that draws in strips and sends them by DMA is **worth one bench step, not a build yet**. By the model the panel wire is the only limit: a full 320 by 240 frame is 38.4 ms at the measured 0.5 microseconds a pixel, so no full-screen game can hold 30 fps (the ceiling is 26 fps). All three showpieces are drawn in 0.7 to 1.3 ms of modelled CPU, so they reach **20 to 25 fps full screen, and a solid 30 fps in a 320 by 192 window** (the rest of the screen static). That is a real step up from today (a full redraw through LVGL takes about 56 ms, 18 fps, and the motion rule allows 16,000 pixels a frame), but it rests on assumptions a host cannot check: who owns the SPI bus, whether LVGL, the face loop, voice and Wi-Fi leave a 30 ms deadline alone, and the real cycle cost on the chip.

## What the numbers say

| Question | Number | Basis |
|---|---|---|
| Full-screen wire time | 38.4 ms (26.0 fps ceiling); 30.7 ms at the 0.4 floor (32.6 fps) | measured link 0.5 microseconds a pixel (fast-eyes bench) |
| Fixed 30 fps full screen | impossible | 38.4 ms is more than 33.3 ms before any drawing |
| Area that still sends at 30 fps | 66,666 px, about 208 rows (a 320 by 192 window is 61,440 px: 31.0 ms) | same |
| Same pixels through LVGL today | about 56 ms full screen (flat box 7.33 ms per 10,000 px) | bench b85 |
| Gain over LVGL for the same pixels | about 1.45 times (0.5 against 0.73 ms per 1,000 px), plus sending only what changed | computed |
| Pixel doubling (160 by 120 raycast, upscaled) | saves CPU, not wire: the panel still gets 76,800 px | no panel scaler in the docs read |
| 80 MHz panel clock | halves every wire time; untested, the panel's own limit is unknown to us, so nothing depends on it | stated as a risk |
| Items per frame at 20 fps, assets in internal RAM | 6,500 sprites 24 by 24, 1,700 sprites 48 by 48 (opaque), 140,000 particles of 4 by 4 | model, cycle costs are assumptions |
| The same, assets in PSRAM at the measured 14.3 MB/s | 450 sprites 24 by 24, 110 sprites 48 by 48 | model |

Read the item counts as "CPU is not the limit": the wire, readable overdraw and the PSRAM read rate end the budget first.

## The three pieces

| Piece | Verdict | Frame cost (model) | Memory | Notes |
|---|---|---|---|---|
| **Engine** (strip pipeline: two 16-row internal buffers, DMA of strip N while N+1 is drawn; dirty strips; RLE sprites; one scrolling tile layer; particles) | REBUILD on the unit (the host core is 270 lines of C99 and ports; the display ownership, task and pause logic are new) | wire-bound: 38.7 ms full, 31 ms at 320 by 192 | 20,480 B internal strips (0 if the two LVGL buffers of 12,800 B are handed over), 2.5 to 5 KB tables, assets in PSRAM; engine and frame code 1.8 to 2.4 KB flash | A PSRAM back buffer (153,600 B) loses: render plus 10.8 ms of PSRAM writes plus wire is 54 ms and up. |
| **Pseudo-3D racing road**, tilt steering (`road_demo.c`) | PORT the demo core, REBUILD the game on the tilt Racing core | 0.7 ms CPU; 25.8 fps full view, 32 fps at 320 by 192; sending only changed area 37 fps at full view | 4.3 KB tables internal, 39 KB PSRAM (tiles and RLE sheets) | Best fit: road and sky change, the HUD does not. Becomes "Racing Deluxe" if the bench passes. |
| **Runner or flyer with parallax and particles** (`runner_demo.c`) | PORT | 0.9 ms CPU; changed area only 30,477 px so 15.6 ms (64 fps) | 2.5 KB tables, 33 KB PSRAM | Cheapest to send; the most exposed to PSRAM read speed (about 5 times headroom at 14.3 MB/s). |
| **Raycast maze shooter**, 160 by 120 upscaled (`raycast_demo.c`) | PORT as a demo at 20 fps full view, or 30 fps in a 320 by 192 window; do not promise more | 1.3 ms CPU; changes 75,207 of 76,800 px, so no saving from changed-area sending | 5 KB tables, 16.5 KB PSRAM | Looks like a corridor with brick and panel walls, shading, a lamp and a drone (frames in the notes folder). The first-person shooter feel at 20 fps is believable on this display; 30 needs the window. |

Frames judged by eye: the road reads as a road (curves, kerbs, rivals, trees), the runner as a runner, the raycaster as a corridor. Contact sheets: `arcade-road-sheet.png`, `arcade-runner-sheet.png`, `arcade-raycast-sheet.png` in the coordinator's notes folder.

## What it would take on the unit

- **Firmware patch:** about 1,000 lines in all by the prototype sizes: the engine core (270), three games (144 to 173 each) and the unit side (a display-ownership hand-over, a render task with a PSRAM stack that never touches flash or NVS, pause and resume of the face loop and LVGL, exit by one full redraw of 56 to 96 ms plus rebuilding the eye pictures). The unit side is the unknown part: size it after the bench.
- **Bench plan (one step, before any game):** a bench-only tool, for example `self.game.bench_strips`, that stops LVGL and the face loop, sends N strips of a test pattern by DMA from two internal buffers for 30 seconds, and reports achieved fps, strip deadline misses, internal free (median and lowest), and what happens to Wi-Fi, audio playback and voice listening meanwhile. Run it four ways: plain, with audio playing, with Wi-Fi traffic, with listening on. Pass: 320 by 192 holds 30 fps with no missed deadline and internal free stays above the gates (median 40,000 B, lowest 24,000 B, largest block 16,000 B).
- **Pause list:** the docs prove the face loop (core 1, priority 3, takes the screen lock) and LVGL (same core, same lock) cannot run beside the engine. They do not say what banner and subtitle timers, Wi-Fi, audio, voice listening and the camera do to a 30 ms strip deadline; each is "unknown, needs a bench step" in `arcade-engine-spike-data.md` section A4. Vision off is a state the games already respect.

## Not worth it if

- The bench shows the strip pipeline cannot hold 30 fps at 320 by 192 beside audio and Wi-Fi: then the honest answer is **SKIP**, and the games stay on LVGL under the motion rule (dirty rectangles, 16,000 px worst, 6,500 mean), where Racing and Flying already fit (see the tilt games plan).
- Owning the display forces voice listening off during a game: that breaks "the household can still say stop".
- Internal RAM free falls under the gates with the strips resident: use the LVGL buffers, or reduce to one 10-row pair.

## Honest limits of this study

The CPU cycle costs (2 cycles an opaque pixel from internal RAM, 6 from PSRAM, 10 to 14 for a scaled or textured pixel) are assumptions; the model has 30 to 57 times of room for the internal case and 5 to 14 times with PSRAM-bound assets, which is wide but not proof. The only measured constants are the panel link (0.5 microseconds a pixel), the LVGL box times and the PSRAM figure of the picture builder. No host number is a unit number.
