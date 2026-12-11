# Color face set and parts kit

Status: a parts kit, seven characters and twelve sample mixes, drawn on the host as SVG and reviewed on a sheet. Nothing here has run on a unit, and no firmware, schema or ORDER file changed.

Pose review: [docs/dev/face-kit-poses.html](../dev/face-kit-poses.html).
Calm face review: [docs/dev/face-kit-calm.html](../dev/face-kit-calm.html).

## Legal guardrails (read first)

- Flat vector shapes and "bold color, big eyes" are free to use. Those are the only things shared with any animated cast.
- We do not reproduce, trace, recolor or closely echo any specific character or its signature feature from the owner's reference poster or its film. That rules out round glasses with a bob of hair on a blue face, a flame head, a crescent paper-clip face, a pink round-nose face, a hair-spike on a yellow face, and a cast of emotion-named, color-coded characters.
- We do not name or credit that work anywhere in the repo.
- Our personas keep our roster names (Atlas, Bruno, Clover, Cosmo, Daisy, Ember) and the personalities in `docs/design/characters.md`.
- Every design starts from our own character art (`docs/images/characters.png`) and is escalated: the same six eye and decoration ideas, now with a color per part.

## Design

A face is a recipe: one part from each shelf plus a named palette. The head shelf adds a silhouette: with a head, the screen shows a dark backdrop and the face sits inside the shape, so a character can be a cloud or a slice of toast, not only a face on a color. The kit (`scripts/face-kit-art.py`, sheet `docs/dev/face-kit-sheet.html`):

| Shelf | Parts |
|---|---|
| Eyes | round, shiny, sleepy, glowing, spiral, sparkle, slit, visor |
| Brows | none, soft, angry, worried, raised |
| Mouth | smile, teeth, tongue, fangs, flat, tiny |
| Nose | none, dot, button, round, snout |
| Top | none, tuft, spikes, swoop, bob, ears, antenna, horns, cap |
| Glasses | none, round, square, goggles |
| Cheeks | none, blush, freckles, circuit, stripes |
| Head | none (full-screen color), balloon, toast, cloud, flower, cube, drop, blob, oval, hex, ghost |

Everything is a rectangle, disc, ellipse, arc, polygon or stroke on one flat background with one lower shade band. States (neutral, happy, thinking, surprised, sleepy) move and scale the same parts and never recolor them. The 75 character and object faces are `docs/images/face-color/NAME-STATE.svg`; the sheet also shows every part and 12 sample mixes. `python3 scripts/face-kit-art.py` writes them, `--check` fails on a stale file or a rule break.

| Character | Palette | Recipe (eyes, brows, mouth, nose, top, glasses, cheeks) |
|---|---|---|
| Atlas | teal | shiny, soft, smile, none, swoop, square, none |
| Bruno | copper | visor, none, flat, none, antenna, none, circuit |
| Clover | mint | slit, raised, fangs, none, ears, none, stripes |
| Cosmo | coral | round, raised, tongue, none, tuft, none, blush |
| Daisy | lilac | sleepy, soft, tiny, none, cap, none, freckles |
| Ember | rose | sparkle, angry, teeth, none, spikes, none, blush |
| Robo (scary) | chrome and black | glowing, angry, teeth, none, horns, none, circuit |

## Accessories and shuffle

Six accessory shelves are separate overlay layers drawn from named anchor points (eyes, brows, forehead, nose, mouth, chin, ears): hats (ballcap, beanie, headband, bow, top hat), glasses (round, square, goggles, shades, monocle), facial hair (moustache, beard, goatee, stubble, sideburns), ears and earrings (studs, hoops, pointed, round), neck pieces (scarf, bow tie, collar) and headphones (over-ear, buds). `docs/design/face-kit-layers.md` has the layer, memory and cost note; `docs/design/character-recipe.md` puts the kit on the bot with a recipe of tens of bytes; `docs/design/character-shuffle.md` designs the random-character button with locks, undo and a short seed. The option categories came from surveying what other avatar generators offer; no art, names or code from any of them is used or credited.

## Object and creature heads

Eight original characters whose silhouette is the head, named from the persona roster. None of these objects is on either reference poster (the poster list is refused by `FORBIDDEN_HEADS` in the script: balloon, banana, toast, cactus, ghost, potato, cloud, flower, cube, dinosaur, one-eyed head, round angry blob, and the near relatives oval and drop).

| Character | Head | Recipe (palette; eyes, brows, mouth, top, glasses, cheeks) |
|---|---|---|
| Marlow | mug with handle and steam | steel; round, soft, smile, none, none, freckles |
| Nadia | table lamp | cream; shiny, raised, tiny, none, none, blush |
| Vincent | teapot | forest; sleepy, soft, smile, none, none, none |
| Velvet | moth | dusk; sparkle, worried, tiny, none, none, stripes |
| Tempo | kite | sunset; round, raised, teeth, none, goggles, none |
| Juniper | acorn | bark; shiny, soft, tongue, none, none, none |
| Serena | jellyfish | orchid; sleepy, none, smile, none, none, blush |
| Rivet | hex nut | slate; visor, none, flat, antenna, none, circuit |

