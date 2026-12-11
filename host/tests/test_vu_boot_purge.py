"""Boot purge on the virtual unit (patches SF242, SF272): a unit that keeps an unreadable old face pack and a style item erases both at boot, before the kit is composed; the one installed readable pack (any name) stays across the boot.

The store logic is the same as the unit's (maipai_facepurge_core.h, host/tests/firmware/facepurge_core_test.c); here it runs through the virtual unit's store and its boot."""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/virtual-unit"))
import assets_sim as A  # noqa: E402

GOOD = (ROOT / "docs/design/base-kit.mpk2").read_bytes()   # a readable pack (kit version 12)
RENDERER = ROOT / ".runs/vu-build/render"


def stale_packs() -> dict[str, bytes]:
    """The pack a robot kept from before: version 11 (the commit that held it) and a version 10 made from it (the version byte is offset 6)."""
    shown = subprocess.run(["git", "show", "bf44951b:docs/design/base-kit.mpk2"], cwd=ROOT, capture_output=True)
    if shown.returncode != 0 or not shown.stdout.startswith(b"MPK2"):
        pytest.skip("the old pack commit is not in this clone")
    v11 = shown.stdout
    assert v11[6] == 11 and v11 != GOOD
    return {"v11": v11, "v10": v11[:6] + bytes([10]) + v11[7:]}


def listing(store: A.AssetStore) -> dict[str, list[dict]]:
    return {k["kind"]: k["items"] for k in store.list()["kinds"]}


def put(store: A.AssetStore, kind: str, name: str, body: bytes) -> None:
    header, sig, body = A.make_asset(kind, name, body, psram=len(body))
    assert A.install_all(store, kind, header, sig, body)["ok"], name


@pytest.mark.parametrize("which", ["v11", "v10"])
def test_the_purge_erases_every_unreadable_kit_style_and_look_and_nothing_else(which):
    store = A.AssetStore()
    put(store, "kit", "old-kit", stale_packs()[which])
    put(store, "style", "old-style", b'{"base":"x"}')
    put(store, "look", "old-look", b"x" * 5000)
    put(store, "game", "keep-game", b"g" * 700)
    put(store, "language", "keep-words", b"w" * 900)
    free_before = store.free_bytes()
    purged = store.purge_stale_face_data()
    assert purged["items"] == 3 and purged["sectors"] >= 3
    items = listing(store)
    assert items["kit"] == [] and items["style"] == [] and items["look"] == []
    assert [i["name"] for i in items["game"]] == ["keep-game"] and [i["name"] for i in items["language"]] == ["keep-words"]
    assert store.free_bytes() > free_before
    assert store.purge_stale_face_data() == {"items": 0, "sectors": 0}   # the next boot finds nothing


@pytest.mark.parametrize("name", ["tab-icons", "tab-classic", "kit", "base-kit"])
def test_the_installed_pack_is_kept_whatever_its_name(name):
    store = A.AssetStore()
    put(store, "kit", name, GOOD)
    put(store, "style", "old-style", b"{}")
    assert store.purge_stale_face_data()["items"] == 1
    items = listing(store)
    assert [i["name"] for i in items["kit"]] == [name] and items["kit"][0]["sha8"] == hashlib.sha256(GOOD).hexdigest()[:8] and items["style"] == []
    assert store.purge_stale_face_data() == {"items": 0, "sectors": 0}


@pytest.mark.skipif(not RENDERER.exists(), reason="virtual unit renderer is not built; run build-face.sh first")
def test_a_unit_with_no_pack_shows_the_plain_face_and_one_with_a_pack_keeps_it_across_the_boot():
    from vunit import VirtualUnit

    with VirtualUnit() as u:
        put(u.assets, "kit", "old-kit", stale_packs()["v11"])
        put(u.assets, "style", "old-style", b'{"base":"x"}')
        booted = u.boot()
        assert booted["purged"]["items"] == 2 and booted["face"] == {"ok": True, "plain": True}, booted
        put(u.assets, "kit", "tab-classic", GOOD)
        booted = u.boot()
        assert booted["purged"]["items"] == 0 and booted["face"].get("ok") and not booted["face"].get("plain"), booted
        u.advance(8500)
        after = {k["kind"]: k["items"] for k in u.call("self.assets.list")["kinds"]}   # the unit's own tool answer
        assert [(i["name"], i["sha8"]) for i in after["kit"]] == [("tab-classic", hashlib.sha256(GOOD).hexdigest()[:8])]
        lit = u.count(40, 40, 280, 170)["lit"]
        assert lit > 4000, f"the face is not drawn ({lit} lit pixels in the eye band)"
