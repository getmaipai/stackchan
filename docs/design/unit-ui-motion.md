# Robot screen motion (design)

Status: DESIGN (2026-11-20). Gentle motion for the setup and system screens of `unit-ui-kit.md` and `first-boot-screens.md`. Small touches show how polished the product is; the budget decides what stays. Not built, not run on a unit.

## Motion tokens

| Token | Value |
|---|---|
| frame rate | 15 fps ceiling (66 ms a frame); loops may run at 8 to 10 fps when that looks the same |
| easing | ease-out for entering (cubic, `1 - (1 - t)^3`), ease-in-out for loops (smooth step); never linear, never bouncing |
| duration | 300 to 600 ms for a move or fade, 1.2 to 2.4 s for a calm loop |
| fade | in the 16 or 20 px text: step the text color between the base and text token in 4 steps (no per-frame alpha layers) |
| quiet | in quiet or night mode every screen shows its still frame (the last frame of its entry), no loop |
| rule | one draw callback; dirty rectangles only; at most 16,000 px worst and 6,500 px mean changed per frame; no per-frame bitmaps; the gradient backdrop is drawn once and cached; no allocation per frame |

A moving part sits on a flat region (card or base color), never on the gradient edge.

## Animations per screen (no new screens)

| Screen | Motion | Region it may touch |
|---|---|---|
| Connect to Wi-Fi | three soft concentric arcs pulsing outward from a small Wi-Fi mark above the QR (one arc at a time, 1.8 s loop); the network name fades in once at entry; the QR is static | the mark's 56 by 40 px box only |
| Adopting | the progress ring easing to each step's percent; the robot's face blinking (the face's own blink, not drawn by us); the four captions cross-fading over 400 ms; three step dots; at the end a check that draws itself (a stroke growing along two segments, 400 ms) before the hello | the ring box, the caption row, the dots row |
| Connect to computer | the plug is plugged in: plug and cable start small and a bit far, grow toward the viewer (scale-up, ease-out, 600 to 900 ms) until they click at full size (a 2 px bounce, the one allowed bounce, and a soft highlight on the port), hold about 600 ms, fade over 300 ms and loop (about 2.4 s in all); the title and instruction line are static and the instruction fades between the start and finish variants when the state changes; a still (plug seated, port lit) in quiet mode | one box around plug and port, about 160 by 96 px |
| Boot | the logo mark drawing in (the same stroke-grow, 600 ms) then holding | the mark's box |
| Update progress | the bar fills; a moving shine (a short pale slice) crosses the filled part every 1.5 s | the bar's rectangle only |
| Update done | a check that draws itself (400 ms) | the check's box |
| Reset, Change Wi-Fi | the same ring and arcs as above, no new shapes | as above |

## What each animation must report

Frames a second, changed pixels a frame (mean and worst) against 6,500 and 16,000, host CPU time a frame from the renderer (relative only), memory (state bytes; none per frame), and its still fallback if it fails the rule. The sheet plays every animation looping, in light and dark, and shows the cost table.
