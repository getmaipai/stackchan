# Host discovery: how a robot can find this computer

Today the robot has no discovery. It learns the host only from the Home address field on its setup page. The host side of discovery is built; the robot side is not. This note gives the firmware track the exact record to look for.

## The record the host sends

| Part | Value |
|---|---|
| Service type | `_maipai-stackchan._tcp.local.` |
| Instance name | `<host name>._maipai-stackchan._tcp.local.` (the first label of the computer's name, at most 63 characters) |
| Server name | `<host name>.local.` |
| Port | the xiaozhi websocket port of the host: 8765, or `MAIPAI_XIAOZHI_PORT` when set |
| Address | one A record per private IPv4 address of the computer (192.168.0.0/16, 10.0.0.0/8, 172.16.0.0/12). Never loopback, link-local or Tailscale |
| TXT `v` | `1` (the record shape version; a robot ignores a record with a version it does not know) |
| TXT `path` | `/` (the websocket path; the robot connects to `ws://<address>:<port><path>`) |

The shape is one place: `host/maipai_body/discovery_advert.py` (`SERVICE_TYPE`, `TXT`). Tests: `host/tests/test_discovery_advert.py`.

## When the host sends it

- Only while the host runs, and only when `[discovery] advertise` is true in `robot.toml` (the default).
- Only on the LAN interfaces. The multicast stays on the home network.
- Not when the host listens on the loopback address only (a robot could not reach it). The host logs one line that names `MAIPAI_XIAOZHI_HOST`.
- A failure logs one plain line and never stops the host.

## What the firmware track builds (not built yet)

1. During Wi-Fi setup, after the robot has joined the home network and before the page shows Saved: query `_maipai-stackchan._tcp.local.` for 3 seconds. One answer fills the Home address field with `<address>:<port>`. Several answers show a short list. No answer leaves the field as typed.
2. After a failed connect to the saved host: query again, and try the address in the first answer. If it differs from the saved one, keep the saved one and say so on the screen. Never replace a typed address without the owner.
3. The "Can't reach Home" message for 3 seconds stays as it is. Add the address that failed to it ("host not found at 192.0.2.10:8765"). Today the robot does not name the address.

Resolve with a plain mDNS query (PTR for the service type, then SRV and TXT for the instance, then A for the server). The ESP-IDF mDNS component does this; a robot that does not have it in the image keeps the typed address.

## What stays true without discovery

The typed address still works and always wins. The host shows it on the empty Home card and in the Add a robot wizard (`host_lan_address` and `host_name` in `/api/stackchan/settings`, from `host/maipai_body/host_address.py`). The whole path is in `docs/dev/first-run-walkthrough.md`.
