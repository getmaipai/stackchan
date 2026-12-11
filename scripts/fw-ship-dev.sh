#!/usr/bin/env bash
# Intent: ONE command from a patched firmware tree to a verdict on the bench robot, no cable: next free build number, dev key required, build, sign, push through the lab host, wait, one result line.
# Usage: bash scripts/fw-ship-dev.sh [TREE] [--kind devcapture|nofont|...] [--unit ID] [--no-build] [--dry-run]
#   TREE  the folder scripts/fw-rebuild.sh made (default $MAIPAI_FW_TREE, else ~/esp/stackchan-rebuild/main-ref). --no-build pushes the image already built in it.
# Output: one line   fw-ship-dev: <validated|rolled back|failed|refused|timeout> build N | version V | uptime S s | restart reason R | build Bs update Us total Ts
#   Details go to .runs/fw-ship-dev.log. Exit: 0 validated, 4 rolled back, 5 failed, 6 refused, 7 timeout, 2 bad input.
# Env: MAIPAI_LAB_URL (the lab host; default http://127.0.0.1:9782, set it to run from another machine on the home network),
#   MAIPAI_LAB_TOKEN (away from home: the host's settings token; the host must have MAIPAI_DEV_REMOTE=1, see docs/design/dev-remote.md), MAIPAI_DEV_UNIT (robot id), MAIPAI_DEV_RELEASE_DIR (default ~/.config/maipai/dev-release; holds dev-release-key.pem and the signed folders),
#   FW_DEV_PUBKEY (64 hex; default: derived from the dev key), MAIPAI_FW_JOBS (passed to the build).
# Rules built in: the image always carries the dev update key and a build number (an image without either refuses later updates and needs the cable);
#   the build number is always above every number used so far (signed folders here, the lab host's last build); never esptool, never a bootloader or partition write.
# Placement: repo dev tool (host). Upstream: scripts/fw-build.sh, scripts/dev-ota.sh, docs/design/dev-ota.md.
set -uo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
mkdir -p .runs
LOG=".runs/fw-ship-dev.log"; : > "$LOG"
TREE="${MAIPAI_FW_TREE:-$HOME/esp/stackchan-rebuild/main-ref}"; KIND=devcapture; UNIT="${MAIPAI_DEV_UNIT:-}"; NOBUILD=0; DRY=0
usage() { echo "Usage: bash scripts/fw-ship-dev.sh [TREE] [--kind KIND] [--unit ID] [--no-build] [--dry-run]" >&2; exit 2; }
POS=0
while (($#)); do
  case "$1" in
    --kind) [ $# -ge 2 ] || usage; KIND="$2"; shift 2 ;;
    --unit) [ $# -ge 2 ] || usage; UNIT="$2"; shift 2 ;;
    --no-build) NOBUILD=1; shift ;;
    --dry-run) DRY=1; shift ;;
    -*) usage ;;
    *) POS=$((POS + 1)); [ $POS -eq 1 ] || usage; TREE="$1"; shift ;;
  esac
done
LAB="${MAIPAI_LAB_URL:-http://127.0.0.1:9782}"
HOME_DIR="${MAIPAI_DEV_RELEASE_DIR:-$HOME/.config/maipai/dev-release}"
HDR=$(mktemp); trap 'rm -f "$HDR"' EXIT  # MAIPAI_LAB_TOKEN (away from home, docs/design/dev-remote.md) goes in a header file, never on a command line
AUTH=(); if [ -n "${MAIPAI_LAB_TOKEN:-}" ]; then printf 'Authorization: Bearer %s\n' "$MAIPAI_LAB_TOKEN" > "$HDR"; AUTH=(-H "@$HDR"); fi
PY=python3; [ -x host/.venv/bin/python ] && PY="$ROOT/host/.venv/bin/python"
refuse() { echo "fw-ship-dev: refused: $*"; exit 2; }
[ -d "$TREE/firmware" ] || refuse "$TREE has no firmware folder. Run bash scripts/fw-rebuild.sh $TREE first."
# 1. The dev key: no key, no build.
KEY="${FW_DEV_PUBKEY:-}"
if [ -z "$KEY" ]; then
  [ -r "$HOME_DIR/dev-release-key.pem" ] || refuse "no developer update key at $HOME_DIR/dev-release-key.pem and FW_DEV_PUBKEY is not set. An image without the key refuses later updates and needs the cable. Make the key with scripts/make-dev-release.sh or set FW_DEV_PUBKEY."
  KEY=$("$PY" -c 'import sys; from cryptography.hazmat.primitives import serialization as s; k=s.load_pem_private_key(open(sys.argv[1],"rb").read(),None); print(k.public_key().public_bytes(s.Encoding.Raw,s.PublicFormat.Raw).hex())' "$HOME_DIR/dev-release-key.pem" 2>>"$LOG") || refuse "could not read the public key from $HOME_DIR/dev-release-key.pem (see $LOG)."
