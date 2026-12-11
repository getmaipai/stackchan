# Faces: Rubber hose

Status: design. Nothing here is in the pack or the firmware yet. Owner ask, 2026-11-26: the Rubber hose skin on the Face Design Board should look like the owner's reference art: a bright yellow face, big shiny eyes, a nose hook, freckles and a friendly open smile. A first dark-field draft was rejected the same day (see the safety rule); this is the redesign, with 22 cards.

See it move: open [preview.html](preview.html) in a browser (every card at 320 by 240, three face colors, 1x and 2x). Screenshots: [shots/rubber-hose-1x.png](shots/rubber-hose-1x.png), [shots/rubber-hose-2x.png](shots/rubber-hose-2x.png).

## Safety rule (owner, 2026-11-26)

Faces never rely on a dark face color with white or red lips. This face has a bright face field (sunny yellow, mint or sky; the check in `scripts/gen-rubber-hose-cards.py` fails when a face color is dark), thin-outlined small mouths (at most 96 px wide and 52 px tall, no lip band), eyes that are white with black pupils, and red only as a small tongue inside an open mouth. No exaggerated lips, no dark face with white features, no caricature cue of any kind. The rule is repeated in [../README.md](../README.md) and every card was checked against it.

## Originality note

**What the references are.** Three third-party stock cartoon images (a yellow face with a pointing hand, a yellow face with a big grin and freckles, a surprised yellow face) and an earlier sheet titled "Cartoon Faces" with 16 retro faces. The makers are unknown and no license is known, so none of it is in the repo and nothing was traced, copied or recolored.

**What was taken (feel and structure only).** A full-screen yellow face with a thin rounded frame, big white eyes with thick outlines and big black pupils, thin arched brows, a small nose mark, freckle dots, an open friendly smile with a dark inside, a teeth strip and a small red tongue, and a pointing hand for thinking. These are traits of a whole drawing tradition, not of one image.

**What we invented.**

- Eye: a tall egg-oval, 78 by 104 px, 5 percent wider at the bottom, with a 6.5 px line.
- Pupil highlight: a slanted lens-shaped cut-out up and left of the pupil's center, plus one tiny dot. The references use a short triangular wedge.
- Brows: a thin leaf, fine at both ends with a thicker belly, our own tilt and arch channels.
- Nose: a small hook with a dot at its tip, not a crescent.
- Freckles: a kite of four dots (two larger, two smaller) under each outer eye.
- Mouth: one cubic outline with a roundness channel and a corner skew, a short chin curve under open mouths, and our 10 speaking frames.
- Hand: a white mitten with a thumb and a pointing finger, drawn from three capsules and an ellipse, sliding in from below.
- Color: our own 14 tokens (`bg`, `frame`, `line`, `ink`, `milk`, `shade`, `mouth_in`, `tongue`, `drop`, `flare`, `spark`, `freckle`, `sick_bg`, `sick_eye`); yellow `#ffd23c` with a coral frame, plus mint and sky variants.
- Timing: the Board's numbers (blink 140 ms, spring damping 0.62, breathing 4 s, gaze drift) and our five easing names (`boing`, `sway`, `pop`, `snap`, `cut`).
- Effects: tear streams, joy drops, anger puff, thought dots, floating hearts, battery and offline icons, sound arcs, all drawn by us.

**Conflict with an owner rule, named.** The tall eyes have a rule: no pupil, iris or glint in ordinary states (2026-11-25). This skin is a separate skin from the Board and has pupils by design, like the Board's Rubber hose entry. It must never replace the tall eyes as the default without the owner saying so.

## Design summary

