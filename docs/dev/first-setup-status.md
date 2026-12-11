# First setup: what is verified and what is not (2026-11-20)

## Verified by tests on this computer
- The install job with a fake serial device and a fake esptool: port detection, signature and hash check before any write, write order (bootloader and table, settings record, rest, app image last), read-back of the settings record, interruption at each step, cancel, one job at a time.
- Pairing: the record is stored provisional before the flash, final when the robot is seen, removed (and the old one restored) on failure, cancel or timeout. A fake unit sends the real header shapes: lowercase colon MAC, Client-Id, Bearer token.
- Wi-Fi picker: scan parsing for mixed 2.4 and 5 GHz networks, empty, Wi-Fi off, hidden names; 5 GHz-only networks are not selectable.
- The dashboard in Safari's engine (Playwright WebKit): the shell does not move, the menu locks, the USB-first welcome fits 800x600.
- Words in 13 languages for every new sentence.

## Seen in the browser pane
- The USB-first Home on the lab host, with the owner's real robot on the cable: "New robot found", Adopt.
- The Adopt sheet with demo networks, the Wi-Fi picker, the five steps.

## Not verified on a real robot
- A full flash of the real robot with the final firmware and the first connection after it (the provisional record fix was written from the bench report; the robot was not flashed again).
- The reset-button sentence and the "Wi-Fi tile, Change Wi-Fi" path on the real screen.
- A Wi-Fi scan on this computer: its radio is off, so only the fallback (typing) shows here. The scan itself is tested with fake results.
- The robot's own scan as a second source (firmware has not said if it exists before adoption).
- Improv, the captive portal and the QR on the robot screen (firmware, not bench-proven).
