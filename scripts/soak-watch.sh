#!/usr/bin/env bash
# Intent: watch the lab host log for a soak: counts panics, other boots, wake_seen lines and listens that ended with no audio, writes one summary file, ends at the hours given or on the first panic.
# Usage: bash scripts/soak-watch.sh HOURS [OUT]   (start it with scripts/run-bg.sh; read OUT at the end of a work block)
# Placement: repo dev tool (host).
set -u
H=${1:?Usage: soak-watch.sh HOURS [OUT]}; OUT=${2:-.runs/soak-summary.txt}
LOG=${MAIPAI_LAB_LOG:-$HOME/stackchan-models/hostdata-lab/logs/lab-host.log}
START=$(wc -l < "$LOG"); T0=$(date +%s); END=$((T0 + H*3600))
while :; do
  S=$(tail -n +"$((START+1))" "$LOG")
  P=$(grep -c "reason_name=panic\|reason_name=.*wdt" <<<"$S"); B=$(grep -c "unit boot:" <<<"$S")
  W=$(grep -c "unit wake seen" <<<"$S"); Z=$(grep "unit listen" <<<"$S" | grep -c "frames=0\|no_audio")
  printf 'soak %s min of %s h | boots %s | panics %s | wake_seen %s | empty listens %s | %s\n' "$(( ($(date +%s)-T0)/60 ))" "$H" "$B" "$P" "$W" "$Z" "$(date '+%F %T')" > "$OUT"
  if [ "$P" -gt 0 ]; then echo "PANIC in soak" >> "$OUT"; grep -E "reason_name=panic|unit crash" <<<"$S" >> "$OUT"; exit 1; fi
  if [ "$(date +%s)" -ge "$END" ]; then echo "SOAK DONE" >> "$OUT"; exit 0; fi
  sleep 60
done
