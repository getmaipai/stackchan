#!/usr/bin/env bash
# Intent: a clean "lab" host for a first-run test: an EMPTY data folder, a minimal environment (no keys from the live env file) and the default ports,
# so a factory-reset robot finds it like a brand-new customer's robot would. The live host's data is never touched; scripts/restore-live-host.sh undoes this.
# Usage: bash scripts/run-host-lab.sh              (stops the live host first, records a hash list of its data folder, starts with an EMPTY lab folder)
#        bash scripts/run-host-lab.sh --keep-data  (restart the lab host on new code and keep the lab folder: a robot paired in the lab stays paired)
# MAIPAI_STACKCHAN_LOG_UTTERANCES=1 in the caller's environment makes the lab host log the words of each utterance (off by default; lab only, never kept elsewhere).
# Placement: host tooling. Upstream: none.
set -euo pipefail
bash "$(cd "$(dirname "$0")" && pwd)/robot-lease.sh" gate "run-host-lab.sh" || exit 7   # the robot lease: one session at a time (docs/design/robot-lease.md)
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LIVE_DATA="${MAIPAI_LIVE_DATA:-$HOME/stackchan-models/hostdata}"
LAB_DATA="${MAIPAI_LAB_DATA:-$HOME/stackchan-models/hostdata-lab}"
STATE="${TMPDIR:-/tmp}/stackchan-lab"
LABEL="com.maipai.stackchan-host"
SETTINGS_PORT="${MAIPAI_STACKCHAN_SETTINGS_PORT:-9782}"
mkdir -p "$STATE"
# One lab or restore at a time: two sessions running these at once is how the old host came back (a lock folder, removed on exit)
if ! mkdir "$STATE/lock" 2>/dev/null; then
  echo "Another lab or restore run is in progress (lock $STATE/lock). Wait for it to finish; if none is running, remove that folder and run this again." >&2; exit 6
fi
trap 'rmdir "$STATE/lock" 2>/dev/null || true' EXIT
# A restart drops the robot's link, so it never happens while a flash tool runs or anything holds the robot's serial port (owner rule 2026-11-20, after a restart during a write).
# MAIPAI_LAB_PS_CMD and MAIPAI_LAB_SERIAL_GLOB exist so a test can stand in for the process list and the port; MAIPAI_LAB_GATE_ONLY=1 stops after this check.
FLASHER="$(${MAIPAI_LAB_PS_CMD:-ps -axo pid=,command=} 2>/dev/null | awk '{ for (i = 2; i <= NF && i <= 4; i++) { n = $i; sub(/.*\//, "", n); if (n ~ /^(esptool|espe[f]use)(\.py)?$/) { print $1 " " n; exit } } }' | head -1 || true)"
if [ -n "$FLASHER" ]; then
  echo "Not restarting the lab host: a flash tool is running (${FLASHER}). A restart now drops the robot's link in the middle of a write. Wait until it ends, then run this again." >&2; exit 7
fi
PORT_HOLDER=""
for dev in ${MAIPAI_LAB_SERIAL_GLOB:-/dev/cu.usbmodem* /dev/cu.usbserial* /dev/tty.usbmodem* /dev/tty.usbserial*}; do
  [ -e "$dev" ] || continue
  holder="$(lsof -t "$dev" 2>/dev/null | head -1 || true)"
  if [ -n "$holder" ]; then PORT_HOLDER="process $holder holds $dev"; break; fi
done
if [ -n "$PORT_HOLDER" ]; then
  echo "Not restarting the lab host: the robot's serial port is in use ($PORT_HOLDER). Wait until it is free, then run this again." >&2; exit 7
fi
[ "${MAIPAI_LAB_GATE_ONLY:-0}" = 1 ] && exit 0
if [ ! -x "$ROOT/host/.venv/bin/python" ]; then
  echo "There is no Python environment in $ROOT/host/.venv. Run: cd $ROOT/host && uv sync --frozen --extra kws,web-search, then run this again." >&2; exit 2
fi
KEEP=0; [ "${1:-}" = "--keep-data" ] && KEEP=1
if [ -f "$STATE/lab.pid" ] && kill -0 "$(cat "$STATE/lab.pid")" 2>/dev/null; then
  if [ "$KEEP" = 1 ]; then
    [ -f "$STATE/guard.pid" ] && kill "$(cat "$STATE/guard.pid")" 2>/dev/null || true
    kill "$(cat "$STATE/lab.pid")" 2>/dev/null || true
    for i in 1 2 3 4 5 6 7 8 9 10; do kill -0 "$(cat "$STATE/lab.pid")" 2>/dev/null || break; sleep 1; done
    echo "stopped the running lab host (its data folder is kept)"
  else
    echo "A lab host is already running (pid $(cat "$STATE/lab.pid")). Run scripts/restore-live-host.sh first, or use --keep-data to restart it on new code." >&2; exit 2
  fi
