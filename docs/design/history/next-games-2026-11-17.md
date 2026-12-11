> History, the code wins. This note was true when written and is kept for the record.

# Next games (2026-11-17)

Status (2026-11-17, later the same day): items 0 to 4 are built (item 3, Copy Me, was removed again by `UI14`) as firmware patches `UI11` to `UI13`; see `games-v2-2026-11-17.md` for what was built, the measured numbers and what was not verified.

Placement: backlog note. Built today: Color Memory, Reaction Time, Mole Pop (data packs in `firmware/games/`). Owner asked for a game that calls moves (Do It) and Tic-Tac-Toe, and for other ideas. Build after the current UI batch (one flash window per batch).

1. **Do It ("Do it!").** The bot calls an action and a clock runs: Tap, Swipe left, Swipe right, Shake, Pet the head, Tilt. It speeds up each round; a miss or a late move ends the run. Needs engine support for swipe, shake (IMU) and head-touch inputs and a voice or tone cue per action. <!-- prose-lint: allow -->
2. **Tic-Tac-Toe.** Three difficulty levels (random, blocks wins, perfect). Big 3x3 board filling the play area; the bot plays by tapping its mark and says its move.
3. **Copy Me (head and face), DROPPED 2026-11-17 by the owner (overlap with Do It; he prefers buttons).** The bot says "copy me, tilt me" and so on; only commands starting with "copy me" count. Uses the IMU only.
4. **Rock, Paper, Scissors.** Tap a choice; the bot shows its pick with a face and a sound.
Skipped on purpose: any game that needs sound direction (the unit has one microphone).

0. **Mole Pop polish (owner, 2026-11-17).** Draw real moles (head, ears, nose, eyes, a hole and dirt mound) instead of colored circles, with several funny faces (grin, goofy tongue, startled, wearing a helmet) picked at random; a hit shows a dazed face with stars. Sounds: a funny "bonk" or squeak on a hit, different funny sounds for a miss and for a mole that escapes (a few of each, chosen at random); volume follows the unit volume. Drawn from shapes in code (no picture files); sounds as short synthesized tone sequences or small clips in the assets partition. Same layout rules as below.

Rules: every game button inside y 28 to 232 with at least 8 px margin and at least 44 px high; tones and lights start together; scores saved through the existing game store; games are data packs wherever the engine allows.
