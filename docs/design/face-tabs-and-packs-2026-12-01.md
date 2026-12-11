# Face tabs and themed packs, 2026-12-01

Owner words: organize the faces in tabs (a Pop Culture style tab and more). Decided: original look-alikes with our own names; room comes from one small pack per tab.

## Tabs on the Face page
- A data file, `host/maipai_body/face_tabs.json`, lists each tab (id, label, pack name) and which face ids belong to it. `/api/stackchan/kit-faces` adds a `tab` field per face from that file; a face in no tab lands in Classic.
- The page shows a tab bar above the tiles (the `.subtabs` style the Network page already uses). The detail-level panel (L0 to L3) stays beside the tiles and works per face in every tab.
- Tabs: Classic (today's kit), Icons (the twelve new faces), Animals (later).

## Pack split
- The robot kit holds one pack (65,535 bytes; the Classic pack is 65,318). So each tab is its own MPK2 pack built by `scripts/face-kit-pack.py` (a `--pack <tab>` option, output `host/tests/golden/face-kit/<tab>.mpk2`). Parts a pack needs from a shared shelf (eyes, mouth) are repeated inside it, so each pack stands alone.
- Each pack has its own version row in `docs/design/kit-pack-versions.json`.
- **One installed face, no built-in pack (decided 2026-12-01, patches SF272 and SF273).** Owner words: "there should be no built in pack, you are wasting space. The last face (only face) installed doesn't go away on reboot, only goes away with a replacement of a new face from the server" and "there is only 1 face ever installed at a time, that is the active face". The robot never holds a 12-face pack or a Classic set. It holds exactly one face: the host cuts the chosen face (at its chosen detail level, so the installed face IS the level) out of its tab's bundled pack (`kit_assets.slice_pack`: only the parts the recipe names, plus the mood marks; the moods and speaking levels are poses inside those parts) and installs it as a one-face kit named `face-<recipe name>`. The kit slot is one slot, so that install replaces the previous face in the same step; nothing else removes it. A one-face kit is 1.1 to 8.1 KB (mean 2.7 KB over all 582 recipes), against 30 to 62 KB for a whole pack. The boot purge (SF242) keeps the installed kit whatever its name (SF272): it erases only a kit that is not a readable pack this reader can show (not MPK2, wrong format, kit version below 12 or above the reader's newest), a second kit when more than one is listed, every style and look item, and saved first frames of a kit that went. The 51,736-byte Classic kit that was embedded in the app image is gone (SF273); Classic is a tab like the others. Platform principle 2 (the robot is complete without a hub) holds through the fallback face: with nothing installed (a new robot before the host connects) the unit shows the plain Big eyes first frames (neutral, blink, sleepy: eyes and mouth only, 10.4 KB, drawn by `maipai_kitface.cc` as before), so it is never blank. Host side: `held_face` reads the installed name (empty when no kit, unknown when the robot is silent, "legacy" for an older kit name); on connect the host sends nothing when the robot already holds the face this host recorded, and installs the recorded face (the default face, Big eyes, on a fresh host) when the robot reports no kit or another face. The page's Look line and tab come from the host's record of the active recipe, not from the installed kit.
- Original risk note: the robot erases a kit that is not the pack built into its software at boot, and the reader patch (SF263) checks versions. A per-tab pack needs the firmware to accept any signed pack of kind `kit`; if it does not, the packs become a firmware-side list. This is checked first, on the bench robot, with the Classic pack renamed.

## A pick across packs
1. The page sends the face recipe as today. The host sees the robot holds another face than the picked one (`held_face`, from `self.assets.list`).
2. The host installs the picked face as a one-face kit with `install_kit` (same slot, replacing the held face), then sets the recipe.
3. The existing modal stays open the whole time: title "Sending {name}", then "Drawing {name}" while the robot installs, and it closes when the robot shows the face (`waitForFace`). A failed install keeps the previous face and shows the plain error.
4. Every pick installs its own one-face kit the same way. An install is skipped when the robot already holds that face at the bundled version or newer.

## Art
Twelve flat faces (big eyes, blush, bright flat backgrounds): Cracked Bot, Gold Droid, Sky Cutie, Night Glare, Wise Elder, Spark Cheeks, Star Eyes, Handlebar, Swamp Pal, Moon Alien, Ember Newt, Mask Hero. Contact sheet: `docs/dev/face-pack-icons-sheet.html` (from `scripts/face-pack-sheet.py`). Nothing enters the kit until the owner approves the sheet. Every face needs the kit's moods, five speaking levels and the top 24 pixels clear.

## Order
1. Contact sheet (done) and owner review.
2. Tab data file, kit-faces `tab` field, tab bar (page code lands first).
3. Pack split in the builder, install on pick, tests.
4. Build approved faces into the Icons pack.

Architect gate: no `docs/design/RULES.md` in this repo, so it does not apply.
