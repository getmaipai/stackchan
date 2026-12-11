# Kit faces in the install wizard and Personalize (design, 2026-11-21)

Placement: host dashboard (brain half of the face feature); the robot half is the face kit (firmware) and the playground's recipes.
Verdict: REBUILD the face pick. The kit's recipes are the only face choice on the dashboard. Decisions taken for the owner (2026-11-21): the default for a fresh adoption is Big eyes (`recommended_default` in the recipes file; Simple is the fallback), the shuffle stays parked.

## What the person sees

- **Wizard step 1, "Choose and style your robot":** a gallery of kit faces: 7 characters (atlas, bruno, clover, cosmo, daisy, ember, robo), the calm faces (bigeyes, hose, stock, simple, pixelbot, eyesonly, later Glow, Round eyes, Iris), each as a thumbnail. Pick one, then a level (0 to 3) for a character and a palette variant. The preview is live: the host proxies the face server (`GET /api/stackchan/kitface.png?recipe=&pose=&emotion=`, so the dashboard opens no new origin), and a row of emotion chips changes the preview (happy, thinking, surprised and the rest of the 29 names).
- **Personalize > Character** shows the same gallery and the same preview; its line "Look: character Atlas level 1" stays.
- No stock or legacy style names appear anywhere. Colors are the recipe's palette variants, not free choice.

## The recipe source

`host/tests/golden/face-kit/recipes.json` (owned by the playground track) is the one list of names. The host keeps a vendored snapshot `host/maipai_body/face_kit_recipes.json` and a drift test that fails when the snapshot differs from the golden file (no import from the playground). The gallery reads the snapshot (names, kind, character, level, palette names, `recommended_default`), never a copy typed in code.

## What the install record carries

The setup record is flat NVS keys in the namespace `mp_prov` (firmware `portal/maipai_prov_core.h`, ver 1), not a JSON object. Unknown keys are ignored by the robot (SF165). If the record carries a kit face, four additive flat keys: `kit_recipe` (the name, up to 24 characters), `kit_ids` (a string of the 13 part ids, "a,b,c,..."), `kit_pal` (a string of the 17 colors, "rrggbb,...", 118 characters) and `kit_ver` (one byte: the pack's header byte 6). Nothing reads them yet; firmware adds a small reader patch on request. About 160 bytes more fits the 16 KB NVS partition.

**The default needs no record.** Firmware SF198 (built, on `fw/faces`, not flashed) embeds the base pack in the app image, installs it on first boot when the store has no kit and composes the default recipe (Stock) itself; a reset keeps the kit and returns to Stock. Since SF240 a kit in the store that cannot compose the boot look (older pack, newer version, damaged, missing) is not shown as a blank screen: the unit composes the base recipe from the kit in its own image and says source fallback in `self.character.status`. So a fresh adoption that keeps the default writes no kit keys. A different recipe: the host reads the robot's support first (`self.character.status`: `kit_version`, `kit_max_version`, `pose_max`; SF199), installs the pack only if the robot lacks the needed version, and calls `self.character.set` after the robot connects. The record route (the four keys above) is an option that needs the firmware reader patch plus compose-from-record at boot; the host route works today.

## The install flow

1. The wizard writes the record (default: no kit keys, the robot composes Stock itself).
2. After the robot connects, the host reads the robot's kit support (the pack-version guard already refuses a pack newer than the robot's software, with a plain message and nothing sent), installs the pack (signed, 1,024 B pieces), then sets the character (`self.character.set`) and records the look.
3. A robot whose software cannot show the pack keeps its current face and the dashboard says so in one line and what to do.

## Pieces (small, in this order)

1. Snapshot, drift test, `kit_faces.py` (list of faces, validator for a recipe name, record builder). 2. The proxy route and its test. 3. The gallery component (JS, one file) used by the wizard and Personalize. 4. `install_flash.py`: the validator accepts recipe names and builds the `face_kit` record; the post-flash step installs and sets. 5. Strings in 12 languages. 6. Tests: gallery content from the snapshot, record shape, validator refusals (unknown recipe), the default is Stock, no legacy style words in the page source.

## Open questions

1. Do we want the record route (firmware reader patch) or only the host route after connect? Default: the host route; the record keys above are ready if the owner wants a first-boot compose of a non-default face.
2. Palette variants: the recipes file lists named palettes (teal, copper and others); is a variant a free pick per character or fixed per recipe? Default: fixed per recipe, with a "More colors" row later.
3. Pack size on the wire: the pack is 28 to 41 KB; the first install after connect takes about 2 to 3 seconds at 1,024 B pieces. Fine for the wizard.
