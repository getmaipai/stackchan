# Firmware foundation decision, 2026-11-23

Placement: unit firmware (decision note). Verdict: PORT the logic, REBUILD the container and four shared owners, SKIP nothing yet.

## The decision

1. Keep the stock base and keep our tested logic. Do not start from an empty tree.
2. Move our own code out of patches into a real source folder. Keep a short list of small patches only where a stock file must call us.
3. Split the firmware into six layers, each with a build switch. Prove the bottom layers on the robot first, then switch the rest on one group at a time.
4. Before any of that, spend two days on the crashes and the wake word in the image the robot runs now.

This is the owner's idea (rebuild by architecture, essentials first) carried out with the code we already have. Below it is called option D.

## What was measured today

- The patch set on `main` holds 526 patches and 159,205 patch lines. This worktree was cut on 2026-11-17 and holds 239, so the "238 patches, 77k lines" figure is six days old. 287 patches landed in those six days.
- 348 files are our own (57,717 lines). 79 stock files are changed (18,175 changed lines). 251 patches touch only our own files.
- 37,125 patch lines only edit files that earlier patches created. That is patches on patches: review cost with no benefit.
- Three stock files carry most of the stacking: the feature switch file (70 patches), the tools file (69) and the display file (62 patches, 2,628 changed lines).
- 157 host test files compile our pure-logic headers with no robot. They do not care where the files live, so they carry over as they are.
- About 40 feature switches exist. Kit faces, picture faces, overlays and face seek have none, so "off costs no memory" cannot be proven for them.
- Memory, from 2,121 reports since 2026-11-20: free internal RAM median 78 KB, lowest 33.8 KB. Low-water mark lowest 17 KB. Largest block median 30.7 KB, lowest 21.5 KB (our floor is 24 KB).
- Stack room, lowest seen: main task 604 bytes, network receive task 864 bytes. Our own rule asks for 1,500.

## The crashes

Eight of the 11 panics sent a crash line. The addresses were decoded today against three builds. Addresses in fixed memory are the same in all three; addresses in app code need the exact build.

| When | Task | What the addresses say |
|---|---|---|
| 11-22 13:18, 11-23 10:17 | idle, inside the screen bus interrupt | A bad pointer in the bus lock (`spi_bus_lock.c:571`, called from `spi_master.c:1087`). |
| 11-20 15:04, 15:05 | `kit_compose` | A deliberate stop: a check failed inside the routine that pauses the cache for a flash operation (`cache_utils.c`). |
| 11-21 00:14 | main | A deliberate stop from a failed check. The caller is in app code, not decoded. |
| 11-21 08:36 | timer | A call marked "must not fail" failed inside a timer callback. |
| 11-20 12:53, 11-21 04:58 | network, main | A bad pointer in app code. Not decoded. |

What this shows: at least three kinds of crash, not one. Two of them involve a shared thing used from more than one place: the screen bus and flash storage.
What is not known: the line of our code behind each one. The check that decides it: a crash dump from the robot, decoded against the build that ran. Builds do not keep their debug file by build id today, so that comes first.

Every option needs this work. The crash fixes carry into the new layout because the logic is kept.

## Options weighed

| Option | Calendar | Risk to what works | End state |
|---|---|---|---|
| A. Fix forward | 2 to 4 days for the known crashes | Low now | None. Nothing stops patch 527 from adding a second path to the screen or the servos. |
| B. Lean build from a patch subset | About as long as C | Medium | A subset does not apply. Core and extra patches edit the same stock files in turn, so dropping some means cutting the rest again. |
| C. Empty tree, rewrite by architecture | 5 to 8 weeks (judgment) | High. The robot loses features for weeks, and one unit tests everything. | Clean, but 57,717 lines and 157 test files of working logic get written twice. |
| D. Same base, own source tree, layers (chosen) | 16 to 23 working days | Low. Steady in 2 days, foundation proven in about 10. | The owner's architecture, checked by scripts, with every feature behind a switch. |

B's good idea, proving a small image first, is kept in D. It is done with build switches instead of a patch subset.

## Architecture: one owner for each shared thing

