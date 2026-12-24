# Release dry run (2026-11-19)

**Which image ships (decision 37):** the `nofont` kind, built with `bash scripts/fw-build.sh <tree> nofont` (the default kind of `fw-build.sh`). Pass `--build-dir <tree>/firmware/build-nofont` to `scripts/release.sh`. The dry run below used the plain kind before this decision; the steps are the same.

One full run of `scripts/release.sh` with a throwaway key on current `main`, to see what the release gate and the packaging do and how long they take. Nothing was published and the output folder was a scratch folder (`/tmp/rel-dry`, marked `TEST-KEY-NOT-FOR-RELEASE.txt`). The command:

The version must equal the one in `host/pyproject.toml`, because the host wheel is built into the release.

```
bash scripts/release.sh --build-dir <tree>/firmware/build-plain --version 0.2.105 --date 2026-11-19 --build-number 1 --test-key --with-gate --app-image maipai-stackchan.bin --output /tmp/rel-dry
```

`--with-gate` makes a test-key run do what a real release always does: the checks, the security scan, the exposure suite and the whole host test suite run first, and any failure stops the release before anything is built.

## Timings (Mac Studio, 4 test processes)

| Step | Time | Result on the first run |
|---|---|---|
| `check.sh` and the security scan | about 5.5 minutes together | pass |
| Exposure suite (`exposure-test.py`) | 50 seconds | **fail**, fixed (below) |
| Host test suite (`test-all.sh`) | about 7.5 minutes | **fail** (below) |
| Packaging: signed manifest, update header, image signature, `SHA256SUMS` and its minisign signature, SBOM, evidence bundle | 2 seconds | pass |

The whole gate takes about 14 minutes when everything passes.

## What the dry run found and what was done

1. **Exposure suite: one outside address in the firmware tree.** `firmware/configs/sdkconfig.cloudtest.defaults` names the vendor's activation address for the cloud brain test image (decision 34). That overlay is never the default and never in a release. The check now allows exactly that host in exactly that file; the same host anywhere else, or another host in that file, still fails (`CLOUDTEST_FILE`, `CLOUDTEST_HOST` in `scripts/exposure-test.py`).
2. **Test suite: the sanitizer fuzz did not build.** The fuzz harness still called the pairing core the way it was before patch SF105. It now passes the time argument (`scripts/fuzz/core_fuzz.c`).
3. **Test suite: the end to end tests failed under load.** They shared one virtual environment, a stale renderer could hang a scenario, and two checks assumed an instant answer. All fixed (commit 668dad9f); both now pass in the 4 process run.
4. **Test suite: the golden frames.** The virtual unit renderer must be built from a firmware tree that holds the same patches as `firmware/patches/ORDER`, and its stamp (`.runs/vu-build/inputs.sha`, written by the test conftest) must be current. On this day no replayed tree (b66, b76, b77, b79) drew all of `main`'s goldens: 63 scenario frames differed or had no golden yet. That is the playground track's to land (a golden for each new scenario, drawn from the reference tree). **The release gate cannot pass until it does.**
5. **Packaging works.** The folder holds the signed `flash-manifest.json`, the image, its detached signature, the signed update header (`.hdr`, `.hdr.sig`), the public keys, `SHA256SUMS` with a minisign signature, and `release-evidence.tar.gz` (the host SBOM; with the gate on, the gate outputs too). The script re-verifies all three signatures before it says ok.
6. **The unit firmware version.** The release carries the version the image reports (for example `1.6.2-maipai.1`), read from the build's `project_description.json` (`project_version`) or given with `--unit-version`. It is written to `unit-version.json` (`unit_version`, `release_version`), signed with the release key the same way as the manifest and listed in `SHA256SUMS`. It is not in `flash-manifest.json` because the pinned manifest schema refuses extra fields. The host reads it from the folder named by `[update] source` in `robot.toml`, checks the signature against its release key, and treats it as the firmware a robot should run: a robot below it gets the older-firmware line, a host with no folder or no file shows none. A release without a unit version prints a warning and writes no file. A malformed version stops the release (exit 2).

## Before a real release

- Build the renderer from the reference tree and write `inputs.sha`, then run `bash scripts/test-all.sh` alone (one run at a time: two runs at once share ports).
- Run the gate with the owner's key file: `--signing-key PATH` (never a command-line value) and a build number above `dist/last-build-number.txt`.
- Read `evidence/` and the checklist in [pre-publish-checklist.md](pre-publish-checklist.md). Publishing needs the owner's word.

