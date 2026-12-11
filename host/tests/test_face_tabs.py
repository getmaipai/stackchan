import json

from maipai_body import kit_faces


def test_data_file_lists_unique_tabs_with_packs():
    tabs = kit_faces.tab_list()
    assert tabs[0]["id"] == "classic"
    ids = [t["id"] for t in tabs]
    assert len(ids) == len(set(ids))
    assert all(t["pack"] and t["label"] for t in tabs)
    seen = [f for t in tabs for f in t["faces"]]
    assert len(seen) == len(set(seen)), "a face is listed in two tabs"


def test_unlisted_face_is_in_first_tab():
    assert kit_faces.tab_of("atlas") == "classic"


def test_listed_face_goes_to_its_tab(tmp_path):
    path = tmp_path / "t.json"
    path.write_text(json.dumps({"tabs": [{"id": "a", "label": "A", "pack": "a", "faces": []}, {"id": "b", "label": "B", "pack": "b", "faces": ["x"]}]}))
    tabs = kit_faces.tab_list(path)
    assert kit_faces.tab_of("x", tabs) == "b"
    assert kit_faces.tab_of("y", tabs) == "a"


def test_page_gets_only_tabs_that_hold_faces():
    items = kit_faces.faces()
    tabs = kit_faces.tabs_for_page(items)
    listed = [t["id"] for t in kit_faces.tab_list() if t["faces"] or t["id"] == "classic"]
    assert [t["id"] for t in tabs] == listed and listed[0] == "classic"   # a tab shows only once its pack has faces
    assert all(item["tab"] in listed for item in items)
    assert all(sum(item["tab"] == t for item in items) == 12 for t in listed[1:])


def test_every_listed_face_exists_in_the_kit():
    names = {f["id"] for f in kit_faces.faces()}
    packs_future = {"animals"}
    for tab in kit_faces.tab_list():
        if tab["id"] in packs_future:
            continue
        assert set(tab["faces"]) <= names


# ---- packs per tab: which pack a face needs and when the host installs it ----
import pytest

from maipai_body import faces, kit_assets

TABS = [{"id": "classic", "label": "Classic", "pack": "classic", "faces": []}, {"id": "icons", "label": "Icons", "pack": "icons", "faces": ["gold-droid"]}]


def test_pack_of_follows_the_face_and_its_levels():
    assert kit_faces.pack_of("gold-droid", TABS) == "icons"
    assert kit_faces.pack_of("gold-droid-L2", TABS) == "icons"
    assert kit_faces.pack_of("atlas-L3", TABS) == "classic"
    assert kit_faces.tab_of("gold-droid-L1", TABS) == "icons"


def _installs(monkeypatch, held, facts=None):
    """Run install_face_if_needed against a robot that holds ``held``; returns the names that were installed."""
    sent = []
    monkeypatch.setattr(kit_assets, "held_face", lambda call, unit: held)
    monkeypatch.setattr(kit_assets, "unit_facts", lambda call, unit: {"kit_max_version": 15, **(facts or {})})
    monkeypatch.setattr(kit_assets, "_install_named", lambda call, unit, pack, name, key, store: sent.append((name, len(pack))))
    return sent


def test_a_different_face_held_installs_one_face_named_after_the_recipe(monkeypatch):
    sent = _installs(monkeypatch, "atlas-L3")
    assert kit_assets.install_face_if_needed(lambda *a: {}, "u", "gold-droid-L2") == ""
    assert [name for name, _ in sent] == ["face-gold-droid-L2"]


def test_the_same_face_held_installs_nothing(monkeypatch):
    sent = _installs(monkeypatch, "gold-droid-L2")
    kit_assets.install_face_if_needed(lambda *a: {}, "u", "gold-droid-L2")
    assert sent == []


def test_a_robot_with_no_kit_or_a_legacy_kit_gets_the_face(monkeypatch):
    for held in ("", "legacy"):
        sent = _installs(monkeypatch, held)
        kit_assets.install_face_if_needed(lambda *a: {}, "u", "bigeyes")
        assert [name for name, _ in sent] == ["face-bigeyes"]


def test_the_held_face_is_replaced_only_when_the_bundled_one_is_newer(monkeypatch):
    bundled = kit_assets.pack_version(kit_assets.face_slice("bigeyes"))
    sent = _installs(monkeypatch, "bigeyes", facts={"kit_version": bundled})
    kit_assets.install_face_if_needed(lambda *a: {}, "u", "bigeyes")
    assert sent == []
    sent = _installs(monkeypatch, "bigeyes", facts={"kit_version": bundled - 1})
    kit_assets.install_face_if_needed(lambda *a: {}, "u", "bigeyes")
    assert [name for name, _ in sent] == ["face-bigeyes"]


def test_a_robot_that_cannot_show_kit_faces_gets_nothing(monkeypatch):
    sent = _installs(monkeypatch, "")
    monkeypatch.setattr(kit_assets, "unit_facts", lambda call, unit: {})
    assert "cannot show kit faces" in kit_assets.install_face_if_needed(lambda *a: {}, "u", "bigeyes")
    assert sent == []


