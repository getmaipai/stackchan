# Updating the robot while away from home (Stage 4 step 28, 2026-11-23)

Placement: host tooling (lab and dev only). Verdict: REBUILD small; the sign-in is the settings-token login the phone already uses (`local_guard.SettingsAuth`, `settings.lan`). The robot gets no new outbound path: it still fetches the image from its paired host on the home network. Status: built and tested against loopback; nothing is exposed on the live host. The off-network run needs a private network to the host (a VPN or tailnet), which this step does not set up.

## What is reachable

With the switch on, a caller signed in with the settings token can use only the update routes of `docs/design/dev-ota.md`:

- `GET /api/stackchan/unit/<id>/dev/ota/status` (also `?report=1`), `GET .../dev/logs`, `GET .../dev/look` (the recorded look, no pictures)
- `POST .../dev/ota/upload` (new: the signed folder's files, base64, at most about 4.2 MB; the host keeps them in a fresh `upload-*` folder under the dev home's `ota/` folder and checks them like the update route does; refused uploads leave nothing behind)
- `POST .../dev/ota` with the folder the upload returned

Never reachable away from this computer: the screen and camera pictures (`dev/look` POST), the tool, asset and capture routes, and every non-dev route that already refuses the token login. The unit still checks the image signature with the developer key it carries, so an upload cannot put an unsigned image on the robot.

## Turning it on (default off)

1. Lab host: `[settings] lan = true` in the lab `robot.toml`, so the settings page asks for the token and listens beyond this computer.
2. Restart the lab host with the switch: `MAIPAI_DEV_REMOTE=1 bash scripts/run-host-lab.sh --keep-data`.
3. Print the token on the host: `stackchan settings-token`. Keep it like a password.
4. From the laptop, on the private network:
   ```
   export MAIPAI_LAB_URL=http://<host address on the private network>:9782
   export MAIPAI_LAB_TOKEN=<the token>
   bash scripts/fw-ship-dev.sh --unit <robot id> --no-build <tree>
   ```
   The scripts send the token in a header file, never on a command line or in an address. A browser can open `/settings?token=<token>` once to sign in.

Do not publish the settings port on the open internet. The token travels in clear over `http`, so use it only over a VPN or tailnet that encrypts the path. Turn the switch off by restarting the lab host without `MAIPAI_DEV_REMOTE`.

## Tests

`host/tests/test_dev_remote.py` (unauthenticated and wrong-token calls refused with the switch on, signed-in calls refused with it off, pictures and tools stay local, upload then update, bad names, tampered image and oversize refused) and `test_dev_ota_script.py` (the script uploads and sends the header).

## Calling tools on a unit that Home hosts (2026-12-24)

Use this to run the card, battery and echo checks on a unit that is enrolled with a Home hub, with no change to the unit and no re-pairing. It needs a program release that has the route's allow-list for `self.card.clear`, `self.robot.create_reminder` and `self.battery.get_status` (stackchan commit `498ed8e9`, first in 0.3.4). Changing the hub's environment is a live-hub change: do it only with the owner's word.

1. Put `MAIPAI_DEV_UNIT_TOOLS=1` in the environment of the hub process, then restart the hub's StackChan program. The unit keeps its enrollment and reconnects in under a minute. Check: `curl -s http://127.0.0.1:8051/api/stackchan/settings` still lists the unit.
2. On the hub computer, call a tool (the route answers only this computer):
   ```
   curl -s -X POST http://127.0.0.1:8051/api/stackchan/unit/<robot id>/dev/tool -H 'Content-Type: application/json' -d '{"name":"self.card.clear","args":{}}'
   ```
   Card check: two `self.robot.create_reminder` calls, then `self.card.clear`; expect `"cleared":true`. Battery check: `self.battery.get_status` shows `on_cable`. Echo reference: `self.bench.mic3_check`, expect `reference_ok`.

Undo: remove the variable and restart the program. Nothing else changed. Opening the unit's USB serial port is not part of this; it resets the unit.
