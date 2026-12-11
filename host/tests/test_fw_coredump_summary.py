"""scripts/fw-coredump.py --summary (patch SF200): the unit's last_crash JSON resolved with the build's ELF, with a fake addr2line."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import stat
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("fw_coredump_summary", ROOT / "scripts" / "fw-coredump.py")
mod = importlib.util.module_from_spec(spec)
sys.modules["fw_coredump_summary"] = mod
spec.loader.exec_module(mod)


def _elf(tmp_path: Path) -> tuple[Path, str]:
    elf = tmp_path / "stackchan.elf"
    elf.write_bytes(b"\x7fELF fake build bytes")
    return elf, hashlib.sha256(elf.read_bytes()).hexdigest()


def _fake_addr2line(tmp_path: Path) -> str:
    script = tmp_path / "fake-addr2line"
    script.write_text(f"#!{sys.executable}\nimport sys\nprint('func_' + sys.argv[-1][-4:] + ' at file.c:7')\n")
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return str(script)


def _crash(sha: str, **extra) -> dict:
    return {"reason": "PANIC", "task": "main", "dump": 1, "pc": "4200abcd", "cause": 28, "vaddr": "10", "sha": sha[:16],
            "bt_n": 2, "bt_bad": 0, "bt": ["4200abcd", "42001234"], **extra}


def test_every_address_is_resolved(tmp_path) -> None:
    elf, sha = _elf(tmp_path)
    lines: list[str] = []
    code = mod.resolve_summary(json.dumps(_crash(sha)), elf, _fake_addr2line(tmp_path), out=lines.append)
    assert code == 0
    text = "\n".join(lines)
    assert "reset reason PANIC, task main" in text
    assert "pc 0x4200abcd  func_abcd at file.c:7" in text
    assert "bt1 0x42001234  func_1234 at file.c:7" in text


def test_the_hello_and_the_tool_answer_wrap_the_same_object(tmp_path) -> None:
    elf, sha = _elf(tmp_path)
    crash = _crash(sha)
    for wrapped in ({"type": "hello", "last_crash": crash}, {"ok": True, "crash": crash}):
        lines: list[str] = []
        assert mod.resolve_summary(json.dumps(wrapped), elf, _fake_addr2line(tmp_path), out=lines.append) == 0
        assert any("bt0 0x4200abcd" in line for line in lines)


def test_another_elf_is_refused_in_plain_words(tmp_path) -> None:
    elf, _sha = _elf(tmp_path)
    with pytest.raises(mod.DumpError, match="not the build that crashed"):
        mod.resolve_summary(json.dumps(_crash("f" * 16)), elf, _fake_addr2line(tmp_path), out=lambda _l: None)


def test_no_dump_means_only_the_reason(tmp_path) -> None:
    elf, _sha = _elf(tmp_path)
    lines: list[str] = []
    crash = {"reason": "BROWNOUT", "task": "", "dump": 0, "bt": []}
    assert mod.resolve_summary(json.dumps(crash), elf, "/nonexistent", out=lines.append) == 0
    assert "no core dump" in "\n".join(lines)


def test_a_null_crash_and_bad_json_say_what_to_do(tmp_path) -> None:
    elf, _sha = _elf(tmp_path)
    with pytest.raises(mod.DumpError, match="no crash in this summary"):
        mod.resolve_summary('{"ok":true,"crash":null}', elf, "/x", out=lambda _l: None)
    with pytest.raises(mod.DumpError, match="not valid JSON"):
        mod.resolve_summary("{oops", elf, "/x", out=lambda _l: None)


def test_main_runs_summary_mode_and_needs_the_elf(tmp_path, capsys) -> None:
    elf, sha = _elf(tmp_path)
    f = tmp_path / "crash.json"
    f.write_text(json.dumps(_crash(sha)))
    assert mod.main(["--summary-file", str(f), "--elf", str(elf), "--addr2line", _fake_addr2line(tmp_path)]) == 0
    assert "func_abcd" in capsys.readouterr().out
    assert mod.main(["--summary-file", str(f)]) == 2
    assert "needs the ELF" in capsys.readouterr().err
