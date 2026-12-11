# Wi-Fi join failure screen (patch WD01)

When the robot cannot join its saved network, its screen follows what the radio sees, so the owner can tell a weak signal from a wrong password. It updates by itself while the owner carries the robot around.

![Not seen: the saved network is out of reach, the closest other network is named](wifidiag-screen.png)
![Seen with a good signal: the unit keeps joining, in blue](wifidiag-screen-good.png)
![Good signal, two failed tries: the password is wrong](wifidiag-screen-wrongpw.png)

Everything is centered, below the top row, one line each, nothing wrapped:

- State line: `Looking for <name>`, `Connecting to <name>`, `Connected to <name>` (a long name is cut with `...`).
- The signal as one big word (Not seen, Weak, Connecting..., Wrong password?, Good once joined) with four big bars under it.
- One small line: `Closest network: <name> (strong, fair or weak)` when the saved network is not seen, `Move closer to the router` when it is weak.
- While the screen is up the Wi-Fi component rescans about every 3 s (never during a turn, a ring or an update). Only what changed is redrawn. A seen network is joined by the component itself, then the screen says Connected for 1.5 s and the face returns.
- The reading is smoothed (the mean of the last two reads; "not seen" only after two misses in a row), so the bars do not flicker.

How it works: the rules are the plain C core `maipai_wifidiag_core.h` (host test `host/tests/firmware/wifidiag_core_test.c`, with the 32-character worst case). The setup component's scan handler passes its scan to `maipai_wifidiag_scan`; a join that fails after its retries arms the next scan. The component is edited only in the build folder by `firmware/vendor_fixes/wifi_diag.cmake`. English and Spanish.

Cost: one 1.7 KB heap block per scan and a one-shot timer, only while the screen is up; about 400 bytes of static state. `CONFIG_MAIPAI_WIFIDIAG=n` compiles nothing.

Good signal (the network is seen and strong): the screen never shows a bare "Good" over a fix line. It shows `Connecting to <name>` with a blue `Connecting...` and keeps joining, with no failure line. After 2 failed tries in a row it shows `Signal is good, can't join` with the big line `Wrong password?` (ES `Clave incorrecta?`) and the network name on the small line (the name does not fit on the 30-character headline). The try count restarts whenever the signal drops below good.

Checked on the robot (test image that fed made-up scans, now replaced by the clean build): the screens above. Not checked on the robot: the real failed-join trigger (the hooks are present in the edited build copy and compile).
