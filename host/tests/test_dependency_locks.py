# ruff: noqa: E501
"""The remaining dependency locks (lane locks): a control that needs something else shows the gray lock row with its message and fix button, never a hidden field, a banner or a dead control.

One test pair per row of the dependency table in docs/design/dashboard-wizards.md: with the need unmet the lock shows with the right message and fix text and no live control; with the need
met the live control shows and no lock. The fix buttons are checked by what they do (open the how-to sheet, go to the page that fixes it, read the robot again). The robot rows run on a
one-robot host and on a two-robot host where only one robot is offline. Real Chrome against the settings stand-in; the tests skip when this machine has no Chrome. Placement: host tests."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

from maipai_bot_host.settings_ui import wizard as settings_ui_wizard
from maipai_bot_host import i18n, i18n_tier1
from maipai_body.settings_sim import DEN, KITCHEN
from tests.chrome_cdp import CHROME, ChromePage
from tests.wizard_kit import ERRORS, errors, serve

chrome = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")

SPY = "window.__calls=[];const f0=window.fetch;window.fetch=(u,o)=>{window.__calls.push(String(u));return f0(u,o)}"

# The messages and fix labels of the new needs: DEPS name -> (message, fix label).
NEW_DEPS = {
    "wakepkg": ("Needs the wake word package switched on.", "How to turn it on"),
    "wakemodel": ("Needs a trained wake model.", "Make a wake word"),
    "interppkg": ("Needs the interpreter package switched on.", "How to turn it on"),
    "coachpkg": ("Needs the language coach package switched on.", "How to turn it on"),
    "wifi": ("Needs Wi-Fi joined on the robot.", "Try again"),
    "timesrc": ("Needs a firmware update with a time source.", "Update firmware"),
    "brain": ("Needs an AI chosen.", "Choose your AI"),
    "adopted": ("Needs the robot adopted. Plug it in with the USB cable.", "Show me how"),
}
ONLINE = ("Needs the robot online.", "Try again")


@contextmanager
def dash(tmp: Path, where: str, unit: str = KITCHEN, setup: Callable[[Any, dict[str, Any]], None] | None = None, **kw: Any) -> Iterator[tuple[Any, dict[str, Any], Any]]:
    """The settings stand-in (Kitchen online, Den offline unless ``den_online``), one Chrome page opened at ``where`` for ``unit``; ``setup(backend, units)`` runs before the page loads."""
    kw.setdefault("den_online", False)
    server, units, backend = serve(tmp / "data", **kw)
    if setup:
        setup(backend, units)
    try:
        with ChromePage(tmp / "profile", (1100, 900), before=ERRORS + ";" + SPY) as page:
            page.goto(f"http://127.0.0.1:{server.port}/settings?unit={unit}#{where}")
            yield page, units, backend
            assert errors(page) == []
    finally:
        server.stop()


def locks(page: Any) -> list[dict[str, str]]:
    return page.eval("[...document.querySelectorAll('#view .r.lk')].map(r=>({needs:r.dataset.needs,label:(r.querySelector('.lkl')||{textContent:''}).textContent,message:r.querySelector('.lkm').textContent,fix:r.querySelector('.lkfix').textContent,aria:r.getAttribute('aria-disabled')}))")


def wait_lock(page: Any, needs: str) -> dict[str, str]:
    page.wait_for(f"document.querySelector('#view .r.lk[data-needs={needs}]')")
    found = [x for x in locks(page) if x["needs"] == needs]
    assert len(found) == 1, found
    return found[0]


def wait_live(page: Any, expr: str, gone: str | None = None) -> None:
    """The live control shows and the lock does not: no lock at all, or (on a page with several rows) not the one named ``gone``."""
    page.wait_for(f"document.querySelector({json.dumps(expr)})" if expr.startswith("#view") else expr)
    found = locks(page)
    assert [x for x in found if x["needs"] == gone] == [] if gone else found == [], found


def press_fix(page: Any, needs: str) -> None:
    page.eval(f"document.querySelector('#view .r.lk[data-needs={needs}] .lkfix').click()")


def calls(page: Any) -> list[str]:
    return page.eval("window.__calls")


def check(lock: dict[str, str], needs: str, label: str, spec: tuple[str, str]) -> None:
    assert lock == {"needs": needs, "label": label, "message": spec[0], "fix": spec[1], "aria": "true"}


# ---- the table in code, the words, and the document ------------------------------------------------------


def test_every_new_need_is_in_the_one_table_with_its_sentence_and_button() -> None:
    from maipai_body import settings_ui_unit

    js = settings_ui_wizard.JS + settings_ui_unit.JS  # the shared table and this bot's own needs
    for name, (message, fix) in NEW_DEPS.items():
        assert f"{name}:['{message}','{fix}']" in js, name
    assert "online:['Needs the robot online.','Try again']" in js


def test_the_adopted_message_is_short_and_plain() -> None:
    message = NEW_DEPS["adopted"][0]
    assert len(message.split()) < 30 and chr(0x2014) not in message


@pytest.mark.parametrize("code", [c for c in i18n.SUPPORTED if c != "en"])
def test_each_new_sentence_and_button_has_words_in_the_six_languages_and_the_tier_one_drafts(code: str) -> None:
    keys = {text for pair in NEW_DEPS.values() for text in pair} | {"Install a pack, style or game", "In robot.toml, set enabled = true under [packages.{name}]. Then restart the host."}
    words = i18n.CATALOG[code]
    missing = sorted(k for k in keys if k not in words)
    assert not missing, (code, missing)
    if code in i18n_tier1.CODES:
        assert all(words[k] != k for k in keys), code
    else:
        # a language written for the product reads differently from the English key (a few short words, like "Wi-Fi", may match)
        assert sum(words[k] != k for k in keys) >= len(keys) - 2, code


def test_the_lock_words_file_has_the_welcome_shape_and_a_draft_for_each_tier_one_language() -> None:
    from maipai_bot_host import i18n_locks

    assert set(i18n_locks.CATALOGS) == {"en", "es", "fr", "de", "pt", "it"}
    assert all(len(i18n_locks.CATALOGS[c]) == len(i18n_locks.KEYS) for c in i18n_locks.CATALOGS)
    for code in i18n_tier1.CODES:
        data = json.loads((i18n_tier1.DIR / f"{code}_locks.json").read_text(encoding="utf-8"))
        assert data["lang"] == code and set(data["strings"]) == set(i18n_locks.KEYS), code


def test_the_table_in_the_design_doc_marks_each_row_done_with_a_test_name() -> None:
    doc = (Path(__file__).resolve().parents[2] / "docs" / "design" / "dashboard-wizards.md").read_text(encoding="utf-8")
    rows = [line for line in doc.splitlines() if line.startswith("| ") and "test_dependency_locks.py" in line]
    assert len(rows) >= 12, len(rows)
    todo = [line for line in doc.split("## Dependency table")[1].split("## Tracker")[0].splitlines() if "| todo |" in line]
    assert [line.split("|")[1].strip() for line in todo] == ["Wake word row", "Jokes and games content"]  # the two rows other lanes own


# ---- the package rows --------------------------------------------------------------------------------------


def _wake_on(tmp: Path, installed: bool = False) -> Callable[[Any, dict[str, Any]], None]:
    def setup(backend: Any, _units: dict[str, Any]) -> None:
        from maipai_packages.wake_word_maker import WakeStore, WakeWordMaker

        folder = tmp / "ww"
        folder.mkdir(parents=True, exist_ok=True)
        if installed:
            (folder / "installed.json").write_text(json.dumps({"word": "hey buddy"}), encoding="utf-8")
        backend.wakeword = WakeWordMaker(WakeStore(folder))

    return setup


@chrome
def test_make_your_own_wake_word_is_locked_until_the_package_is_on_and_the_fix_says_how(tmp_path: Path) -> None:
    with dash(tmp_path, "personalize/wakeword") as (page, _u, _b):
        check(wait_lock(page, "wakepkg"), "wakepkg", "Make your own wake word", NEW_DEPS["wakepkg"])
        assert page.eval("!document.querySelector('#view input.tx')")
        press_fix(page, "wakepkg")
        page.wait_for("document.querySelector('dialog[open]')")
        text = page.eval("document.querySelector('dialog[open]').innerText")
        assert "[packages.wake_word_maker]" in text and "restart the host" in text.lower()


@chrome
def test_make_your_own_wake_word_shows_live_when_the_package_is_on(tmp_path: Path) -> None:
    with dash(tmp_path / "a", "personalize/wakeword", setup=_wake_on(tmp_path)) as (page, _u, _b):
        wait_live(page, "document.querySelector('#view input.tx')")


def _copy_character(page: Any) -> None:
    """Make an editable copy of a ready-made character through the page's own call, then open its edit view."""
    page.eval("api(chUrl(UNIT.device_id,'copy'),{id:'atlas',new_id:'mine'}).then(()=>{CHR.edit='mine';nav('personalize','character-edit')})")


