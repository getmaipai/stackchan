# How it works: Host program, lab host and dashboard

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Area: `host`. Systems: none. Status: shipped. Checked against the code of 2026-11-25.

The host is one Python program, `python -m maipai_body.app`. Four doors start it: `stackchan run` (`cli.py`), the login job that `stackchan service install` writes (`service_cmd.py`, which runs `stackchan run`), `maipai-bot-host run` (`hub_host.py`, which sets ports and a data folder first), and the two shell scripts `scripts/run-host.sh` and `scripts/run-host-lab.sh`. The program reads `robot.toml`, opens the voice socket (8765), the face socket (8766), the vision socket (8767) and the settings page. Once a robot is paired, `run_paired_body` builds the run loop. The lab host is the same program with extra switches that let one computer read and test the bench robot without a cable.

| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |
|---|---|---|---|---|
| Entry points: `stackchan` command (`run`, `service`, `status`, `units`, `logs`, `look`, bench commands), `maipai-bot-host`, `python -m maipai_body.app` | none (host) | `host/pyproject.toml:53-56`, `host/maipai_body/cli.py:22-119,232-235`, `host/maipai_body/hub_host.py:63-97`, `host/maipai_body/app.py:5793` | shipped | `self.version.get` field `uptime_s` answers only while a host is connected |
| Run loop: one state machine (`idle`, `listening`, `thinking`, `speaking`) built by `run_paired_body` when the link reports paired | none (host) | `maipai_bot_host/run_loop.py:1-12`, `host/maipai_body/app.py:5481,5606` | shipped | none on the unit: the loop state is host side. On the computer: read `~/stackchan-models/hostdata-lab/logs/lab-host.log` (the lab host writes it, `scripts/run-host-lab.sh:99`) |
| Live host: a launchd login job on the owner's Mac; label `com.maipai.stackchan-host` (named in `scripts/run-host-lab.sh:13`), started through `scripts/run-host.sh`, which reads a private env file. `stackchan service install` writes a job with the default label `com.maipai.stackchan` unless `MAIPAI_SERVICE_LABEL` is set | none (host) | `scripts/run-host.sh`, `maipai_bot_host/service_cmd.py:17,34,55-71`, `scripts/restore-live-host.sh` | shipped | none read-only from the unit. On the computer: `launchctl print gui/$(id -u)/com.maipai.stackchan-host` |
| Lab host: `bash scripts/run-host-lab.sh [--keep-data]`. Stops the live job, starts the same program with an empty lab data folder, an empty environment, settings port 9782. It refuses to run while `esptool` or `espefuse` runs or while a program holds the robot's serial port. It sets `MAIPAI_DEV_UNIT_TOOLS=1`, `MAIPAI_DEV_VIRTUAL=1`, `MAIPAI_DEV_AUDIO_CAPTURE=1`. `scripts/restore-live-host.sh` puts the live job back | none (host) | `scripts/run-host-lab.sh:13-14,25-40,92-99`, `host/maipai_body/settings_page.py:1046-1066,1637-1650` | shipped | `curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:9782/settings` (200 when the host is up) |
| Lab tool switch `MAIPAI_DEV_UNIT_TOOLS=1`: route `POST /api/stackchan/unit/<id>/dev/tool`. Needs this computer's own admin and a paired robot. It passes the 26 names in `DEV_TOOLS` and any name that starts with `self.bench.`, `self.look.`, `self.page.`, `self.banner.` or `self.dance.`. Read tools: `self.character.status`, `self.version.get`, `self.motion.status`, `self.assets.list`, `self.system.crash_info`, `self.screen.record_status`, `self.privacy.get`, `self.audio.sound_info`, `self.logs.read`, `self.diag.run`. The other 16 change state, for example `self.system.restart`, `self.system.reset`, `self.privacy.set`, `self.character.clear` | none (host) | `host/maipai_body/settings_page.py:1324-1325,1327-1364` | shipped | `self.version.get`, `self.diag.run`, `self.logs.read` through `fw_link.tool(...)` |
| Dashboard and settings pages: one HTTP server, `SettingsServer`, serves `/settings` and every settings page from `SettingsBackend.route_get` and `route_post`. Default port 8051, set by `MAIPAI_STACKCHAN_SETTINGS_PORT`, bound to 127.0.0.1. `[settings] lan = true` binds 0.0.0.0 and then needs a settings token. 23 page files `settings_ui_p_<page>.py` | none (host) | `host/maipai_body/app.py:4092,4141`, `host/maipai_body/settings_hooks.py`, `host/maipai_body/settings_page.py:1046`, `host/maipai_body/config.py:137-140` | shipped | `curl -s http://127.0.0.1:9782/settings` on the lab host |
| `robot.toml`: `~/.config/maipai/robot.toml`, or the file named by `MAIPAI_ROBOT_TOML` (the lab host uses its own copy). Sections: `brain`, `[units.*]`, `[llm]`, `[home]`, `[packages.*]`, `[settings]`, `[discovery]`, `[remote]`, `[link]`, `[update]`, `[local_stack]`. Unknown keys fail (`StrictModel`) | none (host) | `host/maipai_body/config.py:17,235-248,322-324`, `host/robot.example.toml` | shipped | none on the unit. On the computer: `stackchan status` |
| `scripts/fw_link.py`: a Python module (no command line) for bench scripts. `MAIPAI_LINK=1` switches the bench scripts to it. `tool(name, args)` posts to `dev/tool`; `logs(n)` reads `dev/logs?lines=n`; `memory()` returns the 7 memory fields of `self.version.get`; `screen_png(path)` reads `dev/look`. Env: `MAIPAI_LAB_URL` (default `http://127.0.0.1:9782`), `MAIPAI_DEV_UNIT` (robot id) | none (host) | `scripts/fw_link.py:1-85`, `host/maipai_body/dev_link_cli.py` | shipped | `fw_link.memory()` prints `internal_free`, `internal_min`, `internal_big`, `psram_free`, `psram_min`, `psram_big`, `uptime_s` |
| `stackchan map`: every area with its status, patch count and what the robot reports, in one call; calls only six read-only tools | none (host tool) | `host/maipai_body/unit_map.py`, `host/maipai_body/cli.py`, `host/tests/test_unit_map.py` | shipped | `stackchan map` prints the build line and one block per area. Run on 2026-11-25 against build 12527 |

