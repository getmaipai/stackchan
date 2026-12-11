# Finding the host by itself (patch SF136)

The robot looks for the computer that runs the host, so a new owner never types an address.

## What the robot does

- When: right after Wi-Fi is up, and only while no host address was typed on the setup page. A found address is marked (`websocket/url_found=1`); a typed address has no mark and always wins. A typed address is never searched for and never replaced.
- How: one PTR question for `_maipai-stackchan._tcp.local` to the link-local group `224.0.0.251:5353`, sent from an ordinary source port at 0, 2, 5 and 8 seconds. Responders answer such a question by unicast (RFC 6762, 6.7), so the robot never binds port 5353 and never joins a group. Nothing leaves the home network.
- What it accepts: a record with TXT `v=1`, an SRV port, and a private IPv4 address (10/8, 172.16/12, 192.168/16). The address in the robot's own /24 is preferred. Anything else is ignored (record shape: `host-discovery.md`).
- Result: one computer is saved as `ws://<address>:<port>` and the banner row says "Found your computer: <name>" (Spanish: "Encontré tu computadora"). Several computers: nothing is saved, the banner says to type one on the setup page. None: nothing changes and the robot works as before.
- Setup page: the host field says it may be left empty ("leave empty to find it automatically").

## Memory

No component is added (the ESP-IDF mdns component is a registry download with a resident task). One C core, `firmware/main/hal/maipai_hostfind_core.h`, tested with canned packets in `host/tests/firmware/hostfind_core_test.c` (good records, split packets, wrong version, loopback, other services, truncations, loops, random noise, under address and undefined-behavior checks).

| Item | Estimate | Measured |
|---|---|---|
| Flash | 3 to 4 KB | see `docs/dev/memory-budget.md` row `host-find` |
| Internal RAM while searching | about 6 KB (5 KB task stack, one socket) | bench |
| Internal RAM idle | 0 (no task, no socket) | bench |
| PSRAM while searching | 1.5 KB receive buffer and 0.9 KB result set | n/a |

## Not in this patch

- A picker on the robot screen for several computers (size M).
- A second search after a failed connect to a found address, and "host not found at <address>" on the can't-reach message (SF137).