## Dry run 2 (2026-11-19, clean checkout, passed)

The gate passed end to end in 14 minutes 8 seconds on a clean checkout of `main` (a worktree with no earlier run in it), and packaging produced the signed manifest, the update header and its signature, `SHA256SUMS` with its minisign signature, and the evidence bundle. Nine runs on the way found these, all fixed:

- The golden frames now match (the playground track regenerated them for the current patch order).
- The lock page test looked past the old lock section into the new shell; the old section test now stops at the new shell and the new lock page has its own check.
- The release scans need a clean host environment (`.runs/e2e-venv`). A fresh checkout had none, so the gate now builds it first (`scripts/build-clean-host-env.sh`).
- The new pinned-key step (a real release is refused while `flasher/trusted-keys.json` is empty) applied to test releases too. It now applies to a real release only.
- Three end to end checks about "play a game" depend on a known gap in the virtual unit (it refuses the `token` argument the host stamps on a game start) and passed or failed between runs. They are now shown as `SOFT` and never fail the run, until the playground track accepts the token.
- The gate tests that copy `release.sh` into a stub tree now stub the new host environment step.

A real release still needs the owner's signing key and a pinned key in `flasher/trusted-keys.json` (see above).

## Pinning the release key and a date floor

`flasher/trusted-keys.json` holds the release public keys the web flasher trusts and an optional `not_before` date (for example `"2026-11-19"`). A signed release list made before that date is refused, so an old release with a known hole stops being offered once the date is raised. An empty `not_before` means no floor. A real release is refused while `keys` is empty or lacks the key it is signed with.

## Dry run 3 (2026-11-19, clean checkout of main at 1614c061, passed)

The gate passed in 14 minutes 2 seconds with the three "play a game" end to end checks hard again (the virtual unit now accepts the host's token). Packaging produced the signed manifest, update header and signature, `SHA256SUMS` with its minisign signature and the evidence bundle, with a throwaway key. A real release still needs the owner's keys (see `docs/dev/open-questions.md`).

## Dry run 6 (2026-11-19, clean checkout of main at 8440a83b, passed)

The gate passed in 15 minutes 2 seconds on a quiet machine, with the Characters, Interpreter and Language Coach packages in. Dry run 5 (main at 5ad04510) had failed only in the tests step: 20 setup errors in `test_vu_view_pointer.py` while other jobs loaded the machine. That file passes alone, so the failure was load, not code; a fix for the setup is queued.

## Dry run 9 (2026-11-19, clean checkout of main at 3d935d82, passed)

The gate passed in 15 minutes 29 seconds with the interpreter caption-only path, the coach voice trigger and the local voice note in. Dry runs 7 and 8 (main at be557048) each failed in the tests step on a different timing test that passes alone (the end to end scenario run, then a talk panel check in `test_vu_view_pointer.py`). The page checks there now wait up to 30 seconds. Dry run 9 passed with no change to the product code.

## What a release publishes, and how the host checks it (decision 38)

A host release on the public repo's GitHub releases page carries three files the host update needs:

| File | What it is |
|---|---|
| the wheel (`maipai_bot-X.Y.Z-py3-none-any.whl`) | the host program |
| `SHA256SUMS` | one line per file, `hash  ./name`, as `scripts/release.sh` writes it (`shasum -a 256`) |
| `SHA256SUMS.minisig` | the minisign signature of `SHA256SUMS`, made with the owner's minisign key |

`release.sh` lists every file in the release folder, so the wheel must be in the folder before the packaging step for its line to be signed. The script does not build the wheel yet; build it into the output folder first (or add the step), and the list and signature then cover it.

`stackchan service update` (`maipai_bot_host/host_release.py`) reads `[update] host_key` from `robot.toml` and refuses with "No update key is set" when it is empty. It then downloads the three files from `https://github.com/getmaipai/stackchan/releases/latest/download/` (or reads them from a folder given with `--from`), checks the minisign signature of `SHA256SUMS` against `host_key` (both the file signature and the trusted-comment signature; the "Ed" and prehashed "ED" modes; plain Python, so the minisign program is not needed), finds the one `.whl` entry in the signed list, and compares the wheel's SHA256 with it. A wheel name that is not a plain file name, more than one wheel, a missing file or a file above its size limit (1 MiB for the list, 300 MiB for the wheel) stops the update. Only a wheel that passed is copied to a private folder and given to the install path of decision 16e (beside the old, health check, roll back); the hash is checked once more right before `pip` runs. Tests: `host/tests/test_host_update_channel.py` (generated key, a temporary release folder, a fake downloader, and a cross-check against the real minisign program when it is installed).

Not covered yet: the host does not compare the release version with the installed one, so a validly signed older release would install. Build numbers for the host would close that, the way the unit's update header does.


## Dry run 11 (2026-11-19, clean checkout of main at 4eee42f1, passed)

The gate passed in 16 minutes 23 seconds, the first dry run with the host update channel. The release folder now holds the signed host wheel (`maipai_bot-0.2.105-py3-none-any.whl`), and `SHA256SUMS` names it next to the firmware files. The dry run version must equal `host/pyproject.toml` (0.2.105) because the wheel is built into the release. Dry run 10 (main at 6e790d7c) failed only because two signing tests still passed a different version; they now skip the wheel build with a test-only switch that a real release refuses.

## Dry run 12 (2026-11-19, clean checkout of main at 50f4f256, passed)

The gate passed in 15 minutes 12 seconds with the Look page unit state, the firmware line and the signed host wheel in the release folder. Run with `--version 0.2.105`, the same as `host/pyproject.toml`.

## Dry run 13 (2026-11-20, clean checkout of main at 40d6f7be, stopped at the history scan)

The gate stopped at `security-scan`, and only on the secrets scan of the history: 8 findings, of which two are not marked as fakes. Both are made-up test fixtures in firmware-track commits (a `pairkey_hex` in the provisioning test spec, commit 9d3c08ee, and a `tskey-` test vector in the seal core test, commit 4c0ec1c808). A later commit cannot clear them, because the scan reads each line in its own old commit. The decision is the owner's (the secret-scan gate and the egress list are his): owner item 6 in `docs/dev/open-questions.md`. Two review lines on the same scan are not failures: bandit (20 findings: bind-all on purpose, `urlopen` of pinned downloads) and the outbound search (`tailscale.com`, the Away wizard's "Get Tailscale" link, a link the person clicks).

