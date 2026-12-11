# Power cut from the keyboard (Stage 4 step 27, 2026-11-23)

Placement: host tooling (dev only). Verdict: REBUILD, nothing to port. Status: scripts and tests done; no switch has been bought, so no real switch has been called.

The stuck power-on state (boot code 0x3f, flash not answering) clears only after 10 seconds without any power. See `stuck-boot-risks.md`.

## Use

```
bash scripts/robot-power-cycle.sh            # off for 12 seconds, then on
bash scripts/robot-power-cycle.sh --off-seconds 15
```

`fw-ship-dev.sh` prints this command when an update times out and a switch is set up. It never cuts power by itself.

## Setting up a switch

The driver is one small file, `scripts/power-switch.sh`. It sends one HTTP request per action, to a plug on the home network with local control (no cloud account). Set:

- `MAIPAI_POWER_OFF_URL` and `MAIPAI_POWER_ON_URL`: the plug's local addresses for off and on.
- `MAIPAI_POWER_METHOD`: `GET` (default) or `POST`.

Any other switch: write an executable that takes `on` or `off`, and set `MAIPAI_POWER_DRIVER` to its path. `robot-power-cycle.sh` uses only that interface. If the switch will not turn back on, the script says so and the switch stays off until `bash scripts/power-switch.sh on`.

## Battery

A robot with its battery switch on keeps running when the wall supply is cut, so a wall switch does nothing. Cutting power needs the robot on its wall supply with the battery switch off. This matches the 2026-11-21 recovery, where only unplugging USB and the battery switch together for 10 seconds cleared the stuck state. Confirm the switch position on the real robot before relying on it; this has not been tested with a switch.

## Tests

`host/tests/test_power_cycle.py` uses a fake switch (a local HTTP server) and a fake driver. No real device is called.
