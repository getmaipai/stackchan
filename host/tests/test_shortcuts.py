# ruff: noqa: E501
"""The Shortcuts page, host side (firmware patch SC01): the rules, the push, the gray buttons, the press dispatch and the stand-in units."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from maipai_body import shortcuts, swipe_pages
from maipai_bot_host import i18n
from maipai_body.bodies.stackchan.companion import DeviceEvent, StackChanCompanion
from maipai_body.settings_sim import KITCHEN, build
from maipai_packages.home_assistant.shortcut import ShortcutToggle

GET = "/api/stackchan/unit/{}/{}"


class Bad(ValueError):
    pass


def get(backend, unit, what, lang="en"):
    status, _, body = backend.route_get(GET.format(unit, what), lang, True)
    return status, json.loads(body)


def post(backend, unit, what, body, lang="en"):
    return backend.route_post(GET.format(unit, what), {"lang": lang, **body}, True)


def button(i=1, **over):
    return {"id": f"b{i}", "label": f"Btn {i}", "color": "#2a6fd6", "icon": "none", "action": {"kind": "game", "game": "memory"}, **over}


@pytest.fixture
def new(tmp_path: Path):
    backend, units = build(tmp_path, next_unit=True)
    service = backend.polish.shortcuts
    service._spawn = lambda job: job()  # run an action at once, never in a thread
    clock = SimpleNamespace(now=100.0)
    service._clock = lambda: clock.now
    service.clock = clock
    return backend, units, service


@pytest.fixture
def old(tmp_path: Path):
    return build(tmp_path)


# ---- the rules ----------------------------------------------------------------------------------------


def test_the_defaults_are_four_empty_buttons():
    assert shortcuts.clean({}, None, Bad) == {"n": 4, "buttons": []}


@pytest.mark.parametrize(
    ("values", "text"),
    [
        ({"n": 5}, "4 or 6"),
        ({"n": True}, "4 or 6"),
        ({"n": 0}, "4 or 6"),
        ({"buttons": "x"}, "must be a list"),
        ({"buttons": [button(i) for i in range(1, 6)]}, "more buttons"),
        ({"buttons": ["x"]}, "object"),
        ({"buttons": [button(label="")]}, "1 to 12"),
        ({"buttons": [button(label="é")]}, "1 to 12"),  # nothing plain is left of it
        ({"buttons": [button(id="Has Space")]}, "button id"),
        ({"buttons": [button(id="a" * 17)]}, "button id"),
        ({"buttons": [button(1), button(2, id="b1")]}, "share one id"),
        ({"buttons": [button(color="red")]}, "#2a6fd6"),
        ({"buttons": [button(icon="star")]}, "button icon"),
        ({"buttons": [button(action={"kind": "reboot"})]}, "button action"),
        ({"buttons": [button(action="game")]}, "button action"),
        ({"buttons": [button(action={"kind": "game", "game": "chess"})]}, "game"),
        ({"buttons": [button(action={"kind": "ha_toggle", "entity": "lock.front_door"})]}, "light.kitchen"),
        ({"buttons": [button(action={"kind": "ha_toggle", "entity": "light.a;b"})]}, "light.kitchen"),
        ({"buttons": [button(action={"kind": "dance", "name": "moonwalk"})]}, "dance"),
    ],
)
def test_every_rule_refuses_with_a_plain_sentence_that_says_what_to_do(values, text):
    with pytest.raises(Bad) as err:
        shortcuts.clean(values, None, Bad)
    assert text in str(err.value) and str(err.value).endswith(".")


def test_a_good_layout_is_cleaned_ids_are_made_and_six_fit():
    out = shortcuts.clean(
        {
            "n": 6,
            "buttons": [
                {"label": "  Lights  ", "color": "#E0A030", "icon": "lamp", "action": {"kind": "ha_toggle", "entity": "Light.Kitchen"}},
                {"id": "dance-1", "label": "Dance", "action": {"kind": "dance", "name": "sway"}},
                {"label": "Memory game xyz", "action": {"kind": "game", "game": "color memory"}},
                {"label": "Nothing yet"},
            ],
        },
        None,
        Bad,
    )
    ids = [b["id"] for b in out["buttons"]]
    assert out["n"] == 6 and ids == ["b1", "dance-1", "b3", "b4"]
    first, second, third, fourth = out["buttons"]
    assert first["label"] == "Lights" and first["color"] == "#e0a030" and first["action"] == {"kind": "ha_toggle", "entity": "light.kitchen"}
    assert second["color"] == shortcuts.DEFAULT_COLOR and second["icon"] == "none"
    assert third["label"] == "Memory game" and third["action"] == {"kind": "game", "game": "memory"}  # twelve plain characters, the alias names the game
    assert fourth["action"] is None
    assert shortcuts.clean({"n": 4}, out, Bad)["buttons"] == out["buttons"]  # a partial choice keeps the rest


def test_a_smaller_page_than_the_buttons_it_must_hold_is_refused():
    six = shortcuts.clean({"n": 6, "buttons": [button(i) for i in range(1, 6)]}, None, Bad)
    with pytest.raises(Bad, match="more buttons"):
        shortcuts.clean({"n": 4}, six, Bad)


def test_the_wire_shape_has_no_action_and_gray_flags():
    values = shortcuts.clean({"n": 4, "buttons": [button(1), button(2, action=None), button(3, action={"kind": "ha_toggle", "entity": "light.a"})]}, None, Bad)
    out = shortcuts.wire(values, lambda a: a["kind"] == "game")
    assert out["n"] == 4 and [b["on"] for b in out["buttons"]] == [1, 0, 0]
    assert set(out["buttons"][0]) == {"id", "label", "color", "icon", "on"}
    assert all(len(b["id"]) <= 16 and len(b["label"]) <= 12 for b in out["buttons"])


# ---- the pages table and the migration ------------------------------------------------------------------


def test_the_shortcuts_page_replaces_the_games_page_in_the_table_and_a_saved_games_page_moves_over():
    table = swipe_pages.table()
    assert table["pages"] == ["clock", "timers", "shortcuts", "actions", "frame", "tiles"]
    assert table["defaults"]["right"] == ["shortcuts"] and "games" in table["sheet"]
    assert swipe_pages.PAGES == tuple(table["pages"])
    assert swipe_pages.clean({}, {"left": ["clock"], "right": ["games"]}, Bad)["right"] == ["shortcuts"]


def test_every_host_game_is_a_shortcut_choice_and_the_firmware_wall_pack():
    from maipai_body.bodies.stackchan import games
    from test_stackchan_games import COMPILER, GAMES_DIR

    assert {row["id"] for row in shortcuts.table()["games"]} == set(games.IDS)
    firmware_ids = {COMPILER.info(path.read_bytes())["id"] for path in GAMES_DIR.glob("*.mpk")}
    assert set(games.IDS) <= firmware_ids
    root = Path(__file__).resolve().parents[2]
    game_patch = (root / "firmware/patches/SF91-installed-game-packs-join-the-games.patch").read_text()
    wall_patch = (root / "firmware/patches/NX08-wall-tiles-with-pictures-colors-and-big-titles.patch").read_text()
    assert "kBuiltIns   = 7" in game_patch and "askorb" in game_patch
    assert "game_id(int i) override { return maipai_games_id(i); }" in wall_patch
    cards = (root / "firmware/patches/UX35-games-pager-cards.patch").read_text()
    assert '"askorb"' in cards


# ---- the push --------------------------------------------------------------------------------------------


def test_a_unit_without_the_tool_keeps_the_choice_and_says_it_is_coming(old):
    backend, units = old
    status, view = get(backend, KITCHEN, "shortcuts")
    assert status == 200 and view["unit_ready"] is False and view["reachable"] is True
    status, out = post(backend, KITCHEN, "shortcuts", {"n": 4, "buttons": [button(1)]}, "es")
    assert status == 200 and out["pushed"] is False and out["pending"] is True and "próxima actualización" in out["message"]
    assert get(backend, KITCHEN, "shortcuts")[1]["values"]["buttons"][0]["label"] == "Btn 1"
    assert not [c for c in units[KITCHEN].calls if c[0] == "self.shortcuts.set" and c[1]["n"]]  # only the empty probe went out


def test_a_ready_unit_gets_the_layout_with_gray_buttons_and_again_on_connect(new):
    backend, units, service = new
    status, out = post(backend, KITCHEN, "shortcuts", {"n": 6, "buttons": [button(1), button(2, action=None), button(3, action={"kind": "ha_toggle", "entity": "light.den"}), button(4, action={"kind": "dance", "name": "sway"})]})
    assert status == 200 and out["pushed"] is True
    held = units[KITCHEN].shortcuts
    assert held["n"] == 6 and [b["on"] for b in held["buttons"]] == [1, 0, 0, 1]  # no action, Home Assistant off
    assert all("action" not in b for b in held["buttons"])
    assert units[KITCHEN].handle("self.pages.status", {})["shortcuts"] == 4
    units[KITCHEN].shortcuts = {"n": 0, "buttons": []}  # the unit lost it (a restart): the host sends it again on connect
    backend.polish.on_connect(KITCHEN)
    assert units[KITCHEN].shortcuts["n"] == 6


def test_with_home_assistant_on_the_toggle_button_is_pushed_on(new):
    backend, units, service = new
    service.ha_enabled, service.ha_toggle = (lambda: True), (lambda entity: "toggled")
    post(backend, KITCHEN, "shortcuts", {"buttons": [button(1, action={"kind": "ha_toggle", "entity": "light.den"})]})
    assert units[KITCHEN].shortcuts["buttons"][0]["on"] == 1
    assert get(backend, KITCHEN, "shortcuts")[1]["ha_enabled"] is True


def test_a_game_the_unit_does_not_hold_is_grayed(new):
    backend, units, service = new
    post(backend, KITCHEN, "shortcuts", {"buttons": [button(1, action={"kind": "game", "game": "memory"})]})
    assert units[KITCHEN].shortcuts["buttons"][0]["on"] == 1
    original = units[KITCHEN].handle

    def without_memory(name, args):
        reply = original(name, args)
        if name == "self.game.list":
            reply["games"] = [g for g in reply["games"] if g["id"] != "memory"]
        return reply

    units[KITCHEN].handle = without_memory
    post(backend, KITCHEN, "shortcuts", {})
    assert units[KITCHEN].shortcuts["buttons"][0]["on"] == 0


def test_a_bad_layout_is_a_400_and_sends_nothing(new):
    backend, units, service = new
    status, out = post(backend, KITCHEN, "shortcuts", {"n": 5})
    assert status == 400 and "4 or 6" in out["error"]
    assert not [c for c in units[KITCHEN].calls if c[0] == "self.shortcuts.set" and c[1]["n"]]


# ---- a press -----------------------------------------------------------------------------------------------


def press(units, shortcut_id):
    return units[KITCHEN].press_shortcut(shortcut_id)


def test_a_press_starts_the_game_and_an_unknown_id_does_nothing(new):
    backend, units, service = new
    post(backend, KITCHEN, "shortcuts", {"buttons": [button(1, action={"kind": "game", "game": "memory"})]})
    assert service.press(KITCHEN, "b1") is True
    assert ("self.game.start", {"name": "memory"}) in units[KITCHEN].actions
    before = len(units[KITCHEN].actions)
    for bad in ("nope", "", None, 7, "B1", "x" * 40, "a b"):
        assert service.press(KITCHEN, bad) is False
    assert service.press("", "b1") is False
    assert len(units[KITCHEN].actions) == before


def test_a_press_toggles_home_assistant_with_the_entity_of_the_button(new):
    backend, units, service = new
    seen = []
    service.ha_enabled, service.ha_toggle = (lambda: True), (lambda entity: seen.append(entity) or "toggled")
    post(backend, KITCHEN, "shortcuts", {"buttons": [button(1, action={"kind": "ha_toggle", "entity": "light.den"})]})
    assert service.press(KITCHEN, "b1") is True and seen == ["light.den"]


def test_a_button_whose_action_is_unavailable_or_missing_does_nothing(new):
    backend, units, service = new
    seen = []
    service.ha_toggle = lambda entity: seen.append(entity)  # the package is off: ha_enabled stays False
    post(backend, KITCHEN, "shortcuts", {"buttons": [button(1, action={"kind": "ha_toggle", "entity": "light.den"}), button(2, action=None)]})
    assert service.press(KITCHEN, "b1") is False and service.press(KITCHEN, "b2") is False and seen == []


def test_the_same_id_is_one_press_per_300_ms_and_each_id_has_its_own_clock(new):
    backend, units, service = new
    post(backend, KITCHEN, "shortcuts", {"buttons": [button(1, action={"kind": "dance", "name": "sway"}), button(2, action={"kind": "dance", "name": "bow"})]})
    dances = lambda: [a for a in units[KITCHEN].actions if a[0] == "self.robot.dance"]  # noqa: E731
    assert service.press(KITCHEN, "b1") is True
    service.clock.now += 0.1
    assert service.press(KITCHEN, "b1") is False and service.press(KITCHEN, "b2") is True
    service.clock.now += 0.25  # 0.35 s after the first press
    assert service.press(KITCHEN, "b1") is True
    assert [a[1]["name"] for a in dances()] == ["sway", "bow", "sway"]


def test_a_unit_that_reports_a_press_as_a_device_event_reaches_the_action(new):
    backend, units, service = new
    post(backend, KITCHEN, "shortcuts", {"buttons": [button(1, action={"kind": "dance", "name": "sway"})]})
    wire_event = press(units, "b1")
    assert wire_event == {"kind": "shortcut", "at_ms": 0, "id": "b1"}
    events = StackChanCompanion(lambda name, args: json.dumps([wire_event])).poll_events()
    assert events == [DeviceEvent("shortcut", 0, extra={"id": "b1"})]
    service.on_events(KITCHEN, events + [DeviceEvent("head_touch", 5)])
    assert [a[1]["name"] for a in units[KITCHEN].actions if a[0] == "self.robot.dance"] == ["sway"]


def test_the_stand_in_ignores_a_press_on_a_gray_button_and_an_unknown_id(new):
    backend, units, service = new
    post(backend, KITCHEN, "shortcuts", {"buttons": [button(1, action=None)]})
    assert press(units, "b1") == {} and press(units, "zz") == {} and units[KITCHEN].events == []


def test_a_failing_action_is_one_log_line_and_never_raises(new, caplog):
    backend, units, service = new
    service.ha_enabled = lambda: True

    def boom(entity):
        raise RuntimeError("the token is missing")

    service.ha_toggle = boom
    post(backend, KITCHEN, "shortcuts", {"buttons": [button(1, action={"kind": "ha_toggle", "entity": "light.den"})]})
    assert service.press(KITCHEN, "b1") is True
    assert "failed" in caplog.text and "light.den" not in caplog.text  # nothing personal in the log


# ---- the Home Assistant half -----------------------------------------------------------------------------------


def test_the_toggle_helper_follows_the_package_switch_and_posts_the_service_call():
    posts = []

    class Fake:
        def __init__(self, url, **kw):
            self.url, self.kw = url, kw

        def toggle(self, entity):
            posts.append((self.url, entity, self.kw["child_present"]()))
            return "toggled"

    ha = SimpleNamespace(enabled=False, url="https://ha.example.com", token_env="T", allow_plain_http=False)
    helper = ShortcutToggle(lambda: SimpleNamespace(packages=SimpleNamespace(home_assistant=ha)), lambda: False, client_factory=Fake)
    assert helper.enabled() is False
    with pytest.raises(RuntimeError, match="Home Assistant is off"):
        helper.toggle("light.den")
    ha.enabled = True
    assert helper.enabled() is True and helper.toggle("light.den") == "toggled"
    assert posts == [("https://ha.example.com", "light.den", False)]


def test_the_home_assistant_client_toggle_checks_the_name_and_a_child_and_posts_one_call(monkeypatch):
    from maipai_packages.home_assistant.client import HomeAssistant, HomeAssistantError

    calls = []

    class Session:
        def post(self, url, json=None, headers=None, timeout=None):
            calls.append((url, json))
            return SimpleNamespace(raise_for_status=lambda: None)

    monkeypatch.setenv("STACKCHAN_HA_TOKEN", "test-token")
    child = [False]
    ha = HomeAssistant("https://ha.example.com", session=Session(), child_present=lambda: child[0])
    assert ha.toggle("light.den") == "toggled"
    assert calls == [("https://ha.example.com/api/services/homeassistant/toggle", {"entity_id": "light.den"})]
    with pytest.raises(HomeAssistantError, match="looks like light.kitchen"):
        ha.toggle("lock.front_door")
    child[0] = True
    with pytest.raises(HomeAssistantError, match="child"):
        ha.toggle("light.den")
    assert len(calls) == 1


# ---- the page words and the settings key ---------------------------------------------------------------------


def test_every_shortcuts_word_the_script_uses_exists_in_english_and_spanish():
    import re

    from maipai_body import settings_ui_p_personalize
    from maipai_bot_host import i18n_pages

    used = set(re.findall(r"T\('(pg\.(?:sc|icon)\.[a-z._]+?)'", settings_ui_p_personalize.JS))
    used |= {f"pg.icon.{name}" for name in swipe_pages.ICONS} | {"pg.page.shortcuts"}
    for words in (i18n_pages.EN, i18n_pages.ES):
        assert not [k for k in used if k not in words]
    assert i18n_pages.ES["pg.sc.title"] != i18n_pages.EN["pg.sc.title"]
    assert i18n.CATALOG["es"]["settings.ui.pg.sc.title"] == "Atajos"


def test_the_choice_is_saved_in_the_unit_settings_by_the_same_rules(new):
    backend, units, service = new
    post(backend, KITCHEN, "shortcuts", {"n": 6, "buttons": [button(1)]})
    saved = backend.store.get(KITCHEN)["shortcuts"]
    assert saved["n"] == 6 and saved["buttons"][0]["action"] == {"kind": "game", "game": "memory"}


# ---- the host's own touch poll hands a press over ----------------------------------------------------------


def test_the_behaviors_event_poll_hands_a_press_to_the_hook_and_never_treats_it_as_a_touch():
    from maipai_body.app import StackChanBehavior
    from maipai_body.bodies.stackchan.adapter import StackChanRobotAdapter
    from maipai_body.bodies.stackchan.fake import FakeStackChanDeviceClient

    pressed, touched = [], []
    behavior = StackChanBehavior(StackChanRobotAdapter(FakeStackChanDeviceClient()).robot)
    try:
        queue = [[], [{"kind": "shortcut", "at_ms": 5, "id": "b2"}]]
        behavior.event_poll = StackChanCompanion(lambda name, args: json.dumps(queue.pop(0) if queue else [])).poll_events
        behavior.on_shortcut = pressed.append
        behavior.reaction = lambda events: touched.extend(events)
        behavior.wake_on_touch(0.0)  # the first look after a pause only empties the unit's queue
        behavior.wake_on_touch(5.0)
        assert pressed == [{"id": "b2"}] and not [e for e in touched if e.kind == "shortcut"]
    finally:
        behavior.close()


def test_a_press_in_the_first_look_after_a_pause_is_old_news():
    from maipai_body.app import StackChanBehavior
    from maipai_body.bodies.stackchan.adapter import StackChanRobotAdapter
    from maipai_body.bodies.stackchan.fake import FakeStackChanDeviceClient

    pressed = []
    behavior = StackChanBehavior(StackChanRobotAdapter(FakeStackChanDeviceClient()).robot)
    try:
        behavior.event_poll = StackChanCompanion(lambda name, args: json.dumps([{"kind": "shortcut", "at_ms": 1, "id": "b1"}])).poll_events
        behavior.on_shortcut = pressed.append
        behavior.wake_on_touch(0.0)
        assert pressed == []
    finally:
        behavior.close()
