# Character shuffle

Parked (owner, 2026-11-20): shuffle, random and custom mixing wait; the face ladder in docs/design/face-color-set.md comes first.

Status: design with a working reference in `scripts/face-kit-art.py` (`shuffle`, `pack`, `unpack`) and tests in `host/tests/test_face_kit.py`. The studio button, the host validator and the record field are not built.

The robot holds the kit and the character is only a recipe (`docs/design/character-recipe.md`); shuffle is picking a random recipe, on the host or on the bot.

## What it does

One button in the character studio builds a random character from the face kit. The owner can keep any part with a lock and shuffle the rest, undo the last shuffle, and recall a face from a short seed. Every result is valid by construction: nothing the rules refuse, text and features readable against the background, and the originality rules of `docs/design/face-color-set.md` still apply.

## Data shape

The record holds parts and a palette name only. Seeds are for sharing and recall, not state.

```json
{
  "v": 1,
  "palette": "teal",
  "parts": {"head": "none", "eyes": "shiny", "brows": "soft", "mouth": "smile", "nose": "none",
            "top": "swoop", "glasses": "square", "cheeks": "none", "hat": "none", "facial": "none",
            "ears": "none", "neck": "none", "phones": "none"},
  "seed": "K7M2QD"
}
```

- `palette` is one of the named palettes (a custom palette later adds 17 RGB565 colors).
- Each value is an id from its shelf. Shelf lists live in one place, `SHELVES` in the script now and `commons/spec` later; a validator needs only that enum list and the rules below.
- Packed it is 39 bits of part ids in 5 bytes plus 1 palette byte. Missing shelves mean `none`.
- `seed` is optional and informational: 6 characters of Crockford base32 (30 bits, no I, L, O or U; `o`, `i` and `l` read as `0`, `1`, `1`). Parts are what the record stores, because a later kit version changes what a seed means.

## Seed and algorithm

1. Seed to a 30-bit number. A mulberry32 generator starts from it.
2. Pick the palette (every palette except the scary robot's), then one part per shelf in the order of `SHELVES`. Accessory shelves, head, top and nose lean toward `none` by weight, so a shuffle is a face first and an outfit second.
3. A locked shelf keeps its part and consumes no random value for the pick.
4. Check the result against the rules. If it fails, advance the generator by a fixed step and try again, at most 60 times. The same seed and locks always take the same path, so the seed recalls the face (on the same kit version). The reference needs 2.9 attempts on average over 2,000 seeds and failed on none.
5. If no valid result exists with the locks, say so: "These locked parts cannot go together. Unlock a part and shuffle again."

## Rules (valid combinations only)

- **Originality:** `banned()` refuses every poster-inspired combination (poster head shapes, round glasses with a bob, a flame-like top, a hair piece on a creature head and so on). The shuffle never offers a head from the reference posters because the kit has none.
- **No clashing accessories:** `clash()` refuses a hat on a top piece, a hat with over-ear headphones, glasses over a visor, shades over eye designs they would hide, a moustache on a big nose, a beard over a bow tie, ear shapes on any head but the plain one, earrings with headphones, a top hat on a head with no flat top, and more than three accessories at once.
- **Contrast against the background:** every palette used by shuffle passes `CONTRAST_RULES` (WCAG ratio): brows and mouth against the head at least 2.2, pupil against eye white at least 7, iris against white at least 1.15, teeth against mouth at least 4, accent against head at least 1.4, head against backdrop at least 2.0. A palette that fails is not shuffled in.
- **Scary robot:** never shuffled in. Its black chrome palette is excluded and its parts are refused elsewhere. Household policy still hides it from child profiles.

## Locks and undo

- Each shelf (and the palette) has a lock toggle next to its picker. A locked shelf is passed as `locks` and never changes. Locks persist while the studio is open.
- A history list keeps the last 10 states as the record plus the seed and locks. Undo restores the previous record and its locks; a second undo goes back again. Redo is optional.
- Manual picks count as a state, so undo also reverses a hand edit.
- The seed of the current face is shown and can be typed back in; typing a seed runs the same algorithm with the current locks.

## Errors

- A bad seed: "That seed has letters we do not use. Seeds use 0 to 9 and A to Z without I, L, O and U."
- Locks that cannot work: see step 5.
- A record with an unknown part id: the validator names the shelf and the unknown id and keeps the last valid look.

## Checks

`host/tests/test_face_kit.py`: 500 seeds all valid, deterministic, round-trip packed, locks kept, the lock failure message, the seed round trip, the 40-bit budget. `python3 scripts/face-kit-art.py --check` also runs 300 shuffles and the contrast table.

## Not built

The studio button and lock UI (app track), the host validator and the record field (spec first in `commons/spec`), and a live preview in the browser from the same part table.
