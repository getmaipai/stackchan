# Robot lights for the setup and system screens (design)

Status: DESIGN (2026-11-20). What the two light bars do on each setup and system screen, matched to the animations of `unit-ui-motion.md`. Not built, not run on a unit. The patterns are data in `scripts/virtual-unit/lights_patterns.py` (one definition: the sheet and the test read it); the review sheet simulates every one next to its screen.

## The existing light language wins

`docs/user/lights-and-sounds.md` already gives each color one meaning: green is "your voice is being sent", pink the camera (never dims), cyan "the robot needs you" (Wi-Fi setup, waiting to pair, a timer; a slow pulse every 2 seconds), amber "look at the screen" (one short pulse every 10 seconds), blue "your turn to talk", white "updating, do not unplug" (a pulse every second), red and blue a security alert. The bars are off most of the time and light only when something needs you.

So the design reuses those meanings; it does not invent a second set. The two setup cases that look new are not: waiting for a phone or a computer is "the robot needs you" (cyan), and adopting is "do not unplug" (white). A new hue for setup would break the rule that each color has one meaning. Only violet is unused. If the owner wants setup to look distinct anyway, violet is the one free hue (the sheet shows it as the alternative column), and the light table in `lights-and-sounds.md` gets one new row.

Three things in the coordinator's starting proposal change for that reason: red breaths on a failed join become one short amber pulse (red belongs to security alerts); a green success pulse becomes two short cyan pulses (green means the voice is being sent); a brand-color boot fade is dropped (boot needs nothing from you, and a color without a meaning is noise).

## The table (day brightness cap 60 percent, night 20, full quiet off)

| Screen | State | Pattern | Color | Period | Peak |
|---|---|---|---|---|---|
| Connect to computer | waiting, no computer on USB | slow pulse | cyan | 2 s | 60 |
| Connect to computer | computer connected | steady, settles in 600 ms | cyan | none | 35 |
| Connect to computer | found (once) | two short pulses | cyan | 0.9 s | 60 |
| Wi-Fi setup | waiting for the phone | slow pulse | cyan | 2 s | 60 |
| Wi-Fi setup | phone joined | steady | cyan | none | 40 |
| Wi-Fi setup | joined Wi-Fi (success) | two short pulses, once, then off | cyan | 0.9 s | 60 |
| Wi-Fi setup | join failed | one short pulse, then back to the waiting pulse | amber | 10 s | 60 |
| Adopting | step 1 to 4 of 4 | pulse riding on a fill of 25, 50, 75, 100 percent of the bar | white | 1 s | 50 |
| Adopting | done (hello) | one light travels up the bar, then off | white | 0.6 s | 60 |
| Update | progress | the same white pulse with a fill that follows the percent | white | 1 s | 50 |
| Update | done | one white sweep, then off | white | 0.6 s | 60 |
| Update | failed | one short pulse | amber | 10 s | 60 |
| Boot | starting up | off | none | none | 0 |
| Reset | confirm | off | none | none | 0 |

Both bars show the same color at the same time, six lights each, as today.

## Rules

- **Nothing flashes faster than 3 Hz** (photosensitivity). The fastest pattern here is the two-pulse "found" at 2.2 changes a second, once; the test checks every row.
- **Brightness cap:** day peak 60 percent of a light's full output; night 20 percent (the documented "softer at night"); full quiet shows no light, and the screen text carries the meaning. Color is never the only signal: every state above also has its words on the screen.
- **Always-on cues win:** pink (camera) and its never-dim rule, and the other documented cues, override any setup light. The hard mute of the lights stays respected.
- **Cost:** one timeline for the 12 lights, updated at 15 Hz or less from a table of precomputed brightness steps (no float math per light), stopped while the screen is not showing; CPU near zero. The light task only sets two colors and a level; the bars' driver is the existing one.
- **Fills** grow only forward and never retreat when a step repeats; a failed step shows the amber pulse, never a drained bar.

## For firmware

The light calls belong beside the screen calls of `unit-ui-kit-build.md`: one `maipai_light_pattern(id)` per screen state, mapped from `lights_patterns.py` (the ids are the screen and state words of the table). The states are the setup states the firmware already names (`unadopted_no_usb`, `unadopted_usb_connected`, `adopted_needs_wifi`, `phone_joined`, `adopted_joining`, `adopted_wifi_failed`, `adopted_online`, adopting steps).
