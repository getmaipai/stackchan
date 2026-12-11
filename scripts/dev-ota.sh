#!/usr/bin/env bash
# Intent: update a dev robot over the air (no USB reset): sign the app image with the dev key, push it to the lab host's dev OTA route, poll until the robot confirms.
# Usage: bash scripts/dev-ota.sh BUILD_DIR SF [n] [--unit ID] [--dry-run]
#   build number = 10000 + 10 * SF + n (n 0 to 9), so every delivery is higher than the last. BUILD_DIR holds maipai-stackchan.bin.
# Env: MAIPAI_DEV_UNIT (device id), MAIPAI_LAB_URL (default http://127.0.0.1:9782), MAIPAI_DEV_OTA_SIGNER, MAIPAI_DEV_OTA_POLL_S (2), MAIPAI_DEV_OTA_TIMEOUT_S (600).
# Exit: 0 validated, 2 bad input, 3 signing failed, 4 rolled back, 5 failed, 6 push refused, 7 timeout.
# Placement: repo dev tool (host). Upstream: scripts/make-dev-release.sh, scripts/dev-ota-sign.py, docs/design/dev-ota.md.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
usage() { echo "Usage: dev-ota.sh BUILD_DIR SF [n] [--unit ID] [--dry-run]" >&2; exit 2; }
BUILD=""; SF=""; N="0"; UNIT="${MAIPAI_DEV_UNIT:-}"; DRY=0; POS=0
while (($#)); do
  case "$1" in
    --unit) [ $# -ge 2 ] || usage; UNIT="$2"; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    -*) usage ;;
    *) POS=$((POS + 1)); case $POS in 1) BUILD="$1" ;; 2) SF="$1" ;; 3) N="$1" ;; *) usage ;; esac; shift ;;
  esac
done
[ -n "$BUILD" ] && [ -n "$SF" ] || usage
[ -f "$BUILD/maipai-stackchan.bin" ] || { echo "$BUILD has no maipai-stackchan.bin. Pass the firmware build folder that holds the app image." >&2; exit 2; }
[ -f "$BUILD/DEV-KEY-BUILD" ] || { echo "$BUILD was not built with the developer update key (no DEV-KEY-BUILD marker). Such an image refuses later signed updates and only the cable recovers it. Build it with bash scripts/fw-ship-dev.sh, or set FW_DEV_PUBKEY for scripts/fw-build.sh." >&2; exit 2; }
case "$SF" in ''|*[!0-9]*) echo "SF must be the patch number of the image, for example 208." >&2; exit 2 ;; esac
case "$N" in [0-9]) ;; *) echo "n must be a single digit, 0 to 9 (a repeat of the same SF)." >&2; exit 2 ;; esac
[ -n "$UNIT" ] || { echo "Say which robot to update: --unit DEVICE_ID or the MAIPAI_DEV_UNIT variable." >&2; exit 2; }
UNIT=$(printf '%s' "$UNIT" | tr 'A-Z' 'a-z')
BUILD_NO=$((10000 + 10 * SF + N))
LAB="${MAIPAI_LAB_URL:-http://127.0.0.1:9782}"
SIGNER="${MAIPAI_DEV_OTA_SIGNER:-$ROOT/host/.venv/bin/python $ROOT/scripts/dev-ota-sign.py}"
POLL="${MAIPAI_DEV_OTA_POLL_S:-2}"; LIMIT="${MAIPAI_DEV_OTA_TIMEOUT_S:-600}"
echo "dev-ota: build $BUILD_NO"
if [ "$DRY" = 1 ]; then
  echo "dev-ota: step 1 sign: $SIGNER $BUILD/maipai-stackchan.bin --build $BUILD_NO"
  echo "dev-ota: step 2 push: POST $LAB/api/stackchan/unit/$UNIT/dev/ota with the signed folder"
  echo "dev-ota: step 3 poll: GET $LAB/api/stackchan/unit/$UNIT/dev/ota/status every ${POLL}s"
  exit 0
