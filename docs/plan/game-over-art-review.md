# Game-over art: numbers and the resource statement

Playground track, 2026-11-19. Patch `UX34-game-over-art.patch` (not on `firmware/patches/ORDER`); design and audit in `docs/design/game-over-art.md`. Everything here is measured on the host renderer, which draws the real screen with the unit's own code. Nothing is measured on a unit yet.

**Verdict.** 38 pictures cover the 23 games that can end on the game-over screen (27 are registered; Ask the Orb, Dice and Coin, Riddles and Jokes never show it). The table is 5.1 KB of flash and no RAM, and it adds no LVGL object. On the host the entry frame with a picture costs about as much as the generic emblem (median 97 percent of it), up to 12 to 18 percent more for the heaviest pictures, and no pixel outside the emblem band changes. Whether the worst entry frame stays inside 100 ms on the unit is the one open number: the unit bench decides it.

## Against the rule

| What | Rule | Measured | Verdict |
|---|---|---|---|
| Entry frame, whole screen (host) | at most 100 ms on the unit, one time | generic emblem 84 microseconds (median over the 38 pictures); themed 82; per picture 87 to 112 percent of the generic frame in the table below (an earlier run of the same code gave up to 118 percent: the host's own noise is about 10 percent) | open: needs the unit bench |
| Entry frame, unit estimate | 100 ms | pessimistic: b85 measured the look-1 entry frame at 56 to 96 ms; if all of it scaled with draw time, 96 ms times 1.11 to 1.12 is about 106 to 108 ms. Most of that time is the panel flush of 76,800 px, which a picture does not change, so the real change is smaller | watch |
| Pixels the picture changes in the band | inside the band only | 2,890 to 9,936 of the band's 14,976 px against the generic emblem; 0 px outside the band in all 38 | passes |
| Flash | no gate number; the OTA slot rule needs 20 percent of each slot free (`scripts/release-report.py`) | 5,259 B on the unit's compiler (`xtensa-esp32s3-elf-gcc -Os`): 4,712 B of pictures, about 400 B for the game list and its names, 144 B of lookup code. The drawing function in the screen header is about 0.3 KB more (estimate) | small |
| Internal RAM | median at least 40,000 B free | 0 B for the table (const, in flash); 4 B more in the screen's state while the screen shows | passes |
| LVGL objects | at most 15 on a game screen | 0 added (draw calls inside the existing draw callback) | passes |
| Motion | none beyond look 2 | none: the pictures stand still | passes |
| Generic fallback | exactly as today | a new best, a game id the table does not know, and look 0: pixel for pixel the generic screen | passes |

## Resource statement

`docs/dev/resource-budget.md` is not written yet, so the budget is the measured gate numbers of `docs/dev/gate-numbers.md`, and Tailscale is not in those numbers. Internal RAM free median 86,000 B against a gate of 40,000 B (46,000 B headroom); lowest 39,800 B against 24,000 B (15,800 B headroom); PSRAM about 1.8 MB headroom. The entry frame rule is 100 ms, one time, when the screen appears. No motion beyond look 2.

The table is 5,259 B of flash and 0 B of RAM, so it uses none of the 46,000 B and 15,800 B of internal RAM headroom and none of the PSRAM headroom. The only RAM is the 4 B pointer in the screen's state while the screen shows (0.01 percent of the lowest headroom). The gate numbers hold no flash headroom; the OTA slot rule (at least 20 percent of each slot free) is the only flash gate, and 5 KB is a small part of any slot. The entry frame is the full-screen frame the screen already draws; the picture replaces the generic emblem inside it, so the one-off frame is the same size.

## The cost of the heaviest pictures

Rings and arcs cost the most on the host (they are drawn with edge smoothing), then large discs. The Do It picture was 27 percent over the generic frame with a ring and two arcs and is 8 percent over without them. If the bench shows the worst entry frame over 100 ms, the cheap fixes are to cut rings and arcs from the pictures at the top of the table below (Higher or Lower, Flying, Balance, Do It, Color Memory) and replace them with lines, or to drop the pictures for the Game over outcomes, whose generic emblem (a flag) is the cheapest to draw.

## Every picture

Host microseconds for the whole screen drawn and flushed (best of 5 runs of 500 frames), look 1, the generic emblem against the picture. Band px is the number of pixels in the emblem band that differ from the generic screen; outside is the number that differ elsewhere.

| Game | Outcome | Band px | Outside px | Generic us | Themed us | Themed as percent of generic |
|---|---|---:|---:|---:|---:|---:|
| Color Memory | Game over | 6,332 | 0 | 76 | 82 | 108 |
| Mole Pop | Time's up | 6,411 | 0 | 86 | 82 | 95 |
| Tic-Tac-Toe | You won! | 3,352 | 0 | 86 | 83 | 97 | <!-- prose-lint: allow -->
| Tic-Tac-Toe | You lost | 2,890 | 0 | 84 | 88 | 105 |
| Tic-Tac-Toe | Draw | 3,658 | 0 | 82 | 79 | 97 |
| Do It | Game over | 2,985 | 0 | 77 | 83 | 108 |
| Rock Paper Scissors | You won! | 4,374 | 0 | 88 | 83 | 94 | <!-- prose-lint: allow -->
| Rock Paper Scissors | You lost | 6,522 | 0 | 84 | 76 | 91 |
| Rock Paper Scissors | Draw | 5,703 | 0 | 82 | 76 | 93 |
| Four in a Row | You won! | 9,805 | 0 | 87 | 82 | 94 | <!-- prose-lint: allow -->
| Four in a Row | You lost | 9,936 | 0 | 82 | 79 | 97 |
| Four in a Row | Draw | 9,430 | 0 | 80 | 76 | 95 |
| Memory Match | You won! | 7,388 | 0 | 87 | 80 | 92 | <!-- prose-lint: allow -->
| Hangman | You won! | 3,924 | 0 | 87 | 82 | 94 | <!-- prose-lint: allow -->
| Hangman | You lost | 3,120 | 0 | 87 | 84 | 97 |
| Mine Finder | You won! | 7,441 | 0 | 89 | 81 | 91 | <!-- prose-lint: allow -->
| Mine Finder | You lost | 2,957 | 0 | 84 | 83 | 100 |
| 2048 | You won! | 7,355 | 0 | 89 | 81 | 91 | <!-- prose-lint: allow -->
| 2048 | Game over | 9,434 | 0 | 78 | 81 | 104 |
| Snake | Game over | 5,664 | 0 | 77 | 80 | 104 |
| Higher or Lower | Game over | 8,092 | 0 | 76 | 85 | 112 |
| Reversi | You won! | 6,776 | 0 | 87 | 80 | 92 | <!-- prose-lint: allow -->
| Reversi | You lost | 6,658 | 0 | 83 | 81 | 97 |
| Reversi | Draw | 7,511 | 0 | 82 | 77 | 94 |
| Dice Poker | Game over | 5,545 | 0 | 77 | 79 | 102 |
| Fleet Hunt | You won! | 6,865 | 0 | 87 | 87 | 100 | <!-- prose-lint: allow -->
| Fleet Hunt | You lost | 6,524 | 0 | 86 | 80 | 93 |
| Paddle Ball | You won! | 3,590 | 0 | 88 | 76 | 87 | <!-- prose-lint: allow -->
| Paddle Ball | You lost | 3,334 | 0 | 84 | 77 | 92 |
| Flyer | Game over | 3,597 | 0 | 77 | 81 | 105 |
| Balance | Game over | 3,757 | 0 | 76 | 84 | 109 |
| Maze | You won! | 5,680 | 0 | 87 | 80 | 92 | <!-- prose-lint: allow -->
| Trivia | You won! | 3,011 | 0 | 90 | 83 | 92 | <!-- prose-lint: allow -->
| Trivia | You lost | 3,023 | 0 | 88 | 83 | 93 |
| 20 Questions | You won! | 4,598 | 0 | 90 | 83 | 91 | <!-- prose-lint: allow -->
| 20 Questions | You lost | 4,789 | 0 | 94 | 91 | 97 |
| Racing | Game over | 5,513 | 0 | 84 | 85 | 101 |
| Flying | Game over | 3,892 | 0 | 77 | 86 | 112 |

## What was left out

- No motion in the pictures; no picture for a new best (the shared crown).
- No picture for the four games that never show the screen, and none for an outcome a game cannot reach (Maze has no clock end today).
- The callers that still pass an older outcome for a score-only end (the data packs, Snake, 2048) show the generic emblem until the firmware track fixes the three lines listed in `docs/design/game-over-art.md`.
- The unit bench: `self.game.bench_over` needs a `game` property first (call site 3 on the design page).

## Run it again

```
python3 scripts/virtual-unit/game_over_art_sheet.py OUT.html
```

It builds its own renderer with UX34 applied (`.runs/vu-art`), draws all 38 pictures and their generic twins, measures them and writes one self-contained page. The overlay and screen renderers must be built first (`bash scripts/virtual-unit/build-face.sh`, then `bash scripts/virtual-unit/build-screens.sh`).
