# Tall eyes: the former default live face

**Update 2026-11-26.** On the 12536 glass the tall eyes looked nothing like the Board: faceted arches, bowls for sleepy, tall pills for neutral. Why, and the sprite face that replaces drawn shapes with pre-rendered pictures (patches SF255a and SF255b): [glass-fidelity-plan.md](../glass-fidelity-plan.md). The renders on this page are virtual and are not evidence of what the glass shows.

Status: built (patches SF249 to SF252), selectable but not the default: since patch SF254 the default face is the original Big eyes (owner, 2026-11-26: "it is just two balls for eyes"). Select the tall eyes with `maipai_kitface_set_variant(0)` or `self.face.set` variant 0. The tall eyes are two tall white boxes that fill the screen below the status row, with no mouth, no pupil, no iris and no glint.

The design is the "Eyes only" skin of the owner's Face Design Board (private page), drawn taller as the owner asked on 2026-11-25. This page is the reference for what was built. The Twin Eyes cards in this folder are secondary: where a card and the Board disagree, the Board and this page win (see the list at the end).

## Shape

| Number | Value | Named constant (`maipai_twineyes_core.h`) |
|---|---|---|
| Eye size | 80 by 138 px (aspect 1.72); 20 percent under the first 100 by 172 (owner, 2026-11-26: "definitely smaller") | `TWE_EW`, `TWE_EH` |
| Centers | x 83 and 237, y 132: a 74 px gap (pitch 154) | `TWE_SEP`, `TWE_CX`, `TWE_CY` |
| Corner radius | 62 percent of half the width (soft box, not a circle) | `TWE_RADIUS_PCT` |
| Clear of the status row and the screen edges | nothing lit above y 26 or within 4 px of the left or right edge | `TWE_TOP`, `TWE_BOTTOM`, `TWE_EDGE` |
| Closed eye | a flat bar 10 px thick, as wide as the eye, cap radius 5 px | `TWE_BAR_PX`, `TWE_BAR_RADIUS` |
| Mouth | none; one switch, off by default (also gates the Big eyes mouth) | `TWE_HAS_MOUTH`, `maipai_kitface_set_mouth()` |
| Face variant | 0 tall eyes (default), 1 Big eyes | `maipai_kitface_set_variant()` |
| All four options at run time | `self.face.set` variant, mouth, brows, night (-1 keeps a value) | patch SF250 |