- Screen 320 by 240: a coral frame (7 px) around a rounded yellow plate. Eyes 78 by 104 px, centers 112 px apart, eye center y 86, nose at y 148, mouth at y 178.
- Line weights: eye 6.5 px, lids 5 px, mouth 5 px, brows 7 px at the belly, nose 3.6 px.
- Always on, from the Board: blink 140 ms (55 close, 85 open, 15 percent double blinks, 320 ms when sleepy or tired). A blink squashes the white eye and the pupil stays clipped inside the shrinking white, so a pupil is never cut by a lid mid-blink. Gaze drift: a new spot every 0.7 to 2.2 s, a wider look every 5 to 9 s; the pupils move most, the face a little (eyes 2.2 px, nose 1.5 px, mouth 1.1 px). Breathing every 4 s. A spring with damping 0.62 on every state change.
- Gaze is a parameter (`px`, `py`, minus 1 to 1): the pupils follow it inside the white, the host gaze command drives it.
- Parts and channels: [parts-and-presets.md](parts-and-presets.md). Machine-readable copy of every card: [rubber-hose.json](rubber-hose.json); the cards and the preview data come from it (`python3 scripts/gen-rubber-hose-cards.py`).

## Cost on the unit (estimates, not measured)

Basis: the Board's Rubber hose note (about 26 to 32 ms a frame with the eyes moving) and the unit budget: largest free internal block 30 KB against a 24.6 KB line buffer, PSRAM plenty, OTA margin 285 KB.

A full-screen yellow face field with outline shapes costs more draw time and more brightness than a black screen: every pixel is lit, so backlight power is higher at the same level and the screen should not run at full brightness at night (the existing night dim applies). Drawn live, a plain state is about 26 to 33 ms (30 fps); a busy state (dizzy, crying, love, thinking with the hand) reaches about 37 ms.

| Item | Estimate | Why |
|---|---|---|
| Draw time, live, plain state | 26 to 33 ms | field fill, 2 outline ellipses, pupils, brows, mouth, freckles |
| Draw time, busy state | up to 37 ms | spiral sprites, tear streams, hearts, the hand |
| PSRAM, mouth frames (shared) | 125 KB | 10 frames, 104 by 60 px, 2 bytes a pixel |
| PSRAM, extra for busy cards | up to 65 KB | spiral (8 rotation frames, 50 KB), hand 6 KB, heart pupils 6 KB, icons 3 KB |
| Internal RAM | 0 KB new | every sprite is in PSRAM; the line buffer (24.6 KB) is reused; the largest block (30 KB) is untouched |
| Flash (OTA image) | about 15 KB of the 285 KB margin | drawing code about 12 KB, card table about 3 KB; sprites are built at boot, not stored |

**Proposed sprite baking, to cut the cost.** Bake into PSRAM once at boot: the yellow field with its frame (320 by 240 at 2 bytes a pixel, 150 KB) so the background is one blit, six eye-white frames with outline for the blink squash (about 17 KB each, 100 KB), and the mouth frames above. Pupils, brows, freckles and effects stay live. With the field and eyes baked, the estimate drops to about 20 to 26 ms a frame for a plain state; PSRAM use rises to about 375 KB, still well inside the budget. Both versions need a bench on the unit before anything is built.

## What an implementer needs next

1. Add the part types the engine lacks (list in [parts-and-presets.md](parts-and-presets.md)): oval eye with outline and squash, pupil with the lens highlight, leaf brow taper, nose hook, freckle kite, mouth teeth and tongue layers and chin, mouth frame set, hand, the new prop effects.
2. Bake the field, the eye frames, the mouth frames and the spiral frames into PSRAM at boot.
3. Run the unit memory gate and a draw-time bench with the Neutral, Dizzy and Thinking cards first; they bracket the cost. Compare live drawing with baked sprites.
4. Wire the recipe as an optional skin; the tall eyes stay the default.

## Cards

22 cards. Each has parts, parameters, a timeline in ms with easing, a cost estimate and a note on which parts reuse the tall-eyes shelf.

