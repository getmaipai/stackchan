#!/usr/bin/env bash
# Intent: cut the robot's power for 12 seconds and restore it, from the keyboard. The stuck power-on state clears only after 10 seconds without power.
# Usage: bash scripts/robot-power-cycle.sh [--off-seconds N] [--dry-run]
# Env: MAIPAI_POWER_MIN_OFF (test only, default 10), the switch settings in scripts/power-switch.sh, or MAIPAI_POWER_DRIVER (any executable taking on|off). The robot must run from the wall supply:
#   a robot on its battery ignores the switch (docs/design/power-cycle.md says which battery switch position works).
# Output: one line   robot-power-cycle: done off Ns | refused | failed ...   Exit: 0 done, 2 not set up, 3 the switch failed (power is restored on a best effort).
# Placement: repo dev tool (host). Upstream: docs/design/power-cycle.md.
set -uo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
OFF=12; DRY=0
while (($#)); do
  case "$1" in
    --off-seconds) [ $# -ge 2 ] || { echo "Usage: bash scripts/robot-power-cycle.sh [--off-seconds N] [--dry-run]" >&2; exit 2; }; OFF="$2"; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    *) echo "Usage: bash scripts/robot-power-cycle.sh [--off-seconds N] [--dry-run]" >&2; exit 2 ;;
  esac
done
[[ "$OFF" =~ ^[0-9]+$ ]] && [ "$OFF" -ge "${MAIPAI_POWER_MIN_OFF:-10}" ] || { echo "robot-power-cycle: refused: the off time must be a whole number of seconds, 10 or more (the stuck state needs 10 seconds without power)." >&2; exit 2; }
DRIVER="${MAIPAI_POWER_DRIVER:-$ROOT/scripts/power-switch.sh}"
[ -x "$DRIVER" ] || { echo "robot-power-cycle: refused: the switch driver $DRIVER is not an executable file. Run chmod +x on it, or unset MAIPAI_POWER_DRIVER." >&2; exit 2; }
if [ "$DRY" = 1 ]; then echo "robot-power-cycle: dry run: driver $DRIVER, off ${OFF}s"; exit 0; fi
"$DRIVER" off || { echo "robot-power-cycle: failed: could not switch off. Power was not changed." >&2; exit 3; }
python3 -c 'import sys,time; time.sleep(int(sys.argv[1]))' "$OFF"
for try in 1 2 3; do
  "$DRIVER" on && { echo "robot-power-cycle: done, off ${OFF}s, power restored. The robot needs about 30 seconds to boot."; exit 0; }
  python3 -c 'import time; time.sleep(2)'
done
echo "robot-power-cycle: failed: the switch is OFF and would not switch on. Switch it on by hand or run: bash scripts/power-switch.sh on" >&2
exit 3
