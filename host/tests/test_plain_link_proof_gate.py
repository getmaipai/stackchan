"""Decision 39: a real release is refused while the plain-link first-frame proof (option B) is missing. A test release is not."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "plain-link-proof-check.py"


def test_the_gate_fails_while_the_flag_is_off(tmp_path: Path) -> None:
    fake = tmp_path / "link_security.py"
    fake.write_text("PLAIN_LINK_PROOF = False\n", encoding="utf-8")
    done = subprocess.run([sys.executable, str(SCRIPT), str(fake)], capture_output=True, text=True, cwd=ROOT)
    assert done.returncode == 1
    assert "first-frame proof" in done.stderr and "decision 39" in done.stderr
    assert "unit half" in done.stderr  # the host half is built; the message names what is left


def test_the_gate_passes_once_the_host_verifies_the_proof(tmp_path: Path) -> None:
    fake = tmp_path / "link_security.py"
    fake.write_text("PLAIN_LINK_PROOF = True\n", encoding="utf-8")
    done = subprocess.run([sys.executable, str(SCRIPT), str(fake)], capture_output=True, text=True, cwd=ROOT)
    assert done.returncode == 0, done.stderr


def test_release_sh_runs_the_gate_for_real_releases_only() -> None:
    text = (ROOT / "scripts" / "release.sh").read_text(encoding="utf-8")
    block = text[text.index("plain-link-proof-check.py") - 400 : text.index("plain-link-proof-check.py") + 400]
    assert '[ "$TEST" = 0 ]' in block


def test_the_real_gate_passes_with_the_real_flag() -> None:
    done = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, cwd=ROOT)
    assert done.returncode == 0, done.stderr


def test_the_flag_lives_in_link_security_and_is_true_after_the_bench_run() -> None:
    from maipai_body.bodies.stackchan.xiaozhi import link_security

    assert link_security.PLAIN_LINK_PROOF is True  # set 2026-12-10 after the bench run on the real unit agreed


def test_the_host_half_is_built_so_the_flag_is_the_only_thing_left_on_the_host() -> None:
    """Decision 39: the host verifies the proof (tests in test_link_proof.py). The gate stays shut until the unit half ships and the flag is set."""
    from maipai_body.bodies.stackchan.xiaozhi import link_security

    assert callable(link_security.LinkSecurity.verify_proof) and link_security.FEATURE_LINK_PROOF == "link_proof"
    text = (ROOT / "docs" / "design" / "decisions.md").read_text(encoding="utf-8")
    assert "Host half built" in text
