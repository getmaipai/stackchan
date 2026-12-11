# Speech server supervision (lab machine)

The robot's speech-to-text (Moonshine) and text-to-speech (Piper) run as one small program,
`~/stackchan-models/speech_server.py`, on `127.0.0.1:18001`. If it is down the robot hears its
wake word and then stays silent. Two things now prevent that.

## 1. launchd keeps it running

User LaunchAgent `com.maipai.stackchan-speech`: `RunAtLoad`, `KeepAlive`, 5 s restart throttle, the
venv Python (`~/stackchan-models/venv/bin/python`) by explicit path, logs to
`~/stackchan-models/speech.log`. The system Python lacks numpy, which is how it died on 2026-11-25.

```
bash scripts/install-speech-launchagent.sh              # install or reinstall; stops a hand-started server first
bash scripts/install-speech-launchagent.sh --uninstall
launchctl print gui/$(id -u)/com.maipai.stackchan-speech
```

The template is `scripts/launchd/com.maipai.stackchan-speech.plist.template`. The install script
refuses a venv without numpy, sherpa_onnx or aiohttp.

## 2. Health check

```
bash scripts/speech-health.sh          # one line, exit 0 healthy, 1 down
bash scripts/speech-health.sh --fix    # restarts the launchd job, waits up to 60 s, checks again
```

It checks for exactly one listener on 18001, `/health`, and a real speech-to-text call on half a
second of silence. `scripts/run-host-lab.sh` and `~/stackchan-models/start-newhost.sh` call it with
`--fix` before the host starts. `scripts/start-speech-server.sh` asks launchd to start the job when
it is installed and otherwise starts the venv Python by hand; no launcher uses the system Python.

## 3. What the robot does when the server is down anyway

`commons/bot-host/src/maipai_bot_host/speech/fallback_lines.py` holds three canned lines ("I cannot hear you properly
right now. Please try again in a minute." and two variants). `scripts/render-fallback-lines.sh`
renders them through the speech server into `~/stackchan-models/fallback-lines/` (the lab and live
launchers set `MAIPAI_FALLBACK_LINES_DIR` to that folder; it survives lab data resets). The host loads them once at
start. When the speech-to-text link fails past its reconnects, or the spoken apology cannot be
synthesized, the turn plays one line through the normal audio-out path with a sad face
(`reply_mood`, mood `sad`) and the line as the caption. With no rendered file the old behavior
remains (the offline bundle line, else silence), and the host log says to run the render script.