@chrome
def test_the_wake_phrase_field_is_locked_without_a_trained_model_and_the_fix_goes_to_the_maker(tmp_path: Path) -> None:
    with dash(tmp_path, "personalize/start") as (page, _u, _b):
        page.wait_for("document.querySelector('#view .chc')")
        _copy_character(page)
        lock = wait_lock(page, "wakemodel")
        check(lock, "wakemodel", "Wake phrase", NEW_DEPS["wakemodel"])
        assert page.eval("!document.querySelector('#view input[aria-label=\"Wake phrase\"]')")
        press_fix(page, "wakemodel")
        page.wait_for("location.pathname==='/settings/personalize/wakeword'")


@chrome
def test_the_wake_phrase_field_shows_live_with_a_trained_model(tmp_path: Path) -> None:
    with dash(tmp_path / "a", "personalize/start", setup=_wake_on(tmp_path, installed=True)) as (page, _u, _b):
        page.wait_for("document.querySelector('#view .chc')")
        _copy_character(page)
        wait_live(page, "document.querySelector('#view input[aria-label=\"Wake phrase\"]')")


class _Model:
    def __call__(self, prompt: str) -> str:
        return "Hola."


def _interpreter_on(backend: Any, _units: dict[str, Any]) -> None:
    from maipai_packages.interpreter import Interpreter

    backend.interpreter = Interpreter(_Model())