The gap follows the old Big eyes, which the owner liked: 61 px on the unit (79 wide on a 140 pitch, 19 percent of the screen) and 74 px on the Board (96 wide on a 170 pitch, 23 percent). The tall eyes use 74 px (23 percent, the Board's gap), with the eyes 80 px wide. The old Big eyes variant is untouched.

## Happy is an arch with a blush, never a bar

Owner, build 12534: the happy face "just looks like closed eyes". With closed eyes now flat bars, the first thick arch (28 px of rise) was too shallow. Happy, laugh, excited, proud and groove now draw a clear arch (^) as wide as the eye with feet 19 px below the center line and a crown about 38 px above them, a 14 px round stroke, and it springs up on entry (the arch key overshoots 6 to 8 percent). Under each arch sits a soft rose blush oval (the palette's highlight slot, pale and not red, dimmed with the face and at night), the sparkle stars pop near the upper corners, and the pair bounces 2 px at 1.4 Hz. Laugh shares the arch with a quick 4 px shake. A stranger can tell it from sleep at a glance: sleeping and a blink are one flat bar 10 px tall, happy is about 70 px tall, curved, with blush and stars ([happy-vs-closed.png](../../../images/tall-eyes/happy-vs-closed.png)). `host/tests/firmware/twineyes_core_test.c` fails if the arch rise is under 30 px (its design is 38), if the happy list is the closed bar, or if the blush or the sparkles are missing.

## Closed eyes are bars, not curves

Owner rule, 2026-11-25: the tall eyes are rounded boxes, so a curved closed eye looks wrong. A closed eye is a flat bar. A blink squashes the tall box down to the bar and back (55 ms down, 85 ms up, a 6 percent squash of the width), sleeping is two bars with the slow breathing rise (3 px) and the floating z, a wake grows the bars to full height with a pop, and the sleepy lid is a flat level curtain that comes down with a slow nod of the whole pair (7 px, 8 s a cycle). Only happy, laugh, excited, groove and proud keep the thick arch (^), because it is an expression and not a closing. Angry and sad keep slanted flat lids. A wink shuts the right eye to the bar and opens the left. `host/tests/firmware/twineyes_core_test.c` fails if a closed state draws any curve, if the bar is not one flat horizontal rounded box of that thickness, or if a state outside the happy family draws a line shape.

## Board checklist

| Board item | Built | Where |
|---|---|---|
| Eyes only skin, rounded boxes, no mouth | yes, taller proportions | `twe_eye_shapes` |
| State table: neutral, happy, sad, angry, doubt, sleepy, speaking, thinking, listening, surprised, love, dizzy, sleeping | yes, all 13 | `twe_spec` |
| Extra Board rows: low battery, offline, quiet | yes (tired maps to low battery, camera off to offline) | `twe_spec` |
| Muted | no change to the eyes (there is no mouth to seal) | `twe_state_of` |
| Spring on state change: damping 0.62, about 8 percent overshoot, about 350 ms | yes, tested | `TWE_SPRING_K`, `TWE_SPRING_ZETA` |
| Blink: gap 2.5 to 6 s, 55 ms close, 85 ms open, sleepy 320 ms, 15 percent doubles, 6 percent squash | yes, tested (the longest blink is under 170 ms, 360 ms when sleepy) | `TWE_BLINK_*` |
| Gaze drift: new spot every 0.7 to 2.2 s, wider look every 5 to 9 s | yes (9 px radius, the Board's 8 scaled up) | `TWE_DRIFT_*`, `TWE_LOOK_*` |
| Breathing: 4 s, 1.6 px, 1.2 percent; sleeping 5 s, 3 px, 2 percent | yes | `TWE_BREATH_*` |
| Speaking: eyes 14 percent taller with the voice, open 38 ms, close 105 ms | yes, driven by the real speech level | `TWE_VOICE_*` |
| Lids and slants (SP table), arched happy eyes | yes | `twe_arc`, `TWE_SLANT_K` |
| Heart eyes (beat 1.2 Hz), spiral eyes (turning) | yes, inside the eye | `TWE_HEART_*`, `TWE_SPIRAL_K` |
| Marks: sparkles, tears, anger mark, z, dots, listening arcs, sweat, question mark, floating hearts, orbiting stars | yes, 10 of 10, plus the snooze bubble | `twe_prop_shapes` |
| Brows | yes, as an option, off by default | `twe_brow_shapes`, `TWE_BROW_*` |
| Night palette | yes: a dim warm white, no red and no blue | `twe_fg`, `TWE_NIGHT_*` |
| Seven skins, effects, overlays, color tints | no: one skin; white only dims | - |

## Twin Eyes cards that are states

All of these are built as states or sequences on the same engine: wake (a timed sequence, also played whenever the face goes from asleep to awake), yawn (sequence), star-struck, X eyes, look left, right, up, down, look around and side look, bored, confused, crying, excited, groove, grumpy, laugh, proud, scared, shy, sick, silly (a wink), snooze (a growing bubble), blink double (`twe_double_blink`), wink, happy, sad, angry, love, dizzy, sleepy, sleeping, low battery, quiet, thinking, listening, speaking, surprised, idle. The words the host can hold are in `TWE_WORDS` (`twe_word_state`); a word listed there wins over the Big eyes word table. The timed sequences are the first step of engine route E2 (a small preset player: timed keys, eased channels); the state table is one function (`twe_spec`), so another face can reuse it.

## One read says which face draws

`self.character.status` now carries `face_variant` (0 tall eyes, 1 Big eyes), `twe_active` (true while the tall eyes draw), `twe_eye` (the eye box, `80x138`), `twe_lit` (what the left eye lights right now), `twe_state`, `twe_steps` (steps run), `face_mouth`, `face_brows` and `face_night`. The recipe name stays `bigeyes` for the tall eyes too: it names the live parts (17 and 13), not the look. The variant is a run-time setting with the default 0, never read from the saved recipe, so an older saved face cannot switch the tall eyes off.

## Pictures

- [size-before-after.png](../../../images/tall-eyes/size-before-after.png): the eyes at 100 by 172 (top) and 80 by 138 (bottom), neutral, surprised, sad and angry, with the same 74 px gap.
- [happy-vs-closed.png](../../../images/tall-eyes/happy-vs-closed.png): happy, laugh, sleeping, a blink and the happy entry.
- [after.png](../../../images/tall-eyes/after.png): sixteen states, rendered with the project's virtual unit renderer at 320 by 240; [before.png](../../../images/tall-eyes/before.png): the old Big eyes.
- [cards-1.png](../../../images/tall-eyes/cards-1.png), [cards-2.png](../../../images/tall-eyes/cards-2.png), [cards-3.png](../../../images/tall-eyes/cards-3.png): the card states.
- [closed.png](../../../images/tall-eyes/closed.png): awake, sleeping (two bars), the sleepy nod over 8 s, a blink at its lowest, happy and a wink.
- [sequence-wake.png](../../../images/tall-eyes/sequence-wake.png), [sequence-yawn.png](../../../images/tall-eyes/sequence-yawn.png): the two sequences; [options.png](../../../images/tall-eyes/options.png): brows, the night palette and the Big eyes with the mouth switch on.
- [sequences-after.png](../../../images/tall-eyes/sequences-after.png) and [sequences-before.png](../../../images/tall-eyes/sequences-before.png): the first motion comparison (happy, surprised, sleepy) against the old Big eyes.

## Compared with the Board's own preview

The Board's page was opened in the browser pane and its Eyes only skin read state by state (neutral, happy, sad, angry, sleepy, surprised, love, thinking), next to the renders above. Same family: soft rounded boxes with no pupils; sad is a slanted lid with tears; angry is slanted lids with the anger mark; sleepy is a flat level lid curtain with the floating z (which is the reason sleepy is flat here, not curved); love is two hearts with sparkles; thinking is lowered lids with three dots under the eyes. Differences, on purpose: the Board's boxes are almost square (aspect 1.05) and ours are tall (1.72, owner request); the Board's happy is the lower half cut away in a dome, ours is a thick arch (the dome becomes a heavy slab on tall eyes); the Board's eyes sit 150 px apart and ours 154.

## The old Big eyes are untouched

The old Big eyes variant is exactly the face of build 12527: pupil with two glints, the ring, the mouth, brows, the blue and pink tints and its own motion. Commit 228135b0 (clean eyes) had removed the pupil, glints and ring from the shared shape code and SF250 had put the Big eyes mouth behind the tall eyes' switch; neither was asked for on the Big eyes, so patch SF253 restores both (SF244 is back to its text before 228135b0). Clean eyes, the mouth switch, brows, the night palette and every other rule on this page belong to the tall eyes only. Select the old face with `maipai_kitface_set_variant(1)` or `self.face.set` variant 1. `host/tests/test_bigeyes_classic.py` renders the Big eyes variant across 21 states and compares them with `host/tests/golden/bigeyes-classic` (made with `scripts/virtual-unit/bigeyes_classic.py golden` from a tree as it was before 228135b0), and checks the SF244 text; the check fails on the clean-eyes version.

## What differs from the old Big eyes motion

- The old face eased a 16 number pose and ran a nod-off lid loop for sleepy; the tall eyes use the Board's one spring and its blink timings; sleepy is a flat curtain with a nod, and sleeping is two bars.
- Happy was a bitten disc plus a mouth; it is now two arches.
- Speaking pulses the eyes instead of opening a mouth.
- Dizzy and loving show spirals and hearts; before they drew the neutral face.
- The eyes follow a gaze with a 6 percent asymmetry between the left and right eye so the stare never locks.

## Staying awake (settings keys `robot.rest.*`)

On 2026-11-25 the lab log showed the robot asleep 77.9 percent, drowsy 11.7 percent and awake 10.4 percent of the last 12 hours, because the host put it to rest after 2 minutes (drowsy) and 5 minutes (asleep) of quiet. Now by day it is drowsy after 10 minutes and asleep after 30 (`robot.rest.drowsy_after_s`, `robot.rest.asleep_after_s`); at night (quiet hours or a dark room) it keeps 1 and 2.5 minutes (`robot.rest.night_drowsy_after_s`, `robot.rest.night_asleep_after_s`). A person in view, a touch, the wake word, a turn, a ringing timer or a loud sound wakes it at once and starts the count over (`RestPolicy.update`, tested in `host/tests/test_rest_settings.py`).

## Conflicts with the Twin Eyes cards

The pebble squircle (64 by 84, 8 percent narrower on top), the amber and aubergine palette, the lead eye (40 ms), the card timelines and the closed-eye arc are not built. The tall eyes are white, dim only, closed with a flat bar, and use the Board's numbers.

## Follow-up (not done)

- Pushing the face options and the rest times from Home's settings to the unit when they change: the keys, `FaceService.set_options` and the tool exist; the settings page row and the call from `apply_settings` do not.
- The other Twin Eyes timelines as stored data (the full preset player, engine route E1 and E2); today they are code in `twe_spec`.
- A frame recording from the real glass to replace the renders above (the nofont image has no recorder and no capture tool).
