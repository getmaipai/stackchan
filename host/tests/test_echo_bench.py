"""FIX-31: the echo bench turns a recorded trace into the three numbers and one verdict."""

import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "bench" / "echo_bench.py"
spec = importlib.util.spec_from_file_location("echo_bench", SCRIPT)
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)


def trace(replies=100, out_rms=50, self_starts=0, caught=18, interrupts=20):
    events = [{"kind": "reply_start"} for _ in range(replies)]
    events += [{"kind": "aec_trace", "mic_rms": 1000, "ref_rms": 800, "out_rms": out_rms}] * 3
    # no reference playing: the person's own voice, which is not echo and must not count
    events.append({"kind": "aec_trace", "mic_rms": 1000, "ref_rms": 0, "out_rms": 1000})
    events += [{"kind": "speech_start", "self": True}] * self_starts
    events += [{"kind": "interrupt", "detected_ms": 300}] * caught
    events += [{"kind": "interrupt", "detected_ms": 900}] * (interrupts - caught)
    return events


def test_known_numbers_pass():
    report = bench.analyze(trace())
    assert report["replies"] == 100
    assert report["self_triggered"] == 0
    assert round(report["echo_reduction_db"], 1) == 26.0
    assert (report["interrupts_caught"], report["interrupts"]) == (18, 20)
    assert report["verdict"] == "PASS"


def test_each_limit_fails_alone():
    cases = (
        {"self_starts": 1},
        {"out_rms": 100},
        {"caught": 17},
        {"replies": 99},
        {"interrupts": 19, "caught": 19},
    )
    for bad in cases:
        assert bench.analyze(trace(**bad))["verdict"] == "FAIL", bad


def test_no_echo_frames_is_a_fail_not_a_crash():
    report = bench.analyze([{"kind": "reply_start"}])
    assert report["echo_reduction_db"] is None
    assert report["verdict"] == "FAIL"


def test_reads_json_lines_and_the_hosts_own_log_line(tmp_path, capsys):
    path = tmp_path / "trace.log"
    path.write_text(
        json.dumps({"kind": "reply_start"}) + "\n"
        "INFO unit aec trace: mic 1000, ref 800, out 50 (rms), feed drops 0, feed return 0\n"
        "unrelated line\n",
        encoding="utf-8",
    )
    assert bench.main([str(path)]) == 1
    out = capsys.readouterr().out
    assert "echo reduction 26.0 dB" in out
    assert "Verdict: FAIL" in out
