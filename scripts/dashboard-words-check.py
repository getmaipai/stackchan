#!/usr/bin/env python3
# Intent: the dashboard's front pages stay calm (owner request 2026-11-19, five pages and the Mac and iOS style rows added 2026-11-19): at most 7 rows per front page (counted from the page source; a grouped page, Personalize, is held to at most 3 groups of at most 7 rows each, every row in a group, and Home has no setting rows), every row shows a value from live state with a plain fallback, at most 60 words, labels of 1 to 3 words, one help sentence of 12 words or fewer, and no jargon. The text is read from FRONT in host/maipai_body/settings_ui_shell.py, which the page itself uses. Detail pages (DETAIL in the shell and every settings_ui_p_*.py) get the looser limits below: a label of 1 to 4 words and a help line of 14 words or fewer, read from the static T('...') text of each page's JavaScript.
# Usage: python3 scripts/dashboard-words-check.py   exit 1 when a page is over budget (run by scripts/check.sh)
# Placement: docs tooling. Upstream: none.
import os
import re
import shutil
import sys
from pathlib import Path

if sys.version_info < (3, 10):  # the word catalogs use zip(strict=True): hand over to a newer Python when the default one is old
    for _name in ("python3.12", "python3.11", "python3.10"):
        _path = shutil.which(_name)
        if _path:
            os.execv(_path, [_path, *sys.argv])

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "host"))
from maipai_body.settings_ui_shell import BANNED, FRONT, js  # noqa: E402

MAX_CONTROLS, MAX_WORDS, MAX_LABEL, MAX_HELP = 7, 60, 3, 12
MAX_ROWS = 7
MAX_GROUPS = 3  # a grouped page (Personalize, iOS style lists): the row limit is per group
# A row that opens a destination or runs an action has no state to show on the right; every other front row must show a value (vrow with a fallback, a switch, a slider or an inline field).
NO_VALUE = {"pair", "check", "onrobot", "advanced", "support", "about"}
ROW_CALL = re.compile(r"\b(?:rowEl|swRow|slRow|sgRow|vrow)\(")
DETAIL_LABEL, DETAIL_HELP = 4, 14
WEB_SEARCH_PRIVACY_NOTICE = "Sends what you ask to Wikipedia, Google News or Bing News, or a web search engine (Yahoo, Brave, Startpage or DuckDuckGo). Turn it off to keep everything in your home."
# A page starts at DETAIL['page/name']= (a page module) or at 'page/name': (the DETAIL object in the shell) and runs until a line that starts in column 0; the rest is "shared".
PAGE_START = re.compile(r"""DETAIL\['([^']+)'\]\s*=|^\s*'([a-z]+/[a-z0-9-]+)'\s*:""")
_T = r"""T\((?:'([^']+)'|"([^"]+)")\)"""
LABELS = [re.compile(p) for p in (r"label:\s*" + _T, r"label:\s*(?:'([^']+)'|\"([^\"]+)\")", r"(?:swRow|slRow|sgRow)\(" + _T)]
HELPS = [re.compile(p) for p in (r"help:\s*" + _T, r"class:'(?:sub|rh|ok2)'[^)]*?\},\s*" + _T, r"offBanner\(\s*" + _T)]
JARGON = tuple(w for w in BANNED if w != "firmware")  # the Updates and Look pages have to say firmware


def words(text: str) -> list[str]:
    return re.findall(r"[\w'-]+", text)


def detail_texts(source: str, english: dict[str, str]) -> dict[str, list[tuple[str, str]]]:
    """{page: [(kind, English text)]} for the static labels and help lines of every detail page in the page JavaScript. kind is 'label' or 'help'."""

    def say(key: str) -> str:
        return english.get("settings.ui." + key) or english.get(key) or key

    pages: dict[str, list[tuple[str, str]]] = {"shared": []}  # "shared": the helpers and settings list that sit between the pages
    current = None
    for line in source.split("\n"):
        start = PAGE_START.search(line)
        if start:
            current = start.group(1) or start.group(2)
            pages.setdefault(current, [])
        elif line and not line[0].isspace():
            current = "shared"
        if current:
            for kind, patterns in (("label", LABELS), ("help", HELPS)):
                pages[current] += [(kind, say(a or b)) for pattern in patterns for a, b in pattern.findall(line)]
    return pages


def detail_problems(pages: dict[str, list[tuple[str, str]]]) -> list[str]:
    out = []
    for page, texts in sorted(pages.items()):
        for kind, text in texts:
            n = len(words(text))
            if kind == "label" and not 1 <= n <= DETAIL_LABEL:
                out.append(f"{page}: the label '{text}' has {n} words, use 1 to {DETAIL_LABEL}. Shorten it or say the rest in a help line.")
            if kind == "help" and n > DETAIL_HELP and text != WEB_SEARCH_PRIVACY_NOTICE:
                out.append(f"{page}: the help line '{text[:50]}...' has {n} words, at most {DETAIL_HELP}. Cut it or move the detail to the docs.")
            for bad in JARGON:
                if re.search(rf"\b{bad}\b", text, re.I):
                    out.append(f"{page}: the word '{bad}' is jargon ('{text[:50]}'). Say it in plain words.")
    return out


