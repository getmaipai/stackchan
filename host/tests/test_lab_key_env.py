"""The lab host passes the model key named by api_key_env from the household key file, and never prints it."""
from __future__ import annotations

import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "lab-key-env.sh"


def run(toml, keyfile):
    return subprocess.run(["bash", str(SCRIPT), str(toml), str(keyfile)], capture_output=True, text=True, timeout=20)


def test_names_the_variable_and_never_prints_the_key(tmp_path):
    toml = tmp_path / "robot.toml"
    toml.write_text('brain = "llm"\n[llm]\nurl = "http://127.0.0.1:3000"\napi_key_env = "STACKCHAN_HOME_KEY"\n')
    key = tmp_path / "key"
    key.write_text("sk-test-not-a-real-key\n")
    result = run(toml, key)
    assert result.returncode == 0 and result.stdout.strip() == "STACKCHAN_HOME_KEY"
    assert "sk-test" not in result.stdout + result.stderr


def test_prints_nothing_without_a_key_file_or_without_api_key_env(tmp_path):
    toml = tmp_path / "robot.toml"
    toml.write_text('[llm]\nurl = "http://127.0.0.1:3000"\n')
    key = tmp_path / "key"
    key.write_text("x\n")
    assert run(toml, key).stdout == ""
    toml.write_text('[llm]\napi_key_env = "K"\n')
    assert run(toml, tmp_path / "missing").stdout == ""
    key.write_text("")
    assert run(toml, key).stdout == ""