<!--CARDS-->
| Card | Trigger | Type | Draw ms (est.) | Own PSRAM KB |
|---|---|---|---|---|
| [Neutral](neutral.md) | nothing else is set | loop | 27.1 to 33.1 | 0 |
| [Happy](happy.md) | emotion happy, reaction happy | hold | 29.6 to 35.6 | 0 |
| [Laugh](laugh.md) | emotion laughing, reaction laughing | loop | 28.3 to 34.3 | 0 |
| [Sad](sad.md) | emotion sad, reaction sad | hold | 28.1 to 34.1 | 0 |
| [Crying](crying.md) | long sadness, a scolding, a dropped game | loop | 31.4 to 37.4 | 0 |
| [Angry](angry.md) | emotion angry, reaction angry | hold | 27.9 to 33.9 | 0 |
| [Grumpy](grumpy.md) | held anger, a quiet scold, a long wait | hold | 27.4 to 33.4 | 0 |
| [Surprised](surprised.md) | a loud noise, a new face, a sudden touch | hold | 28.9 to 34.9 | 0 |
| [Scared](scared.md) | a sudden fall, a loud bang, the dark | loop | 28.7 to 34.7 | 0 |
| [Sleepy](sleepy.md) | late hour, long silence, low energy | loop | 29.5 to 35.5 | 0 |
| [Sleeping](sleeping.md) | asleep after a long quiet spell | loop | 27.4 to 33.4 | 0 |
| [Thinking](thinking.md) | the brain is working on an answer | loop | 29.4 to 35.4 | 6 |
| [Speaking](speaking.md) | the robot is talking | loop | 29.0 to 35.0 | 0 |
| [Love](love.md) | emotion love, reaction love | loop | 31.5 to 37.5 | 6 |
| [Dizzy](dizzy.md) | a shake, a fall, a spin dance | loop | 31.5 to 37.5 | 50 |
| [Wink](wink.md) | a joke, a secret, a playful reply | loop | 28.1 to 34.1 | 0 |
| [Smug](smug.md) | a correct guess, a won game, teasing | hold | 27.4 to 33.4 | 0 |
| [Tired](tired.md) | after a long session, end of day | loop | 29.1 to 35.1 | 0 |
| [Sick](sick.md) | a fault, overheating, a bad update | loop | 28.8 to 34.8 | 0 |
| [Listening](listening.md) | the wake word was heard, the mic is open | hold | 28.3 to 34.3 | 0 |
| [Low battery](low_battery.md) | charge under 15 percent | loop | 28.5 to 34.5 | 3 |
| [Offline](offline.md) | no network or no home hub | loop | 27.9 to 33.9 | 3 |
<!--/CARDS-->

## Mouth frames

The speaking card swaps these 10 pictures every 85 to 150 ms while the voice is on. Depth numbers are pixels below the corner line; negative is above it.

<!--FRAMES-->
| Frame | Mouth width | Upper depth | Lower depth | Roundness | Teeth | Tongue |
|---|---|---|---|---|---|---|
| `rest` (rest) | 46 | 7 | 13 | 0.3 | 0 | 0 |
| `mbp` (M B P (lips together)) | 44 | 6 | 6 | 0.3 | 0 | 0 |
| `ah` (AH (open)) | 60 | -2 | 38 | 0.1 | 0.7 | 0.6 |
| `eh` (EH (half open)) | 70 | 2 | 24 | 0.2 | 1 | 0.2 |
| `ee` (EE (wide)) | 80 | 6 | 18 | 0.25 | 1 | 0 |
| `oh` (OH (round)) | 36 | -8 | 32 | 0.02 | 0 | 0.6 |
| `oo` (OO (pucker)) | 24 | -5 | 24 | 0.02 | 0 | 0 |
| `fv` (F V) | 66 | 3 | 16 | 0.25 | 1 | 0 |
| `th` (TH L (tongue tip)) | 60 | 3 | 22 | 0.2 | 0.5 | 1 |
| `ch` (CH S T) | 64 | 2 | 14 | 0.2 | 1 | 0 |
<!--/FRAMES-->
