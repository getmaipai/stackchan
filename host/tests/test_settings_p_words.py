"""The word budget of the dashboard's detail pages (scripts/dashboard-words-check.py): a label of 1 to 4 words, a help line of 14 words or fewer, no jargon.
The text is read from the static T('...') calls of each page's JavaScript, so a page cannot grow a long label without this test saying so."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("dashboard_words_check", ROOT / "scripts" / "dashboard-words-check.py")
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

SAMPLE = """
DETAIL['more/one']=async v=>{add(v,...detailHead(T('One'),'more'));
 add(v,h('p',{class:'sub'},T('Say it short.')),grp(null,rowEl({label:T('Plain label'),go:()=>1}),swRow(T('Switch label'),on,fn,{help:T('help.key')})))};
function helper(){return T('Not in a page')}
DETAIL['more/two']=async v=>{
 add(v,rowEl({label:'Quoted label here',value:'x'}),sgRow(T('A long label with many words'),[],0,f),h('div',{class:'ok2'},T('A banner.')),offBanner(T('An offline banner.')))};
"""
ENGLISH = {"help.key": "A short help line.", "settings.ui.Switch label": "Switch label"}


def test_labels_and_help_are_read_per_page_and_helpers_are_left_out():
    pages = check.detail_texts(SAMPLE, ENGLISH)
    assert set(pages) - {"shared"} == {"more/one", "more/two"}
    assert sorted(pages["more/one"]) == sorted([("label", "Plain label"), ("label", "Switch label"), ("help", "A short help line."), ("help", "Say it short.")])
    assert ("label", "Quoted label here") in pages["more/two"] and ("label", "A long label with many words") in pages["more/two"] and ("help", "A banner.") in pages["more/two"] and ("help", "An offline banner.") in pages["more/two"]
    assert all("Not in a page" not in t for page in pages.values() for _, t in page)


def test_a_long_label_a_long_help_line_and_jargon_are_each_reported_with_the_page_name():
    pages = {
        "more/x": [("label", "One two three four five"), ("help", " ".join(["word"] * 15)), ("help", "Paste the token here."), ("label", "Fine label"), ("help", "A line of ten words is fine, and so is this one.")]
    }
    problems = check.detail_problems(pages)
    assert len(problems) == 3 and all(p.startswith("more/x: ") for p in problems)
    assert "5 words" in problems[0] and "15 words" in problems[1] and "token" in problems[2]


def test_an_empty_label_is_reported():
    assert check.detail_problems({"more/x": [("label", "")]})


def test_every_detail_page_of_the_dashboard_is_inside_the_word_budget():
    from maipai_bot_host import i18n
    from maipai_body.settings_ui_shell import js

    pages = check.detail_texts(js(), i18n.CATALOG["en"])
    assert len(pages) >= 40 and sum(len(v) for v in pages.values()) >= 150, "the reader found too little text: did the page JavaScript change shape?"
    for page in ("network/wifi", "control/lock", "control/games", "system/advanced", "network/robots"):
        assert pages.get(page), f"{page} has no static text"
    assert check.detail_problems(pages) == []


def test_front_rows_are_counted_from_the_page_source_and_capped_at_seven():
    front = {"a": {"rows": ["r1", "r2"], "controls": ["One", "Two"]}}
    source = "\n".join(
        [
            " {id:'r1',page:'a',label:'One',words:'x',row:c=>vrow(T('One'),'i',c.v.x,()=>1,T('Off'))},",
            " {id:'r2',page:'a',label:'Two',words:'y',row:c=>swRow(T('Two'),true,()=>1)},",
            "];",
            "const PAGE2={",
            " async a(v){add(v,rowEl({label:'one'}),rowEl({label:'two'}),rowEl({label:'three'}),rowEl({label:'four'}),rowEl({label:'five'}),rowEl({label:'six'}))},",
            " b:v=>1",
            "};",
        ]
    )
    assert check.page_body(source, "a").count("rowEl(") == 6
    problems = check.front_problems(front, source)
    assert len(problems) == 1 and problems[0].startswith("a: 8 rows") and "Advanced" in problems[0]
    short = source.replace("rowEl({label:'three'}),rowEl({label:'four'}),rowEl({label:'five'}),rowEl({label:'six'})", "")
    assert check.front_problems(front, short) == []


def test_a_front_row_must_show_a_value_with_a_plain_fallback():
    front = {"a": {"rows": ["r1", "r2", "r3"], "controls": ["One", "Two", "Three"]}}
    source = "\n".join(
        [
            " {id:'r1',page:'a',label:'One',words:'x',row:c=>vrow(T('One'),'i',c.v.x,()=>1)},",
            " {id:'r2',page:'a',label:'Two',words:'x',row:c=>rowEl({label:T('Two')})},",
            " {id:'r3',page:'a',label:'Three',words:'x',row:c=>vrow(T('Three'),'i',c.v.x,()=>go(1,2),T('Not set'))},",
            "];",
        ]
    )
    problems = check.front_problems(front, source)
    assert len(problems) == 2 and "'r1' has no plain fallback" in problems[0] and "'r2' shows no value" in problems[1]


def test_the_real_front_pages_pass_the_row_checks():
    from maipai_body.settings_ui_shell import FRONT, js

    assert check.front_problems(FRONT, js()) == []
    assert all(len(spec["rows"]) <= check.MAX_ROWS for spec in FRONT.values() if not spec.get("grouped"))
    assert FRONT["personalize"]["grouped"] is True and all(len(ids) <= check.MAX_ROWS for _t, ids in FRONT["personalize"]["groups"])


def _grouped(groups, rows=None):
    ids = rows if rows is not None else [i for _t, g in groups for i in g]
    spec = {"grouped": True, "rows": ids, "controls": ["Row"] * len(ids), "groups": groups}
    source = "\n".join([f" {{id:'{i}',page:'a',label:'Row',words:'x',row:c=>swRow(T('Row'),true,()=>1)}}," for i in ids] + ["];"])
    return {"a": spec}, source


def test_a_grouped_page_may_hold_twelve_rows_in_three_groups_of_at_most_seven():
    front, source = _grouped([["One", ["a1", "a2", "a3", "a4", "a5"]], ["Two", ["b1", "b2", "b3", "b4"]], ["Three", ["c1", "c2", "c3"]]])
    assert check.front_problems(front, source) == []


def test_a_grouped_page_with_a_fourth_group_a_group_of_eight_or_an_ungrouped_row_is_reported():
    front, source = _grouped([["One", ["a1"]], ["Two", ["b1"]], ["Three", ["c1"]], ["Four", ["d1"]]])
    assert any("4 groups" in p for p in check.front_problems(front, source))
    front, source = _grouped([["One", [f"a{i}" for i in range(8)]]])
    assert any("has 8 rows" in p for p in check.front_problems(front, source))
    front, source = _grouped([["One", ["a1"]]], rows=["a1", "a2"])
    assert any("exactly one group" in p for p in check.front_problems(front, source))
