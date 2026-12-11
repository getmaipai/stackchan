# Earcons, power key, update ring and the offline look

Built for briefs 1 to 9 and 11 of `faces-and-lights-status.md`. Patches `EC01`, `EC02` and `EC03` (end of `firmware/patches/ORDER`). Nothing here is flashed yet.

## The seven earcons (EC01)

One family, one timbre: a soft bell (a sine with a quiet second and third partial, 10 ms attack, exponential decay). Good news rises, bad news falls. No recorded voice. `python3 scripts/render-earcons.py` renders them deterministically (numpy and ffmpeg with libopus; `--check` fails when the committed files differ) and writes `sounds.json` beside them: name, ms, bytes, sha256 and the gate rule. Format: Ogg Opus, mono, 16 kHz, the format the unit's player already decodes for its five shipped tones.

| Sound | Notes | ms | Bytes | Gate | Trigger |
|---|---|---|---|---|---|
| needs_you | two rising | 420 | 1390 | day; also at night when urgent | Wi-Fi setup screen waiting for the phone (urgent, once per visit); Home closed the door twice (once per wait) |
| plug_in | two rising | 300 | 968 | day only | charger edge |
| charged | three rising | 450 | 1420 | day only | charge stops after charging, once |
| unplug | one falling | 260 | 1003 | day only | charger edge |
| offline | two falling | 400 | 878 | day only | Home down 10 s with Wi-Fi up, once per outage |
| goodbye | three falling | 450 | 1405 | also at night | power key (EC02) |
| shutter | short click | 130 | 379 | also at night | a photo or snapshot |

Total 7,443 bytes, in flash: the files are embedded in the app image (`target_add_binary_data`, read in place) when `MAIPAI_EARCONS_DIR` names them; `source scripts/fw-env.sh` sets it. Without them the build warns and the sounds answer "missing". The unit never plays them from RAM. The gates are the unit's existing sound policy (`ms_decide` in `maipai_sounds_core.h`: off, muted, quiet hours and night; `ms_night_ok` lists the night exceptions). The charger edge needs three agreeing 1 s polls (`ms_power_update`), so a flapping read never chimes and a unit that boots on a cable stays silent. The old 3 minute offline tone is replaced by the 10 s earcon; the 3 minute spoken line stays.

Tests: `host/tests/firmware/earcon_core_test.c` (gate table for all 12 sounds by day and night, charger edges, once-per-episode rules), `host/tests/test_earcon_manifest.py` (files, 120 to 450 ms, size, night gate equals the unit's rule).

## Power key, blanking, update ring (EC02)

- Power key: the AXP2101 raises its long-press flag after 1 s of holding (IRQ status 2, register 0x49 bit 2) and cuts the power at 4 s (register 0x27 is 0x00 in `Pmic`). The 1 s tick of `maipai_daily.cc` reads the flag, then plays goodbye, shows sleepy, turns the ring dark and the screen off. If the key is let go and the unit stays on, ring and screen return after 5 s. UNPROVEN on the unit: the flag register and bit come from the chip's datasheet, not a run. Deciding check after the flash: hold the key, read `self.logs.read` for `power key held`.
- Update ring: `ShowUpdateCover` drives the UX38 rows (white fill that follows the percent, one white sweep when installed, amber when refused) from a 15 Hz LVGL timer that exists only while an update runs.
- Still open (brief 8, rows 38 and 41): which part powers the ring when the unit is off on USB. That needs the unit; the plan names it a 10 minute check.

## The offline look (EC03 data, hook left for the tall-eyes helper)

Decided yes. `maipai_offline_look_core.h` holds the numbers and words: muted palette (60 percent saturation), eyes lowered 6 px, strip text in six languages, glyph ids. The hook is not written here because the files it touches (`maipai_twineyes_core.h`, SF249, kitface, the `SetLinkLook` case 2 and the HS banner strip) belong to another helper. Brief for that helper:

1. In `StackChanAvatarDisplay::SetLinkLook(2)` keep the face running; replace the "Offline" bubble with the corner strip: Wi-Fi glyph with a slash and `mol_strip_text(lang)`.
2. Apply `mol_scale` to the face colors only (never the camera cue, the green dot or the ring), and offset the eyes by `MOL_EYE_DROP_PX`.
3. Undo all three when the link look returns to 0.
4. Memory: no new task or buffer; internal RAM must not grow (largest free internal block 29,696 B on build 12533, line 24,576 B).

## Memory report (measured: bench build of a replay of ORDER with EC01 to EC03, against the build of main before them)

App image: +10,464 bytes (4,317,248 to 4,327,712), against about 300 KB of OTA margin. Flash code +3,212 bytes, flash read-only data +6,900 bytes (the seven files are 7,443 bytes). Internal RAM: +32 bytes data and +32 bytes bss, 64 bytes in all (once flags, charger state, power key blank state, one second copy of the UX38 state because `maipai_ui_lights.h` is static per file); the update ring's LVGL timer (about 40 bytes) exists only while an update runs. No task, no heap, no buffer. EC03 adds nothing. Not measured: the largest free internal block at run time (needs the unit).
