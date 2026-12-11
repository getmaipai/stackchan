# How it works: Games and swipe pages

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Area: `games-and-pages`. Systems: `games`, `anim`. Status: shipped. Checked against the code of 2026-11-25.

A game starts from a person or from the host. A person taps a tile on the Games wall or the Games page. The host calls `self.game.start`. The player refuses while the unit is locked, while another game runs, in full quiet for a game that needs sound, or during an update. If it accepts, it draws the game over the face and plays it. A game ends when it finishes, on a swipe down from the bottom edge, on the grabber bar, on the word stop, or on `self.game.stop`. A finished game shows the shared game-over screen with Play again and Quit. Swipe pages sit left and right of the face. A swipe up from the bottom band opens the control sheet. Games never move the head.

| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |
|---|---|---|---|---|
| Data-pack games (7 packs: memory, molepop, tictactoe, doit, rps, askorb, dice) and the player | `games.engine` | `firmware/games/*.json`, `firmware/games/*.mpk`, `fw:main/hal/maipai_games.cc:83`, `fw:main/hal/maipai_games.cc:994` | shipped | `self.logs.read` line `MAIPAI-GAMES: games ready: N on this unit`. `self.game.list` is not on the lab host list. |
| Grid and arcade games, 14 built in: fourrow, match, hangman, mines, slide, snake, hilo, reversi, dicepoker, fleethunt, paddleball, flyer, balance, maze | `games.grid`, `games.arcade` | `fw:main/hal/maipai_grid.cc:87`, `fw:main/hal/maipai_grid.cc:100`, `fw:main/hal/maipai_games.cc:1005` | shipped | `self.logs.read` line `MAIPAI-GAMES: game <id> started (<source>), pack N bytes`. Grid games log under their own tag; see Unproven. |
| Start, stop, list, scores tools | `games.engine`, `games.scores` | `fw:main/hal/maipai_games.cc:1443`, `fw:main/hal/maipai_games.cc:1473`, `fw:main/hal/maipai_games.cc:1416`, `host/maipai_body/game_scores.py` | shipped | `self.game.list` field `playing` (not on the lab host list). |
| Installed game packs (8 slots, kind game) | `games.packs` | `fw:main/hal/maipai_games.cc:84`, `fw:main/hal/maipai_games.cc:1416` | shipped | `self.assets.list`, then `self.game.list` field `kind` is `installed` (second tool not on the lab list). |
| Game-over screen, art and sounds | `games.over`, `games.sound` | `fw:main/hal/maipai_game_over.h`, `fw:main/hal/maipai_game_over_wire.cc`, `fw:main/hal/maipai_games.cc:790`, `fw:main/hal/maipai_games_sfx_core.h` | shipped | `self.logs.read` line `MAIPAI-GAMES: game <id> ended (<how>), score N, rank N, N tones`. |
| Question games and the content pantry | `games.qa` | `fw:main/hal/maipai_qa_game.cc:489`, `fw:main/hal/maipai_pantry.cc:197`, `host/tests/test_qa_screens.py` | shipped | none read-only: `self.qa.start` changes state; `self.pantry.status` reads but is not on the lab host list. |
| Swipe gestures (state machine) | `anim.pages` | `fw:main/hal/maipai_gesture_core.h:13`, `fw:main/hal/maipai_gesture_core.h:34`, `host/tests/firmware/gesture_core_test.c` | shipped | `self.logs.read` line `MAIPAI-PAGES: pages ready: N left, N right, touch hooked`. |
| Six swipe pages: clock, timers, games, actions, frame, tiles | `anim.pages` | `fw:main/hal/maipai_pages_core.h:42`, `fw:main/hal/maipai_pages.cc`, `fw:main/hal/maipai_pages_unit.cc:790`, `host/maipai_body/swipe_pages.py` | shipped | `self.pages.status` fields `pages`, `page`, `open` (not on the lab host list). |
| Control sheet: 2 sliders, up to 5 buttons plus More, 4 status lines | `anim.pages` | `fw:main/hal/maipai_pages_core.h:72`, `fw:main/hal/maipai_pages_core.h:78`, `fw:main/hal/maipai_pages_unit.cc:700` | shipped | `self.pages.status` field `sheet_items`. |
| Quick settings, Apps wall, Games wall, More screen | `anim.pages` | `fw:main/hal/maipai_more.cc:157`, `fw:main/hal/maipai_apps.cc`, `fw:main/hal/maipai_pages_unit.cc:790` | shipped | none read-only: `self.page.show` changes state. |

