# Games

System `games`, layer 5 (Extras). Owner: firmware track. State on StackChan: built.

On-unit games and question games run from one engine, one folder per game, on a 256 KB shared arena. No game moves the head.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_GAMES` |
| Loads | on_demand |
| Memory and CPU budget | internal 4 KB, dma 0 KB, psram 256 KB, flash 170 KB, cpu 10% (cap) |
| Capabilities | touch, games |

Never:

- start without guard::admit
- move the head
- keep memory after stop

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Game player and engine (`games.engine`) | service | built | `self.game.start`, `self.game.stop`, `self.game.status`, `self.game.list`, `self.game.scores` | none | `host/tests/test_stackchan_games.py`, `host/tests/test_games_registered.py`, `host/tests/test_games_no_head_motion.py`, `host/tests/test_games_audit.py` |
| Grid games: four in a row, match, hangman, mines, slide, snake (`games.grid`) | service | built | none | none | `host/tests/test_more_games_cores.py`, `host/tests/test_stackchan_games_v2.py` |
| Arcade and board games: paddleball, flyer, racing, balance, maze, reversi, fleet hunt, dice poker (`games.arcade`) | service | built | none | none | `host/tests/test_more_games_cores.py`, `host/tests/test_dice_poker.py`, `host/tests/test_stackchan_games_gm04.py` |
| Installed game packs (`games.packs`) | asset | built | none | none | `host/tests/test_game_lists_have_cards.py`, `host/tests/test_game_cards.py`, `host/tests/test_game_rename_marks.py` |
| Touch, swipe, tilt and shake inputs (`games.input`) | service | built | `self.game.bench_tap`, `self.game.bench_swipe`, `self.game.bench_event`, `self.game.bench_tilt` | none | `host/tests/test_accel_games_design.py` |
| Game over screen and art (`games.over`) | behavior | built | `self.game.bench_over`, `self.game.bench_look` | none | `host/tests/test_game_over_screen.py`, `host/tests/test_game_over_art.py`, `host/tests/test_game_over_look.py`, `host/tests/test_richer_look_bench.py` |
| Game sounds (`games.sound`) | asset | built | none | none | `host/tests/test_game_sounds.py` |
| Question games on the unit (`games.qa`) | service | built | `self.qa.start`, `self.qa.question`, `self.qa.verdict`, `self.qa.end`, `self.qa.stop`, `self.pantry.tell` | none | `host/tests/test_qa_screens.py` |
| Game bench and recorder tools (`games.bench`) | service | built | `self.game.bench_box`, `self.game.bench_frames`, `self.game.bench_gaps`, `self.game.bench_install`, `self.game.bench_record`, `self.game.bench_request_stop` | none | `host/tests/test_games_budget_revisions.py` |
| Best scores per person (`games.scores`) | adapter | built | none | none | `host/tests/test_game_scores.py`, `host/tests/test_game_score_aliases.py` |
| Voice games with no model (`games.voice`) | adapter | built | none | none | `host/tests/test_game_voice.py` |
| Talk games the model plays (`games.talk`) | adapter | built | none | none | `host/tests/test_stackchan_talk_games.py` |

Design notes: `docs/design/game-engine-note.md`, `docs/design/games-2026-11-16.md`, `docs/design/accelerometer-games.md`, `docs/design/foundation/ARCHITECTURE.md`.

