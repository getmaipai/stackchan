# MaiPai Mini AI updates

Placement: host dashboard (`maipai_bot_host/settings_ui/p_aipaths.py` (the framework), `settings_ui_p_home.py`) plus `commons/bot-host/src/maipai_bot_host/brain_setup` (catalog, installed record). Body half; no firmware. Verdict: REBUILD small, one commit per step. Owner request, 2026-12-07: the local AI should show updates and let the person install them, and the state should be visible on the robot's front page.

## What it does

- `maipai_bot_host/brain_setup/updates.py`: `mini_ai_status()` compares the catalog this host ships with against `installed.json` and the files on disk. Offline and cheap (stat calls), so the page can poll it every second. Per part (`runtime`, `model`, `stt`, `tts`, `kws`) it returns the name, the installed and catalog versions, the state (`current`, `update_available`, `missing`, `downloading`, `failed`), the download size of the update and a one-line reason. `mini_ai_chip()` boils the parts down to the Home chip.
- `catalog.Item` has optional `version`, `changes` (one plain sentence about what the new version changes) and `released` (a date). With no `version`, the first 8 characters of the SHA-256 are shown. The runtime carries its llama.cpp release, the Tiny and Small models their revision. No `changes` or `released` text is filled in yet: nobody has published anything to say.
- `installed.json` now names each part: `components.<part> = {version, sha256, dest}`, written at install and rewritten by an update. A record from before this change has no `components`; its parts are compared by cheap fingerprints instead: file size for the model and the stop-word archive, the `llama-bNNNN` folder name for the runtime, and which speech folder is present. A tiny speech model under a tier that wants base shows as the hearing update (the same one the **Better hearing** button already did).
- `Installer.update()` is the one update path. It downloads every new file to `partial/`, checks size and SHA-256 with the same `_verify` the install uses, and only then switches: each old file or folder is kept in `partial/old/` (a hard link for files, so the old name stays valid until the new one replaces it in one step). The runtime folder is exclusive (one `llama-server` may remain, because `paths()` takes the first it finds). After the switch the controller's `_updated()` rewrites the config paths and restarts the model server when the runtime or model changed, and waits for it to answer. If it does not answer, or any switch step raises, every old file is put back, `installed.json` is restored and the old model is started again. Only then are the kept files removed.
- Routes (local administrator only): `GET /api/stackchan/brain/mini-ai` (status and chip, no speed probe), `POST .../brain/update` (`{"components": [...]}` or nothing for all), `POST .../brain/check-updates`. The brain view (`GET /api/stackchan/brain`) also carries `updates` and `chip`.
- AI page: an **Updates** block under MaiPai Mini AI (`#aipupdates`): a line per part that is not current, **Update**, **Update all**, **Check for updates** and the plain error sentences. The progress and the one **Stop** button are the shared progress view at the top of the panel (see Install progress and a tier change below). Error states carry a `code` so the page says them in the person's language.
- Home: a **Mini AI** chip in the hero (`.mchip`), shown only while Mini AI is installed. It re-reads the light route every 2 seconds while a download runs. A tap sets `AIP.sel='setup'` and `AIP.focus='updates'` and opens the AI page, which scrolls to the block.

## No update channel of its own

The check does not use the network. The repo's only update channel is the host release (decision 38: a signed wheel and `SHA256SUMS` on github.com, fetched only when the person runs `stackchan service update`). It carries the host, not the AI parts, and it is one large download, so a check button cannot reuse it cheaply. Instead, **Check for updates** re-reads the catalog that shipped with this host and says so: "Updates come with host updates; this host's catalog has nothing newer." No server was invented. A newer catalog arrives with a host update, and the Updates block then offers it. Zero phone-home holds: nothing is contacted until the person presses **Update**, and then only the addresses in the catalog.

## Rules kept

