"""Trademarked game names (owner rule 2026-11-19): the check fails on a banned name, the debt list only shrinks, the map is sound."""
import json, os, re, subprocess, sys, tempfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CHECK = os.path.join(ROOT, "scripts", "banned-names-check.py")
def run(*files, debt=False, noallow=False):
    a = [sys.executable, CHECK] + (["--debt"] if debt else []) + (["--no-allow"] if noallow else []) + list(files)
    return subprocess.run(a, cwd=ROOT, capture_output=True, text=True)
def test_a_banned_name_fails_and_a_plain_one_passes():
    with tempfile.TemporaryDirectory() as d:
        bad = os.path.join(d, "note.md"); open(bad, "w").write("We added a Battle" "ship clone and a Magic 8 " "Ball.\n")
        ok = os.path.join(d, "ok.md"); open(ok, "w").write("Fleet Hunt, Ask the Orb, a ping-pong buffer, wordless mumble.\n")
        assert run(bad).returncode == 1 and "trademarked" in run(bad).stdout
        assert run(ok).returncode == 0, run(ok).stdout
def test_a_banned_file_name_fails():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "wha" "ck-a-mole.txt"); open(p, "w").write("fine text\n")
        assert run(p).returncode == 1
def test_debt_list_only_shrinks():
    allow = [l.split("  #")[0].strip() for l in open(os.path.join(ROOT, "scripts", "banned-game-names-allow.txt")) if l.strip() and not l.startswith("#")]
    debt = [g for g in allow if "*" not in g and os.path.isfile(os.path.join(ROOT, g))]
    exempt_other = {"docs/design/game-names.md", "schema/game-names.json", "scripts/banned-game-names.txt", "scripts/banned-names-check.py",
                    "scripts/rename-game-names.py", "host/maipai_body/bodies/stackchan/game_voice.py", "scripts/banned-game-names-allow.txt"}
    stale = []
    for g in debt:
        if g in exempt_other: continue
        # a debt entry must still contain a banned name; when a file is clean its line must be deleted so the check guards it
        r = run(g, debt=True, noallow=True)
        if g not in r.stdout.split("\n"): stale.append(g)
    assert not stale, "clean files still on the debt list, delete these lines from scripts/banned-game-names-allow.txt: %s" % stale
def test_map_is_sound():
    m = json.load(open(os.path.join(ROOT, "schema", "game-names.json")))
    ids = [g["id"] for g in m["games"]]; assert len(ids) == len(set(ids))
    for g in m["games"]:
        assert g["title"]["en"] and g["title"]["es"] and g["reason"]
    olds = [o for g in m["games"] for o in g["old_ids"]]; assert not set(olds) & set(ids)


def _banned_pattern(word):
    body = re.escape(word).replace(r"\ ", "[ -]?").replace(r"\-", "[ -]?")
    return re.compile(r"(?<![\w-])" + body + r"(?![\w-])", re.I)


def test_the_hosts_visible_game_names_hold_no_banned_word_in_any_language():
    """Every title, line and settings word the host can show or speak: none holds a word of schema/game-names.json banned_never_appear."""
    from maipai_body import settings_sim, settings_ui, settings_ui_pages
    from maipai_bot_host import i18n
    from maipai_body.bodies.stackchan import game_voice, games

    schema = json.load(open(os.path.join(ROOT, "schema", "game-names.json")))
    patterns = [(w, _banned_pattern(w)) for w in schema["banned_never_appear"]]
    shown = []
    for g in games.GAMES:
        shown += list(g.title.values()) + list(g.unit.values())
    for table in (games._LINES, games._PLAIN, game_voice.LINES):
        shown += [text for lang in table.values() for text in lang.values()]
    for code in i18n.ALL_LANGUAGES:
        shown += list(i18n.CATALOG[code].values())
    shown += [settings_ui_pages.JS_PAGES_FULL, settings_ui.JS]
    sim_source = open(settings_sim.__file__, encoding="utf-8").read()
    bad = [(word, text[:80]) for text in shown + [sim_source] for word, rx in patterns if rx.search(text)]
    assert not bad, "a banned game name is visible in the host, use the plain title of schema/game-names.json: %s" % bad[:5]


def test_the_hosts_game_titles_follow_the_map_in_all_six_languages():
    from maipai_bot_host import i18n

    schema = json.load(open(os.path.join(ROOT, "schema", "game-names.json")))
    for code in i18n.ALL_LANGUAGES:
        for new_id in ("molepop", "doit"):
            assert i18n.CATALOG[code].get("settings.ui.pg.sample." + new_id), "%s has no title for %s, add settings.ui.pg.sample.%s to its language file" % (code, new_id, new_id)
    en = {g["id"]: g["title"]["en"] for g in schema["games"]}
    assert i18n.CATALOG["en"]["settings.ui.pg.sample.molepop"].lower() == en["molepop"].lower()
    assert i18n.CATALOG["en"]["settings.ui.pg.sample.doit"].lower() == en["doit"].lower()
    es = {g["id"]: g["title"]["es"] for g in schema["games"]}
    assert i18n.CATALOG["es"]["settings.ui.pg.sample.molepop"] == es["molepop"]
    assert i18n.CATALOG["es"]["settings.ui.pg.sample.doit"] == es["doit"]