## Known gaps

- `docs/dev/systems/games.md` lists a racing game under `games.arcade`. The tree has none: `racing` appears in no game file (`fw:main/hal/maipai_games.cc`, `fw:main/hal/maipai_grid.cc`).
- The Reaction Time game was removed by patch GM06 (`firmware/patches/GM06-remove-the-reaction-time-game.patch`). Any doc that still lists it is stale.
- A swipe down from the face ends a game only from y 224 and below for games that take vertical swipes (2048, Snake): `fw:main/hal/maipai_gesture_core.h:73`.
- `self.game.status` and the `self.game.bench_*` tools are bench builds only (`fw:main/hal/maipai_games.cc:1598`); a production image answers none of them.
- The Kconfig switches `MAIPAI_GAMES` and `MAIPAI_PAGES` default to `y` in the patches (`firmware/patches/G01-game-engine-core.patch`, `firmware/patches/P13-pages-wiring-tools-and-switch.patch`); `firmware/sdkconfig.core.defaults` does not set them.

## Unproven

- UNPROVEN: the nofont image build 12524 has the games and pages switches on. Deciding check: `self.logs.read` shows a line starting `MAIPAI-GAMES: games ready:` and `MAIPAI-PAGES: pages ready:`.
- UNPROVEN: the tag the grid games log under. Deciding check: start one on the bench, then `self.logs.read` and look for the line with its id; `maipai_grid.cc` was not searched for its tag.

## From the code

Everything below is read from the code on each run.

Unit tools (30): `self.game.bench_box`, `self.game.bench_event`, `self.game.bench_frames`, `self.game.bench_gaps`, `self.game.bench_install`, `self.game.bench_look`, `self.game.bench_over`, `self.game.bench_record`, `self.game.bench_request_stop`, `self.game.bench_swipe`, `self.game.bench_tap`, `self.game.bench_tilt`, `self.game.list`, `self.game.scores`, `self.game.start`, `self.game.status`, `self.game.stop`, `self.page.bench_swipe`, `self.page.bench_tap`, `self.page.show`, `self.page.tiles`, `self.pages.get`, `self.pages.set`, `self.pages.status`, `self.pantry.tell`, `self.qa.end`, `self.qa.question`, `self.qa.start`, `self.qa.stop`, `self.qa.verdict`.

Build switches its patches add (3): `CONFIG_MAIPAI_GAMES`, `CONFIG_MAIPAI_GAMES_BENCH`, `CONFIG_MAIPAI_PAGES`.

Firmware files its patches touch (88; the number is how many patches): `firmware/main/hal/maipai_games.cc` (24), `firmware/main/hal/maipai_grid.cc` (20), `firmware/main/hal/maipai_pages.cc` (19), `firmware/main/hal/maipai_apps.cc` (14), `firmware/main/hal/maipai_pages_core.h` (12), `firmware/main/hal/maipai_apps_core.h` (10), `firmware/main/hal/maipai_pages_unit.cc` (9), `firmware/main/hal/maipai_games_core.h` (8), `firmware/main/hal/board/stackchan_display.cc` (7), `firmware/main/hal/maipai_more.cc` (7), `firmware/main/CMakeLists.txt` (5), `firmware/main/hal/maipai_games.h` (5), `firmware/main/hal/maipai_games_draw.h` (5), `firmware/main/hal/maipai_gesture_core.h` (5), `firmware/main/hal/maipai_grid.h` (5), `firmware/main/hal/maipai_pages.h` (5), `firmware/main/hal/maipai_game_over.h` (4), `firmware/main/hal/maipai_games_sfx_core.h` (4), `firmware/main/hal/maipai_qa_game.cc` (4), `firmware/main/Kconfig.projbuild` (3) and 68 more.

## Patches

94 of 639 patches in apply order.