Each head is one vector path (or a few discs and rectangles) in the palette's head color; the face parts are drawn inside it at 92 percent size so a mouth never leaves the shape. The sheet has all five states for each, and six of the twelve sample mixes use heads.

## Originality check

Iris's originality comparison and full-size poses are in [docs/dev/face-kit-iris.html](../dev/face-kit-iris.html).

The sheet ends with a one-page table: for every character, the nearest poster character checked and three things that differ (shape, palette, eyes, proportions or expression). The rules in `banned()` also refuse the poster combinations (glasses with a bob, a hair-spike on yellow, a flame-like top, a leaf or tuft on a nut body, a hair piece on a creature head). A design that looks close at a glance gets redrawn. Neither poster file was available here, so the table compares against the written descriptions only.

## The scary robot

Robo is the seventh character: black face, red glowing eyes, angular brows, a toothy grin, circuit-line cheek plates and chrome-gray trim. It is an original design in the spirit of the owner's chrome-robot render, not traced from it. Rules:

- A playful menace look. It is never the default character.
- Hidden for child profiles by the household policy (Home owns that policy; this repo only marks the recipe `scary` and builds none of it).
- The scary combination (glowing eyes, angry brows, circuit cheeks) is allowed only on the black chrome palette and only for this character.

## Color recipe, named per part

Seventeen named color slots per palette (`bg` doubles as `head`), 24-bit in the source (`PAL` in the script, and the sheet's table): `bg`, `shade` (floor band), `white`, `iris`, `pupil`, `spark`, `brow`, `mouth`, `tongue`, `teeth`, `cheek`, `sig` and `sig2` (top piece, two tones), `back` (backdrop behind a head), `nose`, `glass`, `circ` (circuit marks). Twelve palettes: teal, copper, mint, coral, lilac, rose, sand, slate, plum, forest, ocean, sunset, plus chrome for Robo. All but the first six derive from a background, an iris color and an accent.

## Rules and the check against the reference

`banned()` in the script refuses any head shape on the poster list, a leaf or tuft on a nut body, a hair piece on a creature head, and also refuses a combination that echoes a specific character: round glasses with a bob (banned on any color, and the blue face is the case that matters), a round nose on a pink face, hair spikes on a yellow face, a flame-like top with glowing eyes on a warm face, and the scary combination outside Robo. All seven characters, the eight object heads and all twelve sample mixes pass; the sheet lists the result per recipe. The kit has no flame top, no crescent clip shape and no emotion-named cast.

I was given neither poster file, only the owner's descriptions and the coordinator's lists of features to avoid. Each character was compared against those descriptions in the originality table, and no character name from either poster is used. Greens, teals, purples and reds are common hues and cannot be avoided entirely; the shapes, proportions and part mixes differ. The owner should hold both posters next to the sheet once before anything ships, since that comparison was not possible here.

## Wizard implication

The Choose-and-style step could later let the owner mix parts (eyes, mouth, nose, top, glasses, cheeks) with a live preview, starting from a character. The preview is the same recipe drawn in the browser.

## Not proven

On-glass look, color accuracy on the real panel (RGB565 rounds each color), frame time and memory. Contrast of the brow and mouth colors against each background was judged by eye, not measured.

## Face ladder

The face ladder has levels 0 to 3. Level 0 is plain: eyes with brows and mouth (two features). Level 1 adds each character's one signature feature (three features). This is the first step to show on the robot, so each character is recognizable immediately. Level 2 adds a mark only that character has (four features). Level 3 adds one more for the full look (five features). No feature is shared between characters in levels 1 and 2.

| Character | Signature at level 1 | Level 2 | Level 3 |
|---|---|---|---|
| Atlas | square glasses | top swoop | neck collar |
| Bruno | top antenna | nose dot | neck scarf |
| Clover | top ears | cheek stripes | neck scarf |
| Cosmo | top tuft | cheek blush | neck bowtie |
| Daisy | top cap | cheek freckles | neck scarf |
| Ember | top spikes | goggles | cheek blush |
| Robo (scary) | top horns | cheek circuit | neck collar |

All levels keep the character's palette, eyes, brows and mouth. Head, nose, hat, facial hair, ears and headphones are absent unless listed above. Robo stays scary on the chrome palette at every level.

The contact sheet is [docs/dev/face-kit-ladder.html](../dev/face-kit-ladder.html). The demo recipe is Atlas level 1 with square glasses.
