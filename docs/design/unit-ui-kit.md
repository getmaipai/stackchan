# Robot screen design system (the unit UI kit)

Status: DESIGN (2026-11-20). Nothing is built or drawn yet. Builds on `screen-style.md` (type ladder, eight roles, physical sizes) and keeps every number there. Applies to the system screens (boot, connecting, first-boot setup, update, error, pairing, Wi-Fi list, settings roots), not to the face or the games (`games-look.md`, `game-over-look.md` stay as they are; they are the quality reference).

Why: the first-boot screen the owner photographed (flat blue, default white text, a Wi-Fi bars icon, a wrapped URL) breaks four things at once: the picture says "connecting" while the unit waits, text wraps mid-address, nothing is grouped, and there is no hierarchy. One kit fixes all system screens the same way.

## Tokens (defined once, in `hal/maipai_ui_style.h`; no screen file holds a literal)

| Token | Value | Use | Contrast on base / on card |
|---|---|---|---|
| base | 0x0B0F1A | the glass behind a screen (near black with a blue cast; the face's black stays black) | |
| card | 0x182033 | a rounded card | |
| text | 0xFFFFFF | titles, digits | 19.1 / 16.2 |
| text2 | 0xB8C2D6 | body hints | 10.7 / 9.1 |
| muted | 0x8C96AA | captions, disabled | 6.4 / 5.5 |
| accent | 0x5AAAFF | the one brand color: primary pill, ring, active dot, icons | 7.9 / 6.7 |
| accent deep | 0x2E5E99 | ring track, card outline, pressed pill | |
| accent pale | 0xBFE0FF | a highlight edge on a card, a selected chip | 14.0 / 11.8 |
| good, warn, bad | 0x46BE6E, 0xFABE32, 0xFF6B6B | status only, never decoration | 8.1, 11.4, 6.9 on base |

All text pairs are at least 4.5:1 (computed; the three weakest are muted on card 5.5, bad on card 5.9, accent on card 6.7). One finding: white text on the accent is only 2.4:1, so a primary pill uses **base-colored text on accent** (7.9:1), never white. `bad` is lightened from the old 0xE64646 so red text passes; the old value stays for fills.

| Shape token | Value |
|---|---|
| radius card, pill | 16 px, full pill (height 56, radius 28) |
| grid | 8 px; margins 16 px; gap between targets 8 px |
| screen safe area | 16 px margin; no text closer to the edge (the corners of the glass are rounded) |

## Type scale (the unit's real fonts only)

| Role | Font | Size | Use |
|---|---|---|---|
| caption | Noto Sans basic | 16 px | labels, step hints (never smaller) |
| body | Noto Sans basic | 20 px | sentences, buttons, names |
| title | Noto Sans basic | 20 px, text color, with the accent rule above it | screen title (one size, hierarchy by color and spacing; the basic font has no bold and no larger size) |
| big digits | the clock's 48 px digit font | 48 px | the six-digit codes (digits only, so a numerals-only font is fine) |

Noto basic carries every Latin-1 letter, so the six languages draw. A string that does not fit at 20 px falls back to 16 (as `screen-style.md` says); the strings in `first-boot-screens.md` are written to fit at 20 px.

## Components (one draw helper each in `maipai_ui_kit.h`, header only, LVGL objects counted)

1. **Card**: rounded rect, card color, 1 px accent-deep outline, 16 px radius. 1 object.
2. **Primary pill**: 56 px high, accent fill, base text at 20 px, full radius; a secondary pill has a card fill and accent text with accent-deep outline. 1 object (label inside, counted as one with the pill).
3. **Status chip**: 32 px high pill, tinted fill (the status color at 20 percent over card), 16 px text, a 12 px dot of the status color. 1 object.
4. **Progress ring**: a 160 px arc, 10 px stroke, accent over accent-deep, a centered number or icon; the only moving part of the pairing screen (updates at most 4 times a second; the motion rule of `games-visual-budget.md` section 4 applies: the ring arc changes a few pixels a step).
5. **Dots**: three 10 px discs, the active one accent, others accent-deep, 3 states cycling every 400 ms (changes 3 small rectangles, under 1,000 px a frame). Used for "waiting".
6. **QR frame**: a white quiet zone of 4 modules around the code (the standard needs 4), a 16 px card ring outside it; the code is drawn as one rectangle per dark run, not per module. Dark modules are 0x000000 on 0xFFFFFF (a phone camera needs real contrast; this is the one place pure white is a large area).
7. **Icon set (12, original, drawn from discs, rings, rects, lines and arcs, 48 by 48, accent or status color, 3 px stroke)**: wave (hello), phone, wifi (arcs plus a dot; shown only when joining, never for waiting), wifi-off, computer, link, check, cross, lock, update (two arcs with arrowheads), power, warning. The signal-bars icon of today's screen is retired: "bars" means connected, and the unit is not.
8. **Step label**: a 24 px accent disc with the step number (caption font, base text) before a caption, for "1 2 3" checks.

## Static looks and the display budget (`games-visual-budget.md` section 4, `gate-numbers.md`)

- **At most one gradient per screen**, a vertical base-to-slightly-lighter fill (0x0B0F1A to 0x111A2E) drawn once at entry and cached in the screen's background style; nothing that moves sits on a gradient edge. A card shadow is one pre-drawn, blurred-looking pair of offset rounded rectangles (no real blur), only on non-moving cards.
- **Entry frame at most 100 ms**, one-off, measured on the renderer (`timeit`) and listed per screen in the sheet. The kit adds no bitmaps and no new fonts; the QR is rectangles; the icons are shapes.
- **Motion only** in the progress ring (pairing countdown, update bar) and the dots; each motion frame at most 6,500 px mean and 16,000 px worst. Everything else is one static frame.
- **Memory:** no allocation beyond the LVGL objects of the screen; a screen is built on show and deleted on leave. Each screen lists its object count (target 12 or fewer).
- **Rules every screen keeps:** one idea per screen; text from the table above only; no scrolling on a setup or status screen; a primary target of at least 56 px; every string in the six languages; the status icon says what is happening (a spinner for working, dots for waiting, a check or cross for a result).

## Title and caption (rule, owner 2026-11-20)

Every screen has a **title** and, separately, a calmer **caption** (instruction or status); the two never share a style. Two kit components with fixed positions:

| Component | Style | Position |
|---|---|---|
| screenTitle | 20 px Noto, text color (0xFFFFFF) on a 32 px top bar, an accent rule 3 px high above the text, one short line (at most 24 characters), the largest and highest-contrast text on the screen | fixed: top bar, text baseline at y 24, left margin 16 (centered on the splash screens) |
| screenCaption | 16 px Noto (20 px when it is the only instruction), text2 color (0xB8C2D6), regular weight, one line, below the content or directly under the title on text-only screens | fixed: the row at y 200 to 224 (or under the title at y 40 where a screen has no big content) |

The basic font has no bold or larger size, so the title's weight comes from color, the accent rule and the bar; the caption is smaller and secondary. Dynamic status (a network name, a step) is a caption, never a title. A screen with no caption must say why in the screen registry ("no caption: the face is the content"); a test fails when a registered screen declares no title and no caption or reason. Strings are split into `<screen>_title` and `<screen>_caption` keys in the six languages.

## Screens the kit covers

First-boot sequence (see `first-boot-screens.md`), plus: boot, connecting (Wi-Fi, Home), update progress, update done, update failed, generic error, Wi-Fi list, settings roots. The before and after of each is in the review sheet; the cost per screen is measured, not guessed.
