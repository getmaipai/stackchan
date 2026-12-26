---
title: "Bench checklist for the release firmware image"
type: how-to
audience: developer
status: current
date: 2026-12-24
---
Run this after flashing the release firmware image (kind `nofont`, built with the 2026-12-24 patches) on a unit that a Home hub hosts. Every step is one call to the dev tool route with an expected value. Part B needs the bench image `devaec` and is not a release gate.

## Before you start

1. The hub process has `MAIPAI_DEV_UNIT_TOOLS=1` and the StackChan program is a release with the route's allow-list (stackchan `498ed8e9`, first in 0.3.4). How to set it and undo it: [dev-remote.md](../design/dev-remote.md), section "Calling tools on a unit that Home hosts".
2. Do not open the unit's USB serial port. It resets the unit.
3. On the hub computer set two variables, then use `tool` below:

```
UNIT=<robot id>
tool() { curl -s -X POST "http://127.0.0.1:8051/api/stackchan/unit/$UNIT/dev/tool" -H 'Content-Type: application/json' -d "$1"; echo; }
```

Check the route first: `curl -s http://127.0.0.1:8051/api/stackchan/settings` lists the unit.

## Part A: the release image

| # | Call | Expect | If not |
|---|---|---|---|
| 1 | `tool '{"name":"self.version.get","args":{}}'` | `"ok":true`; `version` and `tag` match the image you flashed; `image` says trusted or cable-flashed as you flashed it; `uptime_s` small after the flash | wrong version: the old slot is running; reflash |
| 2 | `tool '{"name":"self.system.crash_info","args":{}}'` | no crash recorded since the flash (a crash before the flash may show once; reboot the unit with `self.system.restart` and ask again, it must be empty) | a crash after the flash fails the release; save the answer in `docs/dev/` and stop |
| 3 | `tool '{"name":"tools/list","args":{}}'` | names only; contains `self.card.clear`; does not contain `self.bench.mic3_check` (the release has no echo reference tool) | `self.card.clear` missing: AC01 is not in the image |
| 4 | `tool '{"name":"self.version.get","args":{}}'` again after 5 minutes | heap fields below | see "Heap numbers" |
| 5 | `tool '{"name":"self.avatar.status","args":{}}'` | `connected` true on a unit enrolled by Home; the unit dials the avatar port its host enrolled (AV01) | not connected after 60 s: read the host log for the avatar port the unit was told |
| 6 | `tool '{"name":"self.battery.get_status","args":{}}'` with the cable in | `"on_cable":true` (also at 100 percent, where `"charging"` is false) | `on_cable` missing: C02 is not in the image |
| 7 | pull the cable, repeat step 6 | `"on_cable":false` | |
| 8 | `tool '{"name":"self.robot.create_reminder","args":{"duration_seconds":3600,"message":"Notice: first"}}'` then the same with `"message":"Weather alert: second"` | after the second call the screen shows one card, titled `Weather alert:`, with the second text; the first is gone | two cards stacked: AC01 is not in the image |
| 9 | `tool '{"name":"self.card.clear","args":{}}'` | `{"ok":true,"cleared":true}`; the card is gone | |
| 10 | the same call again | `{"ok":true,"cleared":false}` | |

### Heap numbers (steps 1 and 4)

Read `internal_free`, `internal_min`, `internal_big`, `psram_free`, `psram_min` and `psram_big` from `self.version.get`. Write the two readings (right after boot, after 5 minutes) into the release report.

| Field | Pass line | Why this line | Last measured on a unit |
|---|---|---|---|
| `internal_min` | at least 33,484 | the lowest the devaec bench image reached in a run without a crash; the build gate floor is 24,000 | 33,484 (devaec, 2026-12-24) |
| `internal_big` | at least 30,000 | the largest block on devaec (30.7 KB); the gate floor is 24,000 | about 30,700 (devaec) |
| `internal_free` after 5 minutes | at least 40,000 | the gate floor for the idle median | not read on this image |
| `psram_min` | at least 6,000,000 | the gate floor | 7,170,496 (2026-12-02 gate) |

Patch HP01 moves the tool table to PSRAM, so the release should read well above the devaec lines (about 20 KB or more of internal free; the exact figure is the number to report). If `internal_min` or `internal_big` is below its pass line, the release is not ready: send the two readings and the build hash to the firmware owner.

## Part B: the bench image `devaec` (echo reference)

Flash `build-devaec` (3,947,456 bytes) only for this part. It is a bench image: `scripts/release.sh` refuses it.

| # | Call | Expect |
|---|---|---|
| B1 | `tool '{"name":"self.bench.mic3_check","args":{}}'` | the unit plays a 1 kHz tone for two seconds; the answer has `reference_ok` true, a MIC3 tone amplitude far above its room rms and a peak under 30,000 |
| B2 | speak a long reply, then `self.version.get` | `internal_min` at least 33,484 (the figure that image held without a crash) |

`reference_ok` false means the echo reference is still empty and the canceller stays a bench option.