fi
if [ "$KEEP" = 1 ] && [ ! -d "$LAB_DATA" ]; then echo "There is no lab data folder $LAB_DATA to keep. Run this without --keep-data." >&2; exit 2; fi
# 1. what the live data looks like now (a hash of every file), so restore can prove it did not change
if [ "$KEEP" != 1 ] && [ -d "$LIVE_DATA" ]; then
  (cd "$LIVE_DATA" && find . -type f ! -name '*.log' ! -path './logs/*' -print0 | sort -z | xargs -0 shasum -a 256 2>/dev/null) > "$STATE/live-before.sha"
  echo "recorded $(wc -l < "$STATE/live-before.sha" | tr -d ' ') files of the live data folder"
else
  : > "$STATE/live-before.sha"
fi
# 2. stop the live host: the login job, and any host program started by hand that listens on the settings or robot ports (never the Home hub's own program)
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null && echo "stopped the login job $LABEL" || true
: > "$STATE/stopped.txt"
for port in "$SETTINGS_PORT" 8765 8766 8767 18765 18766 18775 18776 8777; do
  for pid in $(lsof -nP -iTCP:"$port" -sTCP:LISTEN -t 2>/dev/null | sort -u); do
    cmd="$(ps -o command= -p "$pid" 2>/dev/null || true)"
    case "$cmd" in
      */usr/local/maipai-home/*) echo "leaving the Home hub's own program alone (pid $pid)"; continue ;;
      *maipai_body.app*) echo "$pid $cmd" >> "$STATE/stopped.txt"; kill "$pid" 2>/dev/null && echo "stopped a host program (pid $pid) on port $port" || true ;;
      *) echo "port $port is used by something else (pid $pid: ${cmd:0:60}). Stop it, then run this again." >&2; exit 3 ;;
    esac
  done
done
sleep 2
# 3. a fresh, empty data folder (an old lab folder is moved aside, never deleted)
if [ "$KEEP" != 1 ]; then
  if [ -e "$LAB_DATA" ]; then mv "$LAB_DATA" "$LAB_DATA.old-$(date +%Y%m%d-%H%M%S)"; fi
fi
mkdir -p "$LAB_DATA/logs"
# 3b. a development release for the USB install (scripts/make-dev-release.sh): the lab gets its OWN robot.toml (a copy of the live one plus an [update] section for the DEV TEST release and its dev public key). The live robot.toml is never edited.
LAB_TOML=""
DEVREL="$HOME/.config/maipai/dev-release/release"
if [ -f "$DEVREL/flash-manifest.json" ] && [ -f "$DEVREL/release-key.pub.pem" ]; then
  LAB_TOML="$LAB_DATA/robot.toml"
  if [ -f "$HOME/.config/maipai/robot.toml" ] && ! grep -q '^\[update\]' "$HOME/.config/maipai/robot.toml"; then cp "$HOME/.config/maipai/robot.toml" "$LAB_TOML"; else : > "$LAB_TOML"; fi
  printf '\n[update]\nsource = "%s"\ntrusted_key = "%s/release-key.pub.pem"\n' "$DEVREL" "$DEVREL" >> "$LAB_TOML"
  [ -n "${MAIPAI_LAB_EXTRA_TOML:-}" ] && printf '\n%s\n' "$MAIPAI_LAB_EXTRA_TOML" >> "$LAB_TOML"   # lab-only extra settings, for example '[voice]' and 'speculative_reply = true'
  chmod 600 "$LAB_TOML"; echo "  DEV TEST release : $DEVREL (signed with a test key; lab only)"
fi
# 3c. the local speech engines, when robot.toml points at this computer and nothing listens (after a reboot nothing does): see scripts/start-speech-server.sh
bash "$ROOT/scripts/start-speech-server.sh" "${LAB_TOML:-$HOME/.config/maipai/robot.toml}" || echo "  (the speech server did not start; the robot will hear its wake word but not answer. Read ~/stackchan-models/speech.log)"
# 3d. one line on whether the speech server really works (a real tiny speech-to-text call), restarting its launchd job if not; then the canned "my ears are down" lines the robot says when it is not
bash "$ROOT/scripts/speech-health.sh" --fix || echo "  (the speech server is down; the robot will say its canned line instead of answering. Run scripts/install-speech-launchagent.sh, then scripts/speech-health.sh --fix)"
FALLBACK_DIR="${MAIPAI_FALLBACK_LINES_DIR:-$HOME/stackchan-models/fallback-lines}"
bash "$ROOT/scripts/render-fallback-lines.sh" "$FALLBACK_DIR" || ls "$FALLBACK_DIR"/*.wav >/dev/null 2>&1 || echo "  (no canned fallback lines yet; they are rendered the next time the speech server is up)"
# 4. the lab host: a minimal environment (no keys, no tokens), the default robot ports (8765, 8766, 8767) and the settings page on the usual address
LAN="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || true)"
# the model key: the lab starts with an empty environment, so the key the lab robot.toml names (api_key_env) is passed from the household key file (never printed)
KEYVAR="$(bash "$ROOT/scripts/lab-key-env.sh" "${LAB_TOML:-}" 2>/dev/null || true)"
KEYARG=(); [ -n "$KEYVAR" ] && KEYARG=("$KEYVAR=$(tr -d '\n' < "$HOME/.config/maipai/stackchan-home-key")")
cd "$ROOT/host"
# the developer update key path (a path only, never its contents) so picking a kit face can install the signed face kit
DEV_KIT_KEY=""; [ -f "${MAIPAI_DEV_RELEASE_DIR:-$HOME/.config/maipai/dev-release}/dev-release-key.pem" ] && DEV_KIT_KEY="${MAIPAI_DEV_RELEASE_DIR:-$HOME/.config/maipai/dev-release}/dev-release-key.pem"
nohup env -i HOME="$HOME" ${KEYARG[@]+"${KEYARG[@]}"} PATH="/usr/bin:/bin:/usr/sbin:/sbin:$HOME/.local/bin" \
  ${MAIPAI_DEV_REMOTE:+MAIPAI_DEV_REMOTE=$MAIPAI_DEV_REMOTE} ${DEV_KIT_KEY:+MAIPAI_DEV_KIT_SIGNING_KEY=$DEV_KIT_KEY} ${MAIPAI_STACKCHAN_LOG_UTTERANCES:+MAIPAI_STACKCHAN_LOG_UTTERANCES=$MAIPAI_STACKCHAN_LOG_UTTERANCES} MAIPAI_FALLBACK_LINES_DIR="$FALLBACK_DIR" MAIPAI_DEV_UNIT_TOOLS=1 MAIPAI_DEV_VIRTUAL=1 MAIPAI_DEV_AUDIO_CAPTURE=1 MAIPAI_BODY=stackchan MAIPAI_HUB_HOST=1 MAIPAI_BOT_LABEL=StackChan \
  MAIPAI_XIAOZHI_HOST=0.0.0.0 MAIPAI_STACKCHAN_AVATAR_HOST=0.0.0.0 MAIPAI_VISION_HOST=0.0.0.0 MAIPAI_VISION_URL="http://${LAN:-127.0.0.1}:8767" \
  MAIPAI_BOT_DATA_DIR="$LAB_DATA" MAIPAI_STACKCHAN_SETTINGS_PORT="$SETTINGS_PORT" ${LAB_TOML:+MAIPAI_ROBOT_TOML="$LAB_TOML"} \
  .venv/bin/python -m maipai_body.app >> "$LAB_DATA/logs/lab-host.log" 2>&1 &
echo $! > "$STATE/lab.pid"
up=0
for i in $(seq 1 30); do
  if ! kill -0 "$(cat "$STATE/lab.pid")" 2>/dev/null; then break; fi
  # the program that answers must be the lab host, not something else that took the port
  if [ "$(lsof -nP -iTCP:"$SETTINGS_PORT" -sTCP:LISTEN -t 2>/dev/null | head -1)" = "$(cat "$STATE/lab.pid")" ] && curl -fs -o /dev/null "http://127.0.0.1:$SETTINGS_PORT/settings" 2>/dev/null; then up=1; break; fi
  sleep 1
done
if [ "$up" != 1 ]; then
  echo "The lab host did not start (or another program holds port $SETTINGS_PORT). Read $LAB_DATA/logs/lab-host.log, then run scripts/restore-live-host.sh." >&2; exit 4
fi
# 5. the stray-host guard: every 5 s, any other host program is recorded (and stopped when it is the old code in the primary checkout)
nohup bash "$ROOT/scripts/stray-host-guard.sh" "$(cat "$STATE/lab.pid")" "$STATE/stray-host.log" 5 > /dev/null 2>&1 &
echo $! > "$STATE/guard.pid"
NAME="$(scutil --get LocalHostName 2>/dev/null || hostname -s)"
echo
echo "Lab host is up (pid $(cat "$STATE/lab.pid")), empty data folder $LAB_DATA"
echo "  Settings page : http://127.0.0.1:$SETTINGS_PORT/settings"
echo "  Address for the robot's setup page : ${LAN:-YOUR-COMPUTER-ADDRESS}:8765  (or ${NAME}.local:8765)"
echo "  Stray hosts   : recorded in $STATE/stray-host.log"
echo "  Put it back  : bash scripts/restore-live-host.sh"
