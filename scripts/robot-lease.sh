#!/usr/bin/env bash
# Intent: one check-out for the bench robot and the lab host, so two sessions never restart the host or push firmware at the same time.
# Usage: robot-lease.sh acquire <purpose> [--pid N]   prints a lease id; refuses (exit 7) with owner, purpose and age when another live lease is held
#        robot-lease.sh renew <id>                    keeps the lease alive (it expires 20 minutes after the last renew)
#        robot-lease.sh release <id>                  gives it back (only the holder's id works)
#        robot-lease.sh status                        one line: free, or who holds it, for what, since when
#        robot-lease.sh gate <what>                   exit 0 when the lease is free or MAIPAI_LEASE_ID matches; else prints who holds it and exits 7
# State: a folder $TMPDIR/stackchan-lab/lease made with an atomic mkdir (the same place as the lab lock). A lease is dead when it was not renewed for
#   MAIPAI_LEASE_TTL_S seconds (default 1200) or when its --pid owner no longer runs, so a dead session never blocks the next one. Read-only calls need no lease.
# Placement: host tooling. Upstream: none.
set -euo pipefail
STATE="${TMPDIR:-/tmp}/stackchan-lab"
LEASE="$STATE/lease"
TTL="${MAIPAI_LEASE_TTL_S:-1200}"
mkdir -p "$STATE"

field() { cat "$LEASE/$1" 2>/dev/null || true; }
age() { local t; t=$(field "$1"); [ -n "$t" ] && echo $(( $(date +%s) - t )) || echo 0; }

# 0 when the lease folder exists and its holder is alive and recent
live() {
  [ -d "$LEASE" ] || return 1
  local pid; pid=$(field pid)
  if [ -n "$pid" ] && [ "$pid" != "0" ] && ! kill -0 "$pid" 2>/dev/null; then return 1; fi
  [ "$(age renewed)" -lt "$TTL" ] || return 1
  return 0
}

describe() {
  echo "held by '$(field purpose)' (lease $(field id | cut -c1-6), pid $(field pid)), taken $(age taken) s ago, last renewed $(age renewed) s ago"
}

refuse() {
  echo "The robot and lab host are checked out: $(describe). Wait for it to finish (it frees itself after $TTL s without a renew), or ask that session to release it. Do not restart the host or push firmware meanwhile." >&2
  exit 7
}

cmd="${1:-}"; shift || true
case "$cmd" in
  acquire)
    purpose="${1:-}"; [ -n "$purpose" ] || { echo "Usage: robot-lease.sh acquire <purpose> [--pid N]" >&2; exit 2; }
    shift; pid=0
    [ "${1:-}" = "--pid" ] && pid="${2:?--pid needs a number}"
    for _ in 1 2 3; do
      if mkdir "$LEASE" 2>/dev/null; then
        id=$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n')
        now=$(date +%s)
        printf '%s' "$id" > "$LEASE/id"; printf '%s' "$purpose" > "$LEASE/purpose"; printf '%s' "$pid" > "$LEASE/pid"
        printf '%s' "$now" > "$LEASE/taken"; printf '%s' "$now" > "$LEASE/renewed"
        echo "$id"; exit 0
      fi
      if live; then refuse; fi
      # a dead lease: move it aside (one winner), then try again
      mv "$LEASE" "$STATE/lease.dead.$$" 2>/dev/null && rm -rf "$STATE/lease.dead.$$" || true
    done
    echo "Could not take the robot lease (another session took it at the same moment). Run this again." >&2; exit 7 ;;
  renew)
    id="${1:?Usage: robot-lease.sh renew <id>}"
    live && [ "$(field id)" = "$id" ] || { echo "That lease is not yours or it expired. Run acquire again." >&2; exit 7; }
    date +%s > "$LEASE/renewed" ;;
  release)
    id="${1:?Usage: robot-lease.sh release <id>}"
    if [ -d "$LEASE" ] && [ "$(field id)" = "$id" ]; then rm -rf "$LEASE"; else echo "Nothing released: that lease is not held with this id." >&2; exit 7; fi ;;
  status)
    if live; then echo "held: $(describe)"; else echo "free"; fi ;;
  gate)
    what="${1:-this step}"
    if live && [ "${MAIPAI_LEASE_ID:-}" != "$(field id)" ]; then
      echo "Cannot run $what: $(describe). Take the lease first (bash scripts/robot-lease.sh acquire <purpose>, then set MAIPAI_LEASE_ID to the id it prints), or wait for the holder." >&2
      exit 7
    fi ;;
  *) echo "Usage: robot-lease.sh acquire|renew|release|status|gate" >&2; exit 2 ;;
esac
