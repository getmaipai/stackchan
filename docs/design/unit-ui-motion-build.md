# The screen motion, built (patch UX36): numbers and call sites

Status: BUILT AS A DESIGN PROOF (2026-11-20, round 3). Every animation of `unit-ui-motion.md` exists as header-only unit code in `firmware/patches/UX36-first-boot-ui.patch` and is drawn by the real renderer. Nothing on the unit calls it yet and the patch is not on `firmware/patches/ORDER`. The firmware track wires the 15 fps tick listed below. The design is `unit-ui-motion.md`; the screens are in `unit-ui-kit-build.md`; the owner's review sheet plays every animation (`python3 scripts/virtual-unit/system_screens_sheet.py OUT.html`).

## What the patch adds for motion

| File | What it holds |
|---|---|
| `hal/maipai_ui_motion_core.h` | Pure C99, no LVGL, no clock, no heap, no math library (a 91 entry sine table). The easing functions (`mum_ease_out`: 1 - (1 - t)^3, `mum_ease_inout`: the smooth step, both in permille and never decreasing), a tiny timeline (`mum_tl_t`), the dirty-rectangle list (`mum_dirty_t`, at most 4 rectangles, plus a `full` flag for the one full frame), one frame function per animation, the animation table (`MUM_ANIMS`: rate, loop, entry, state bytes) and the regions (`mum_regions`). The caller passes the time; a quiet flag returns the still frame; the same time gives the same frame. Host test: `host/tests/firmware/ui_motion_core_test.c`. |
| `hal/maipai_boot_ui.h` | The draw hooks: `tick(screen, ms)` asks the core for the frame at `ms`, keeps its state in the screen's State and calls `lv_obj_invalidate_area` once per dirty rectangle. One draw callback paints the state. `set_step`, `set_finish`, `set_percent` and `set_quiet` start the moves that depend on the firmware. No per-frame bitmap, no allocation per frame, no timer. |
| `hal/maipai_ui_kit.h` | The drawing helpers the motion needs: `wifi_mark`, `check_stroke`, `power_mark`, `bar` with its shine, `ring_arc`, `usb_graphic` (the plug scaled through the core's transform), and the 4 step color `mix`. |

Rules the code keeps (`unit-ui-motion.md`): 15 fps ceiling, ease-out for entering, the smooth step for loops, never linear and never bouncing (the one bounce is the plug's 2 px click), 300 to 600 ms for a move or fade, 1.2 to 2.4 s for a calm loop, text fades in 4 steps of its color, quiet and night mode show the still, one draw callback, dirty rectangles only, at most 16,000 px worst and 6,500 px mean per frame, a moving part on a flat region, no allocation per frame.

## The animations

| Animation | Screens | Rate | Loop | What moves | Region |
|---|---|---|---|---|---|
| `wifi_pulse` | Wi-Fi setup, Change Wi-Fi | 10 fps | 1.8 s | three arcs of a small Wi-Fi mark pulse outward, one at a time (ease-in-out, 600 ms each); the network name fades in once (4 steps, 400 ms); the QR is static | the mark's 56 by 40 px box; the name chip during the entry |
| `adopt_run` | Adopting | 15 fps | a 10 s demo | the ring eases to 33, 66, 100 percent (ease-out, 600 ms); the caption fades out and in (4 steps, 400 ms); three dots turn inside the ring; at step 4 a check draws itself (two segments, 400 ms), holds 300 ms, then the face screen with the hello; steps 5 and 6 (UX36d, the host has not approved) ease the ring to 66 percent, cross-fade to their caption and keep the dots turning, never a check (the demo itself still plays steps 0 to 4) | the ring box (144 px square), the caption row; the face is the one full frame |
| `usb_plug` | Connect to computer | 15 fps | 2.4 s | plug and cable start at 55 percent and 28 px short, grow toward the viewer (ease-out, 900 ms) and click into the port (a 2 px bounce, a highlight on the port that settles lit); hold 600 ms; fade over 300 ms; loop. The title and the instruction swap with a fade (400 ms) when `finish` changes | one 172 by 96 px box |
| `boot_logo` | Boot | 15 fps | 2.4 s | the logo mark draws in (stem, then arc, 600 ms), then holds while the dots turn | the mark box and the dots |
| `update_shine` | Update progress | 15 fps | a 7.5 s demo | the bar fills; a pale slice crosses the filled part every 1.5 s (900 ms crossing) | the bar rectangle and the digits |
| `done_check` | Update installed | 15 fps | 1.2 s | a check draws itself (400 ms) and holds | the check box |
| `reset_ring` | Reset | 15 fps | 1.8 s | a quarter arc turns once around the ring (ease-in-out); only its tail and its head are redrawn | the ring box |
| `dots` | Connecting Wi-Fi, Connecting Home | 8 fps | 2.4 s | three waiting dots, 400 ms a step | the dots box |
| `wait_dots` | Waiting for adoption (`wait_adopt`) | 8 fps | 2.4 s | three dots take turns under the USB mark, 400 ms a step; quiet holds the middle dot | the dots box at y 154 to 166 |

The still of every animation is its last entry frame: Wi-Fi arcs all at level 3, plug seated and port lit, logo drawn, check drawn, the adopting step's caption at full color, the update bar without its shine, the Reset arc at the top. The goldens `host/tests/golden/screens/boot-ui-*.png` are these stills.

## Numbers (measured by `boot_render` with `PERF=1`, every frame of a loop at the animation's own rate)

Changed px are pixels that differ from the frame before; tiles count them in 16 by 16 tiles; flushed px are what the display is asked to send (the dirty rectangles). Rule: 6,500 mean and 16,000 worst. CPU time a frame is the host's, relative only (the unit is slower); `timeit frame N` prints it.

| Animation | Frames | Changed px mean / worst | 16 px tiles mean / worst | Flushed px mean / worst | CPU time a frame (host) | State bytes |
|---|---|---|---|---|---|---|
| `wifi_pulse` | 17 | 232 / 711 | 1,054 / 2,560 | 2,782 / 6,848 | 16 us | 4 |
| `adopt_run` | 148 | 221 / 1,650 | 1,304 / 9,472 | 1,855 / 12,352 | 8 us | 8 |
| `usb_plug` | 35 | 531 / 2,688 | 2,706 / 7,424 | 3,323 / 8,199 | 15 us | 6 |
| `boot_logo` | 35 | 42 / 264 | 343 / 2,048 | 791 / 3,376 | 4 us | 2 |
| `update_shine` | 111 | 294 / 2,405 | 922 / 6,656 | 1,962 / 10,400 | 5 us | 4 |
| `done_check` | 17 | 30 / 111 | 376 / 1,792 | 1,106 / 3,136 | 5 us | 1 |
| `reset_ring` | 26 | 336 / 490 | 1,723 / 2,560 | 1,343 / 1,920 | 23 us | 2 |
| `dots` | 18 | 48 / 176 | 398 / 1,536 | 186 / 672 | 2 us | 1 |
| `wait_dots` | 18 | 48 / 176 | 398 / 1,536 | 186 / 672 | 5 us | 1 |

Over the entries only (the part of the loop before it settles, where every frame moves): `usb_plug` 16 frames, 494 / 1,329 changed, 4,080 / 7,424 tiles, 5,214 / 8,199 flushed; `wifi_pulse` 4 frames, 398 / 711, 1,536 / 2,560, 4,544 / 6,848; `adopt_run` 9 frames, 328 / 938, 1,792 / 4,864, 3,146 / 9,216; `boot_logo` 9 frames, 87 / 264, 711 / 2,048, 2,778 / 3,376; `done_check` 6 frames, 87 / 111, 1,066 / 1,792, 3,136 / 3,136. Every one is inside the rule: **no animation needs its still fallback.** (The first version of the plug repainted one box around plug and cable and flushed 6,787 px a frame over its entry, over the 6,500 mean; it now repaints the cable and the plug as two boxes.)

The adopting demo has one full frame: the face screen with the hello appears in one repaint (45,056 px in tiles, 76,800 flushed), the same one-off cost as any screen entry (about 65 ms on the unit at 0.85 ms per 1,000 px, inside the 100 ms rule). It is left out of the means above and counted on its own. Every frame drawn from the dirty rectangles equals a full redraw of the same frame (0 px off, tested for every frame of every loop). The Wi-Fi mark's 56 by 40 px box and the dots' box are the only things that repaint while the Wi-Fi setup screen and the adopting ring wait.

Memory: 0 B of RAM at rest; the animation state is 1 to 8 bytes inside the screen's State (432 B in all, one per screen, freed with it); a frame needs a 26 B dirty list on the stack; nothing is allocated per frame. Flash: the motion core and its drawing helpers are about 4.7 KB of code (xtensa gcc 15 `-Os`, the unit's flags: the frame functions 0.1 to 0.7 KB each, the easing, boxes and dispatcher about 1.5 KB shared); the patch as a whole is about 27 KB (17.1 KB code, 3.1 KB literals, 6.8 KB words and tables). An animation that is off (quiet, night, a screen without one) costs nothing: no tick, no invalidate.

## Call sites for the firmware track

1. **The tick.** The existing 30 ms display timer calls `mbui::tick(s, ms_since_shown)` while a screen shows. Call it at most 15 times a second (`MUM_FRAME_MS` is 66); a tick in which nothing moved invalidates nothing, so a faster call is harmless but wasteful. Pass milliseconds since `mbui::build`; the core never reads a clock. Stop calling it when the screen is deleted (`lv_obj_delete(s.root)` frees the State).
2. **Quiet and night mode.** Build with `prm.quiet = true`, or call `mbui::set_quiet(s, true, ms)` when the mode starts and `false` when it ends. In quiet mode `tick` moves nothing and the still frame stays on the glass. Wire it to the same flag that already quiets the face's motion.
3. **Adopting.** `mbui::set_step(s, step, ms)` on every host report (0 getting started, 1 joining Wi-Fi, 2 finding the computer, 3 getting my face, 4 done). The ring eases from where it is; the caption fades; step 4 draws the check, holds, then the face screen replaces the ring screen (the face code draws the real face and its own blink). When the host closes the connection before its hello, call `set_step(s, 5, ms)` ("Waiting for your computer to approve", two 16 px rows) and 30 s later `set_step(s, 6, ms)` ("Check the dashboard"): the ring eases to 66 percent, the dots keep turning, the caption cross-fades, no check and no face; the cost is the ring's move once, then the dots box.
4. **Connect to computer.** `mbui::set_finish(s, true, ms)` when an adoption was started and no computer is doing it: the title and the instruction fade between "Start setup" and "Finish setup" while the plug keeps playing.
5. **Update.** `mbui::set_percent(s, pct)` for every progress report (it repaints the digits and the change of the fill); the shine runs on `tick`. At most 4 reports a second keeps the digits repaint (an 8,960 px box) well inside the mean.
6. **Update installed, Boot, Reset, Wi-Fi setup, Change Wi-Fi, the connecting screens, Waiting for adoption:** `tick` only. Waiting for adoption (`MBU_SCR_WAIT_ADOPT`, firmware state `unadopted_usb_connected`) is built instead of Connect to computer while `usb_serial_jtag_is_connected()` (host SOF packets, a charger never counts) has held 1,000 ms; it goes back to Connect to computer after 500 ms without; the adopting screen takes over when the install starts. The loop and the cost rule (6,500 mean, 16,000 worst changed px) are met with room: the cost is the dots box alone.
7. **Tick budget on the unit.** The host CPU times above are 2 to 23 microseconds a frame; the flush is what costs (flushed px at 0.85 ms per 1,000 px: the worst frame, `adopt_run` at 12,352 px, is about 10 ms; the plug's worst 8,199 px about 7 ms; both inside the 66 ms frame). The bench check after a flash is the real number.

## Checks

- `cd host && python -m pytest -q tests/test_ui_motion.py`: the motion core's C test against the patch text (easing endpoints and monotonic, every frame's dirty rectangles inside the region, quiet gives the still, same time same frame, a changed frame is invalidated and an unchanged one is not, the plug only grows, the click is 2 px, one Wi-Fi arc at a time, the shine stays on the bar), five mutations that must turn it red, the renderer's cost of every animation against the rule, the dirty rectangles equal to a full redraw, quiet equal to the still at any time, nothing within the glass edge, and the sheet.
- `python3 scripts/virtual-unit/system_screens_sheet.py OUT.html`: one self-contained page with every animation playing beside its still, play and pause, the still under `prefers-reduced-motion`, and the cost table.
- Frames: `boot_render` takes `anim NAME N|Nms` (play an animation at its own rate up to a frame or a time and leave it on screen), `diffbegin` and `diffend NAME` (changed px, tiles, flushed px, mismatch against a full redraw), `timeit frame N`, `anims`, `quiet 0|1`, `finish 0|1`, and `quiet=0` on `screen` (the default is the still).
- After a flash, once the call sites exist: each animation plays at its rate without flicker or tearing; the plug's click shows; quiet and night mode show the stills; the bench frame time stays inside 66 ms.

## What is not done

The face's own blink on the adopting screen (the face code's), any run on a unit, the firmware tick, and the hold on the check before the hello is 300 ms by my choice (the design says only that the check draws before the hello). The Reset, Change Wi-Fi and Quick settings screens are minimal: they carry the title and caption rule and the motion, and their words are my guess at what the firmware track wires.