fi
[[ "$KEY" =~ ^[0-9a-f]{64}$ ]] || refuse "the developer public key must be 64 lowercase hex characters."
# 2. The robot.
if [ -z "$UNIT" ]; then
  STATE="${MAIPAI_LAB_DATA:-$HOME/stackchan-models/hostdata-lab}/dev-ota-state.json"
  [ -f "$STATE" ] && UNIT=$("$PY" -c 'import json,sys; k=list(json.load(open(sys.argv[1]))); print(k[0] if len(k)==1 else "")' "$STATE" 2>/dev/null)
fi
[ -n "$UNIT" ] || refuse "say which robot to update: --unit DEVICE_ID or MAIPAI_DEV_UNIT."
UNIT=$(printf '%s' "$UNIT" | tr 'A-Z' 'a-z')
# 3. The next free build number: above every signed folder here and the lab host's last build.
LAST=$(ls "$HOME_DIR/ota" 2>/dev/null | sed -nE 's/^build-([0-9]+)-.*/\1/p' | sort -n | tail -1); LAST=${LAST:-0}
HOSTLAST=$(curl -sS -m10 ${AUTH[@]+"${AUTH[@]}"} "$LAB/api/stackchan/unit/$UNIT/dev/ota/status" 2>>"$LOG" | "$PY" -c 'import json,sys; d=json.load(sys.stdin); print(max(int(d.get("build") or 0), 0))' 2>>"$LOG") || HOSTLAST=""
[ -n "$HOSTLAST" ] || refuse "the lab host at $LAB did not answer for robot $UNIT. Start it with bash scripts/run-host-lab.sh --keep-data, or set MAIPAI_LAB_URL."
[ "$HOSTLAST" -gt "$LAST" ] && LAST=$HOSTLAST
[ "$LAST" -ge 10000 ] || LAST=10000
N=$((LAST + 1)); REL=$((N - 10000)); SF=$((REL / 10)); D=$((REL % 10))
BUILD="$TREE/firmware/build-$KIND"
if [ "$DRY" = 1 ]; then
  echo "fw-ship-dev: dry run: build $N (SF $SF n $D) kind $KIND from $TREE, robot $UNIT, lab $LAB, key ${KEY:0:8}..."
  exit 0
fi
BEGAN=$SECONDS
# The robot lease: one session at a time pushes or restarts the host. Take it here when the caller has none, give it back when this script ends (docs/design/robot-lease.md).
if [ -z "${MAIPAI_LEASE_ID:-}" ]; then
  MAIPAI_LEASE_ID=$(bash "$ROOT/scripts/robot-lease.sh" acquire "fw-ship-dev build $N" --pid $$) || exit 7
  export MAIPAI_LEASE_ID
  trap 'rm -f "$HDR"; bash "$ROOT/scripts/robot-lease.sh" release "$MAIPAI_LEASE_ID" >/dev/null 2>&1 || true' EXIT
fi
bash "$ROOT/scripts/robot-lease.sh" gate "fw-ship-dev.sh" || exit 7
# 4. Build with the key and the number.
if [ "$NOBUILD" = 1 ]; then
  [ -f "$BUILD/DEV-KEY-BUILD" ] || refuse "$BUILD was not built with the developer key (no DEV-KEY-BUILD marker). Build it with this script, without --no-build."
  BSEC=0
