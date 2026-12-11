# Character recipe on the bot

Status: design. The kit art, rules, shuffle and packing are built and tested on the host (`scripts/face-kit-art.py`, `host/tests/test_face_kit.py`). The bot's reader, renderer and pack are not built. Nothing here has run on a unit, and every number marked estimate must be measured.

## The idea

The robot holds the face kit once: heads, eyes, brows, mouths, noses, top pieces, glasses, facial hair and accessories, as a signed asset pack in the assets partition (flash, not RAM). A character is a tiny recipe sent to it: a handful of part ids, a palette name and a short seed. There are no per-character pictures.

## Poses and frames

A frame chooses one pose per shelf. Part ids remain stable and append-only. Every part stores neutral, happy, thinking, surprised and sleepy. Eyes add closed, wide, worried, half-lid and authored emotion poses; mouth adds flat, speaking, small, wide and round; brows add half-raise. Repeated neutral poses fill the contiguous shared runs required by the firmware table. Props have 16 poses and phones keep their two band and cups poses. The pack header version byte remains 2; kit version is 10. A part without a requested pose falls back to pose 0.

| Id | Frame | Eyes | Brows | Mouth | Props | Other shelves |
|---:|---|---:|---:|---:|---:|---:|
| 0 | neutral | 0 | 0 | 0 | 0 | 0 |
| 1 | happy | 1 | 1 | 1 | 1 | 1 |
| 2 | thinking | 2 | 2 | 2 | 2 | 2 |
| 3 | surprised | 3 | 3 | 3 | 3 | 3 |
| 4 | sleepy | 4 | 4 | 4 | 4 | 4 |
| 5 | speaking | 0 | 0 | 6 | 0 | 0 |
| 6 | listening | 6 | 3 | 0 | 0 | 0 |
| 7 | muted | 0 | 0 | 5 | 0 | 0 |
| 8 | camera_off | 5 | 0 | 0 | 0 | 0 |
| 9 | quiet | 4 | 4 | 4 | 5 | 0 |
| 10 | error | 7 | 2 | 5 | 6 | 0 |
| 11 | blink | 5 | 0 | 0 | 0 | 0 |

The appended eyes modes are closed, wide and worried; mouth modes are flat and speaking; props modes are quiet_bars, error_mark, anger_mark, tear, hearts, question, sparkle, blush and three falling tear poses. Closed eyes use a lid line, wide eyes enlarge the gaze, worried eyes lower it, flat mouths draw a short line, speaking mouths open, quiet_bars draws two pause bars, and error_mark draws an alert triangle and exclamation point. The frame maps are exported in `kit.json` and `recipes.json`.

## Animation poses

Animation pose numbers are shared across every part on a shelf. Eyes use poses 0 to 7 as before, poses 8 to 11 repeat neutral, 12 is half-lid, then 13 to 15 are emotion poses. Mouth uses poses 0 to 6 as before, poses 7 to 11 repeat neutral, 12 small, 13 wide, 14 round and 15 frown. Brows use 0 to 4 as before, 5 half-raise, then 6 to 9 are emotion poses. Props use 0 to 6 for frames and append emotion marks at 7 to 12. The recipe pack publishes `anim`: eyes half-lid 12, mouth levels small 12, mid 6, wide 13 and round 14, and brows half-raise 5. `FRAME_POSES` and its twelve firmware frames are unchanged.

Animation shapes stay within the 320 by 240 face box. The pack remains below the 65,535-byte asset limit; version 10 carries the expanded authored emotion poses.

The studio Play panel previews blink, simulated speech levels, brow changes and a 300 ms neutral/happy crossfade at no more than 15 frames per second. It uses the current recipe and part picks. Gaze moves need runtime support in the robot core; they are not played here. Still outstanding for firmware: an iris-group flag and clamp for gaze, per-side offset and rotation for independent brows, a runtime parameter for the blink lid cut, and shape interpolation for tweening. These are requests for the firmware track, not implemented runtime behavior.

## Emotion set

The host's `SetEmotion` names map to the generated emotion table, aliases or one of the twelve base frames in `scripts/face-kit-art.py` and `recipes.json`. The table has 29 names: 5 base names and 24 new composed frames. Three tear helpers support the crying animation and do not count as names. `recipes.json` records `frame_count: 39` for the 12 base frames, 24 new frames and 3 helpers. Cheeks is 0 in every recipe. A null gaze or animation means no runtime value; a null palette variant keeps the authored palette. Unknown names use neutral and set `emotion_unknown` to `{"fallback":"neutral","log":true}` so the reader logs them.

