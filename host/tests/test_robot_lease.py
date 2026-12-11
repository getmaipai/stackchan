"""The robot lease (scripts/robot-lease.sh): one session at a time restarts the lab host or pushes firmware."""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
LEASE = ROOT / "scripts" / "robot-lease.sh"


def run(tmp_path, *args, env=None, check=False):
    e = {**os.environ, "TMPDIR": str(tmp_path), **(env or {})}
    e.pop("MAIPAI_LEASE_ID", None) if not (env and "MAIPAI_LEASE_ID" in env) else None
    return subprocess.run(["bash", str(LEASE), *args], env=e, capture_output=True, text=True, check=check)


def test_acquire_then_second_is_refused_with_owner(tmp_path):
    a = run(tmp_path, "acquire", "ship build 1")
    assert a.returncode == 0 and len(a.stdout.strip()) == 16
    b = run(tmp_path, "acquire", "mouth check")
    assert b.returncode == 7
    assert "ship build 1" in b.stderr and "s ago" in b.stderr
    assert run(tmp_path, "status").stdout.startswith("held: held by 'ship build 1'")


def test_release_needs_the_holders_id_and_frees_it(tmp_path):
    lease = run(tmp_path, "acquire", "x").stdout.strip()
    assert run(tmp_path, "release", "wrong").returncode == 7
    assert run(tmp_path, "release", lease).returncode == 0
    assert run(tmp_path, "status").stdout.strip() == "free"
    assert run(tmp_path, "acquire", "y").returncode == 0


def test_gate_refuses_without_the_id_and_passes_with_it(tmp_path):
    lease = run(tmp_path, "acquire", "lab").stdout.strip()
    refused = run(tmp_path, "gate", "run-host-lab.sh")
    assert refused.returncode == 7 and "run-host-lab.sh" in refused.stderr and "lab" in refused.stderr
    assert run(tmp_path, "gate", "run-host-lab.sh", env={"MAIPAI_LEASE_ID": lease}).returncode == 0
    run(tmp_path, "release", lease)
    assert run(tmp_path, "gate", "run-host-lab.sh").returncode == 0   # free: nothing to refuse


@pytest.mark.slow   # waits a few seconds of wall-clock time
def test_expires_without_renew_and_renew_keeps_it(tmp_path):
    env = {"MAIPAI_LEASE_TTL_S": "6"}  # wide margins: the gate runs this next to a loaded suite, where a script start can take a second
    lease = run(tmp_path, "acquire", "slow", env=env).stdout.strip()
    time.sleep(3)
    assert run(tmp_path, "renew", lease, env=env).returncode == 0
    time.sleep(2)
    assert run(tmp_path, "status", env=env).stdout.startswith("held")   # renewed 2 s ago, ttl 6
    time.sleep(7)
    assert run(tmp_path, "status", env=env).stdout.strip() == "free"
    assert run(tmp_path, "acquire", "next", env=env).returncode == 0


def test_dead_owner_pid_frees_it_at_once(tmp_path):
    p = subprocess.Popen(["sleep", "30"])
    lease = run(tmp_path, "acquire", "mine", "--pid", str(p.pid))
    assert lease.returncode == 0
    assert run(tmp_path, "status").stdout.startswith("held")
    p.kill(); p.wait()
    assert run(tmp_path, "status").stdout.strip() == "free"
    assert run(tmp_path, "acquire", "other").returncode == 0


def test_the_scripts_that_restart_or_push_check_the_lease():
    for name in ("run-host-lab.sh", "restore-live-host.sh", "dev-ota.sh", "fw-ship-dev.sh"):
        text = (ROOT / "scripts" / name).read_text()
        assert "robot-lease.sh" in text, f"{name} must check the robot lease before it restarts the host or pushes"
