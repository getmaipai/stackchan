#!/usr/bin/env bash
# Intent: the one small file that talks to the robot's power switch. Swap this file (or set MAIPAI_POWER_DRIVER) to fit any switch.
# Usage: bash scripts/power-switch.sh on|off
# Env: MAIPAI_POWER_OFF_URL and MAIPAI_POWER_ON_URL (an HTTP address on the home network that turns the switch off or on; for a plug with local
#   control, such as a Tasmota or Shelly plug, the plain local address, never a cloud address), MAIPAI_POWER_METHOD (GET default, or POST).
# Exit: 0 the switch answered 2xx, 2 not set up or bad input, 3 the switch did not answer or refused.
# Placement: repo dev tool (host). Upstream: docs/design/power-cycle.md.
set -uo pipefail
case "${1:-}" in
  on) URL="${MAIPAI_POWER_ON_URL:-}" ;;
  off) URL="${MAIPAI_POWER_OFF_URL:-}" ;;
  *) echo "Usage: bash scripts/power-switch.sh on|off" >&2; exit 2 ;;
esac
NAME=$(printf '%s' "$1" | tr a-z A-Z)
[ -n "$URL" ] || { echo "power-switch: no switch address for '$1'. Set MAIPAI_POWER_${NAME}_URL to the plug's local address (see docs/design/power-cycle.md)." >&2; exit 2; }
case "$URL" in http://*|https://*) ;; *) echo "power-switch: the address must start with http:// or https://. Fix MAIPAI_POWER_${NAME}_URL." >&2; exit 2 ;; esac
CODE=$(curl -sS -m10 -o /dev/null -w '%{http_code}' -X "${MAIPAI_POWER_METHOD:-GET}" "$URL" 2>&1) || { echo "power-switch: the switch at the set address did not answer ($CODE). Check that it is plugged in and on the home network." >&2; exit 3; }
case "$CODE" in 2??) echo "power-switch: $1 ok"; exit 0 ;; *) echo "power-switch: the switch answered $CODE for '$1'. Check the address and any password setting on the plug." >&2; exit 3 ;; esac
