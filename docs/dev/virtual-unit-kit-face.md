# Virtual unit kit face

The simulation installs the golden MPK2 pack through the virtual asset store as kind `kit`. `self.character.set` loads the installed bytes into the renderer, where firmware `maipai_kit_core.h`, `maipai_parts_core.h` and `maipai_rle16_core.h` compose and store the twelve face frames. `maipai_kitface.cc` is included in the build, but its device implementation is behind the asset-store config gate, which is off in the host sdkconfig. The virtual renderer presents the selected firmware-composed frame in its LVGL output buffer. The unit shows no face until a recipe is set.

Build from the face reference tree:

```sh
source scripts/virtual-unit/kit-tree.env
bash scripts/virtual-unit/build-face.sh
bash scripts/virtual-unit/build-screens.sh
```

Run the renderer tests with `host/.venv/bin/python -m pytest host/tests/test_vu_kit_face.py`. Neutral appears after 0.5 simulated seconds. Remaining frames complete in the background, with the twelfth frame ready after about 2.7 simulated seconds.

## Animation on the unit's clock

The virtual renderer uses `maipai_kitface_core.h` for frame choice, blink timing and ready-frame fallback. It advances that scheduler from the same fake clock as the unit, with a fixed seed so a run is repeatable. The firmware blink interval is 2.5 to 6.0 simulated seconds, and each blink lasts 160 ms. Speaking, listening, thinking and emotion states select the corresponding composed frame; an unavailable frame falls back through `mkf_pick_available` until composition finishes. `kit_status()` reports the current frame name and blink count, and `/state` includes the current kit animation fields.
