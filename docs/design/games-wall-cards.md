# Games wall cards

Status: patch `firmware/patches/UX32-games-wall-cards.patch`, not on ORDER yet (the firmware track adds it). Owner bug: some cards on the Games wall (Quick settings, then Games) were blank.

## What was wrong

- The wall (`maipai_apps.cc`, `game_art`) drew a picture for the seven data packs only. Every other game got a gray play triangle: all fourteen grid games (Four in a Row, Memory Match, Hangman, Mine Finder, 2048, Snake, Higher or Lower, Reversi, Dice Poker, Fleet Hunt, Paddle Ball, the flyer, Balance, Maze) and any installed pack.
- The tile color came from the game's place in the list (four colors in turn), so it changed whenever a game was added before it. `mac_game_accent` held a color per game but the wall never called it.
- The wall stopped at 16 games (`kMaxGames`). The unit registers 21 (seven packs and fourteen grid games), so Dice Poker, Fleet Hunt, Paddle Ball, the flyer, Balance and Maze never showed.

Pictures of the wall before and after are in the playground notes folder (`games-wall-before.png`, `games-wall-after.png`).

## The fix

- `maipai_game_cards_core.h` (pure C99, new): one card per game with an accent and at most 12 plain shapes (rectangles, discs, rings, lines) in the 48 by 44 box, in six color roles the wall maps to its own palette. No bitmaps. The accents follow the families of `docs/design/games-look.md` section 2: boards blue and teal, table greens, reflex one saturated color per game, tilt deep blue. Racing and Flying have cards already.
- `maipai_apps.cc` draws a card with a small drawer; a game with no card and no old picture gets a gamepad on the neutral gray (an installed pack the build does not know). The wall uses `mac_game_accent` for the tile color and the cap is 32.
- Cost: about 2 KB of flash, no new task and no heap; each card is at most 12 LVGL objects, four cards at a time.

## Checks

- `host/tests/test_game_cards.py` reads the registered games from `firmware/games/*.json` and every grid kind row in the patches, compiles the card table from the patch text and runs `host/tests/firmware/game_cards_core_test.c` with all of them. A registered game without a card (or one of the seven old pictures) fails the test, and another test proves that an unknown id fails it.
- The core test also checks the shape budget, that every shape lies inside the picture box, that the tile stays dark enough for light words, that colors differ between games and that the tilt family is blue.
- Goldens `host/tests/golden/screens/games-wall-all-1.png` to `-6.png` (every registered game, page by page) come back with the patch (they wait for UX32 on ORDER).

## The pager's Games page (patch UX35)

The bench found a second games list: the third main page of the pager (`self.page.show {"name":"games"}`) was still plain title and Best tiles. Patch `firmware/patches/UX35-games-pager-cards.patch` (on top of UX32, not on ORDER) gives it the same cards:

- Each tile takes the game's own color (a quarter of its accent for the background, 70 percent for the border, as on the wall), its card at three quarters of the wall's size on the left, and the title and the Best line on the right.
- One drawer for every list: `maipai_game_cards_draw.h` (LVGL, header only, scaled by num/den). The wall and the pager both call it, so a list cannot draw a game without its picture.
- The seven data packs (Color Memory, Mole Pop, Tic-Tac-Toe, Do It, Rock Paper Scissors, Ask the Orb, Dice and Coin) were drawn by code in `maipai_apps.cc`; they are cards of the same table now, so the table holds every game and `mgc_old_art` is gone. A game with no card (an installed pack this build has never heard of) gets the gamepad, never a plain tile.
- Cost: about 1.5 KB more flash; while the pager page is open, up to eight tiles of at most 12 shapes plus three objects each, about 3 KB of internal RAM at most, freed with the page (46,000 B of median headroom in `docs/dev/gate-numbers.md`; `docs/dev/resource-budget.md` is not written yet and Tailscale is not in those numbers).

Checks: `host/tests/test_game_lists_have_cards.py` fails when either list builder stops using the shared drawer and the card accent, and when any tile of the wall or pager goldens has no color of its own or no picture (a plain tile is rejected: the old plain page fails it). `host/tests/test_game_cards.py` builds the final table from UX32 and UX35 and checks it against every registered game. Goldens: `screen-page-games-cards-1.png` to `-6.png` (all 21 games, scrolled) and `games-wall-all-1.png` to `-6.png`, both waiting for UX35 on ORDER.