1. **Movement.** Every servo target passes the limiter (ML01). ML02 adds "hold still while listening". No other code writes to the servos. Dance by voice is fixed by sending it through the same door.
2. **Screen.** One task owns the screen bus and all drawing. Everything else asks it to draw.
3. **Storage.** One worker with a stack in internal RAM does every flash and settings write.
4. **Turn state.** One state machine (idle, listening, thinking, speaking). Features read it or subscribe. None keeps its own copy.
5. **Animation.** One engine with reusable parts: eyes, mouth, overlay, text zone, timeline. Faces, kits and game screens are data for it.
6. **Logging and safeguards.** Boot reason, crash dump fetched and decoded by the host, memory report, restart guard, rollback.
7. **Updates and adoption.** USB flash, signed wireless update, first-boot rollback, Wi-Fi setup and pairing. These are built. They move into layer 1 and get a round-trip test.

Each rule gets a check in `scripts/check.sh`. Example: a servo write outside the limiter file fails the check. A rule with no check does not count.

## Layers

| Layer | Holds |
|---|---|
| 0 Base | The stock tree with the off list applied: vendor cloud, registry, vendor update, Bluetooth, stock apps, public time, public certificate roots. |
| 1 Foundation | Updates, rollback, logging, crash dump, memory report, restart guard, Wi-Fi setup, pairing, host link. |
| 2 Voice | Wake word, voice turn, stop word, mute and privacy cues, core sounds, offline label. |
| 3 Body | Limiter, head tools, touch, battery ladder, on-robot timers. |
| 4 Face and screen | Screen owner, animation engine, face looks, banner, control sheet, pages. |
| 5 Extras | Games, dances, kit and picture faces, overlays, face seek, travel network. One switch each. |

## How the patch model changes

Files come in three kinds:

- **Our source** in `firmware/src/`: real files with normal diffs and history. 348 files today.
- **Replaced stock files**: where we changed most of a stock file (display, eyes, mouth) we keep our whole file and record the base commit it came from, so a base bump shows the drift.
- **Seam patches**: small hooks into stock files, one patch per stock file, with the usual Intent and Placement header. Target: under 80, and shrinking.

License notices stay where they are. `decisions.md` says "Patches stay; revisit only on a measured cost." The numbers above are that cost. The stock base stays; only the container for our own code changes. This revises a recorded decision, so it needs the owner's yes.

## Phases

| Phase | What ships | How it is verified | Days |
|---|---|---|---|
| 0 Steady now | Feature freeze. Fixes for the screen bus and flash crashes. ML02. Wake settings back to the 2026-11-15 values, each behind a switch. Every build keeps its debug file. The host fetches and decodes a crash dump. | 24 hour soak with no panic. Wake rate on the voice bench at least equal to the 2026-11-15 backup. One dump decoded end to end. | 2 |
| 1 Source tree | Our code as source, seam patches, old ORDER retired. | The rebuilt tree matches the 526-patch tree file by file (hash). The host tests pass. No flash needed. | 2 to 3 |
| 2 Foundation image | The missing switches. One image of layers 0 to 3. | Each layer builds alone. Off and compiled-out differ by under 1 KB. 48 hour soak. USB flash, wireless update and a forced rollback each run once. A memory table per layer. | 3 to 4 |
| 3 Four owners | Screen owner, storage worker, state hub, servo door audit, the check scripts. | Host tests, script checks, a 24 hour soak after each owner. | 4 to 6 |
| 4 Extras return | In order: faces and animation, banner and pages, games, dance, kit and picture faces and overlays, face seek, travel. | Per group: memory gate, 12 hour soak, seen on the real screen and written down. | 5 to 8 |

The single robot and its soak hours set the pace, not the coding.

## Cost and risks

- **The daily robot.** It stays on today's full image with the phase 0 fixes. During soak windows, about 4 days across phases 2 and 3, it runs the foundation image: voice, timers, a plain face and touch, with no games, dances or kit faces.
- **A group fails its gate.** It stays off in the released image and does not hold the others.
- **The conversion changes behavior.** The hash match in phase 1 rules that out before anything is flashed.
- **New glue brings new bugs.** One owner at a time, with a soak between.
- **Flashing.** Wireless update by default. USB only in planned windows, because a USB reset can leave the robot stuck at power-on.
- **The wake problem may sit in the host** (quick wait, noise gate) and not in the firmware. Phase 0 measures with recorded clips before any firmware setting changes.

## First three steps

1. Freeze new firmware features. Land ML02 and WD01, make the build save its debug file by build id, then fetch and decode the dump from the last crash.
2. Run the voice bench on the current image and on the 2026-11-15 settings. Set back every setting that lowers the wake rate.
3. Write the conversion script (source folder plus seam patches from the reference tree) and prove the hash match.
