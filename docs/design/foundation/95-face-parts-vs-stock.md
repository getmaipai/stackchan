# Face parts: what is true today and the route to the goal

**Goal.** Good animated face parts that are reusable: two faces share the same animated eyes stored once, and later a person builds a face from parts.

**Bottom line.** Still parts are shared and stored once today. The good animation is not a part: it is code for one face, Big eyes. So two faces cannot share the animated eyes yet.

What draws each face state is written once, in [how-it-works/face-and-animation.md](how-it-works/face-and-animation.md), with the read from the bench robot. This page only holds the goal check and the route. An earlier version of this page said the answer for the sleepy face was not proven and guessed "likely live". It is now measured: the live Big eyes path draws it (`layers_live` true with `emotion` 5 on build 12524).

## 1. The goal, piece by piece

| Goal | Today | Status | Evidence |
|---|---|---|---|
| Parts stored once, shared by faces | One pack of 51,736 bytes holds 86 parts on 13 shelves. A recipe is 13 part ids and 17 colors. The 56 recipes use 14 eye parts; 49 of them share 7. A pose equal to another pose of the same part is stored once | shipped | `host/maipai_body/face_kit.mpk2`, `host/maipai_body/face_kit_recipes.json`, `scripts/face-kit-pack.py:105`; robot: `kit_bytes` 51736, `kit_version` 12 |
| Parts that carry their own animation | No. A part is a list of still poses. No frame sequence and no motion rule is stored in a part | design only | `scripts/face-kit-pack.py:105` |
| Animation for any recipe | One shared set of springs moves the six part pictures: drift, blink squash, pose spring, sleepy nod, yawn, heart beat, a mouth scaled by the voice | partly: in the image and passing host tests, not seen on the robot because the default face does not use it | `fw:main/hal/maipai_kitmotion_core.h`, `host/tests/firmware/kitmotion_core_test.c` |
| The good animated eyes | Drawn as shapes on every refresh for one recipe only (eyes part 17 with mouth part 13). The shapes are code. Only the background and two colors come from the pack | shipped for Big eyes | `fw:main/hal/maipai_kitface.cc:553`, `:1068`, `fw:main/hal/maipai_kitface_core.h:171`; robot: `layers_live` true, `layers_bytes` 0 |
| Two faces share the animated eyes | No. A recipe with eyes 17 and any other mouth gets the still sprites, not the live eyes | design only | `fw:main/hal/maipai_kitface_core.h:173` |
| Mouth | Live mouth for Big eyes: a stroke that opens with the voice, yawns and snores. Other recipes: a mouth picture scaled by the voice | shipped for Big eyes, partly for the rest | `fw:main/hal/maipai_kitface.cc:576`, `:636` |
| Dance faces as recipes | No. A dance face is a word (wink, silly, serene, excited) looked up in a code table of flags | design only | `fw:main/hal/maipai_bigeye_core.h:785`, `fw:main/hal/maipai_dance_ladder_core.h:405` |
| A person builds a face | The robot already takes any recipe: `self.character.set` with 13 ids and 17 colors. No page, no check and no preview for a made-up recipe; the host only offers the 56 recipes of the snapshot | partly (the wire), design only (the builder) | `fw:main/hal/maipai_kit.cc:526`, `host/maipai_body/kit_faces.py:46` |

`fw:` paths are in the replayed firmware tree (all of `firmware/patches/ORDER` applied).

## 2. What was said before and is wrong

- "The stock avatar draws the sleepy face." Wrong. SF239 deleted the avatar's drawn eyes and mouth. The shell that stays holds numbers and draws the speech bubble (`fw:main/stackchan/avatar/skins/default/default.cpp:39`).
- "The dance faces are stock procedural drawing." Wrong. The dance sends a word to the kit face (`fw:main/hal/board/stackchan_display.cc:1671`, patch SF248). On Big eyes the live path draws it.
- "The sleepy face is most likely the live path." Right, and now measured, not guessed.

## 3. Smallest route to the goal

Sizes: S is up to a day, M is two to three days, L is about a week. Each step ends with a host test and one read on the robot.