- A failed or stopped download never touches the running AI. The old files stay until the new model has answered.
- The model restarts only after the new files are verified and only when the person pressed **Update**. A check never touches the live model.
- A tier change (Small to Medium, or over a legacy install) goes through the same update path (`Installer.update(tier=...)`, started by the same Download press): it never removes the old AI first. See below.
- All new sentences are in the six shipped languages (`i18n_literals._MINI_UPDATES`) and the seven tier 1 drafts (`i18n_tier1/<code>_mini_updates.json`).

## Verified

Tests: `host/tests/test_mini_updates.py`.

- `mini_ai_status()` with a fake catalog and installed record: current, update available, missing, downloading, failed, nothing installed, and a record from before part records.
- The update flow with a fake downloader: success switches the file, restarts once after the switch and removes the old; a download that stops keeps the old model (the model server was never touched); a wrong checksum is thrown away; a new model that does not answer is put back and the old one restarted; a failed switch step restores every part; a newer runtime leaves one `llama-server`; a missing part is downloaded again.
- The controller and routes: a check and a failed download never restart the model; local-administrator checks on all three routes.
- Real headless Chrome: the Home chip shows the tier and a different dot for current, update available, downloading (with percent) and failed, and opens the AI page at the Updates block; the Updates block updates a part from the button.
- By eye (headless Chrome screenshots at 1400 px and 390 px wide, against the settings simulator with a fake installed stack): the chip sits under the version line of the hero and wraps well on a phone; the Updates block fits beside the size cards and stacks on a phone; the progress bar and the percent move while the file downloads.

## Not verified

- No real download from huggingface.co or github.com, and no real llama-server restart. The tests use a fake downloader and a fake model server; the harness used a fake installed stack in a scratch folder. Nothing touched the live host, its model, its data or a robot.
- The catalog pins no newer version of anything today, so on a real host every part reads as current until a host update brings a newer catalog.
- An install from before part records is fingerprinted, not proven: a model of the same size but different content would read as current. Parts installed or updated by this version are compared by SHA-256.
- The restart notice for a new hearing, voice or stop-word model is a message; the host does not reload those engines by itself.

## Install progress and a tier change (2026-12-08)

Owner report: no feedback on Download, a second click said an install was running with no way to stop it, and a tier change removed the working model first.

- Feedback: the Download press disables the button as **Starting...** and opens the Mini AI panel with the progress view in the same tick. The host also sets `phase: "starting"` before its thread has fetched a byte, so a reload or someone else's page shows it too.
- The install state carries `phase` (starting, downloading, checking, unpacking, switching, speech, testing), `part`, `file`, `number`, `of`, `percent`, `bytes_done`, `bytes_total`, `speed_bps`, `eta_s` (both null until one second of data), `source` and `tier`. `GET /api/stackchan/brain/mini-ai` returns it as `install`; the AI page polls that route once a second and repaints only the progress and the card badge. The progress element is built once and updated in place (`role=progressbar`, `aria-valuenow`).
- One **Stop** button next to the bar, the same word on the AI page and in the Add a robot wizard. Stop keeps the downloaded parts in `partial/` (named by part and the first 12 characters of the pin's SHA-256, so a part of another pin is never reused); the next press continues a half file with a Range request and only checks a whole one. A checksum failure throws the whole `partial/` folder away. A fresh install now unpacks only after every part is downloaded and checked.
- The Mini AI card shows **Installing N%** next to (not instead of) **In use now**; the panel opens on it while an install runs.
- A tier change: parts that differ between the installed tier and the new one are downloaded to `partial/` and checked, then switched, the model server restarts on the new model, and one test turn must be answered (an empty reply counts as no answer). Only then the old model file and an old hearing folder are removed; `installed.json` names the new tier at the same time. A failure at any step, or Stop, leaves the old files and the running model untouched; a new model that does not answer is put back and the old one restarted. When the Mini AI is not the brain right now (Your own model, say), the server runs only for the test and stops again.
- Tests: `host/tests/test_install_ux.py` (every tier change case with a fake downloader and a fake model server, including that the old files exist at every download callback and at the test turn; real headless Chrome for the page).