| Emotion | Poses (eyes / brows / mouth / props) | Runtime or variant |
|---|---:|---|
| neutral | 0 / 0 / 0 / 0 | base frame |
| happy | 1 / 1 / 1 / 0 | base frame |
| laughing | 1 / 1 / 13 / 0 | bounce dy [0, -5, 0, -5, 0], 110 ms |
| funny | 1 / 5 / 13 / 11 | none |
| sad | 14 / 7 / 15 / 0 | none |
| angry | 13 / 6 / 15 / 7 | shake dx [-4, 4, -3, 3, 0], 55 ms; angry variant on Glow |
| crying | 14 / 7 / 15 / 8 | tear frame list: crying, crying_tear1, crying_tear2, crying_tear3; 250 ms |
| loving | 15 / 0 / 1 / 9 | none |
| embarrassed | 4 / 7 / 12 / 12 | gaze [-14, 3] |
| surprised | 3 / 3 / 14 / 0 | base frame |
| shocked | 3 / 3 / 14 / 0 | shake dx [-3, 3, -2, 2, 0], 60 ms |
| thinking | 2 / 2 / 2 / 0 | base frame |
| winking | 1 / 0 / 1 / 0 | left eye pose 1, right eye pose 0; core needs per-eye pose |
| cool | 12 / 9 / 1 / 0 | none |
| relaxed | 12 / 0 / 0 / 0 | none |
| delicious | 1 / 5 / 13 / 11 | none |
| kissy | 12 / 0 / 14 / 9 | none |
| confident | 0 / 9 / 1 / 0 | none |
| sleepy | 4 / 4 / 4 / 0 | base frame |
| silly | 2 / 8 / 13 / 0 | none |
| confused | 2 / 8 / 5 / 10 | none |
| tired | 14 / 4 / 4 / 0 | none |
| sleeping | 5 / 0 / 4 / 4 | sleep z prop |
| content | 1 / 0 / 0 / 0 | none |
| joy | 1 / 1 / 13 / 11 | bounce dy [0, -3, 0, -3, 0], 120 ms |
| excited | 3 / 3 / 13 / 11 | bounce dy [0, -5, 0, -5, 0], 100 ms |
| curious | 6 / 5 / 12 / 0 | gaze [10, -6] |
| worried | 7 / 7 / 5 / 0 | none |
| dizzy | 2 / 8 / 5 / 11 | shake dx [-3, 3, -3, 3, 0], 70 ms; gaze [8, -8] |

Aliases: `love` → `loving`, `wink` → `winking`, `doubt` and `doubtful` → `confused`, `serene` → `relaxed`, `closing` → `sleepy`, and `listening` → the base `listening` frame (`pose: true`). The host names and resolved targets are `joy` → `joy`, `content` → `content`, `excited` → `excited`, `curious` → `curious`, `love` → `loving`, `worried` → `worried`, `doubt` → `confused`, `serene` → `relaxed`, `sleeping` → `sleeping`, `tired` → `tired`, `closing` → `sleepy`, `dizzy` → `dizzy`, `listening` → frame `listening`, and `wink` → `winking`.

`animated` lists angry, laughing and crying for frame-list/first-sheet handling; `runtime_motion` is shake for angry and shocked, and bounce for laughing, joy and excited. The appended shared pose arrays are eyes 16, mouth 16, brows 10 and props 16. Eyes 13 to 15 are angry lid, droop and heart; mouth 15 is frown; brows 6 to 9 are angry, sad, confused and smug; props 7 to 12 are anger mark, tear, hearts, question, sparkle and blush, and props 13 to 15 are tear_1 to tear_3. The tear drops share x 78 and descend through y 150, 168, 186 and 204, with opacity 90, 90, 50 and 25 percent. Every props part carries all 16 poses, with neutral fillers where a pose is not drawn. Poses 13 to 15 are authored for every eye kind except the future glossy Iris kind; sleepy, glowing, spiral, sparkle, ring, hose, oval, dot and pixel now have their own forms. Brows, mouths and each eye kind keep their own style. Part ids and all earlier pose numbers remain frozen.

Runtime core asks are per-eye pose for winking, per-side brow offset and tilt, a runtime lid cut, palette variant selection, prop animation, and shake and bounce ticks. Glow's angry variant changes `sig` to `#ff7043` and `white` to `#ffb199`; other calm palettes publish an angry variant of null. Gaze remains a pair of pixel offsets. The pose art is static when runtime animation support is absent.

