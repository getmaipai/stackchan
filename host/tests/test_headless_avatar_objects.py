"""SF220: a headless avatar still has eye and mouth objects (the modifiers dereference them); their screen parts are dropped at once."""
from pathlib import Path

PATCH = (Path(__file__).resolve().parents[2] / "firmware/patches/SF220-headless-avatar-keeps-objects.patch").read_text()
ADDED = "\n".join(l[1:] for l in PATCH.splitlines() if l.startswith("+") and not l.startswith("+++"))


def test_objects_are_always_created_and_dropped_when_headless():
    assert ADDED.count("std::make_unique<DefaultEyes>") == 2 and "std::make_unique<DefaultMouth>" in ADDED
    assert ADDED.count("->setHeadless(true);") == 3
    assert "-    if (!_headless) {" in PATCH  # the old guarded creation is what the patch removes