1. **Prove the sprite path on the robot (S).** Show one other recipe, read `self.character.status`, record the screen on a devcapture image. Until then the shared motion is unproven on the glass.
2. **Name the live parts (S).** Give the live eyes and the live mouth their own part ids with a "live" mark in the pack, and make the firmware ask "is this part live" per shelf, not "is this the Big eyes recipe". Eyes 17 then work with any mouth.
3. **Mix live and sprite layers (M).** Let one face use live eyes with a sprite mouth, brows, hat and glasses. The layer objects already exist, one per shelf.
4. **Move the looks out of code (M).** Put the per-state numbers (lid, slant, tint, mouth row) and the named face flags in a small table inside the pack. Sleepy, wink and the dance faces become rows of data.
5. **A second live eye set (M).** Add one more set of live eyes as data on the same drawer. This is the test that the parts are truly reusable.
6. **Shape and memory check (S).** Count shapes per face against the live caps (24 eye, 24 mouth, 8 props) and refuse a face over the budget, on the host and on the robot.
7. **Face builder page (L).** Pick parts by shelf and colors, check them with the clash rules of `scripts/face-kit-art.py:1592`, preview on the virtual unit, then send with `self.character.set`.
8. **Share and keep (S).** Save a built face as a named recipe file, so it can be installed again or given to another robot.

Steps 1 to 3 give "two faces share the same animated eyes". Steps 4 and 5 give "animated, reusable parts". Steps 6 to 8 give "a person builds a face".

## 4. Route progress (2026-11-25)

| Step | Verdict | State |
|---|---|---|
| 1. Prove the sprite path on the robot | SKIP for now | Needs the bench robot online and a recipe sent to it; the lab lists no paired robot online. Do it in the same session as the next flash (see the brief below). |
| 2. Name the live parts | REBUILD | Done as patch FP02 (Placement: unit). The core asks "is this part live" per shelf (`mkf_live_part_id`, `mkf_shelf_live`, `mkf_live_shelves`). The live recipe is still eyes plus mouth, so the screen does not change. App size: 4,064,256 bytes before and after (inline code only). The pack is untouched: the live mark stays two constants that `host/tests/test_face_live_part_ids.py` ties to the pack's bigeye and cute part ids, so a reordered shelf fails on the host. |
| 3. Mix live and sprite layers | not started | Stopped here: it changes how the layer set is built and shown (`maipai_kitface.cc`), and its proof is a face on the glass, so it needs a flash. |

### Brief for the next session (steps 1 and 3, one flash)

Placement: unit (new patch FP03, after FP02). Verdict: REBUILD. Goal: live eyes (shelf 0, part 17) with the recipe's own sprite mouth, brows, hat and glasses.

1. Replay `firmware/patches/ORDER` with `scripts/fw-rebuild.sh`, then `scripts/fw-build.sh TREE bench 4` for the host renderer (`MAIPAI_RENDER_KITREAL=1 scripts/fw-face-render/build.sh`, driven by `scripts/virtual-unit/kit_real.py`). Two tests in `host/tests/test_vu_kit_real.py` already fail on main (`test_real_kit_face_parity`, `test_shown_by_name_each_frame_draws_its_own_pose`); read why before relying on that file.
2. In `maipai_kitface.cc`, `maipai_kitface_layers_build` branches on `mkf_live_recipe`. Add a third case: `mkf_shelf_live(ids, MPP_SH_EYES)` true and the mouth shelf not live. Build the sprite set as today but leave the eye and brow layers empty (no sprites), set a `live_eyes` flag on the `LayerSet`, and keep the mouth, props and front layers as sprites moved by `maipai_kitmotion_core.h`.
3. In `live_show` and `live_step`, draw only the eye and brow objects from `kLiveBoxes` when `live_eyes` is set; do not clear the mouth and props objects. `live_hide` restores only what was taken. The mouth keeps its voice scaling from the sprite motion path.
4. Tests that fail without the change: a core test for the new case in `host/tests/firmware/kitface_core_test.c`, and a `kit_real` scenario (eyes 17 with mouth 5) asserting `layers_live` true, `layers_bytes` above 0 and a mouth object that is a picture.
5. Limits: total firmware growth across steps 2 to 3 under 10 KB (report the app size from `build-nofont`), largest free internal block at 24,576 bytes or more, echo cancellation untouched, no red, no em dashes.
6. After the flash: send eyes 17 with another mouth through `self.character.set`, read `self.character.status`, record the screen on a devcapture image, and then do step 1's proof for a sprite-only recipe in the same session.