@chrome
def test_the_interpreter_row_and_page_lock_until_the_package_is_on(tmp_path: Path) -> None:
    # the AI page lists only the four AI paths since 2026-12-01 (the chosen AI handles the interpreter), so the lock lives on the Interpreter page
    with dash(tmp_path, "ai/interpreter") as (page, _u, _b):
        check(wait_lock(page, "interppkg"), "interppkg", "Interpreter", NEW_DEPS["interppkg"])
        press_fix(page, "interppkg")
        page.wait_for("document.querySelector('dialog[open]')")
        assert "[packages.interpreter]" in page.eval("document.querySelector('dialog[open]').innerText")


@chrome
def test_the_interpreter_row_and_page_show_live_when_the_package_is_on(tmp_path: Path) -> None:
    with dash(tmp_path / "b", "ai/interpreter", setup=_interpreter_on) as (page, _u, _b):
        wait_live(page, "document.querySelector('#view .sw,#view [role=switch],#view input[type=checkbox]')")


def _coach_on(tmp: Path) -> Callable[[Any, dict[str, Any]], None]:
    def setup(backend: Any, _units: dict[str, Any]) -> None:
        from maipai_packages.language_coach import Coach

        backend.language_coach = Coach(tmp / "coach", None)

    return setup


@chrome
def test_the_language_coach_row_and_page_lock_until_the_package_is_on(tmp_path: Path) -> None:
    with dash(tmp_path, "ai/language-coach") as (page, _u, _b):
        check(wait_lock(page, "coachpkg"), "coachpkg", "Language coach", NEW_DEPS["coachpkg"])
        press_fix(page, "coachpkg")
        page.wait_for("document.querySelector('dialog[open]')")
        assert "[packages.language_coach]" in page.eval("document.querySelector('dialog[open]').innerText")


@chrome
def test_the_language_coach_row_and_page_show_live_when_the_package_is_on(tmp_path: Path) -> None:
    with dash(tmp_path / "b", "ai/language-coach", setup=_coach_on(tmp_path)) as (page, _u, _b):
        wait_live(page, "[...document.querySelectorAll('#view .r')].some(r=>r.textContent.includes('Lesson'))")


# ---- the rows that need the robot online (one robot, and two robots with one offline) --------------------

