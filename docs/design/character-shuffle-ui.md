# Shuffle: random characters in the character studio

Status: the version for today is built (persona and color). The parts version waits for the parts kit (`docs/design/character-shuffle.md`, written by the playground track, holds the rules for heads, eyes, mouths, noses, tops, glasses, facial hair and accessories).

## What it is

A Shuffle button that makes a random look from the choices the person already has. It never saves or sends anything by itself: a shuffled look is shown in the live preview, and the person keeps it by pressing Next (in the install wizard) or Use (in Personalize). Nothing is chosen silently.

## Where the button sits

- **Install wizard, "Choose and style your robot":** in the color row, to the right of the swatches: Shuffle, then Undo, with a small readable code next to them. The persona tiles, the preview and the name field are the ones that already exist.
- **Personalize > Start from:** a Shuffle button above the character cards, with Undo and, once a look is shown, Use. It shows one random character with a random color in a preview card and its code. Use applies it the way the Use button of a card does (the character, then the color); Shuffle again makes another. Here there are no lock toggles and no typed code yet (the wizard has them); Undo steps back through the shuffles.

## What it randomizes today

Only combinations the robot's setup record accepts (`install_flash.RECORD_STYLES`, `RECORD_COLORS`, `RECORD_BACKGROUNDS`, one definition):

- the character: one of the characters on the page (the six shipped ones and the person's copies);
- the color: "Full color" or one of the tints (white and the seven palette colors);
- the name: follows the character unless the person typed one (the same rule as clicking a tile); a typed or suggested name is kept.

Every shuffle result is checked with the page's copy of the host rule (`validate_face_words`: style, color and background words must be in the record's sets) before it is applied; a result that fails is dropped and another is drawn. The host checks the same words again before anything is written.

## Locks, undo and the code

- **Locks:** two toggles, "Keep character" and "Keep color". A locked part stays as it is; the other is drawn. With both locked the button says there is nothing left to shuffle.
- **Undo:** each shuffle remembers the look before it (character, color, name rule); Undo steps back one shuffle at a time, as far as the first. Choosing a tile or a swatch by hand clears the undo history.
- **Code:** a short readable code (six letters and digits without 0, 1, I, O) stands for one shuffle: the same code on the same list of characters and colors gives the same look. It is shown next to the buttons and can be typed into the small field to get a look back. A code that does not fit the current list is refused in plain words.

## What it will randomize later (parts kit)

When the parts kit lands, a look is a set of parts. Shuffle draws one part per slot, a lock per slot (the two locks above become one per slot), the code covers every slot, and the rules in `docs/design/character-shuffle.md` (which parts may go together, which are never combined) decide what a draw may produce. The validator guard stays: a draw that the record or the asset rules refuse is dropped and drawn again.

## Tests

`test_install_wizard_ui.py`: the draw is always inside the accepted sets (all 6 characters by all 9 colors, through the page), the locks hold, Undo walks back, the code repeats a look, nothing is saved or posted by Shuffle, the name rule. The pure draw function has a source test.
