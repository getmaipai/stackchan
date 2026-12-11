"""SF236: the old websocket is destroyed before the new one is created (source order check; the unit measures the effect with int_big)."""
from pathlib import Path

PATCH = Path(__file__).resolve().parents[2] / "firmware" / "patches" / "SF236-websocket-handover.patch"


def test_old_socket_destroyed_before_create():
    body = PATCH.read_text().split("\n@@", 1)[1]   # the hunk, context lines included, in file order
    text = "\n".join(l[1:] for l in body.splitlines() if l[:1] in "+ ")
    assert "old.reset()" in text and "std::move(websocket_)" in text
    assert text.index("old.reset()") < text.index("GetNetwork()"), "The old socket must be destroyed before the network creates the new one. Move the handover block above CreateWebSocket."
