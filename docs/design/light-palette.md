# One palette for the icons and the light ring

The top-row icons and the light ring tell the same story, so a state has the same color on both. The list is `schema/palette.json`. The ring side is `host/maipai_body/bodies/stackchan/ring.py` (`RING_RGB`, the one place the ring colors are numbers). The icon side is `maipai_hearspeak_core.h` (patches `HS01` to `HS04`). `host/tests/test_palette_match.py` fails when an icon color differs from its token, when a token differs from its ring color, when an icon is blue, or when anything but the dot's "down" is red.

| Meaning | Color | Icon | Ring look |
|---|---|---|---|
| Listening (microphone live) | green `00FF1A` | microphone | `LIVE` (steady green, connected) and `LISTENING` (steady green at the level) |
| Speaking | cyan `00E6FF` | speaker | `SPEAKING`, steady cyan |
| Thinking | white `FFFFE6` | brain | `THINKING`, steady white |
| Getting data | violet `7300FF` | brain with an orbiting dot | `GETTING_DATA`, violet breathing |
| Camera or photo | pink `FF408C` | camera | `CAMERA`, pink, two flashes then steady |
| Face seen | yellow `FFD600` | face | `FACE_SEEN`, yellow double blink every 10 s |
| Healthy link | green `00FF1A` | dot, 28 percent | none (the `LIVE` row shows a connected body) |
| Trouble | amber `FF7300` | dot, full | `ATTENTION`, amber pulse |
| Down (no host link) | red `FF4D4D` | dot, full | none: red is never put on the ring |

Red and blue are kept for security alerts (`docs/user/lights-and-sounds.md`). The owner allowed one red outside them: the connection dot's "down", and the crossed Wi-Fi icon.

## Decisions of 2026-11-25 and what they changed

- One listening color is green, for the microphone icon and the unit's listening light (patch `HS05`: the saved default is now `#00ff1a`; a color a person already chose is kept). Speaking is cyan on the speaker icon and on the unit's speaking glow. Thinking is the ring's white on the brain icon and on the unit's thinking pulse (the old rule rotated the listening color, which would turn a green into red). Blue stays reserved for security alerts.
- The low-battery glyph is amber (the ring's `ATTENTION` amber), pulsing under 10 percent, no longer red. Red now appears only on the connection dot's "down" and the crossed Wi-Fi icon.
- The brain icon is event-driven from the host: `self.brain.state {state, check}` (`host/maipai_body/brain_state_push.py`), pushed on change and repeated every 10 s, with the unit forgetting it after 30 s. The host raises thinking (from the turn's thinking cue), idle, `data` (a package or memory call for the turn) and `down` (the model unreachable); the unit's own link down also crosses the icon out.

## Ring rows follow the shared standard (2026-11-25)

The host ring table is the vendored copy of the shared indicator standard (`host/spec-vendor/indicator-standard.md`, from commons spec 0.1.485). The spec was changed first: listening is green (it was blue), speaking is cyan, thinking is white, getting data is violet, face seen is yellow. `looks.py` follows the standard row for row, and `tests/test_indicator_looks.py` and `tests/test_palette_match.py` fail when the ring, the standard and `schema/palette.json` disagree.

- Face seen is yellow `FFD600` (owner rule: not blue, not red, apart from amber and white). The face icon changed from violet to yellow in patch `HS04` so the icon equals the ring; violet is now only getting data. The dance keeps a true magenta, apart from violet.
- Violet and yellow are new `Palette` members (`VIOLET`, `YELLOW`); the Reachy eyes map them to its nearest words (magenta, amber).

## Gaps and proposals

- Getting data, AI down and face seen are now raised by the host (2026-11-25): a package or memory call for a turn (`brain_state_push.data_scope`), an unreachable model (`ai_failed`, shown as the one amber on the ring) and a face in a frame (`FaceSeenSignal(on_seen=...)`). The table is in `faces-and-lights-status.md`. The icon's orbiting dot and the ring's breathing are not the same animation (the ring has no per-LED orbit).
- The unit's own ring (firmware, patch `HS05`) already uses these colors; the new face yellow on the unit's icon needs a firmware build to show (not flashed in this change).
- Down: icon only; red is never put on the ring. The host `ATTENTION` row (amber) already shows offline.
- Charging: ring only (the red light at the back and the screen's battery glyph).