else
  # shellcheck disable=SC1091
  . "$ROOT/scripts/fw-env.sh" >>"$LOG" 2>&1 || true
  echo "=== build $N" >> "$LOG"
  if ! FW_DEV_PUBKEY="$KEY" FW_BUILD="$N" bash "$ROOT/scripts/fw-build.sh" "$TREE" "$KIND" ${MAIPAI_FW_JOBS:+"$MAIPAI_FW_JOBS"} >>"$LOG" 2>&1; then
    echo "fw-ship-dev: failed: the build did not finish (build $N). Last lines:"; tail -n 5 "$LOG" | cut -c1-200; exit 5
  fi
  BSEC=$((SECONDS - BEGAN))
  [ -f "$BUILD/DEV-KEY-BUILD" ] || { echo "fw-ship-dev: refused: the build has no DEV-KEY-BUILD marker, so it carries no developer key. Not pushing."; exit 2; }
fi
# 5. Sign, push, wait.
USEC=$SECONDS
MAIPAI_LAB_URL="$LAB" MAIPAI_DEV_RELEASE_DIR="$HOME_DIR" bash "$ROOT/scripts/dev-ota.sh" "$BUILD" "$SF" "$D" --unit "$UNIT" >>"$LOG" 2>&1
RC=$?
USEC=$((SECONDS - USEC))
case $RC in 0) WORD=validated ;; 4) WORD="rolled back" ;; 5) WORD=failed ;; 6|2) WORD=refused ;; 7) WORD=timeout ;; *) WORD=failed ;; esac
# 6. What the robot says now (the status route with ?report=1): version, uptime, restart reason, crash summary and the last log lines, saved to .runs/.
REPORT=".runs/fw-ship-dev-$N.report.txt"
SUMMARY=$(for _ in 1 2 3; do
  curl -sS -m30 ${AUTH[@]+"${AUTH[@]}"} "$LAB/api/stackchan/unit/$UNIT/dev/ota/status?report=1" 2>>"$LOG" | "$PY" -c '
import json,sys
d=json.load(sys.stdin); r=d.get("report") or {}
def v(k): return "?" if r.get(k) in (None,"") else str(r[k])
crash=r.get("crash")
out=["verdict: "+str(d.get("verdict","")), "restart reason: "+v("reset_reason"), "uptime: "+v("uptime_s")+" s", "build: "+v("fw_build"), "version: "+v("version"),
     "crash: "+("none" if not crash else "%s in %s (pc %s)"%(crash.get("reason"),crash.get("task"),crash.get("pc")))]
if r.get("note"): out.append("note: "+r["note"])
out.append("last log lines (up to 60):"); out+=["  "+x for x in r.get("log_tail",[])]
open(sys.argv[1],"w").write("\n".join(out)+"\n")
print("version "+v("version")+" | uptime "+v("uptime_s")+" s | restart reason "+v("reset_reason")+(" | crash "+str(crash.get("reason")) if crash else ""))' "$REPORT" 2>>"$LOG" && break
  "$PY" -c 'import time; time.sleep(3)'
done)
[ -n "$SUMMARY" ] || SUMMARY="version ? | uptime ? | restart reason ? (the lab host gave no report)"
echo "fw-ship-dev: $WORD build $N | $SUMMARY | build ${BSEC}s update ${USEC}s total $((SECONDS - BEGAN))s"
if [ "$RC" != 0 ]; then
  echo "fw-ship-dev: why (report saved in $REPORT):"
  [ -f "$REPORT" ] && grep -E "^(verdict|crash|note)" "$REPORT" | cut -c1-300; [ -f "$REPORT" ] && tail -n 8 "$REPORT" | cut -c1-200
  tail -n 2 "$LOG" | cut -c1-240
fi
if [ "$RC" = 7 ] && { [ -n "${MAIPAI_POWER_DRIVER:-}" ] || [ -n "${MAIPAI_POWER_OFF_URL:-}" ]; }; then
  echo "fw-ship-dev: the robot may be stuck. A power cut clears it: bash scripts/robot-power-cycle.sh"
fi
exit $RC