fi
bash "$(cd "$(dirname "$0")" && pwd)/robot-lease.sh" gate "dev-ota.sh" || exit 7   # the robot lease: one session at a time (docs/design/robot-lease.md)
OUT=$(mktemp); ERR=$(mktemp); HDR=$(mktemp); RESP=$(mktemp); trap 'rm -f "$OUT" "$ERR" "$HDR" "$RESP"' EXIT
# Away from home (docs/design/dev-remote.md): MAIPAI_LAB_TOKEN is the host's settings token. It goes in a header file, never on a command line or in an address.
AUTH=(); if [ -n "${MAIPAI_LAB_TOKEN:-}" ]; then case "$LAB" in http://127.*|http://localhost*|https://*) ;; *) echo "dev-ota: warning: the token travels unencrypted to $LAB. Use it only over a VPN or tailnet." >&2 ;; esac; printf 'Authorization: Bearer %s\n' "$MAIPAI_LAB_TOKEN" > "$HDR"; AUTH=(-H "@$HDR"); fi
# shellcheck disable=SC2086
HOME_DIR="${MAIPAI_DEV_RELEASE_DIR:-$HOME/.config/maipai/dev-release}"
OTA_OUT="$HOME_DIR/ota/build-$BUILD_NO-$(date +%H%M%S)"   # a fresh folder each run: the signer refuses an existing one
if ! $SIGNER "$BUILD/maipai-stackchan.bin" --build "$BUILD_NO" --out "$OTA_OUT" >"$OUT" 2>"$ERR"; then
  echo "Signing failed: $(cat "$ERR")" >&2; exit 3
fi
DIR=$(grep 'ready in' "$OUT" | tail -1 | awk '{print $NF}')
[ -n "$DIR" ] || { echo "The signer did not say where the signed folder is. Check scripts/dev-ota-sign.py." >&2; exit 3; }
echo "dev-ota: signed in $DIR"
if [ -n "${MAIPAI_LAB_TOKEN:-}" ]; then  # the host cannot read this machine's disk: hand it the signed folder's files first
  python3 -c 'import base64,json,os,sys; d=sys.argv[1]; print(json.dumps({"files": {n: base64.b64encode(open(os.path.join(d,n),"rb").read()).decode() for n in sorted(os.listdir(d)) if os.path.isfile(os.path.join(d,n))}}))' "$DIR" > "$OUT"
  CODE=$(curl -sS -m120 -o "$RESP" -w '%{http_code}' -X POST ${AUTH[@]+"${AUTH[@]}"} -H 'Content-Type: application/json' --data-binary "@$OUT" "$LAB/api/stackchan/unit/$UNIT/dev/ota/upload" 2>"$ERR" || true)
  if [ "$CODE" != "200" ]; then
    MSG=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("error",""))' "$RESP" 2>/dev/null || true)
    echo "The lab host refused the upload (HTTP ${CODE:-none}): ${MSG:-$(cat "$ERR")}" >&2; exit 6
  fi
  DIR=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["folder"])' "$RESP")
  echo "dev-ota: uploaded to the lab host"
fi
BODY=$(python3 -c 'import json,sys; print(json.dumps({"folder": sys.argv[1]}))' "$DIR")
CODE=$(curl -sS -o "$OUT" -w '%{http_code}' -X POST ${AUTH[@]+"${AUTH[@]}"} -H 'Content-Type: application/json' -d "$BODY" "$LAB/api/stackchan/unit/$UNIT/dev/ota" 2>"$ERR" || true)
if [ "$CODE" != "200" ]; then
  MSG=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("error",""))' "$OUT" 2>/dev/null || true)
  echo "The lab host refused the update (HTTP ${CODE:-none}): ${MSG:-$(cat "$ERR")}" >&2; exit 6
fi
echo "dev-ota: pushed"
LAST=""; START=$(date +%s)
while :; do
  sleep "$POLL"
  if curl -sS -o "$OUT" ${AUTH[@]+"${AUTH[@]}"} "$LAB/api/stackchan/unit/$UNIT/dev/ota/status" 2>/dev/null; then
    KIND=$(python3 -c 'import json,sys; e=json.load(open(sys.argv[1])).get("event") or {}; print(e.get("kind",""))' "$OUT" 2>/dev/null || true)
  else
    KIND=""   # the robot restarts after the done event: no answer is normal
  fi
  if [ -n "$KIND" ] && [ "$KIND" != "$LAST" ]; then LAST="$KIND"; echo "dev-ota: ${KIND#firmware_update_}"; fi
  case "$KIND" in
    firmware_update_validated) echo "dev-ota: build $BUILD_NO validated on the robot"; exit 0 ;;
    firmware_update_rolled_back) echo "The robot went back to its old image: $(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("verdict",""))' "$OUT")" >&2; exit 4 ;;
    firmware_update_failed) echo "The update failed: $(python3 -c 'import json,sys; e=json.load(open(sys.argv[1])).get("event") or {}; print((e.get("extra") or {}).get("reason",""))' "$OUT")" >&2; exit 5 ;;
  esac
  [ $(( $(date +%s) - START )) -lt "$LIMIT" ] || { echo "The robot did not confirm the update in ${LIMIT} seconds. Check it with the status route and try again." >&2; exit 7; }
done