def test_held_face_reads_the_installed_name(monkeypatch):
    class T:
        def __init__(self, call):
            pass

        def items(self, unit):
            return [{"kind": "kit", "slot": 0, "name": "face-gold-droid-L2", "version": 14}]

    monkeypatch.setattr(kit_assets, "AssetTransport", T)
    assert kit_assets.held_face(lambda *a: {}, "u") == "gold-droid-L2"


def test_held_face_says_empty_for_no_kit_unknown_for_silence_and_legacy_for_an_old_name(monkeypatch):
    def make(items=None, error=None):
        class T:
            def __init__(self, call):
                pass

            def items(self, unit):
                if error:
                    raise error
                return items

        return T

    monkeypatch.setattr(kit_assets, "AssetTransport", make([{"kind": "look", "slot": 0, "name": "x", "version": 1}]))
    assert kit_assets.held_face(lambda *a: {}, "u") == ""
    monkeypatch.setattr(kit_assets, "AssetTransport", make(error=TimeoutError("no answer")))
    assert kit_assets.held_face(lambda *a: {}, "u") is None
    monkeypatch.setattr(kit_assets, "AssetTransport", make([{"kind": "kit", "slot": 0, "name": "tab-icons", "version": 14}]))
    assert kit_assets.held_face(lambda *a: {}, "u") == "legacy"


def test_pack_file_refuses_odd_names():
    with pytest.raises(kit_assets.KitError):
        kit_assets.pack_file("../x")


def _all_face_names():
    names = []
    for face in kit_faces.faces():
        names.append(face["id"])
        if face.get("kind") == "character":
            names += [f"{face['name']}-L{level}" for level in kit_faces.levels(face["name"])]
    return names


def test_every_face_slices_to_a_valid_one_face_kit_with_the_same_part_bytes():
    from maipai_body.kit_assets import MPK_ENTRY, MPK_HEADER

    checked = 0
    for name in _all_face_names():
        try:
            record = kit_faces.record(name)
        except kit_faces.KitFaceError:
            continue
        pack = kit_assets.pack_file(kit_faces.pack_of(name)).read_bytes()
        sliced = kit_assets.slice_pack(pack, list(record["ids"]))
        assert sliced[:4] == b"MPK2" and int.from_bytes(sliced[8:12], "little") == len(sliced) and len(sliced) < len(pack)
        assert len(f"face-{name}") <= 40, f"{name} is too long for an install name"
        def parts(blob):
            out = {}
            for i in range(blob[5]):
                e = blob[MPK_HEADER + i * MPK_ENTRY : MPK_HEADER + (i + 1) * MPK_ENTRY]
                out[(e[0], e[1])] = blob[int.from_bytes(e[2:4], "little") : int.from_bytes(e[2:4], "little") + int.from_bytes(e[4:6], "little")]
            return out
        original, kept = parts(pack), parts(sliced)
        assert kept and all(original[key] == body for key, body in kept.items())
        assert {(shelf, pid) for shelf, pid in enumerate(record["ids"][:13]) if pid} <= set(kept)
        assert sliced[6] == pack[6]
        checked += 1
    assert checked > 100


def test_a_face_the_pack_lacks_a_part_for_says_what_to_do():
    pack = kit_assets.pack_file("classic").read_bytes()
    with pytest.raises(kit_assets.KitError, match="Update the host"):
        kit_assets.slice_pack(pack, [250] + [0] * 13)


class _Service:
    _timeout = 1

    def __init__(self, recipe):
        self._recipe = recipe
        self.set_recipes = []

    def look(self, unit):
        return {"recipe": self._recipe}

    def set_recipe(self, unit, recipe):
        self.set_recipes.append(recipe)

    def _call(self, tool, args, device_id=None, timeout=None):
        return {}


def _restore(monkeypatch, held, recipe):
    monkeypatch.setattr(faces.kit_assets, "held_face", lambda call, unit: held)
    service = _Service(recipe)
    faces.restore_face_on_connect(service, "unit-1")
    return service


def test_reconnect_sends_nothing_when_the_robot_holds_the_recorded_face(monkeypatch):
    assert _restore(monkeypatch, "gold-droid-L2", "gold-droid-L2").set_recipes == []


def test_reconnect_sends_nothing_when_the_robot_did_not_answer(monkeypatch):
    assert _restore(monkeypatch, None, "gold-droid").set_recipes == []


def test_reconnect_puts_back_the_recorded_face_when_another_is_held(monkeypatch):
    assert _restore(monkeypatch, "atlas-L3", "gold-droid").set_recipes == ["gold-droid"]


def test_a_fresh_host_installs_the_default_face_on_a_robot_with_no_kit(monkeypatch):
    assert _restore(monkeypatch, "", "").set_recipes == [kit_faces.default_face()["id"]]
