# Game-over art: one picture per game and outcome

Playground track, 2026-11-19. Owner feedback: the picture on the game-over screen must fit the game, not be generic. A driving game ends with a flat tire or a crumpled bumper, not a trophy. This page audits how every game can end, gives each way a picture idea, and describes the table, the drawing hook and the checks. The prototype is patch `UX34-game-over-art.patch`, on top of the look patches (`docs/design/game-over-look.md`). It is not on `firmware/patches/ORDER`: nothing from it lands there until the firmware track's combined resource proof (`docs/dev/resource-budget.md`, not written yet) says there is headroom. Numbers and the resource statement are in `docs/plan/game-over-art-review.md`.

![The Racing game-over screen: a car with a flat front tire and smoke over the bumper](../../host/tests/golden/screens/game-over-art-racing-over.png)

*Racing, Game over. The other five goldens, and every picture beside its generic emblem, are in the review sheet (`python3 scripts/virtual-unit/game_over_art_sheet.py OUT.html`).*

## What changes

- The emblem band of the shared screen (208 by 72 px, the trophy, rain face, clasp, flag or clock) shows the game's own picture for the way the game ended.
- Everything else is the same: the backdrop of the result (won warm, lost dusk blue, draw slate, Game over and Time's up sand), the result word, the score line, the best chip and both buttons.
- **A new best keeps the shared crown for every game.** The celebration is the same everywhere; the themed picture replaces only the outcome emblem.
- A game or outcome without a picture keeps the generic emblem exactly as today. So does look 0, and so does an installed pack this build does not know.
- The pictures stand still. At look 2 the confetti of a win and the count-up of the score still move; the rain, the squeeze and the clock hand of the generic emblems are skipped when a picture replaces them.

## The audit

Read from `maipai_grid.cc` (`finish()` and the kind table), `maipai_games.cc` (`show_game_over`), `maipai_qa_game.cc` (`show_over` and `self.qa.end`), the seven packs in `firmware/games/`, and the racing, flying and flyer pages. "Reaches" is what the game can show under owner decision 33: a game with a real winner says won, lost or draw; a score-only game says Game over, or Time's up when it is timed.

| Game | How it ends | Reaches | Score line | Picture for each outcome |
|---|---|---|---|---|
| Color Memory (`memory`) | a round is missed | Game over | Round 9 | Game over: four pads, the missed one crossed out and ringed |
| Mole Pop (`molepop`) | the clock runs out | Time's up | Score 120 | Time's up: a tired mole peeks out of its hole, a drop of sweat, a small clock |
| Tic-Tac-Toe (`tictactoe`) | three in a row, or a full board | You won!, You lost, Draw | Wins 3 | You won!: three amber rings in a glowing line. You lost: three blue crosses in a line. Draw: a board with no line | <!-- prose-lint: allow -->
| Do It (`doit`) | the first miss | Game over | Score 12 | Game over: the big button with a red cross over it |
| Rock Paper Scissors (`rps`) | the best of three | You won!, You lost, Draw | Match 2 to 1 | You won!: a rock breaks the scissors. You lost: paper wraps the rock. Draw: two rocks and an equals sign | <!-- prose-lint: allow -->
| Ask the Orb (`askorb`) | never ends | none | none | no game-over screen |
| Dice and Coin (`dice`) | never ends | none | none | no game-over screen |
| Four in a Row (`fourrow`) | four in a line, or a full board | You won!, You lost, Draw | Score 38 (a win only) | You won!: your four glow amber. You lost: the unit's four glow red. Draw: a full board and no four | <!-- prose-lint: allow -->
| Memory Match (`match`) | every pair found | You won! | 14 turns | You won!: all pairs turned, a green check | <!-- prose-lint: allow -->
| Hangman (`hangman`) | the word is found, or the figure is complete | You won!, You lost | Score 70, or The word was robot | You won!: the rope is cut and the figure stands free. You lost: the figure is complete on the gallows | <!-- prose-lint: allow -->
| Mine Finder (`mines`) | the field is cleared, or a mine goes off | You won!, You lost | Cleared in 82 s, or Boom! | You won!: the field is cleared, a flag on the last tile. You lost: a mine going off | <!-- prose-lint: allow -->
| 2048 (`slide`) | the 2048 tile is made, or no move is left | You won!, Game over | Score 5184 | You won!: the big tile is made, with a sparkle. Game over: a packed board with no move left | <!-- prose-lint: allow -->
| Snake (`snake`) | a wall or itself | Game over | Length 12 | Game over: the snake meets the wall |
| Higher or Lower (`hilo`) | a wrong guess | Game over | Score 7 | Game over: the streak ends, an up arrow and a red cross |
| Reversi (`reversi`) | the board is full or no move is left | You won!, You lost, Draw | Discs 38 | You won!: your discs take the board. You lost: the unit's discs take the board. Draw: equal discs on both sides | <!-- prose-lint: allow -->
| Dice Poker (`dicepoker`) | the last hand | Game over | Score 230 | Game over: the last hand, a bar under three of a kind |
| Fleet Hunt (`fleethunt`) | every ship found, or the shots run out | You won!, You lost | Shots left 9 | You won!: the last ship goes down. You lost: the shots ran out and the fleet sails away | <!-- prose-lint: allow -->
| Paddle Ball (`paddleball`) | first to the point limit | You won!, You lost | You 5, Unit 3 | You won!: the ball passes the unit's paddle. You lost: the ball passes your paddle | <!-- prose-lint: allow -->
| Flyer (`flyer`) | the bird hits a pipe or the ground | Game over | Score 12 | Game over: a dizzy bird, feathers flying, a pipe |
| Balance (`balance`) | the ball rolls into a hole | Game over | Score 41 | Game over: the ball rolls into the hole |
| Maze (`maze`) | the marble reaches the door | You won! | Time 41 s | You won!: the marble reaches the door | <!-- prose-lint: allow -->
| Riddles (`riddle`) | never ends | none | none | no game-over screen |
| Jokes (`joke`) | never ends | none | none | no game-over screen |
| Trivia (`trivia`) | the last question | You won!, You lost | 7 of 10 | You won!: a lit bulb. You lost: a dark bulb and three dots of thought | <!-- prose-lint: allow -->
| 20 Questions (`twenty`) | the robot runs out of questions, or guesses | You won!, You lost | It was a pear | You won!: the robot is stumped, a question mark over a dizzy head. You lost: the robot guessed it, a happy head and a check | <!-- prose-lint: allow -->
| Racing (`racing`) | the car hits something | Game over | Score 36 | Game over: a flat front tire, smoke over a crumpled bumper |
| Flying (`flying`) | the third ring is missed | Game over | Score 18 | Game over: the plane tumbles past a missed ring, smoke behind |

Notes on the table:

- The polished flyer has no page of its own (there is no `flyer-polish.md`); it keeps the id `flyer` and shares the Flyer picture.
- Maze has no clock that ends a run today (`MZ_WON` is its only end). The owner's idea of a clock for time up has no outcome to hang on. If the game gets a time limit, add Time's up to its mask in the table and draw it.
- Twenty Questions is shown from the person's side: the person wins when the robot runs out of questions and loses when it guesses (`docs/design/qa-game-screens.md`).
- 27 games are registered; 23 can end on the game-over screen and have 38 pictures between them.

## The data

`maipai_game_over_art_core.h` is pure C99: no LVGL, no heap, no clock. Const data in flash.

| Part | What |
|---|---|
| Game list `MGOA_GAMES` | one row per game id: the family (boards, table, reflex, tilt, oracle) and a **mask** of the outcomes the game can reach |
| Picture `MGOA_ART` | one entry per game and outcome: at most 12 shapes, a palette of at most 6 colors (0xRRGGBB), the counts |
| Shapes | rectangle with a radius, disc, ring, line with round ends, arc. Eight bytes each: kind, color index, six small numbers. Coordinates are in the emblem band (208 by 72, origin at its top left) |
| Lookup | `mgoa_find(id, outcome)` gives the picture or null; `mgoa_mask(id)` gives the mask or -1 for an id the table does not know |

Rules the host test enforces: every shape lies inside the band, no text, no more than 12 shapes and 6 colors, every palette entry below the count is used, a picture shows on the dark backdrops (at least two bright shapes), no two outcomes of a game share a picture, a picture exists for exactly the outcomes in the mask, and the table stays under 8 KB.

## The drawing hook

- `mgo::set_art(screen, game_id)` in `maipai_game_over.h`. Call it right after `mgo::build` or `mgo::build_lang`. It looks the picture up once and keeps a pointer in the screen's state (4 bytes); a game, outcome, look 0 or id the table does not have leaves the screen as it is.
- The one draw callback of look 1 and 2 calls `draw_art` in place of the generic emblem. It uses the pen the emblem functions use (`pen_fill`, `pen_disc`, `pen_ring`, `pen_seg`, `pen_arc`), inside the same clip to the band. Zero new LVGL objects.
- At look 2, `set_pop_new` asks the dirty-rectangle function for no emblem motion when a picture replaces a loss, a draw or a Time's up, so no rectangle is redrawn for the rain, the squeeze or the clock hand.
- `static_assert`s tie the band size and the five outcome numbers to the look's own constants, so the two cannot drift apart.

## Call sites

In the patch, one line each, applied after the existing `mgo::build_lang`:

| File | Line added |
|---|---|
| `maipai_grid.cc` (`finish`) | `mgo::set_art(g->over, kInfo[g->kind].id);` |
| `maipai_games.cc` (`show_game_over`) | `mgo::set_art(g->over, g->id);` |
| `maipai_qa_game.cc` (`show_over`) | `mgo::set_art(g->over, <trivia, twenty or riddle>);` |

`maipai_game_over_wire.cc` plays the tones and needs no id. Racing and flying get their picture through the grid line above once they register as grid kinds with the ids `racing` and `flying`.

Not in the patch, because they change game behavior and belong to the firmware track. Until they are done these games show the generic emblem for the outcome they pass today:

1. `maipai_games.cc` `show_game_over`, the line `result = score > 0 ? MGO_WON : MGO_LOST;`: Color Memory and Do It should pass `MGO_OVER`, Mole Pop `MGO_TIMEUP` (decision 33). Tic-Tac-Toe is already right.
2. `maipai_grid.cc` `finish`, the Slide line `mgo_result = (result == GR_PERSON_WON || record) ? MGO_WON : MGO_LOST;`: it should be `result == GR_PERSON_WON ? MGO_WON : MGO_OVER`. The Snake line `mgo_result = record ? MGO_WON : MGO_LOST;` should be `MGO_OVER`.
3. `self.game.bench_over` (UX15d, the bench tool in `maipai_grid.cc`): add a `game` string property and call `mgo::set_art(sc, game)` after `build_lang`, so the unit bench can time the entry frame with a picture.

## The checks

- `host/tests/test_game_over_art.py` with `host/tests/firmware/game_over_art_core_test.c`. Every registered game (the seven packs, every grid kind row in the patches, the question games, racing and flying) must be in the audit data (`GAMES` in `scripts/virtual-unit/game_over_art_sheet.py`) and in this page; every outcome the audit lists must have a picture. Four tests prove the failure: a fake game id, an outcome the table does not draw, a picture deleted from the table, and a picture for an outcome the game cannot reach.
- The renderer checks (`host/tests/test_game_over_art.py`, when the renderers are built): a new best, an unknown game id and look 0 are pixel for pixel the generic screen, and with a picture nothing outside the emblem band changes.
- Six goldens, judged by eye: `game-over-art-racing-over` (flat tire), `game-over-art-flyer-over` (dizzy bird), `game-over-art-fourrow-won` (winning line), `game-over-art-fleethunt-won` (sunk ship), `game-over-art-hangman-lost` (complete gallows), `game-over-art-molepop-timeup` (tired mole).

## Drawing the frames

The renderer command is `over RESULT|SCORE|BEST|NEWBEST|LANG|LOOK|MS|PRESSED|GAME`: the last field is the game id. `overart GAME OUTCOME` says whether the table has a picture, and `timeit N` with a game-over screen up times the entry frame.

UX30 to UX34 are not on ORDER, so the overlay build does not draw them. To draw their scenes: append the patch name to `firmware/patches/ORDER` on your machine only, run `bash scripts/virtual-unit/build-face.sh` and `bash scripts/virtual-unit/build-screens.sh`, take the line out again, and run `MAIPAI_SCENARIO_PATCHES="UX34-game-over-art.patch" python3 scripts/virtual-unit/scenarios.py game-over-art-racing-over` (the variable lifts the gate that hides the scenario; name UX30, UX31 or UX32 the same way). `python3 scripts/virtual-unit/game_over_art_sheet.py OUT.html` needs none of that: it builds its own renderer with UX34 applied in `.runs/vu-art` and writes the review sheet.

## Bench

Bench images only, after the firmware track adds the `game` property to the bench tool (call site 3 above). Replay the series with UX34 after UX15d, build the bench image, and for each of the 38 pictures call `self.game.bench_over` with `look` 1: read `entry_us` (gate 100,000) against the generic emblem of the same outcome, and `objects` (no change). The host numbers are in `docs/plan/game-over-art-review.md`.