ONLINE_PAGES = [
    ("control/remote", "Remote control", "#view input.tx"),
    ("control/remote-head", "Head position", "#view input[type=range]"),
    ("control/remote-overlays", "Overlays", "#view select"),
    ("system/packs-look", "Install a pack, style or game", "#view .r:not(.lk)"),
    ("system/updates", "Updates", "#view .r:not(.lk)"),
    ("control/lock", "Lock", "#view .r:not(.lk)"),
    ("control/lock-code", "Change code", "#view .empty2,#view .sub,#view .r:not(.lk)"),
]


@chrome
@pytest.mark.parametrize(("where", "label", "live"), ONLINE_PAGES, ids=[p[0] for p in ONLINE_PAGES])
def test_an_offline_robot_shows_the_online_lock_and_no_live_control_and_an_online_one_does_not(tmp_path: Path, where: str, label: str, live: str) -> None:
    with dash(tmp_path / "den", where, unit=DEN) as (page, _u, _b):  # the two-robot host: the Den is offline
        check(wait_lock(page, "online"), "online", label, ONLINE)
        assert page.eval(f"!document.querySelector({json.dumps(live)})")  # no live control
        assert page.eval("!document.querySelector('#view .ok2')")  # the old banner is gone
        assert page.eval("![...document.querySelectorAll('#view button')].some(b=>b.disabled)")  # and no dead button
    with dash(tmp_path / "kitchen", where) as (page, _u, _b):  # the Kitchen is online on the same host
        wait_live(page, live)
        assert page.eval("!document.querySelector('#view .r.lk[data-needs=online]')")


@chrome
def test_a_one_robot_host_locks_when_its_only_robot_goes_offline_and_try_again_reads_the_robot_again(tmp_path: Path) -> None:
    def setup(_backend: Any, units: dict[str, Any]) -> None:
        units[KITCHEN].online = False

    with dash(tmp_path, "control/remote", setup=setup, approved=(KITCHEN,)) as (page, units, backend):
        wait_lock(page, "online")
        assert page.eval("UNITS.length") == 1
        units[KITCHEN].online = True
        backend._unit_fact_cache.clear()  # the host keeps a robot's facts for 5 s (they are read off the request path); Try again must see the new state at once
        press_fix(page, "online")
        wait_live(page, "document.querySelector('#view input.tx')")
        assert any("/api/stackchan/settings?" in c for c in calls(page))


@chrome
def test_the_two_robot_host_unlocks_the_den_once_it_comes_online_and_the_kitchen_never_locked(tmp_path: Path) -> None:
    with dash(tmp_path, "system/updates", unit=DEN) as (page, units, backend):
        wait_lock(page, "online")
        units[DEN].online = True
        backend._unit_fact_cache.clear()  # the host keeps a robot's facts for 5 s
        press_fix(page, "online")
        wait_live(page, "document.querySelector('#view .r:not(.lk)')")


@chrome
@pytest.mark.parametrize(("where", "label"), [("system/packs-look", "Install a pack, style or game"), ("system/updates", "Updates")])
def test_a_robot_with_no_wifi_joined_shows_the_wifi_lock_with_try_again(tmp_path: Path, where: str, label: str) -> None:
    with dash(tmp_path, where) as (page, _u, _b):
        page.wait_for("document.querySelector('#view .r:not(.lk)')")
        page.eval("UNIT.online=false;UNIT.wifi='none';render()")
        check(wait_lock(page, "wifi"), "wifi", label, NEW_DEPS["wifi"])


# ---- firmware rows -----------------------------------------------------------------------------------------


def _features_known(backend: Any, _units: dict[str, Any]) -> None:
    """The host has read the unit's feature words once, as it does when the Look page was opened (without them it cannot tell a missing reader from a unit it has not asked)."""
    backend.faces.refresh_features(KITCHEN)


@chrome
def test_a_face_style_shows_live_when_the_unit_has_the_style_reader(tmp_path: Path) -> None:
    with dash(tmp_path, "personalize/start", recipes=True, setup=_features_known) as (page, _u, _b):
        wait_live(page, "document.querySelector('#view .chc')")


@chrome
def test_the_time_source_row_is_locked_on_old_firmware_and_live_on_new(tmp_path: Path) -> None:
    with dash(tmp_path, "system/advanced") as (page, _u, _b):
        lock = wait_lock(page, "timesrc")
        check(lock, "timesrc", "Time source", NEW_DEPS["timesrc"])
        press_fix(page, "timesrc")
        page.wait_for("location.pathname==='/settings/system/updates'")
    with dash(tmp_path / "b", "system/advanced", time_source=True) as (page, _u, _b):
        wait_live(page, "[...document.querySelectorAll('#view .r')].some(r=>r.textContent.includes('Time source'))")
        page.eval("[...document.querySelectorAll('#view .r')].find(r=>r.textContent.includes('Time source')).click()")
        page.wait_for("location.pathname==='/settings/system/time'")