## Known gaps

- `docs/design/CODEMAP.md` says the dashboard port default is 8052. In `config.py:93` 8052 is the coding companion's port. The page server defaults to 8051 (`host/maipai_body/app.py:4092`).
- The dashboard server (a separate stdlib server in the pinned `maipai_bot_host.dashboard`, started by `python -m maipai_body.dashboard`, with this bot's `dashboard_hooks.py`) is not imported by `app.py`; the StackChan pages come from `settings_server.py`. Nothing in `app.py` starts it.
- The lab host lets through 26 named tools and 5 name families, not the 10 read tools. Calls such as `self.system.restart` are allowed (`settings_page.py:1324`).
- `scripts/fw_link.py` has no command line, although the lane brief calls it the way to read the unit. Use it as a module or use `stackchan logs` and `stackchan look`.
- `service_cmd.py` defaults to label `com.maipai.stackchan`; the live job is named `com.maipai.stackchan-host` in `run-host-lab.sh:13`.

## Unproven

- UNPROVEN: the live host listens on port 9782. Deciding check: `lsof -nP -iTCP:9782 -sTCP:LISTEN` with the lab host stopped; the port comes from a private env file that is not in the repo (`scripts/run-host.sh:7`).
- UNPROVEN: the live host runs from the runtime checkout and the job label `com.maipai.stackchan-host`. Deciding check: `launchctl print gui/$(id -u)/com.maipai.stackchan-host` and read the `program` and `working directory` lines.

## From the code

Everything below is read from the code on each run.

Unit tools (0): none.

Build switches its patches add (0): none.

Firmware files its patches touch (0; the number is how many patches): none.

## Patches

none
