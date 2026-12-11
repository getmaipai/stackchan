# The screen kit, built (patch UX36): call sites, numbers, checks

Status: BUILT AS A DESIGN PROOF (2026-11-20, round 3: title and caption on every screen, then motion). The kit, the three setup screens and twelve system screens exist as header-only unit code in `firmware/patches/UX36-first-boot-ui.patch` and are drawn by the real renderer, but nothing on the unit calls them yet and the patch is not on `firmware/patches/ORDER`. The firmware track wires the call sites listed below; it also owns the hotspot, the portal page, the Wi-Fi password and the adoption states. The design is `unit-ui-kit.md` and `first-boot-screens.md`; the motion is in `unit-ui-motion-build.md`; the owner's review sheet is made by `scripts/virtual-unit/system_screens_sheet.py`.

## What the patch adds (four new files, no existing file changes)

| File | What it holds |
|---|---|
| `hal/maipai_boot_ui_core.h` | Pure C99: the color tokens, the contrast pairs, the 45 strings in six languages with the real accents (split into title and caption keys), the 15 screen ids (the first three are the setup screens) in the **screen registry**, the fixed layout positions (title bar, caption row, the boxes of the moving parts), the adopting ring steps, the dots phase, the QR module size, the Wi-Fi join text with its escapes, `mbu_short_name`. Host test: `host/tests/firmware/boot_ui_core_test.c`. |
| `hal/maipai_ui_motion_core.h` | The motion: easing, a timeline, one frame function per animation. See `unit-ui-motion-build.md`. |
| `hal/maipai_ui_kit.h` | The components as draw helpers into one layer: **screenTitle** and **screenCaption**, card, pill, status chip, progress ring, dots, QR card, 13 icons, the USB graphic, the Wi-Fi mark, the check and power strokes, the update bar, seven-bar digits, a stand-in face. No object of its own. |
| `hal/maipai_boot_ui.h` | `mbui::build(parent, screen, lang, params)` makes a screen: a root, ONE canvas object with one draw callback, the touch targets, and on the Wi-Fi screens the `lv_qrcode` object. `tick`, `set_step`, `set_finish`, `set_percent`, `set_quiet`, `set_pressed` move only what moves. |