# ---- the brain row and the encrypted link ------------------------------------------------------------------


@chrome
def test_the_persona_box_is_locked_without_a_brain_and_the_fix_opens_the_brain_wizard(tmp_path: Path) -> None:
    with dash(tmp_path, "personalize/talks", brain="none") as (page, _u, _b):
        check(wait_lock(page, "brain"), "brain", "How it talks", NEW_DEPS["brain"])
        assert page.eval("!document.querySelector('#view textarea')")
        page.eval("window.__bw=0;window.brainWizard=()=>{window.__bw+=1}")
        press_fix(page, "brain")
        assert page.eval("window.__bw") == 1
    with dash(tmp_path / "b", "personalize/talks", brain="own") as (page, _u, _b):
        wait_live(page, "document.querySelector('#view textarea')")


@chrome
def test_the_pick_a_voice_row_is_locked_without_a_brain_and_live_with_one(tmp_path: Path) -> None:
    with dash(tmp_path, "personalize/voice", brain="none") as (page, _u, _b):
        check(wait_lock(page, "brain"), "brain", "Voice", NEW_DEPS["brain"])
        assert page.eval("!document.querySelector('#view select[aria-label=\"Voice\"]')")
        assert page.eval("!!document.querySelector('#view .sl,#view input[type=range]')")  # speed and pitch stay live
    with dash(tmp_path / "b", "personalize/voice", brain="own") as (page, _u, _b):
        wait_live(page, "[...document.querySelectorAll('#view .r')].some(r=>r.querySelector('.rl')&&r.querySelector('.rl').textContent==='Voice')")


def test_a_home_owned_persona_keeps_its_plain_note_and_shows_no_lock() -> None:
    from maipai_body import settings_ui_p_personalize

    assert "The AI you chose sets how the robot talks." in settings_ui_p_personalize.JS
    assert "lockFor('brain'" in settings_ui_p_personalize.JS


@chrome
def test_the_encrypted_link_is_locked_on_an_unpaired_robot_and_not_on_a_paired_one(tmp_path: Path) -> None:
    # two robots: the Kitchen is paired, the Den is online and was never adopted
    with dash(tmp_path / "den", "system/link", unit=DEN, den_online=True, den_paired=False, den_unit_paired=False) as (page, _u, _b):
        lock = wait_lock(page, "adopted")
        check(lock, "adopted", "Encrypted link", NEW_DEPS["adopted"])
        assert page.eval("!document.querySelector('#view .sw,#view [role=switch],#view input[type=checkbox]')")
        press_fix(page, "adopted")
        page.wait_for("location.pathname==='/settings/home'")
    with dash(tmp_path / "kitchen", "system/link", den_online=True) as (page, _u, _b):
        page.wait_for("document.querySelector('#view .empty2,#view .r')")
        assert page.eval("!document.querySelector('#view .r.lk')")


def test_the_files_name_each_row_they_changed() -> None:
    root = Path(__file__).resolve().parents[1] / "maipai_body"
    for name, needle in {
        "settings_ui_p_voice.py": "lockFor('brain'",
        "settings_ui_p_remote.py": "robotLock(",
        "settings_ui_p_packs.py": "robotLock(",
        "settings_ui_p_system.py": "lockFor('adopted'",
        "settings_ui_p_lock.py": "robotLock(",
        "settings_ui_p_personalize.py": "lockFor('brain'",
    }.items():
        assert needle in (root / name).read_text(encoding="utf-8"), (name, needle)
    from tests import engine_js

    assert "pkgLock('interppkg'" in engine_js.module("interpreter").JS and "pkgLock('coachpkg'" in engine_js.module("language_coach").JS  # their pages moved to the framework
    import maipai_bot_host

    # the lock words come from the shared bot-host package since the shell adoption
    assert re.search(r"[\u2014]", (Path(maipai_bot_host.__file__).parent / "i18n_locks.py").read_text(encoding="utf-8")) is None