The stages after the gate were run on their own, without the gate, with the test key: the release built, the manifest, the image signature and the update header verified, the signed host wheel and the evidence bundle were written, and `SHA256SUMS` and its minisign signature were made and verified (`release: ok`, 5 seconds). The two checks that only a real release makes still refuse, as they should: `pinned-key-check.py` (the list in `flasher/trusted-keys.json` is empty until the owner's key is pinned) and `plain-link-proof-check.py` (`PLAIN_LINK_PROOF` stays False until the bench agrees). Nothing else is broken.

## A release MaiPai Home can run (0.3.1, 2026-12-23)

Home starts the robot's program from a release it downloads by itself, so a release carries four more files than the host update needs:

| File | What it is |
|---|---|
| `bot-darwin-arm64.tar.gz` | the host program as one bundle: a standalone Python, the locked packages, the host wheel and the launcher `bot/bin/maipai-bot-host` |
| `stackchan-firmware-X.Y.Z.tar.gz` | `flash-manifest.json` and exactly the image files it names |
| `SHA256SUMS` | one list for both readers: `hash  ./name` lines from `release.sh`, plain `hash  name` lines for the bundle and the firmware archive |
| `SHA256SUMS.sig.json` | the release key's signature over the hash of that list, the form Home checks against the keys it pins |

The order:

1. `bash scripts/release.sh ...` with the real keys writes the release folder (the gate runs first).
2. `bash scripts/build-hub-bundle.sh vX.Y.Z darwin-arm64 <folder>/maipai_bot-X.Y.Z-py3-none-any.whl <folder>` adds the bundle. It downloads the standalone Python pinned in the script and refuses another hash. Before it adds the bundle to the list it runs `scripts/check-hub-bundle-runs.py`: the bundle is started with `run` and its voice port must answer for 30 seconds (0.3.1 passed a `--help` check and still stopped at start, because Python 3.12 lacks the call the encrypted link uses).
3. `MAIPAI_BOT_BUNDLE_OUT_DIR=<folder> bash scripts/build-stackchan-firmware-asset.sh vX.Y.Z <folder>` adds the firmware archive.
4. `bash scripts/sign-release-sums.sh --signing-key PATH --minisign-key PATH <folder>` checks every file against the list, then signs the list both ways and rebuilds the evidence archive.

Only the Mac bundle is built, because `host/uv.lock` resolves for macOS. Home's pin names the release, each file's hash and size, and the release public key. Tests: `host/tests/test_release_home_assets.py`.
