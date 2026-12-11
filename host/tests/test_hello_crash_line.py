"""The hello's last_crash reaches the host log (firmware patch SF200), so a watchdog crash keeps its task and backtrace there."""

from maipai_body.bodies.stackchan.xiaozhi.server import hello_crash_line


def test_crash_summary_is_one_sorted_line():
    hello = {"type": "hello", "last_crash": {"reason": "INT_WDT", "task": "audio_input", "pc": "0x4200abcd", "bt": "4200abcd:4200beef"}}
    line = hello_crash_line(hello)
    assert line == "bt=4200abcd:4200beef pc=0x4200abcd reason=INT_WDT task=audio_input"


def test_no_crash_gives_nothing():
    assert hello_crash_line({"type": "hello"}) == ""
    assert hello_crash_line({"last_crash": {}}) == ""
    assert hello_crash_line({"last_crash": "text"}) == ""
    assert hello_crash_line(None) == ""


def test_long_summary_is_cut():
    assert len(hello_crash_line({"last_crash": {"bt": "x" * 2000}})) <= 600
