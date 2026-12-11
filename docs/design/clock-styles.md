# Clock styles, the tap and the sleep sign

Owner idea of 2026-11-18, changed 2026-12-03: the clock page (the first swipe page) shows when the unit sleeps. The person previews and picks its look (style, color, digit shape) in the server app, on the Clock and time zone page, the same way a bot face is chosen; the host sends the one chosen look and the robot keeps it across restarts. Nothing on the robot changes it: a tap does nothing and a swipe is only a page or sheet gesture (patch SF314). Display patch: `firmware/patches/UX14-clock-styles-tap-and-sleep-sign.patch`. The renderer draws the screens from the unit's own page code, so the pictures below are the unit's pictures: `host/tests/golden/screens/clock-*.png`.

## The styles

| Number | Name | What it shows |
|---|---|---|
| 0 | Classic | The big seven-segment digits, white on the black card, the short date under them (today's clock, unchanged). |
| 1 | Ring | Smaller digits inside the seconds ring (today's ring style, unchanged). |
| 2 | Desk | Four corner brackets around 52 by 104 digits, a small date widget (calendar mark and yyyy/mm/dd) under the time (patch SF309). |
| 3 | Flip | Two cards, one for the hour pair and one for the minute pair, split by a line, no colon; the date under the cards (patch SF309). |

Only styles that exist are in the cycle. A new style is added by raising `MPG_CLOCK_STYLES` in `maipai_pages_core.h` and giving it a layout; nothing else changes. The number is the host's choice (0, 1, 2, 3). The date and time style is gone; a saved 2 now reads as the desk clock.

## Tap, centering, color, shape and the edge band (2026-12-03)

- **Only a tap changes the style (SF307).** LVGL sends a click after a swipe over a page that does not scroll, so the page now checks that the finger moved at most 12 px and lifted within 500 ms (`mgs_is_tap`).
- **Centered by ink (SF308).** A digit 1 is one bar wide and a missing hour digit takes no room, so the row is centered by what is drawn, with equal space each side of the colon.
- **Color and shape (SF310).** Eight colors (white, amber, green, cyan, blue, pink, red, violet) and three digit shapes (segments, round, slim) ride in the saved `clock_style` byte with the style, so older saves read the same. Settings, Time page, has a row for each.
- **Swipe up (SF311).** On the clock a swipe up from anywhere opens the control sheet.
- **Edge band (SF312).** A page swipe must begin in the middle 240 px; the 40 px at each side stay the volume swipe (20 px while a game runs). A swipe from the right edge no longer opens the games page.
- **Face heal (host).** `faces.py heal_faceless` and a loop in `app.py` reload the kit face when the unit reports a face with no frames ready.

## The sleep sign

When the unit is asleep the clock page shows a moon and "Zz" and is dimmed to 40 percent (`MPG_ASLEEP_DIM_PCT`). The sign is a steady dim white that the dimming does not touch, so it stays readable. The colon stops blinking while asleep. Places: left of the date line in the classic style, top left in the other styles; the digits never touch it (checked in `pages_core_test.c`).

"Asleep" is the host call `asleep()`: true while the unit is in its sleeping state (the sleeping face, the dim idle screen). Waking the unit repaints the page at full brightness and removes the sign within one page tick.

## No switching on the robot (SF314)

- The tap handler, the press tracking, the style-change card flip (UX14b, a 64-item state) and the debounced style save are gone from the robot. A tap on the clock page does nothing; a sleeping unit's tap only wakes the screen.
- The settings page shows a preview drawn from the unit's own layout table (`host/maipai_body/clock_layouts.json`, made from `maipai_pages_core.h` and checked by `test_clock_preview_layouts.py`), so the picture matches the glass. Choosing sends `self.page.clock_style` with `save 1, show 0`; the host also sends the saved look once when a unit first connects. A look pushed while the clock page is up shows at once.
- The robot builds only the look in use; a style that is not chosen costs no memory while it is off. All four layouts stay in one small table in the core.

## The page loop and the dots (SF315)

- With a page on each side of the face, the pages and the face form a loop: a swipe past the last page comes round to the first (clock, face, right-hand page, clock again). A strip with a page on one side only still bumps at its end.
- The page dots show after a swipe and hide about 2 s later (`MPG_DOTS_SHOW_MS`); the next swipe builds the page again and they come back.
- The edge band keeps its meaning: a swipe right from the left edge raises the volume, a swipe left from the right edge lowers it (`gesture_core_test.c`).
- The server app chooses the clock look on Personalize, Clock look (live preview, style, color, digit shape, 24-hour, idle time); the Time page links to it.

## The flip clock cards (SF313)

- Every digit has its own slot one digit wide on its card (a 1 is centered in its slot, a lone hour digit is centered on the card), so a 1 or a missing hour digit never moves the other digit. Checked for every digit combination in `pages_core_test.c`.
- When a card's digits change, the card closes to its middle line in 120 ms (the bars shrink toward it), the new digits are drawn there and the card opens in 120 ms. A few bytes of state and a 30 ms timer live for those 240 ms. The first paint and a sleeping unit change at once. Pictures: `clock-flip-minute-change.png` and `clock-flip-hour-change.png` (nine frames, 33 ms apart).

## Keeping the choice

- Stored as the clock look in the face configuration (`clock_style`: style in the low bits, color and digit shape packed above, so an older saved 0 or 1 reads the same; the check is `style > 3`). The host sends it with `self.page.clock_style` (`style`, `color`, `font`, `save`, `show`); with `save 1` the unit writes it once, with `show 0` the clock page is not opened for it.
- Restart: the page reads `clock_style()` when it is built, so the saved look shows from the first frame.

## Host interface (additive, safe defaults)

```
virtual int  clock_style()          // 0 to 3; the default maps clock_ring() to 1, else 0
virtual bool asleep()               // true while the unit sleeps
```

The virtual unit keeps the style in the stand-in host (`pset cstyle N`, `pset asleep 1`).

## Proof on the virtual unit

- Goldens: `clock-classic`, `clock-ring`, `clock-desk`, `clock-flip`, each awake and `-asleep`, `clock-desk-12h`, three color and shape frames (`clock-desk-amber-round`, `clock-flip-cyan-slim`, `clock-classic-green-round`), `clock-flip-ones`, `clock-flip-lone-hour`, `clock-tap-changes-nothing`, and the two flip filmstrips.
- `host/tests/test_clock_styles.py`: each style draws differently, a tap changes nothing; a tap on a sleeping unit changes nothing.
- `pages_core_test.c`: every style fits above the page dots, the sign has room, the cycle wraps.
- Not yet proven on a unit: the touch feel of a tap on the page, the sleeping dimming against a real backlight, the saved style after a restart.

## Answers from the firmware track (2026-11-18, patch SF81)

1. **What `asleep()` is.** The unit has no sleep state of its own. A host that puts it to sleep dims the screen: the live backlight level falls below the level the person saved (`maipai_screen_levels`). So `asleep()` is true while the screen is dimmed below the saved level (live less than saved, saved above 0). A touch restores the level (`maipai_screen_wake`) and that press is flagged `MGS_F_WOKE`, so the page's tap does nothing. A screen that is fully off (privacy sleep) shows nothing, so there is no sign. The face's "sleepy" emotion is a different thing and does not count.
2. **Tap against swipe.** A tap is a touch that stays within 12 px and under 450 ms (500 ms at most). A swipe is at least 36 px, within 900 ms and at least 60 px a second, mostly one direction. A move of 12 to 36 px is neither: the gesture layer gives the page no tap for it. The unit proof will show whether the LVGL click still fires for such a short drag; if it does not, the page's tap tolerance is widened (a firmware change).
3. **Saving.** The style is saved 700 ms after the last tap, on the application task, only when it changed. The face configuration keeps the same byte; the tool names are `digits`, `ring` and `date_time`.