Rules the code keeps: text 16 or 20 px only (Noto Sans basic); an 8 px grid (nothing within 8 px of the left, right and bottom glass edge and 3 px of the top, where the title's accent rule starts: tested); 56 px primary pills; no bitmap, no new font, no timer, no heap beyond the screen's own State; the signal-bars icon is never shown while waiting. The QR is LVGL's own `lv_qrcode` (`CONFIG_LV_USE_QRCODE=y` is already in `firmware/sdkconfig.defaults`); no other QR code is used, copied or written here.

## Title and caption (owner rule, 2026-11-20)

Every screen has a **title** and, separately, a calmer **caption**. Two kit components with fixed positions (the numbers are `MBU_TITLE_*` and `MBU_CAP_*` in the core, tested in pixels by `test_boot_ui.py` in six languages):

| Component | Style | Position |
|---|---|---|
| screenTitle | 20 px, text color, one line (the 16 px font if a title is wider than the row), a 32 by 3 px accent rule above it | the 32 px top bar: rule at rows 3 to 5, text baseline at y 24, left margin 16 or centered (the splash and status screens) |
| screenCaption | 16 px, or 20 px when it is the only instruction, text2 color, one line; a line too wide at 16 px breaks at a space into two 16 px rows | the row y 200 to 224; two rows end at y 224 |

Dynamic status (a network name, a step) is a caption, never a title. The registry (`MBU_SCREENS` in the core) makes every screen declare a title string, and a caption string or an explicit reason it has none. `mbu_screen_registry_check` fails a screen with no title (1), neither a caption nor a reason (2), both (3), a title or caption that is not one of its own strings or not in the table, a fake id (4), or an empty reason (5); the C test runs it on every screen and on made-up ones, and `test_boot_ui.py` mutates the patch text to prove the test goes red. The three screens with no caption say so: the Wi-Fi list ("the networks are the content"), the settings roots ("the rows are the content") and quick settings ("the tiles are the content").

| Screen | Title key | Caption key | Title |
|---|---|---|---|
| `wifi_setup` | `WIFI_TITLE` Set up Wi-Fi | `WIFI_SCAN` Scan to join (`WIFI_RETRY` Try again is an added line at the right of the code) | centered |
| `adopting` | `ADOPT_TITLE` Setting me up | `STEP_START`, `STEP_WIFI`, `STEP_FIND`, `STEP_FACE` by step; `STEP_APPROVE` (step 5) and `STEP_CHECK` (step 6) when the host closed the connection before its hello (UX36d); `STEP_SETUP` is the single caption of the firmware's placeholder; the hello frame has no title (it is the face screen) | centered |
| `connect_computer` | `USB_START_TITLE` Start setup / `USB_FINISH_TITLE` Finish setup | `USB_START_LINE` / `USB_FINISH_LINE` | centered |
| `wait_adopt` | `WAIT_TITLE` Waiting for adoption | `WAIT_LINE` Open the dashboard on your computer and press Adopt (two 16 px rows, broken between words; the one string allowed over 44 characters, cap 56) | centered |
| `boot` | `BOOT_TITLE` | `BOOT_CAPTION` | centered |
| `conn_wifi`, `conn_home` | `CONN_TITLE` | `STEP_WIFI`, `CON_HOME` | centered |
| `update` | `UPD_TITLE` | `UPD_CAPTION` | centered |
| `update_done` | `UPD_DONE_TITLE` | `UPD_DONE_CAPTION` | centered |
| `update_refused` | `UPD_REFUSED_TITLE` | `UPD_REFUSED_CAPTION` | centered |
| `error` | `ERR_TITLE` | `ERR_CAPTION` | centered |
| `wifi_list` | `WL_TITLE` | none | left |
| `settings` | `SET_TITLE` | none | left |
| `quick_settings` | `QS_TITLE` | none | left |
| `reset` | `RESET_TITLE` | `RESET_CAPTION` | centered |
| `change_wifi` | `CHANGE_WIFI_TITLE` | `WIFI_SCAN` | left (the Cancel pill sits at the right of the bar) |

The setup screens keep the keys of `first-boot-screens.md` (`wifi_scan`, `step_*`, `usb_*_line`); the system screens use `<screen>_title` and `<screen>_caption`. The old keys `UPD_WARN`, `BOOT_HINT`, `UPD_DONE_HINT`, `UPD_REFUSED_FIX` and `UPD_REFUSED_FIX2` are gone (renamed to the caption keys, the two refused-update lines merged into one caption).

## The three setup screens

| # | Screen id | Shown |
|---|---|---|
| 1 | `MBU_SCR_WIFI_SETUP` | the title, the QR (152 px card at the left, 4 px a module for a version 3 code), at its right the Wi-Fi mark (three arcs, pulsing) and the network name chip, and the caption "Scan to join"; `retry` adds one line "Try again" between the mark and the chip |
| 2 | `MBU_SCR_ADOPTING` | the title "Setting me up", one ring (128 px) with three dots inside it, the step as the caption at 0, 33, 66, 100 percent; step 4 draws a check in the ring, then the face with "Hello, I'm Nova"; steps 5 and 6 are the two added captions below (the ring at 66 percent, no check) |
| 3 | `MBU_SCR_CONNECT_COMPUTER` | the title "Start setup" or "Finish setup", the USB graphic (the plug grows toward the viewer and clicks into the port), the instruction as the caption: "Plug me into your computer" or "Open the dashboard on your computer" |

### The adopting screen has two more captions (UX36d, firmware request 2026-11-20)

When the host closes the connection before its hello, the robot is on Wi-Fi and the computer has not approved it. Step 5 shows `MBU_S_STEP_APPROVE` "Waiting for your computer to approve" while the host refuses; after 30 s of that, step 6 replaces it with `MBU_S_STEP_CHECK` "Check the dashboard". Both steps draw the ring at 66 percent (the same arc as step 2, so it eases back from 100 percent when it comes after step 3), the three dots keep turning, and there is never a check or the face. The caption cross-fades as for steps 1 to 4. `MBU_ADOPT_STEPS` stays 4 (the progress percent and the end); `MBU_ADOPT_LAST` is 6, the highest step `set_step` takes (a larger number is 6). Six languages (en es written; fr de pt it drafts). The English approve line is 36 characters, over 24: it is listed with the 16 px fallback and breaks between words into two 16 px rows ("Waiting for your computer to" / "approve"); "Check the dashboard" fits one 20 px row. Goldens: `boot-ui-adopting-approve` and `boot-ui-adopting-check` (English) and `-es`; scenario names are the same; the review sheet has a row for each step.

### Screen 3 has a waiting sub-state (UX36c, owner tweak 2026-11-20)

`connect_computer` is shown by USB state, three variants in the flow connect_computer, wait_adopt, adopting, regular face:

| Variant | Screen | Shown |
|---|---|---|
| (a) not on a computer | `MBU_SCR_CONNECT_COMPUTER` (name `connect_computer`) | "Start setup" or "Finish setup", "Plug me into your computer", the plug zoom-in (`usb_plug`) |
| (b) a computer is on the USB port, the install has not started | `MBU_SCR_WAIT_ADOPT` (name `wait_adopt`, registry id last, after the system screens; `MBU_SETUP_SCREENS` stays 3: it is the fourth screen of the flow, a sub-state, not a fourth setup screen id) | title "Waiting for adoption" (`MBU_S_WAIT_TITLE`), caption "Open the dashboard on your computer and press Adopt" (`MBU_S_WAIT_LINE`, two 16 px rows), the USB mark with the plug seated and three pulsing dots under it (`wait_dots`, y 160, 400 ms a step, 8 fps); quiet and night mode hold the middle dot |
| (c) the install starts | `MBU_SCR_ADOPTING` | takes over (the flash resets the robot, then the adopting screen shows) |

Own screen id, not a variant flag of `connect_computer`: it has its own registry entry, strings, animation and golden, and `set_finish` stays a text swap of screen 3 only. The dots are the `dots` frame function at another y (`mum_dots_frame_at`, `MBU_WAIT_DOTS_Y` 160 against 176, so the two caption rows keep clear air); no new frame code. Call site, the firmware's state `unadopted_usb_connected`: build `MBU_SCR_WAIT_ADOPT` instead of `MBU_SCR_CONNECT_COMPUTER` while a computer is on the USB port and the install has not started; `tick` only. Detection: `usb_serial_jtag_is_connected()`, which follows the host's SOF packets (a charger never counts), debounced: on after 1,000 ms steady, off after 500 ms without it; unplugging returns to `connect_computer` (a). Goldens: `boot-ui-wait-adopt` (English) and `-es -fr -de -pt -it` (fr, de, pt, it are drafts).

Every other case shows the regular face screen. The pairing digits, the code box, the URL line, the separate error screens and the welcome screen of round 1 are gone from the code, the tests and the goldens. `MBU_SCR_CHANGE_WIFI` (Settings, Wi-Fi, Change Wi-Fi: screen 1 with its own title and a Cancel pill, top right, 112 by 48 px touch target) and `MBU_SCR_RESET` are system screens, not a fourth and fifth setup screen.

## How a caller uses a screen

```
char join[96];
mbu_wifi_join_text(ssid, password, join, sizeof(join));   // WIFI:T:WPA;S:<ssid>;P:<password>;; with the escapes a phone needs
mbui::Params prm;                                          // only the fields a screen needs
prm.ssid = ssid; prm.join = join; prm.quiet = night_mode;  // copied: the buffers need not outlive build()
mbui::Screen s = mbui::build(lv_screen_active(), MBU_SCR_WIFI_SETUP, lang, prm);   // lang 0 en, 1 es, 2 fr, 3 de, 4 pt, 5 it
// from the display timer, at most 15 times a second:   mbui::tick(s, ms_since_shown)
// adoption moved on:                                    mbui::set_step(s, step, ms_since_shown)
// the connect screen changes variant:                   mbui::set_finish(s, true, ms_since_shown)
// update progress:                                      mbui::set_percent(s, percent)
// quiet or night mode starts or ends:                   mbui::set_quiet(s, on, ms_since_shown)
// leaving: lv_obj_delete(s.root)                        (the State, the QR image and every object go with it)
```

The hotspot password: 10 letters and digits keep the code at version 3 (29 modules, 4 px a module, 148 px of the 152 px card). 11 to 30 characters make version 4 (33 modules, 3 px a module). A longer text than 213 bytes draws no code (`mbu_qr_size_for_len` returns 0): shorten the password. `\ ; , : "` in the name or the password are escaped by `mbu_wifi_join_text`; letters and digits need none. A frame decodes with the system decoder (`swift scripts/qr-decode-check.swift host/tests/golden/screens/boot-ui-wifi-setup.png` gives the join text back).

## Call sites for the firmware track, by state (overlay tree of 2026-11-20)

The overlay tree has no adopted or unadopted flag yet: the firmware track adds it. All line numbers are in `firmware/main/hal/board/stackchan_display.cc` of the overlay tree (`.runs/fixtree`, the ORDER series plus UX36) unless said otherwise, and the quoted text is the search key.

| State | Today (line, text) | New screen | Parameters and moves |
|---|---|---|---|
| Unadopted, no USB computer connected | 2447 to 2471: status WIFI_CONFIG_MODE and friends call `ShowBootCover("Wi-Fi setup needed", 2, 1)`; 479 and 480: `"Connecting to Wi-Fi..."` at power on | `MBU_SCR_CONNECT_COMPUTER`, `finish = false` | none; the plug plays on `tick`. An unadopted robot has no hotspot and no page, so the Wi-Fi cover must not show here. |
| Unadopted, USB computer connected, install not started (`unadopted_usb_connected`) | none today | `MBU_SCR_WAIT_ADOPT` | none; the dots play on `tick`. Debounce `usb_serial_jtag_is_connected()`: on after 1,000 ms steady, off after 500 ms without; off returns to `MBU_SCR_CONNECT_COMPUTER` |
| Unadopted, USB computer connected, the install started (the host is doing the setup) | none today | `MBU_SCR_ADOPTING` | `set_step` 0 "Getting started...", 1 "Joining your Wi-Fi...", 2 "Finding your computer...", 3 "Getting my face...", then 4 with `name` (the check, then the face screen with the hello). Send the step when the host reports it; the ring eases from where it is. If the host closes the connection before its hello (the robot is on Wi-Fi, the computer has not approved it): `set_step(s, 5, ms)` "Waiting for your computer to approve", and `set_step(s, 6, ms)` "Check the dashboard" after 30 s of that. |
| Adopted, needs Wi-Fi (no saved network works) | 2452 to 2454 and 2466 to 2468: `ShowBootCover("Wi-Fi setup needed", 2, 1)`; 2268 to 2284: the hotspot name and address become `boot_label_` text | `MBU_SCR_WIFI_SETUP` | `ssid` is the hotspot name, `join` from `mbu_wifi_join_text` with the hotspot's random WPA2 password; stop parsing the hint text (no address, no code on screen). A failed join returns here with `retry = true`. |
| Settings, Wi-Fi, Change Wi-Fi | the Wi-Fi pane of `maipai_more.cc` | `MBU_SCR_CHANGE_WIFI` | as the row above; the Cancel pill is `s.hit[0]`; attach the firmware's click callback there |
| Adopted, joining Wi-Fi (a later boot with a saved network) | 479 and 480, 2459: `ShowBootCover("Connecting to Wi-Fi...", 1)` | `MBU_SCR_CONN_WIFI` (a kept system screen, not a setup screen) | dots move with `tick`; `MBU_SCR_CONN_HOME` for 700 to 702 and 2457: `ShowBootCover("Connecting to Home...", 1[, 0])` |
| Power on | the boot cover | `MBU_SCR_BOOT` | the logo draws in, then the dots turn |
| Adopted, online | `HideBootCover` (status STANDBY) | the regular face screen | none |
| Adoption was started and no computer is doing it | none today | `MBU_SCR_CONNECT_COMPUTER`, `finish = true` (or `set_finish(s, true, ms)` on a screen that is up) | none |
| Settings, Reset | none today | `MBU_SCR_RESET` | the ring plays on `tick` while the erase runs |

Other call sites that stay as in round 1: `ShowUpdateCover(percent)` at 758 and 763 to 785 draws `MBU_SCR_UPDATE` (a bar now, not a ring), `MBU_SCR_UPDATE_DONE`, `MBU_SCR_UPDATE_REFUSED` (line 771 holds the words); `MBU_SCR_ERROR` has no call site today; `MBU_SCR_WIFI_LIST`, `MBU_SCR_SETTINGS` and `MBU_SCR_QUICK_SETTINGS` are drawn for the title and caption rule and do not replace the stock panels yet (`maipai_more.cc`, the control sheet). The `"Waiting for Home to approve me"` cover (line 700) has no screen any more: the owner's list removed the pairing screen, so that wait shows the connecting screen until the firmware track decides what a pairing wait looks like.

## The robot's Wi-Fi page (the phone side)

The review sheet draws a mock next to screen 1, following `first-boot-screens.md`: title "Set up Wi-Fi", a Networks list (strongest first, lock icons, ending with Other network), Password with Show, Connect and one status line. The spec decided there is no setup code field (the QR carries the hotspot password), so the mock has none; the brief's open point on a code field is shown as a struck dashed block, marked as closed by the spec. The mock is HTML, not the real page.

## Numbers (measured by `scripts/virtual-unit/system_screens_sheet.py`)

| Screen | Entry frame flush | Objects | Motion |
|---|---|---|---|
| Wi-Fi setup (both variants) | 76,800 px | 3 | `wifi_pulse`: 232 / 711 changed px mean / worst |
| Change Wi-Fi | 76,800 px | 4 | `wifi_pulse` |
| Adopting (all steps) | 76,800 px | 2 | `adopt_run`: 221 / 1,650 |
| Connect to computer (both variants) | 76,800 px | 2 | `usb_plug`: 531 / 2,688 |
| Waiting for adoption | 76,800 px | 2 | `wait_dots`: 48 / 176 (rule 6,500 / 16,000) |
| Boot | 76,800 px | 2 | `boot_logo`: 42 / 264 |
| connecting Wi-Fi, connecting Home | 76,800 px | 2 | `dots`: 48 / 176 |
| update at 62 percent | 76,800 px | 2 | `update_shine`: 294 / 2,405 |
| update installed | 76,800 px | 2 | `done_check`: 30 / 111 |
| Reset | 76,800 px | 2 | `reset_ring`: 336 / 490 |
| update refused, error, Wi-Fi list, settings, quick settings | 76,800 px | 2 to 6 | static |

The full per-animation table (tiles, flushed px, CPU time, state bytes, the entry costs) is in `unit-ui-motion-build.md` and the sheet. The unit's entry frame is flush-bound: 76,800 px at 0.85 ms per 1,000 px is about 65 ms, inside the 100 ms rule (the b85 bench measured 56 to 96 ms for the game-over entry frame). The host draw takes 20 to 70 microseconds, a relative number only.

Resources: the patch is about 27 KB of flash (xtensa gcc 15 `-Os`, the unit's flags, on a probe object that references the kit, the motion core and every screen, less the probe's own code: 17.1 KB code, 3.1 KB literals, 6.8 KB words and tables; the 13-icon function is 3.7 KB of it; round 2 was 18.8 KB for 12 screens and 30 strings: the rest is 3 more screens, 11 more strings, the registry and 4.7 KB of motion). Internal RAM: 0 B at rest; 0.7 to 1.1 KB while a screen shows (2 to 4 objects and a 432 B State that holds the animation state); about 3.1 KB on the Wi-Fi setup screens (the code's 1-bit image, 116 by 116 px, about 1.9 KB, plus a 0.2 KB encoder scratch inside the entry call); no PSRAM. Against `docs/dev/gate-numbers.md` (internal RAM median 86,000 B against a 40,000 B gate, lowest 39,800 B against 24,000 B; `docs/dev/resource-budget.md` is not written yet and Tailscale is not in those numbers) the worst screen is about 7 percent of the median headroom and about 20 percent of the lowest (estimates, if LVGL's heap is internal RAM).

## Checks

- `cd host && python -m pytest -q tests/test_boot_ui.py tests/test_ui_motion.py`: the core tests against the patch text, exactly three setup screens, six languages, fit (one row or a proven two-row break), the registry (a screen with neither a caption nor a reason, a fake id, no title: each fails), the title bar and caption row in pixels in six languages, contrast, em dashes, no bitmap or timer, no other QR code, objects, nothing near the glass edge, the goldens (and no golden of a removed screen), the motion, the sheet.
- `python3 scripts/virtual-unit/system_screens_sheet.py OUT.html`: the review sheet.
- Frames: add `UX36-first-boot-ui.patch` to `ORDER` locally (and take the line out again), `bash scripts/virtual-unit/build-face.sh`, `bash scripts/virtual-unit/build-screens.sh`, then `python3 scripts/virtual-unit/scenarios.py --update boot-ui-wifi-setup ...`. `boot_render` takes `screen NAME LANG key=value`, `tick`, `advance`, `anim`, `adopt`, `finish`, `quiet`, `timeit`, `diffbegin` and `diffend`, `objcount`, `widths`, `qrinfo`, `screens`, `anims`.
- After a flash, once the call sites exist: each screen draws with its title in the top bar and its caption in the row below, text at least 16 px, the Wi-Fi code scans from a phone at arm's length and joins the hotspot, the animations play without flicker, a pill held down shows its pressed look, and the bench entry frame stays under 100 ms.

## Findings for the design notes (the dispatcher edits them)

1. The spec says a "32 px top bar" with the accent rule "above the text" and the baseline at y 24. The 20 px font has a 28 px line and an 8 px base line, so the line box starts at y 4 and the rule can only sit at rows 3 to 5. A filled bar would break the 8 px glass-edge rule, so the bar is the reserved row, not a fill. The edge test keeps the top 3 rows clear and the other three edges 8 px clear.
2. The motion note puts the Wi-Fi mark "above the QR". A 32 px bar, a 40 px mark, a 152 px code and a 24 px caption row add up to 248 px on a 240 px glass. The mark sits in the column at the right of the code, with the name chip under it, which keeps the 56 by 40 px region.
3. The motion note says the update screen's bar fills; round 1's update screen was a ring with digits. It is a bar with the digits above it now.
4. The finish line "Open the dashboard on your computer" is 35 characters (fr 42). Measured: es and pt fit one row at 20 px (276 and 271 px of 288), de and it fit one row at 16 px (273 and 240 px), en (300 px) and fr (320 px) do not and break into two 16 px rows. The caption rule lets a caption use two rows ending at y 224, so the plug box ends at y 166, above the two-row start at y 186. The string limit in the test is 44 characters for strings with a listed fallback.
5. Reset, Change Wi-Fi and Quick settings are named in the title and caption rule but have no layout in the notes. I drew them minimal (a ring with an arc and "Erasing my settings...", screen 1 with a Cancel pill, four tiles). Their strings are mine.
6. `STEP_SETUP` ("Setting me up...") stays in the table as the firmware placeholder's one caption; the four step captions are the richer option.
7. The Wi-Fi password length decides the QR size (see above): the firmware track picks 10 letters and digits, or accepts 3 px modules.
8. "Waiting for Home to approve me" (line 700) has no screen in the owner's list; see the call site note.
9. The unit still has no 48 px digit font; the only digits left are the update percent, drawn with the clock page's seven bars.
10. Entry costs are unchanged from round 2 for every screen: every entry flushes the whole glass once (about 65 ms on the unit).
