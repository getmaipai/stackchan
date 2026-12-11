---
title: "Keep the host running"
type: how-to
audience: user
---

# Keep the host running

The host should run all the time, even after a restart or a crash. One command sets that up. You run it once.

```bash
stackchan service install
```

What it does:

- **Mac:** starts the host when you log in, and starts it again if it stops.
- **Linux and Raspberry Pi:** starts the host when the computer starts and starts it again if it stops. If it says it needs one more step for starting before anyone logs in, it prints the exact line for an administrator.
- **Windows:** Host service support is coming after v1.

No terminal? Open the status page on the host computer (`/health`) and press **Keep the host running** when it is shown. It does the same thing, once, and the page stops for about a minute while the host restarts as a service. If the service does not come up healthy, the host is started the old way and the page says why on your next visit.

It runs the same program you would start by hand. Your settings, pairings and notes are not touched.

## Look after it

| Command | What it does |
|---|---|
| `stackchan service status` | Says if it is installed and running |
| `stackchan service start` | Starts it |
| `stackchan service stop` | Stops it until your next login |
| `stackchan service logs` | Shows the last lines of the log |
| `stackchan service uninstall` | Removes it. Your settings stay |
| `stackchan service update` | Downloads the latest signed release, checks it, installs it beside the old one, switches to it and checks it is healthy. If it is not healthy within a minute, it goes back to the old version by itself |
| `stackchan service update --check` | Downloads and checks the latest release, then stops without installing |
| `stackchan service update --from FOLDER` | The same, from a release you downloaded into a folder (no network) |
| `stackchan service update --allow-older` | Installs a signed release that is not newer than the one you run, to go back on purpose |

The log is kept in your data folder under `logs`. It never grows past about 25 MB: old files are replaced.

## Update with a safety net

`stackchan service update` never replaces the running host in place. It installs the new version in its own folder, stops the service, switches, starts, and waits up to 60 seconds for the status page to say everything runs. If it does not, the old version is started again and `stackchan service status` says the update did not take. The last two versions are kept.

## Where the update comes from

The update is the signed release of the public project on GitHub, and nothing else. Each release holds the host wheel, a checksum list (`SHA256SUMS`) and its signature (`SHA256SUMS.minisig`). Before anything is installed the host checks that the signature on the list matches the release key you pinned, then that the wheel matches the signed checksum. If a check fails, the update stops with a message saying what failed, and nothing changes: the old version keeps running.

The update also only goes forward. A release whose version is the same as, or older than, the one you run is refused with "This release (X) is not newer than the installed host (Y). Nothing changed." That stops someone from handing you an old, validly signed release that has a known problem. To go back on purpose, run `stackchan service update --allow-older`; the signature and checksum checks still apply.

The update refuses to run until you set the release key. Add it to `robot.toml`:

```toml
[update]
host_key = "RW..."   # the line that starts with RW in the release's minisign.pub
```

The release key comes with every release as `minisign.pub`. Before you pin it, compare it with a second copy the project publishes elsewhere (its docs site, for example), so one hacked place cannot hand you a different key. The host never fetches the key for you.

Privacy: the update asks github.com for three files (the list, its signature and the wheel), only when you run the command. There is no background check and no update check at start. GitHub may send the download on to its own download hosts, which the host allows. The install step still asks the Python package index for the libraries the new version needs, as `pip` always does. Use `--check` to see what would be installed first, or `--from` with a folder you downloaded to keep the host's own request off the network.

## If it keeps stopping

The host restarts itself, and a part that keeps failing is reported on the [status page](status-and-health.md) with what to do. If the whole program keeps stopping, run `stackchan service logs` and read the last lines.

## Run the host from a checkout

If you run the host from a copy of the source (not from `pipx`), keep one private settings file and one start script:

1. Put your host settings in `~/.config/maipai/stackchan-host.env`, one `export NAME=value` line each (the data folder, the ports, the host address). Run `chmod 600` on it: the script refuses a file other users can read.
2. Start the host with `bash scripts/run-host.sh` from the checkout. It reads that file, then runs the host from the checkout's own Python environment (`cd host && uv sync --frozen --extra kws,web-search` makes it).
3. To start it at login, make a login job that runs that script. On a Mac, copy this to `~/Library/LaunchAgents/com.maipai.stackchan-host.plist`, replace `/path/to/checkout`, then run `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.maipai.stackchan-host.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
  <key>Label</key><string>com.maipai.stackchan-host</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>/path/to/checkout/scripts/run-host.sh</string></array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
</dict></plist>
```

To update, fast-forward the checkout, run `uv sync --frozen --extra kws,web-search` in `host`, then `launchctl kickstart -k gui/$(id -u)/com.maipai.stackchan-host`. Your data stays in the data folder named in the settings file, so pairing and settings survive.
