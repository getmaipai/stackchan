# The /install page and the QR component

Slice C and D of `docs/design/install-wizard.md` (route 2: install from another computer).

## What the host serves

All routes need the same login as the dashboard (this computer, or a device holding the settings token). They are read from `host/maipai_body/install_page.py`.

| Route | Answer |
| --- | --- |
| `GET /install` | The page: one browser line, the version, the install button, the Wi-Fi note, the address as a QR code, a link back to `/settings`. |
| `GET /install/manifest.json` | The ESP Web Tools list: chip family `ESP32-S3`, each part with a `path` (relative, `files/<name>`) and an `offset`. |
| `GET /install/files/<name>` | One image, only for a name in the verified list. Anything else is 404. |
| `GET /install/vendor/<name>.js` | The downloaded ESP Web Tools 10.5.2 files, each served only when it matches its SHA-256 in the pin. 404 until they are downloaded. |
| `POST /install/fetch` | Downloads the pinned files once, with the hash check. Local administrator only (the dashboard on the host computer). Answers `{ok, downloaded, skipped}` or a plain error. |

The page needs two things before it shows the install button: the release passes the check, and the installer files are downloaded and match the pin. While the files are missing the page says "The installer files are not downloaded yet." and shows a "Download the installer files" button. The button sends `POST /install/fetch`, then reloads the page. A failure shows the plain error (what failed and what to do). Opening the page never uses the network.

The release comes from `[update] source` in `robot.toml` and is checked on every request by `updater.load_release` (signature, every hash, chip, slot rule). A file is read and hashed again right before it is sent. If the check fails, the page names the reason and shows no install button and no script; the manifest and file routes answer 409 with the same reason. Names are matched whole against the verified list and must be plain (`A-Z a-z 0-9 . _ -`), so a path or `..` never reaches the disk.

## ESP Web Tools

ESP Web Tools is downloaded, not vendored (org rule: `docs/RELEASES-AND-DEPENDENCIES.md` in the `.github` repository). `flasher/esp-web-tools.PIN` holds the package name, the version (10.5.2), the license (Apache-2.0) and, for each of the 24 files of the npm package's `dist/web/` and its `LICENSE`, the address and the SHA-256. The pin also records the npm tarball's integrity hash; every file was compared byte for byte with that tarball. The `THIRD-PARTY.md` row says the same in one line.

Two ways to fetch, same result and same rules:

- `bash scripts/fetch-esp-web-tools.sh` (curl). Each file goes to a temporary name, its SHA-256 is checked, and only then it is moved into place. A mismatch deletes the file and stops with a plain error. A file already in place and correct is skipped.
- `host/maipai_body/fetch_assets.py` (urllib, an opener can be injected for tests). The button on `/install` calls it through `POST /install/fetch`.

The files live in `host/maipai_body/_download/esp-web-tools/`, which is git-ignored, or in `$MAIPAI_DOWNLOAD_DIR/esp-web-tools/` when that variable is set. `install_page.vendor_dir()` reads the same place. `scripts/no-vendored-downloads.sh` (in `scripts/check.sh`) fails when a tracked path matches `flasher/vendor/esp-web-tools*` or `host/maipai_body/_download/*`.

The wheel does not pack the download folder (`exclude` in `host/pyproject.toml`). It packs only the pin, so an installed host downloads the files on first use. If the package folder is not writable, set `MAIPAI_DOWNLOAD_DIR`; the error message says so.

To update: change the version, the addresses and the hashes in the pin together (download the new npm tarball into `data-scratch/`, check the license, compare the files), update the `THIRD-PARTY.md` row, and run the script once.

## QR

`maipai_bot_host/qr.py`: `svg(text, *, label, scale=6, dark='currentColor', light='transparent')`. segno, error correction M (no automatic boost), quiet zone 4, `role="img"`, `aria-label`, no script, no link, no network. `light='transparent'` draws no background. Colors are checked against a short pattern before they go into the SVG.

`GET /api/stackchan/qr?text=...&label=...` (dashboard login only, no cross-origin header, text 1 to 256 characters) returns the SVG as `image/svg+xml`. The dashboard helper `qrEl(text, label)` in `settings_ui_p_qr.py` returns a `div.qr` (a light card with padding) and fills it from that route; other pages call it.

## Tests

`host/tests/test_qr.py`, `host/tests/test_install_page.py`, `host/tests/test_fetch_assets.py`, `host/tests/test_no_vendored_downloads.py`. Not checked without a person: a real USB write from Chrome or Edge, and whether the firmware speaks Improv Wi-Fi.
