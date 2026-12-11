# Suite speed (2026-11-18)

Before: `scripts/test-all.sh` ran 5,700 tests in one pytest process, about 13 minutes without the end to end and about 25 with it.

Now:
- `bash scripts/test-all.sh`: everything, in 4 pytest processes at once (`scripts/test-sharded.py`; the test files are dealt out largest first by the time each took last run, kept in `.runs/test-times.json`, so the groups finish together). `JOBS=1` runs it the old way.
- `bash scripts/test-fast.sh`: the same without the tests marked `slow` (the end to end on the virtual unit and the sanitizer fuzz), for quick feedback while working.
- The end to end runs its 16 scenarios 4 at a time, each in its own process with its own host and ports (`e2e.py --jobs N`, `MAIPAI_E2E_JOBS`), the clean install done once.
- The soak (`MAIPAI_SOAK=1`, 500 turns, half an hour) stays out of every default run.

Measured on the Mac Studio, idle: see playground report 16 for the numbers. Rules that keep the sharding safe: a test must not rely on a fixed port or a shared folder (use `tmp_path` and free ports); a file that must run alone is a candidate for a `serial` marker (none needed so far: all 5,675 tests passed when sharded). A new slow test gets `@pytest.mark.slow` (or `pytestmark`) so the fast run stays fast.

Under heavy CPU load the e2e timing is the weak point; `bash scripts/e2e-flake-hunt.sh [runs] [burners]` runs it in a loop under load and keeps the full logs of the first failure (it found the avatar-port start race, fixed).

## Firmware build speed (2026-11-22)

`scripts/fw-build.sh` now uses the compiler cache (ccache, when installed; `MAIPAI_FW_CCACHE=off` turns it off) and builds with two thirds of the cores (18 cores: 12 jobs) instead of 2. The cache is keyed so that object files are reused across replay trees under the same parent folder.

Measured on the Mac Studio, `bash scripts/fw-rebuild.sh TREE --from-local main-ref` into a fresh tree (replay of all 523 patches, then the shipped-kind build):

| Run | Time |
| --- | --- |
| Before: 2 jobs, no cache | 232 s |
| After, cold cache (12 jobs) | 118 s |
| After, one late patch changed (a fresh tree, 2213 of 2216 compiles served from the cache) | 65 s |

A one-patch change rebuilds in 28 percent of the old time (goal: under a third).

Not done on purpose: caching the patched tree by a hash of the `ORDER` prefix. The measured replay of all 523 patches is 8 seconds of the 232, so the saving is too small to justify the extra moving parts. Revisit only if the replay passes 30 seconds.

## Wireless update time (2026-11-22)

`bash scripts/fw-ship-dev.sh [TREE]` builds with the dev key and the next free build number, signs, pushes through the lab host, waits, and prints one line (validated, rolled back, failed, refused or timeout, plus build, version, uptime and restart reason). `MAIPAI_LAB_URL` points it at the lab host from another machine. `scripts/dev-ota.sh` now refuses an image whose build folder lacks the `DEV-KEY-BUILD` marker, so a key-less image cannot take the documented path.

Measured on the Mac Studio with the bench robot, seven real updates (builds 12491 to 12497, same image, nofont kind), all validated:

| Run | Build | Push to validated | Build plus load |
| --- | --- | --- | --- |
| 1 | 76 s | 65 s | 141 s |
| 2 to 7 | 18 to 23 s | 62 to 74 s | 82 to 96 s |

Median push to validated: 65 s. A normal change is about 1.5 minutes from finished patch to a validated robot, no cable.
