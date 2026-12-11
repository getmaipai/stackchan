# Shortcuts page (built, host half; owner's idea 2026-11-20)

Status: host half built (this note). The firmware half is patch SF316 (`firmware/patches/SF316-shortcuts-page-replaces-the-games-list-one-tap-rule-no-list-fling.patch`). Placement: the robot draws the grid and holds only the layout in RAM; the host keeps the layout, looks up the action and runs it. Verdict: REBUILD (the Games page it replaces is gone from the strip; the control sheet keeps its Games tile).

Swiping from the face shows a Shortcuts page, a grid of four or six buttons like a Stream Deck. A button is not for the robot and not a game page: pressing it makes the dashboard host do something. The robot sends only a shortcut id; the host looks up and runs the action. The page replaces the right-hand Games list page.

## Contract with the unit (fixed)

- Page name `shortcuts` replaces `games` in `host/maipai_body/pages_table.json` (`clock`, `timers`, `shortcuts`, `actions`, `frame`, `tiles`; default right side `["shortcuts"]`). `games` stays a control sheet item. `swipe_pages.migrate` reads a saved `games` page as `shortcuts`.
- Tool `self.shortcuts.set` with `{"n": 4 or 6 (0 clears), "buttons": [{"id": <=16 of [a-z0-9_-], "label": <=12, "color": "#RRGGBB", "icon": none|sun|cloud|rain|home|bell|heart|lamp|temp|check, "on": 1|0}]}`, up to n buttons. `on` 0 draws the button gray and not pressable. `self.pages.status` reports `shortcuts`: the button count.
- A press is a device event `{"kind": "shortcut", "id": "<id>"}`, polled with the other events (`self.robot.get_events`).
- The unit holds the layout in RAM only. The host sends it on save and on every connect (`Polish.on_connect`).

## Host half

| Piece | File |
|---|---|
| Model, rules, push, press dispatch | `host/maipai_body/shortcuts.py` (`ShortcutsService`, owned by `Polish.shortcuts`) |
| Saved under the unit settings key `shortcuts` | `unit_settings.py` (same rules as the service) |
| Routes | `GET /api/stackchan/unit/<id>/shortcuts`, `POST` the same path |
| Press from the first unit | `StackChanBehavior.on_shortcut`, called from `wake_on_touch` (not in the first look after a pause) |
| Press from other units | `other_unit_event_handlers` gets `ShortcutsService.on_events` |
| Home Assistant toggle | `host/maipai_packages/home_assistant/shortcut.py` and `HomeAssistant.toggle`; only while `[packages.home_assistant] enabled` |
| Dashboard | Personalize, `personalize/shortcuts` (`settings_ui_p_personalize.py`), a row in search and a link under Swipe pages; the preview is `pgShortcuts` in `settings_ui_pages.py` |
| Words | `i18n_pages.py`, keys `pg.sc.*` and `pg.icon.*`, English and Spanish |
| Stand-ins | `settings_sim.SimUnit` and `virtual_unit.VirtualUnit`: accept `self.shortcuts.set`, keep the layout, `press_shortcut(id)` queues a `shortcut` event (a gray or unknown button sends nothing) |

Action kinds, each tied to something that exists: `game` (the unit's `self.game.start` through `GameService`), `ha_toggle` (Home Assistant `homeassistant.toggle` for a light, switch, fan or input_boolean) and `dance` (`self.robot.dance`, one of the known dances). A button with no action, a game the unit does not hold, or a Home Assistant button while the package is off is pushed with `on` 0.

Rules: a button id is made (`b1`, `b2`, ...) when missing and is unique; the label is 1 to 12 plain characters (the same cleaning as the unit); the color is `#RRGGBB`; a smaller page than its button count is refused with a sentence that says what to do. A press of an unknown id, a malformed id or a repeat within 300 ms of the same id does nothing. The action runs on its own thread so the touch poll never waits. Nothing personal is logged (the kind of action only).

Brain half: with the own-LLM brain nothing more is needed. With the Home brain the same events, the same lookup and the same actions run: nothing here reads the brain.

Tests: `host/tests/test_shortcuts.py`, `host/tests/test_swipe_pages.py`.

## Firmware half (patch SF316, 2026-12-03)

- Page type `shortcuts` replaces `games` in the strip (a saved or sent `games` is read as `shortcuts`). `self.shortcuts.set` takes `{n, buttons}`; the unit keeps the layout in RAM only, allocated by the tool and freed by `n` 0, so no layout means no memory. `self.pages.status` reports `shortcuts`.
- A press is a tap on an enabled button: it logs `shortcut pressed: <id>` on dev images and queues the device event `shortcut` with the id for the host. Pressed state: bright fill and white border while the finger is down. A gray button is not clickable.
- One tap rule for every tappable page and screen: `maipai_pages_tap_gate` is registered before each CLICKED handler on pages, the control sheet, the Apps screens and More. A click counts only when the finger moved at most 12 px and lifted within 500 ms (`mgs_is_tap`).
- Removed: the Games list page, its scroll grid and its layout helpers (`mpg_gscroll_*`, `mpg_games_row`); a quit from a game returns to the paged games wall. The Apps, Settings, Timers and More lists no longer fling (scroll momentum off): they follow the finger and stop with it.
- Dev images (the developer update key) also carry the two finger tools `self.page.bench_tap` and `self.page.bench_swipe`, so touch can be checked over the air (the bench image is over the OTA size limit).

Checked on the robot (build 12683, dev image): a tap on a button logs one press; a gray button, a 900 ms hold, a 20 px drag and a swipe starting on a button press nothing; swipes change pages and the strip loops shortcuts, clock, face. Size: app image 3,937,376 bytes (SF315 dev image) to 3,941,424 (+4,048: the new page, the tap gate and the finger tools in dev images). Boot heap on build 12681: internal free 182,355 bytes, largest block 73,728. Not measured: the saving from removing the games page alone; the games page held up to eight cards while open, the Shortcuts page holds none when no layout is set. The virtual renderer does not link on main (LVGL memory backend and three stubs), so no Shortcuts goldens were drawn; `pshortcuts` is ready in `scripts/fw-face-render/hooks_banner.cc`.

## One tap rule everywhere (SF316, audit 2026-12-04)

A finger that drags past 12 px never clicks anything. Three layers hold it:

- **Input device (every screen).** `on_indev_click` in `maipai_pages_unit.cc` stops CLICKED and SHORT_CLICKED when the finger ended more than 12 px from where it went down. The lock keypad, first-run screens, the legacy sheet and Wi-Fi page are covered without per-object code.
- **Pages, Apps and More.** `maipai_pages_guard(obj)` also takes the pressed look off an object as soon as the finger drags past the slop, and keeps the 500 ms rule for a tap.
- **Running games.** A press on a game is remembered and acted on when the finger lifts, only if it did not drag. A swipe left or right on a board no longer places a piece, flips a card or hops. Drag games (paddle, slide, snake) read the lift as before.

Checked on the robot (build 12688, injected touch at 500 ms per swipe): 4 swipes across Shortcuts buttons pressed 0, a tap pressed; 21 games, 4 swipes each, 0 taps; tictactoe, fourrow and mines gave 3 taps for 3 taps and 0 for 3 swipes; the games wall started a game for a tap and for none of 5 swipes. Injected swipes shorter than about 200 ms can drop motion samples (the press and lift read the same point); use 400 ms or more.
