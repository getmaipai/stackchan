# Virtual unit: setup states, provisioning record and adoption

The virtual unit (`scripts/virtual-unit/tools/setup.py`) models which of the robot's three setup screens shows and what the hotspot does, so host tests and the install wizard can run with no robot. It is written from `docs/design/provisioning.md`, `hotspot-setup.md` and the firmware patches SF139, SF144, SF147, SF149 and SF150 (on the firmware branch; not on main). Nothing here has run on a unit.

## What it answers

- **Tool `self.adoption.finish`** (no arguments, returns true): the host calls it after the first paired connection; the adopting mark clears. Listed in `scripts/virtual-unit/tools-pending.json` until `schema/tools.json` has it (a test says when to delete the entry).
- **Which screen** (`sim.setup.state`): `regular`, `wifi_setup`, `adopting`, `connect_computer_start`, `connect_computer_finish`, chosen as the firmware's `msq_boot_screen` does: adopting wins, working Wi-Fi shows the regular screen, an adopted robot without Wi-Fi shows the QR screen, an unadopted one shows Connect to computer ("finish" when a record exists and was never applied or the app is not valid). Adopting gives way after 10 minutes.
- **Hotspot services:** `ap`, `dns`, `portal`, `improv` only for an adopted robot without working Wi-Fi; an unadopted robot opens none, and a setup-page join is refused (`no_hotspot`).
- **The record** (`sim.setup.record`, `sim.setup.boot`): validated by the table rules of `provisioning.md` with plain lines that never echo a value; applying it (at boot, valid app) saves the networks and host, stores the pairing key, erases the secret keys from the record, and sets `done` and `adopting`.
- **Join attempts** (`sim.setup.wifi`): `ok`, `wrong_password`, `network_not_found`, `other`; a failure goes back to the QR screen with the reason in the state name (`adopted_wifi_failed:wrong_password`).
- **Discovery** (`sim.setup.discovery`, `sim.setup.find_host`): the saved host wins, else the first hub the scripted mDNS answer lists, else `host_missing`.

## Added for the final unit behavior (firmware SF150 to SF155)

- **A computer on the USB port:** `sim.setup.usb {connected, kind}` with kind `computer` or `charger`. A charger never counts. A computer counts after 1,000 ms steady and stops counting 500 ms after it goes (the debounce of SF155). An unadopted robot with a computer on the port shows the screen `wait_adopt` (waiting for adoption; state `unadopted_usb_connected`) instead of `connect_computer_start`.
- **First-run gate:** `first_run_screen` is `skipped` once a record is applied (the record holds language and name), else `language`; the legacy language screen never shows after a record.
- **Banner:** `hub_banner` is `hidden` while any setup screen (adopting included) owns the glass, `normal` otherwise.
- **Bench tool `self.bench.setup_state {state, step}`** (SF155; listed in `tools-pending.json`): forces one setup screen without an adoption (`normal`, `unadopted`, `unadopted_finish`, `waiting_adoption`, `adopting`, `wifi_setup`, `wifi_failed`); an unknown state returns a plain line naming the valid ones.

## Not modeled

Screen pixels (see `docs/design/first-boot-screens.md` and the renderer), the NVS layout, the sealed key, real mDNS packets, the Improv bytes of a join (see `scripts/virtual-unit/provisioning.py` for the serial side).
