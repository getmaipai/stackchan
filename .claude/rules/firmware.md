---
paths:
  - "firmware/**"
---
# Firmware changes
- New patch goes in `firmware/patches/` (never the numbered folder under `host/.../firmware/patches/`), named `<family><NN>-<slug>.patch`, with one row added to `ORDER`.
- Header lines first: `# Intent:`, `# Placement:` (required; `scripts/boundary-check.sh` fails without it), `# Upstream:` only for edits to upstream files.
- Memory gate on every step: an optional feature that is off costs no memory (`scripts/off-cost.sh`). Run `scripts/psram-stack-lint.py` for new tasks.
- Build and load with `bash scripts/fw-ship-dev.sh` only: it adds `FW_DEV_PUBKEY` and the next `FW_BUILD`, and `scripts/dev-ota.sh` refuses an image without the key marker (`docs/design/dev-ota.md`). Build numbers only rise.
- A patch that joins `ORDER` stales the goldens: regenerate (`docs/design/recipes.md`, golden recipe).
- Flash by dev OTA first. No esptool resets without the owner and `park_camera` proven (`docs/design/stuck-boot-risks.md`).
- Replay check: `bash scripts/fw-rebuild.sh TREE`; long builds through `scripts/run-bg.sh`.