def page_body(source: str, page: str) -> str:
    """The text of one front page in PAGE2 of the page JavaScript: from its name at the start of a line to the next page or the end of the object."""
    start = re.search(rf"^ (?:async )?{page}[(:]", source, re.M)
    if not start:
        return ""
    nxt = re.search(r"^ (?:async )?\w+[(:]|^\};", source[start.end() :], re.M)
    return source[start.start() : start.end() + nxt.start()] if nxt else source[start.start() :]


def call_args(text: str, start: int) -> list[str]:
    """The top level arguments of the call whose opening bracket is at ``text[start]``."""
    depth, args, cur, quote = 0, [], "", ""
    for ch in text[start:]:
        if quote:
            cur += ch
            quote = "" if ch == quote else quote
            continue
        if ch in "'\"`":
            quote = ch
        elif ch in "([{":
            depth += 1
            if depth == 1:
                continue
        elif ch in ")]}":
            depth -= 1
            if depth == 0:
                args.append(cur.strip())
                return args
        elif ch == "," and depth == 1:
            args.append(cur.strip())
            cur = ""
            continue
        cur += ch
    return args


def front_problems(front: dict, source: str) -> list[str]:
    """Rows per front page, counted from the page source: the ids FRONT lists (each page draws exactly those) plus any row the page builds by hand. And the value rule for every listed row."""
    out = []
    for page, spec in front.items():
        by_hand = len(ROW_CALL.findall(page_body(source, page)))
        if spec.get("grouped"):
            groups = spec.get("groups", [])
            if len(groups) > MAX_GROUPS:
                out.append(f"{page}: {len(groups)} groups on the front page, at most {MAX_GROUPS}. Merge groups or move the rarer rows behind the Advanced row in System.")
            for title, ids in groups:
                if len(ids) > MAX_ROWS:
                    out.append(f"{page}: the group '{title}' has {len(ids)} rows, at most {MAX_ROWS}. Split the group or move the rarer rows behind the Advanced row in System.")
            if sorted(i for _t, ids in groups for i in ids) != sorted(spec["rows"]):
                out.append(f"{page}: every row must sit in exactly one group. Put each row of rows into a group, or take it out of rows.")
            if by_hand:
                out.append(f"{page}: {by_hand} rows built by hand on a grouped page. Add them to the SET list and to a group.")
        elif len(spec["rows"]) + by_hand > MAX_ROWS:
            out.append(f"{page}: {len(spec['rows']) + by_hand} rows on the front page, at most {MAX_ROWS}. Move the rarer ones behind the Advanced row in System.")
        if len(spec["controls"]) != len(spec["rows"]):
            out.append(f"{page}: controls and rows differ ({len(spec['controls'])} and {len(spec['rows'])}). List one label for each row.")
        for _title, ids in spec.get("groups", []):
            if not set(ids) <= set(spec["rows"]):
                out.append(f"{page}: a group names a row that is not on the page. Add it to rows or take it out of the group.")
        for row in spec["rows"]:
            entry = re.search(rf"^(?: |SET\.push\()\{{id:'{row}',page:'{page}'.*?(?=\n \{{id:|\nSET\.push|\n\];|\nDETAIL|\n/\*)", source, re.M | re.S)
            if not entry:
                out.append(f"{page}: the row '{row}' has no entry in the SET list. Add one with its label, words and row.")
                continue
            line = entry.group(0)
            call = re.search(r"\bvrow\(", line)
            if row in NO_VALUE or re.search(r"\b(?:swRow|slRow)\(|control:", line):
                continue
            if not call:
                out.append(f"{page}: the row '{row}' shows no value. Use vrow(label, icon, value, go, fallback) so the right side shows the state in gray.")
                continue
            args = call_args(line, call.end() - 1)
            if len(args) < 5:
                out.append(f"{page}: the row '{row}' has no plain fallback for its value. Add a fifth argument to vrow, for example T('Not set').")
    return out


def main() -> int:
    problems = []
    for page, spec in FRONT.items():
        controls = spec["controls"]
        if len(controls) > MAX_CONTROLS and not spec.get("grouped"):
            problems.append(f"{page}: {len(controls)} controls on the front page, at most {MAX_CONTROLS}. Move the rest behind the Advanced row in System.")
        for label in controls:
            if not 1 <= len(words(label)) <= MAX_LABEL:
                problems.append(f"{page}: the label '{label}' has {len(words(label))} words, use 1 to {MAX_LABEL}.")
        if len(words(spec["help"])) > MAX_HELP:
            problems.append(f"{page}: the help line has {len(words(spec['help']))} words, at most {MAX_HELP}.")
        shown = [spec["title"], spec["help"], *controls, *spec["text"]]
        total = sum(len(words(t)) for t in shown)
        if total > MAX_WORDS:
            problems.append(f"{page}: {total} words on the front page, at most {MAX_WORDS}. Cut words or move text behind the Advanced row in System.")
        for t in shown:
            for bad in BANNED:
                if re.search(rf"\b{bad}\b", t, re.I):
                    problems.append(f"{page}: the word '{bad}' is jargon on a front page ('{t}'). Say it in plain words or move it behind the Advanced row in System.")
    from maipai_bot_host import i18n

    problems += front_problems(FRONT, js())
    problems += detail_problems(detail_texts(js(), i18n.CATALOG["en"]))
    for line in problems:
        print(line)
    print("dashboard-words: ok" if not problems else f"dashboard-words: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
