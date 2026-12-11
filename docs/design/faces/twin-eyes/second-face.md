# Twin Eyes: second face from the same parts (Bramble)

Card `second-face`. Proves that the parts and presets are generic: **Bramble** reuses the Twin Eyes eye and lid parts, the effect parts and every motion preset, and only changes parameters, the palette and three optional parts (brows, cheeks, mouth).

## The recipe

| Shelf | Twin Eyes | Bramble |
|---|---|---|
| eyes | `eye.pebble` | `eye.pebble` |
| brows | `none` | `brow.arc` |
| mouth | `none` | `mouth.curve` |
| cheeks | `none` | `cheek.blush` |
| other 9 shelves | none | none |
| palette | `dusk` | `moss` |
| eye parameters | w 64, h 84, n 3.0, egg 0.08, spacing 124 | w 58, h 70, n 2.4, egg 0.02, spacing 108 |
| sub-layers | `lid.upper`, `lid.lower` | the same two |

A recipe stays 13 part ids plus a 17-color palette (the existing format). The sub-layer part names live in the eye part record, not in the recipe, so the recipe format does not change.

## What is shared and what is new

- Shared, stored once: `eye.pebble`, `lid.upper`, `lid.lower`, every inner and outer effect part, every preset on every card.
- Added by Bramble: `mouth.curve`, `brow.arc`, `cheek.blush` (generic parts, also available to Twin Eyes as options) and the `moss` palette.
- The mouth channels `mb` and `mo` and the brow and cheek channels were already set in every card; Twin Eyes simply has no part on those shelves, so they do nothing there.

## What the preview shows

The second section of [preview.html](preview.html) runs Bramble on the same timelines as the Twin Eyes tiles. Screenshots of it at the real screen size and at 2x are in [shots/](shots/).

## Engine claim

Reuse works only when the engine takes the preset by part kind and not by recipe name. That is the whole point of steps 2 to 5 in [engine-needs.md](engine-needs.md). Today the live path is chosen by two numbers (eyes 17 and mouth 13), so Bramble would fall to the still sprites.