Each recipe has a `ui_slot`: the first of sig2, sig and white with contrast ratio at least 3.0 against its background, or whichever of those three has the highest contrast. `ui565` is that palette color in RGB565. The local lab endpoint serves `/health`, `/recipes`, `/poses` and `/face.png` on 127.0.0.1:8795 (override with `--port` or `FACE_KIT_PORT`; 8765 and 8766 are the lab host's robot link ports).

Kit version 10 is 40,700 bytes, up 1,636 bytes from version 9 at 39,064 bytes and below the 65,535-byte pack limit. The current pack (kit version 11, with the Big eyes parts) is 51,736 bytes. The self-contained review page is [docs/dev/face-kit-emotions.html](../dev/face-kit-emotions.html); it shows all 29 names across Atlas L1, Glow, Round eyes, Bruno L1, Clover L1, Cosmo L1, Daisy L1, Ember L1, Robo L1, Big eyes, Rubber hose, Stock oval, Simple dot and Pixel bot.

## 1. The recipe

Same container as a style recipe: `MPS1` then a version byte. Version 2 adds a kit block. One byte per shelf (not the 39-bit packed form the host uses for compact sharing), so a shelf can grow past eight parts with no format change.

| Bytes | Field |
|---|---|
| 0 to 3 | `MPS1` |
| 4 | Version, 2 |
| 5 to 16 | Name, up to 12 letters, digits or underscores (as today) |
| 17 | Kit version needed (1 for the first kit) |
| 18 to 30 | 13 part ids, one byte per shelf, in the order eyes, brows, mouth, nose, top, glasses, cheeks, hat, facial, ears, neck, phones, head; 0 is always none |
| 31 | Palette id (a name in the pack) or 255 for a custom palette |
| 32 to 65 | Only when byte 31 is 255: 17 colors in RGB565 (34 bytes), or 5 base colors with the rest derived |
| next 4 | Seed, 30 bits, optional (0 means none): informational, never needed to draw |

That is 36 bytes with a named palette and 70 with a full custom one: tens of bytes, under the 256-byte style asset kind. Numbers from the version 1 recipe (eye size and spacing, mouth place) stay available as optional tweaks after the kit block and apply on top of the parts.

Shuffle is picking a random recipe. It can run on the host (the studio button, `docs/design/character-shuffle.md`) or on the bot (a "surprise me" action): the algorithm is about 60 lines, a seeded generator plus the rule tables, and the rule tables are data in the pack so both sides refuse the same combinations.

## 2. What stays on the bot and what the host sends

| On the bot (signed pack, flash) | The host sends |
|---|---|
| Shape lists for every part and head, the ten anchor points | The recipe, 36 to 70 bytes |
| Palettes by name, each with a `shuffle_ok` flag from the contrast check | Nothing else: no pictures, no part shapes |
| The rule tables: forbidden combinations, clashes, the three-accessory limit, the scary-robot restriction | |
| The renderer and the recipe cache (the current look, a small list of recent ones) | |

The host validates before sending (the same `banned()`, `clash()` and contrast rules, one table), and the bot validates again on receipt: an unknown part id, a clash or a forbidden combination changes nothing and answers one plain sentence ("This look uses a part this robot does not have. Update the face kit, then try again."). Household policy that hides the scary robot from child profiles stays Home's; the bot only refuses a recipe the pack marks as scary when the profile says so.

## 3. Draw cost: compose once, move only the eyes

Compose the face into one cached bitmap when the recipe or the expression changes, not every frame. Blink and gaze redraw only the eye layer.

- **Base canvas:** everything except the eyes (backdrop, head, ears, top piece, cheeks, glasses, brows, nose, facial hair, mouth, hat, neck piece, headphones), drawn once per recipe or expression change into one 320 by 240 RGB565 canvas, 153,600 bytes.
- **Per frame:** a blink or gaze step restores the two eye boxes from the base canvas and draws the eyes over them: about 5,600 pixels each, so about 4 ms for both at the bench constant of 0.733 ms per 1,000 pixels (estimate). Eyes sit under glasses and brows, so those two layers are redrawn with the eyes (a few ms more).
- **Compose cost:** backdrop plus head up to about 90 to 112 ms at the bench constant before any part, then parts and accessories (up to about 20 ms for a hat, glasses and scarf at the upper bound). A first compose can pass the 100 ms entry-frame rule. It runs once per change, so hide it behind a short fade or a 150 ms transition; measure it.
- **Motion rule:** the expression and the recipe are stills; blink and gaze are the only motion, as today.

## 4. Memory: the largest free block is about 25,600 B

The robot's largest free internal block is about 25,600 B (floor 24,000), so nothing here may allocate more than a few KB internally.

- **The pack is never copied to RAM.** It is memory-mapped read-only from the assets partition and parts are decoded from it a shape at a time with a stack buffer under 1 KB.
- **The canvas lives in PSRAM** (153,600 bytes, about 8 percent of the roughly 1.8 MB PSRAM headroom of `docs/dev/gate-numbers.md`, which does not include Tailscale). Internal RAM cost is a canvas object and the cached recipes: a few hundred bytes.
- **No PSRAM free, or a cache miss:** draw the layers straight to the screen as today's styles do, slower and one-off per change. This is the fallback and it must still pass the gate.
- **Measure:** LVGL drawing into a PSRAM canvas versus internal (PSRAM is slower), the compose time of a worst-case recipe, internal free median and lowest block with a compose in flight against the 40,000 and 24,000 gates, and the pack's flash size. Accessories alone are about 1.2 KB of shape data (estimate, `docs/design/face-kit-layers.md`); the whole kit has not been sized.

## 5. Updates

The kit is a signed asset pack, installed and verified like any asset. New parts arrive as a pack update: new ids are appended to a shelf and ids are never reused, so an older recipe never changes meaning. A recipe names the kit version it needs; a robot with an older pack answers the plain sentence above and keeps its current look. Palettes and rule tables are in the pack, so a rule fix (a new forbidden combination) also ships as an update and applies to every recipe on the next validation.

## 6. Virtual unit parity

The virtual unit renders the same recipes with the same renderer the firmware uses (the host build of the face renderer, as for the existing styles). `scripts/face-kit-art.py` is the reference drawing today and the spec for the bot's renderer: a golden test draws a fixed set of recipes (the 7 characters, 8 object heads and 12 sample mixes, five states each) on the bot renderer and compares them with the reference within a tolerance, the same way `host/tests/test_face_styles_golden.py` does for styles. The virtual unit's `self.face.*` tools accept a recipe, so a recipe a person builds in the studio previews on the virtual unit before it reaches a robot.

## The first real pack

`python3 scripts/face-kit-pack.py` writes `host/tests/golden/face-kit/kit.mpk2` (19,534 bytes, 68 parts: 67 on the 13 shelves plus the mood props) in the firmware's MPK2 format (patch SF168 on `fw/faces`, `maipai_parts_core.h`), and `recipes.json` (the 7 characters, 8 objects and 6 hand-picked samples with part names, part ids per shelf, the palette name and the palettes as 17 RGB565 values). The six samples put a head, eyes, mouth, hat and glasses together (a kite with a cap, a mug with a beanie, an acorn with a headband, a hex nut with headphones and shades, a jellyfish with goggles and a bow, a gentleman with a top hat and monocle). Every recipe passes the rules.

How the parts are stored: every part uses the anchor `center` and a 320 by 240 box, so its shapes are in absolute face coordinates (tight boxes and pairs are a later size saving, not needed to draw). The five poses of a part are the five states, so a state is a pose number; headphones are two poses (band, cups). The head shelf's part 1 is the plain full-screen head. Part ids are the index in the shelf's list, plus one on the eyes and head shelves, which have no `none`; 0 is no part. Ids are stable and never reused: a new part is appended at the end of its shelf's list, and `test_part_ids_are_stable_append_only` fails if a part moves or goes. The mood marks are shelf 13, id 1.

How to see it, in order of closeness to the robot:

1. `scripts/virtual-unit/face_kit_render.py` draws every recipe and state with the firmware's own parts core (the header is read from the SF168 patch on `origin/fw/faces`, or from the file named by `MAIPAI_PARTS_CORE`) and writes PNGs to `.runs/vu-face-kit/`. This is the virtual unit renderer: the same drawing code the robot will run, on the same pack bytes.
2. `docs/dev/face-kit-studio.html` is one page with a recipe picker, a part picker per shelf, locks, Shuffle with a short seed, Recall and Undo. It reads the pack bytes in the page and draws every layer in the firmware's order and 16-bit colors; its rules and shuffle are a JavaScript port that `host/tests/test_face_kit_studio.py` compares with the Python reference on 609 shuffles and 4,000 random recipes.
3. `docs/dev/face-kit-sheet.html` is the review sheet from the reference drawings.

Not measured: the pixel difference between the firmware core and the reference SVGs (the core has no anti-aliasing), and the moth's wings, which are a 12-point polygon in the pack.

## Export for the pack builder

`python3 scripts/face-kit-export.py` writes `host/tests/golden/face-kit/kit.json` (every part of every shelf, for each of the five states, as shapes in absolute face coordinates with colors as slot indexes 0 to 16) and `golden.json` (the seven characters in five states, and the eight objects and twelve sample mixes in neutral, layer by layer in compose order). Shape kinds are ellipse, round rect, line, polygon (3 to 12 points) and quadratic path (5 pairs at most per shape; longer paths are split). `kit.json` also holds `props`, the mood marks (thought dots, a sweat drop, a sleep z): not a shelf, one fixed set per state, drawn between the top piece and the cheeks. The nightcap's group offset is applied to its shapes, so `golden.json` holds the shapes where they are drawn (no per-layer offsets to apply). A rotated ellipse becomes a 12-point polygon, an elliptical arc and a cubic become quadratic pieces, and each is marked `approx`. The firmware track builds its parts pack from `kit.json` and compares its renderer with `golden.json` and the SVGs in `docs/images/face-color/`. The reference drawing stays `scripts/face-kit-art.py`; opacity there is limited to the four levels 100, 90, 50 and 25 percent so the export and the SVG agree.

## Calm faces

The calm recipes include Big eyes (`bigeyes`, pure black), Rubber hose (`hose`, cream), Stock (`stock`, black), Simple (`simple`, charcoal), Pixel bot (`pixelbot`, phosphor) and Round eyes (`eyesonly`, plum). The calm recipes have no accessories or signature extras and use only two features: eyes and mouth. Big eyes is the recommended first-boot face (`recommended_default`); Stock and Simple are the quieter alternatives.

Big eyes is the filled-eye face of the old procedural renderer rebuilt as kit parts (eyes `bigeye`, mouth `cute`, appended at the end of their shelves). Every number is the old face's: two white stadium eyes 79 by 85 at x 90 and 230 (center y 92) on a pure black screen, a black pupil disc of radius 29.2 cut into each eye with two small highlights, and a round-ended mouth stroke at y 162. The tints of the old face are palette slots, because a pose picks its own colors: `sig` red (angry), `sig2` blue (sad, crying), `cheek` pink (loving) and `nose` dim (sleepy). Brows are drawn inside the eye poses (thinking, surprised, angry, sad), together with the angry and sad frowns, because the shared brow and mouth poses also belong to the listening, muted and error frames and to angry and sad together. The eye poses also paint the screen color over the shared props marks (thought dots, drop, z, sparkles, tears) that the old face never had. Parity with the old face, frame by frame, is in `docs/design/kit-parity.md` and the side by side sheets in `docs/dev/bigeyes-parity/`.

Glow (`glow`) expresses itself through two mint eyes on an ink-blue screen. Rounded rectangles change shape for each expression, with happy arcs, a worried tilt, and two soft halo layers. Its mouth shelf carries a halo ring pulse for speaking and a small bar mark for muted and error frames. Glow entered in kit version 6; its authored emotion poses remain in version 10. The version 10 pack is 40,700 bytes.

The appended kit parts are eyes `ring`, `hose`, `oval`, `dot`, `pixel` and `bubble`, and mouths `thin`, `hose`, `pixel` and `hidden`. Each supports the existing eight eye poses or seven mouth poses, including the twelve exported frames. The version 4 pack is 28,350 bytes, below the 65,535-byte limit. Calm palettes use separate contrast checks and stay out of shuffle.

The faces are original generic forms made from ovals, discs, rings, blocks and lines. They have no character identity, accessories or signature extras. Their shapes and palettes differ from the kit characters and from any poster character. The full review sheet is [docs/dev/face-kit-calm.html](../dev/face-kit-calm.html).

## Not decided

Whether the cached canvas is kept for a second recipe (memory for speed), whether "surprise me" runs on the bot at first or host only, and the exact pack layout. Each needs the measurements in section 4 first.

## Glossy eyes with flat shapes

Iris uses three highlight pieces on each iris, an amber ring, a lower rim light, and a two-step mint edge glow at 50 and 25 percent opacity. It adds the `glossy`, `bow`, `pal` and `glow2` parts in kit version 11; the pack is 44,844 bytes. At 320 by 240, the flat shapes read clearly and the small eye details remain distinct. I would not ask firmware for more depth yet. If later testing calls for it, a two-stop linear or radial gradient fill for ellipses and round rectangles would add smooth glow falloff, gradient sclera shading and a softer iris. Estimates, not measurements: about 1 KB of core code and a per-pixel blend, several milliseconds for a full-screen glow and under 1 ms for two eyes.
