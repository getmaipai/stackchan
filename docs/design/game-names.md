# Game names: plain titles only

Owner rule, 2026-11-19: no copyrighted or trademarked game name appears anywhere in this repo. That covers text people see, docs, tool text, art, tests, ids and file names. A game is named from what it is.

The data is `schema/game-names.json` (new id, old ids, titles in English and Spanish, the reason). This page is the one doc allowed to name the banned marks, because it has to say what they are.

## The map

| New title | New id | Old id (hidden alias) | Was named after |
|---|---|---|---|
| Fleet Hunt (Caza de flota) | `fleethunt` | `battleship` | a registered toy-maker mark (Battleship) |
| Paddle Ball (Pelota y paleta) | `paddleball` | `pong` | a registered game-company mark (Pong) |
| Ask the Orb (Pregunta al orbe) | `askorb` | `eightball`, `magic8ball` | a registered toy-maker mark (Magic 8 Ball) |
| Mole Pop (Topos) | `molepop` | `whack`, `whackamole` | a registered mark (Whack-a-Mole) |
| Four in a Row (Cuatro en raya) | `fourrow` | `connect4` | a registered mark (Connect Four); the title was already fine |
| Do It (Hazlo) | `doit` | `bopit` | a registered mark (Bop It); the title was already fine |
| Mine Finder (Detector de minas) | `mines` | none | the Spanish title was the Spanish name of a registered mark |
| Tile Merge (Une fichas) | `slide` | none | the title was the number of one specific game |

Generic and kept as they are: Reversi, Hangman, Snake, Tic-Tac-Toe, Higher or Lower, Rock Paper Scissors, Dice Poker, Maze, Balance, Racing, Flying, Twenty Questions, Memory Match, Color Memory, Flyer.

The ban list (checked by `scripts/banned-names-check.py`, list in `scripts/banned-game-names.txt`): Battleship, Pong, Magic 8 Ball, Whack-a-Mole, Connect Four, Bop It, Simon, Minesweeper, Othello, Tetris, Wordle, Doom, Cuphead, Flappy. A docs line about the idea behind a game says what it is ("a tap-to-flap game", "a color-sequence game"), never the mark.

## How the old ids stay alive

- A saved best score is keyed by the game id. The unit and the app read a score under the new id first, then under each old id, and write the new one.
- A voice phrase for an old name ("play whack a mole") may stay in a recognition table only. It is never shown, spoken back or written in a doc. The game answers with its new title.
- An old id reaching a tool call, a pack name or a scenario resolves through the alias list and then behaves as the new id.
- Alias tables are exempt from the check by path (`scripts/banned-game-names-allow.txt`, section 2). Nothing else is.

## The check

`bash scripts/check.sh` runs `scripts/hygiene-check.sh`, which calls `scripts/banned-names-check.py` on every tracked file and file name. A hit prints the file and the line and fails the run. File names are checked as paths. A path-like token inside a text line (a patch or test file name) is not scanned as text, because the file itself is checked as a path.

The allow list has three kinds of entry: this page and the data file, internal alias tables, and a debt list of files the firmware and app tracks still have to rename. The debt list may only shrink; a new entry needs the owner. When a file is renamed or cleaned, delete its line and the check starts guarding it.

## What each track changes

The full file list is in the playground state note (`playground-state.md` of the coordinator's notes folder). In short: the firmware track renames the ids and titles in the unit patches and the data packs (`firmware/games/*.json`, `*.mpk`), and the app track the host body, the voice phrases and the settings samples. Both apply `schema/game-names.json`.
