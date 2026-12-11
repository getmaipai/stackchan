# Remote playground over Tailscale

The remote gate exposes the virtual unit playground to the tailnet through Tailscale Serve HTTPS. It does not bind a network interface: `view.py` stays on `127.0.0.1:8780`, and Serve forwards only that local port. The viewer must be started with `MAIPAI_PLAYGROUND_REMOTE=1`.

```sh
MAIPAI_PLAYGROUND_REMOTE=1 python3 scripts/virtual-unit/view.py 8780
```

At startup, the viewer prints a one-time link. Open it once on the remote device. The link expires after 15 minutes and creates a browser session that lasts 24 hours. The link and session files live in `MAIPAI_LAB_DATA` or `~/.config/maipai/lab`, with directory mode 700 and file mode 600. The session remains valid across viewer restarts. Do not paste the one-time link into logs or shared messages.

In another terminal, run:

```sh
bash scripts/virtual-unit/playground-remote.sh on
bash scripts/virtual-unit/playground-remote.sh status
bash scripts/virtual-unit/playground-remote.sh link
bash scripts/virtual-unit/playground-remote.sh off
```

`on` publishes HTTPS port 8780 through Tailscale Serve and prints the tailnet URL. `link` prints a replacement one-time link. `off` disables only the 8780 Serve entry. The helper never enables Funnel and never changes other Serve entries. Share the one-time link only with the intended device owner.

Authenticated tailnet requests can control the Simulation, use the face picker and use the virtual voice bridge. The gate refuses backend discovery, backend selection, unknown paths and `/call` whenever the active backend is not the Simulation. Requests must use the session cookie created by the one-time link. Requests from loopback keep local playground behavior.

The browser microphone is off until the user enables it. HTTPS provides the browser secure context; it does not enable the microphone by itself. The lab voice bridge can reach the configured lab host, so use a lab host intended for this virtual unit.