| Patch | File name | Touches |
|---|---|---|
| patch `C03` | C03-swipe-gestures-and-quick-settings | stackchan_display.cc, stackchan_display.h |
| patch `G01` | G01-game-engine-core | CMakeLists.txt, Kconfig.projbuild, maipai_games_core.h, sdkconfig.core.defaults |
| patch `G02` | G02-game-player-and-tools | hal_mcp.cpp, maipai_games.cc, maipai_games.h |
| patch `G03` | G03-game-touch-voice-and-menu | stackchan_display.cc, stackchan_display.h, maipai_more.cc, maipai_more.h and 1 more |
| patch `P10` | P10-gesture-state-machine-core | maipai_gesture_core.h |
| patch `P11` | P11-pages-data-and-layout-core | maipai_pages_core.h |
| patch `P12` | P12-pages-and-control-sheet-drawing | maipai_pages.cc, maipai_pages.h |
| patch `P13` | P13-pages-wiring-tools-and-switch | Kconfig.projbuild, hal_bridge.cc, hal_bridge.h, stackchan_display.cc and 17 more |
| patch `UI01` | UI01-bigger-targets-longer-sheet-no-find-clock-games | maipai_gesture_core.h, maipai_pages.cc, maipai_pages_core.h, maipai_pages_unit.cc |
| patch `UI02` | UI02-quick-settings-and-more-screens-dismissable | stackchan_display.cc, maipai_more.cc |
| patch `UI03` | UI03-color-memory-tone-and-light-together | maipai_games.cc, maipai_games_core.h, audio_service.cc |
| patch `UI05` | UI05-icon-sheet-status-row-and-bot-settings-screen | maipai_pages.cc, maipai_pages.h, maipai_pages_core.h, maipai_pages_unit.cc |
| patch `UI08` | UI08-game-buttons-inside-the-safe-area | maipai_games_core.h |
| patch `UI09` | UI09-single-overlay-screen-wifi-page-die-icon | maipai_more.cc, maipai_screens.h, maipai_screens_core.h |
| patch `UI11` | UI11-dim-floor-readable-night | maipai_face_tod_core.h, maipai_pages_core.h |
| patch `UI12` | UI12-games-engine-inputs-board-and-sounds | maipai_games_core.h, maipai_games_input_core.h, maipai_games_sfx_core.h |
| patch `UI13` | UI13-games-v2-draw-inputs-and-page | CMakeLists.txt, stackchan_display.cc, hal_head_touch.cpp, hal_imu.cpp and 6 more |
| patch `UI14` | UI14-do-it-buttons-and-no-copy-me | CMakeLists.txt, maipai_games.cc, maipai_games_core.h |
| patch `UI15` | UI15-ask-the-orb-dice-and-gentle-shake | CMakeLists.txt, hal_imu.cpp, maipai_fx.cc, maipai_fx.h and 5 more |
| patch `GM01` | GM01-games-use-the-full-height-and-no-subtitles | maipai_games_core.h, maipai_subtitles.cc |
| patch `GM02` | GM02-game-drag-bar-dismisses-the-game | maipai_games.cc, maipai_games_draw.h, maipai_games_input_core.h |
| patch `GM03` | GM03-game-effects-normalized-to-chime-loudness | maipai_games_sfx_core.h |
| patch `UI16` | UI16-apps-core-layout-words-and-sheet-tile | maipai_apps_core.h, maipai_pages_core.h, maipai_screens_core.h |
| patch `UI17` | UI17-apps-wall-timers-alarms-and-tabbed-settings | maipai_apps.cc, maipai_apps.h, maipai_pages.cc, maipai_pages.h and 1 more |
| patch `GM04` | GM04-games-icon-shape-ceil-action-and-xlarge-text | maipai_games_core.h |
| patch `GM05` | GM05-games-draw-icons-pop-and-bump | maipai_games_draw.h |
| patch `GM06` | GM06-remove-the-reaction-time-game | CMakeLists.txt, Kconfig.projbuild, maipai_games.cc, maipai_games.h |
| patch `NX01` | NX01-quick-sheet-lock-tile-and-listening-light-row | maipai_apps.cc, maipai_apps_core.h, maipai_pages.cc, maipai_pages_core.h and 1 more |
| patch `NX02` | NX02-info-tab-shows-every-row-no-ten-taps | maipai_apps.cc, maipai_apps_core.h, maipai_more.cc, maipai_version_core.h |
| patch `NX03` | NX03-one-surface-on-the-glass-sheet-and-pages-join-the-manager | maipai_pages.cc, maipai_pages.h, maipai_screens.h, maipai_screens_core.h |
| patch `NX08` | NX08-wall-tiles-with-pictures-colors-and-big-titles | maipai_apps.cc, maipai_apps_core.h, maipai_pages.h, maipai_pages_unit.cc |
| patch `NX09` | NX09-timers-preset-column-and-tall-rows-no-word-timer | maipai_apps.cc, maipai_apps_core.h |
| patch `UX02a` | UX02a-screen-palette | maipai_apps.cc, maipai_pages.cc, maipai_ui_style.h |
| patch `UX02b` | UX02b-screen-type-ladder | maipai_apps.cc, maipai_pages.cc |
| patch `UX02c` | UX02c-sheet-icon-labels | maipai_pages.cc, maipai_pages_core.h |
| patch `UX02d` | UX02d-info-tab-plain-words | maipai_apps.cc, maipai_apps_core.h |
| patch `UX07a` | UX07a-screen-fonts-with-accents | maipai_apps.cc, maipai_firstrun.cc, maipai_pages.cc, maipai_ui_style.h |
| patch `UX07b` | UX07b-screen-words-with-accents | maipai_apps.cc, maipai_apps_core.h, maipai_firstrun.cc, maipai_more.cc and 1 more |
| patch `UX07c` | UX07c-symbols-keep-their-font | maipai_firstrun.cc, maipai_pages.cc, maipai_ui_style.h |
| patch `UX10` | UX10-plain-words-home-link-original | maipai_pages.cc, maipai_pages_core.h |
| patch `SF62` | SF62-grid-game-engine-core-fourrow-memory | maipai_grid_c4_core.h, maipai_grid_core.h, maipai_grid_mem_core.h |
| patch `UX13a` | UX13a-settings-at-finger-size | maipai_apps.cc, maipai_apps_core.h |
| patch `SF63` | SF63-grid-games-on-the-unit-fourrow-and-match | maipai_games.cc, maipai_grid.cc, maipai_grid.h |
| patch `SF67` | SF67-grid-rule-sets-hangman-slide-snake-mines | maipai_grid_core.h, maipai_grid_hangman_core.h, maipai_grid_mines_core.h, maipai_grid_slide_core.h and 1 more |
| patch `UX13b` | UX13b-more-at-finger-size | maipai_more.cc |
| patch `SF70` | SF70-hangman-and-mines-on-the-unit | maipai_games.cc, maipai_grid.cc |
| patch `SF72` | SF72-grid-animation-layer-and-fourrow-chip-drop | maipai_games_sfx_core.h, maipai_grid.cc, maipai_grid_anim_core.h, maipai_grid_c4_core.h |
| patch `SF74` | SF74-flips-and-pops-for-memory-mines-hangman | maipai_grid.cc, maipai_grid_anim_core.h |
| patch `SF75` | SF75-bench-grid-frame-recorder | maipai_games.cc, maipai_grid.cc, maipai_grid.h |
| patch `SF76` | SF76-grid-inputs-swipes-long-press-vertical-flag | maipai_gesture_core.h, maipai_grid.cc, maipai_grid.h, maipai_grid_input_core.h and 1 more |
| patch `SF77` | SF77-2048-and-snake-on-the-unit | maipai_games.cc, maipai_grid.cc |
| patch `SF78` | SF78-redraw-only-what-moves | maipai_grid.cc |
| patch `UX13e` | UX13e-games-page-at-finger-size | maipai_apps_core.h, maipai_pages.cc, maipai_pages_core.h |
| patch `UX13c` | UX13c-control-sheet-at-finger-size | maipai_pages.cc, maipai_pages_core.h |
| patch `UX15` | UX15-shared-game-over-screen | maipai_game_over.h, maipai_game_over_core.h |
| patch `SF82` | SF82-grid-games-end-on-the-shared-game-over-screen | maipai_grid.cc |
| patch `SF84` | SF84-snake-start-grace-and-bench-events-for-grid-games | maipai_games.cc, maipai_grid.cc, maipai_grid_snake_core.h |
| patch `SF86` | SF86-data-pack-games-on-the-shared-game-over-screen | maipai_games.cc |
| patch `UX17` | UX17-question-and-answer-game-screens | maipai_qa.h, maipai_qa_core.h |
| patch `SF88` | SF88-question-games-on-the-unit | maipai_games.cc, maipai_qa_game.cc, maipai_qa_game.h, maipai_qa_state_core.h |
| patch `SF91` | SF91-installed-game-packs-join-the-games | maipai_games.cc |
| patch `SF94` | SF94-pantry-tellings-on-the-question-screens | maipai_qa_game.cc |
| patch `SF95` | SF95-2048-large-tiles-on-one-line | maipai_grid.cc |
| patch `SF101` | SF101-old-default-quick-actions-move-to-the-new-default | maipai_pages_core.h |
| patch `UX15c` | UX15c-game-over-neutral-end-after-sf82 | maipai_game_over.h, maipai_game_over_core.h |
| patch `UX18` | UX18-dice-poker | maipai_dicepoker.h, maipai_dicepoker_core.h |
| patch `UX21` | UX21-higher-or-lower | maipai_hilo.h, maipai_hilo_core.h |
| patch `UX22` | UX22-reversi | maipai_reversi.h, maipai_reversi_core.h |
| patch `SF107` | SF107-analog-tilt-for-games | maipai_games.cc, maipai_games.h, maipai_games_analog_core.h |
| patch `SF108` | SF108-write-back-the-migrated-quick-actions | maipai_pages_unit.cc |
| patch `UX26` | UX26-four-in-a-row-richer-look-bench | maipai_grid.cc |
| patch `UX15d` | UX15d-game-over-look | maipai_game_over.h, maipai_game_over_core.h, maipai_grid.cc |
| patch `SF109` | SF109-game-over-look-language-and-tones | maipai_game_over_wire.cc, maipai_game_over_wire.h, maipai_games.cc, maipai_grid.cc and 1 more |
| patch `UX18b` | UX18b-dice-poker-one-draw-callback | maipai_dicepoker.h |
| patch `UX23` | UX23-fleethunt-lite | maipai_fleethunt.h, maipai_fleethunt_core.h |
| patch `UX24` | UX24-paddleball | maipai_paddleball.h, maipai_paddleball_core.h |
| patch `UX25` | UX25-flyer | maipai_flyer.h, maipai_flyer_core.h |
| patch `UX27` | UX27-balance | maipai_balance.h, maipai_balance_core.h |
| patch `UX28` | UX28-maze | maipai_maze.h, maipai_maze_core.h |
| patch `UX29` | UX29-pack-engine-one-draw-callback | maipai_games.cc, maipai_games_draw.h |
| patch `SF111` | SF111-register-eight-games | maipai_games.cc, maipai_grid.cc |
| patch `SF115` | SF115-game-over-bench-times-the-flush | maipai_games.cc, maipai_grid.cc, maipai_qa_game.cc |
| patch `SF124` | SF124-quiet-blocks-only-games-that-need-sound | maipai_game_sound_core.h, maipai_games.cc, maipai_grid.cc, maipai_pages.cc |
| patch `UX32` | UX32-games-wall-cards | maipai_apps.cc, maipai_apps_core.h, maipai_game_cards_core.h |
| patch `UX35` | UX35-games-pager-cards | maipai_apps.cc, maipai_game_cards_core.h, maipai_game_cards_draw.h, maipai_pages.cc |
| patch `SF134` | SF134-game-score-aliases | maipai_game_aliases.h, maipai_games.cc, maipai_grid.cc |
| patch `SF297` | SF297-game-over-tap-names-itself | maipai_games.cc |
| patch `SF302` | SF302-game-over-root-lets-the-press-through | maipai_game_over.h |
| patch `SF311` | SF311-swipe-up-on-the-clock-opens-the-sheet-from-anywhere | maipai_gesture_core.h, maipai_pages.cc |
| patch `SF312` | SF312-page-swipes-start-in-the-middle-edges-are-40-px | maipai_gesture_core.h |
| patch `UX39` | UX39-paddleball-follows-the-finger-and-says-how | stackchan_display.cc, maipai_games.cc, maipai_games.h, maipai_grid.cc and 3 more |
| patch `UX40` | UX40-say-hi-speaks-through-the-host | maipai_pages_unit.cc |
| patch `UX41` | UX41-paddle-ball-takes-drags-in-the-side-strips-and-down | stackchan_display.cc, maipai_grid.cc, maipai_grid.h, maipai_paddleball.h |
| patch `GP01` | GP01-wall-page-change-draws-once | maipai_apps.cc |
