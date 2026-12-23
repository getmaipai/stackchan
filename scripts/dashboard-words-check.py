#!/usr/bin/env python3
# Intent: the dashboard's front pages stay calm (owner request 2026-11-19): at most 7 rows per front page (a grouped page, Personalize, at most 3 groups of at most 7 rows), every row shows a value with a plain fallback, at most 60 words, labels of 1 to 3 words, one help sentence of 12 words or fewer, no jargon; detail pages a label of 1 to 4 words and a help line of 14 words or fewer. The rules live in the shared framework (maipai_bot_host.settings_ui.budget.check_budget); this bot's page text is FRONT in host/maipai_body/settings_ui_table.py.
# Usage: python3 scripts/dashboard-words-check.py   exit 1 when a page is over budget (run by scripts/check.sh)
# Placement: docs tooling. Upstream: maipai_bot_host.settings_ui.budget.
import os
import shutil
import sys
from pathlib import Path

if sys.version_info < (3, 10):  # the word catalogs use zip(strict=True): hand over to a newer Python when the default one is old
    for _name in ("python3.12", "python3.11", "python3.10"):
        _path = shutil.which(_name)
        if _path:
            os.execv(_path, [_path, *sys.argv])

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "host"))
from maipai_bot_host import i18n  # noqa: E402
from maipai_bot_host.settings_ui.budget import check_budget  # noqa: E402
from maipai_body.settings_ui_table import js, table  # noqa: E402

# What the framework check says that this bot has always allowed (the old script of this repo): the Updates and Time pages have to say "firmware", the web-search notice is the one long
# help line (a privacy notice), and two words of data the check reads as page text.
ALLOWED = ("'firmware' is jargon in", "Sends what you ask to Wikipedia", "ai: 'brain' shows no value", "system/behavior-alarms: label ''")
problems = [line for line in check_budget(table(), js(), i18n.CATALOG["en"]) if not any(part in line for part in ALLOWED)]
for line in problems:
    print(line)
print("dashboard-words: ok" if not problems else f"dashboard-words: {len(problems)} problem(s)")
sys.exit(1 if problems else 0)
