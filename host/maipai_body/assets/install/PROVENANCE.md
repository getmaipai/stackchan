# Install-flow artwork provenance

Original SVG made for this project by `scripts/install-art.py` (reuses the helpers and tokens of `scripts/firstrun-art.py`). No third-party art.
Same files in `host/maipai_body/assets/install/` and `docs-site/assets/install/`; `host/tests/test_install_art.py` checks the hashes below.
License: AGPL-3.0, as the repository. Light and dark: each file switches by `prefers-color-scheme`.

Facts the pictures rest on (check them on the bench before the words go final):
- The back USB-C socket carries data and power (bench evidence 2026-11-18, `scripts/virtual-unit/hw.py` notes). The side socket also works; the pictures show the back one.
- Download mode: press and hold the small reset button, a flush pill-shaped key under the controller, for about 3 seconds until the green light comes on (owner statement 2026-11-20; `docs/plan/view-requests.md`). The robot has no boot button. Quick settings > Reset (hold 3 s on the screen) is a different thing, and Change Wi-Fi is a row in Settings > Wi-Fi. This sentence must be verified with a photo of the real robot (docs/design/install-wizard.md); the owner confirms at the first real flash. The drawing position is illustrative.
- The QR join, the progress percent and the error wording are DRAFTS: `docs/design/provisioning.md` does not exist yet.

Drawn, not rendered: everything. The face inside the robot in the route cards is the real Big eyes render from `assets/firstrun/`.
The QR patterns are illustrative and are NOT scannable. `robot-screen-qr-draft.svg` is a draft of the robot's screen; re-render it from the virtual unit once the firmware defines the screen.

Files:

- `route-this-computer.svg`: Route card: plug into this computer.
- `route-another-computer.svg`: Route card: plug into another computer.
- `route-already-installed.svg`: Route card: already installed.
- `step-1-cable-and-port.svg`: Step 1: USB-C cable in the back socket.
- `step-2-hold-reset.svg`: Step 2 (if it does not show up): press and hold the small reset button for about 3 seconds, until its green light comes on.
- `step-3-flashing.svg`: Step 3: installing, with a progress bar.
- `step-4-wifi-and-lock.svg`: Step 4: Wi-Fi name and password, stays on this computer.
- `step-5-qr-join.svg`: Step 5: phone scans the robot's screen QR.
- `qr-card-on-computer.svg`: QR card on a computer screen with a phone scanning it.
- `robot-screen-qr-draft.svg`: DRAFT: the robot's own screen with the QR (firmware has not defined it).
- `error-no-cable.svg`: Error: cable not found.
- `error-port-busy.svg`: Error: port busy.
- `error-driver.svg`: Error: driver missing.

sha256 lines:

```
f5a66796c379554857009b44c4ffca866a693dd32a62c8a9c10b4a9683fd943c  error-driver.svg
3091520367e5c1b034cc3bf8e8ec1c141879ee0d703f0f3e5e5265ea4ca9ca89  error-no-cable.svg
421c8618b16303d489680f6e0a01d40a9ed35040aae8e15dd478d24685c9e761  error-port-busy.svg
5f837d8a3c677db43811990d8e4452008ea8c578c6a41b6389a3a827147c537f  qr-card-on-computer.svg
44688f066b9f13db37bd5d86219174a0baeb946e2257eeefef61468634d5127b  robot-screen-qr-draft.svg
84bb2dfdbc888dd108650a0734f94805dc72e3d9a2d8f6e72da5ffcd92bed075  route-already-installed.svg
e9228a83cd642b4fbf6f0dcff0697c611a13b5f54fb40dabe8b41e198bf77934  route-another-computer.svg
5f37c85e884e1e5cf3cce4ff82b4f1e12e2deca4056ed150c06544058acf2fb8  route-this-computer.svg
6523cee228b63e8580d0f22e7232b77d96b1fa1ee39cbf9ad7e008755daa54bf  step-1-cable-and-port.svg
19ddff35bada9a664ea8d583fbdc8a765a27de2260e79ec68e6e604f24e8a0d4  step-2-hold-reset.svg
f3c008bee64a9c9616602ced9b65cdfc154dfcfa4e77f95d50adcd7918836f3b  step-3-flashing.svg
f73f681aaa88697e4935c4078f2b4454b4978488bd1182e470fe07d002685699  step-4-wifi-and-lock.svg
d646fba3d1e7a96e194a33cf81c5d932a9557b69de0031824804fed2ef3c7ea4  step-5-qr-join.svg
```
