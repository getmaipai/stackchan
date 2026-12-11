# Robot lease

Placement: host tooling (lab and dev only). Verdict: REBUILD small; it reuses the lab lock's folder and its atomic `mkdir`.

Sessions that share the bench robot and the lab host on port 9782 used to restart the host or push firmware over each other. One push cut by another restart leaves the robot's flash writer open until a power cycle. The lease is a check-out: one holder at a time.

## Use

- `bash scripts/robot-lease.sh acquire "<purpose>"` prints a lease id, or refuses with exit 7 and says who holds it, for what, and how many seconds ago it was taken.
- Set `MAIPAI_LEASE_ID` to that id in every command that restarts the host or pushes firmware, then `release <id>` when done. `renew <id>` keeps a long job alive.
- `status` prints `free` or who holds it. `gate <what>` exits 0 when the lease is free or the id matches, else 7.
- Read-only calls (status, logs, screen records, tool reads) need no lease.

## Rules

- State is the folder `$TMPDIR/stackchan-lab/lease` (id, purpose, pid, taken, renewed), made with an atomic `mkdir`.
- A lease is dead after 20 minutes without a renew (`MAIPAI_LEASE_TTL_S`), or at once when its `--pid` owner no longer runs. The next `acquire` clears a dead lease, so a dead session never blocks.
- `run-host-lab.sh`, `restore-live-host.sh`, `dev-ota.sh` and `fw-ship-dev.sh` call `gate` and refuse without the matching id. `fw-ship-dev.sh` takes the lease itself, tied to its own pid, when no id is given, and gives it back on exit.
- If another live holder shows in `status`, wait for it in the background. Do not take the host.

Test: `host/tests/test_robot_lease.py`.
