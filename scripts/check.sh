#!/usr/bin/env bash
# Intent: repo gate. Hygiene check over every tracked file; add tests here as they exist.
set -eu
cd "$(dirname "$0")/.."
# The last line always says the outcome, so a caller that filters the output for words still sees a failure (a filtered run once missed the choices check and left main red).
trap 'rc=$?; if [ "$rc" -eq 0 ]; then echo "check: ALL PASSED"; else echo "check: FAILED (exit $rc), read the lines above"; fi' EXIT
bash scripts/fresh-check.sh || exit 1  # a stale checkout fails first (2026-11-22)
# Usage: bash scripts/check.sh [--docs|--history]. --docs runs only the org standards core (the docs gate), for a Markdown-only change.

# Org standards core, pinned by tag. The checkout is found through MAIPAI_STANDARDS_DIR, else the first
# .github folder beside this repo or beside the main checkout when this is a worktree under .claude/worktrees.
STD_TAG="std-v0.4.3"
STANDARDS_REPO="${MAIPAI_STANDARDS_DIR:-}"
if [ -z "$STANDARDS_REPO" ]; then
  d="$(pwd)"
  while [ "$d" != "/" ]; do
    if [ -x "$d/../.github/standards/bin/ensure-tag.sh" ]; then STANDARDS_REPO="$d/../.github"; break; fi
    d="$(dirname "$d")"
  done
fi
if [ -z "$STANDARDS_REPO" ] || [ ! -x "$STANDARDS_REPO/standards/bin/ensure-tag.sh" ]; then
  echo "getmaipai/.github is missing or older than $STD_TAG. Clone it beside this repo, or set MAIPAI_STANDARDS_DIR to a checkout that has standards/bin/ensure-tag.sh."
  exit 1
fi
STANDARDS_REPO="$(cd "$STANDARDS_REPO" && pwd)"
export MAIPAI_STANDARDS_DIR="$STANDARDS_REPO"
STANDARDS_DIR="$(bash "$STANDARDS_REPO/standards/bin/ensure-tag.sh" "$STD_TAG")"
if [ "$(cat "$STANDARDS_DIR/standards/VERSION")" != "${STD_TAG#std-v}" ]; then
  echo "@maipai/standards at $STANDARDS_DIR is $(cat "$STANDARDS_DIR/standards/VERSION"), but the tag is $STD_TAG. Check the pin."
  exit 1
fi
if [ "${1:-}" = "--docs" ]; then
  echo "== standards core ($STD_TAG)"
  bash "$STANDARDS_DIR/standards/bin/check-core.sh" "$(pwd)"
  echo "docs: ok"
  exit 0
fi
bash scripts/hygiene-check.sh $(git ls-files -co --exclude-standard)

bash scripts/boundary-check.sh
(cd host && uv run python -m maipai_bot_host.drift_guard maipai_body --allow ../docs/design/shared-code-allow.txt) || exit 1  # no copy of a shared dashboard or settings module (commons docs/dev/shared-dashboard-code.md)
(cd host && uv run python -m maipai_bot_host.behavior_guard maipai_body --debt ../docs/design/behavior-debt.txt --seams ../docs/design/body-seams.txt) || exit 1  # commons defines every behavior and Home message type, the bot implements it (needs bot-host 0.76.0 or later); the debt list only shrinks
bash scripts/cloud-label-check.sh
python3 scripts/gen-systems.py --check || exit 1
python3 scripts/gen-how-it-works.py --check || exit 1  # the how-it-works map is a fresh run of its generator; every patch, tool and settings key has one owning area; no area names a file that is gone
python3 scripts/lint-check.py || exit 1  # ruff correctness rules on host/ (unused imports and variables, undefined names), baseline in scripts/lint-baseline.json
bash scripts/face-trace-check.sh  # no trace of the old face system (owner rule 2026-11-21)
bash scripts/no-vendored-downloads.sh  # downloaded third-party files (ESP Web Tools) are never tracked
python3 scripts/efuse-check.py || exit 1  # owner decision 14: nothing burns an eFuse

bash scripts/spec-drift-check.sh
python3 scripts/golden-stamp.py || exit 1  # the renderer goldens are for this ORDER (regenerate them in the landing that changes it)
python3 scripts/voice-clips-check.py || exit 1  # every pre-recorded speech clip is in the one character voice (owner rule 2026-11-25)
python3 scripts/character-check.py || exit 1  # every shipped character file passes schema/character.json
# Secret scan: tracked files by the image-level scanner, tracked files and history by gitleaks when it is installed.
git ls-files -z | xargs -0 python3 scripts/check-no-keys.py >/dev/null || { echo "secrets: FAIL (check-no-keys.py found a key-shaped value)"; exit 1; }
if command -v gitleaks >/dev/null 2>&1; then
  gitleaks detect --no-git --source . -c .gitleaks.toml --redact --no-banner >/dev/null 2>&1 || { echo "secrets: FAIL (gitleaks, current files)"; exit 1; }
  # History is scanned on request (bash scripts/check.sh --history): early commits hold old test fakes (docs/plan/history-scan-2026-11-18.md).
  if [ "${1:-}" = "--history" ]; then
    gitleaks detect --source . -c .gitleaks.toml --redact --no-banner --log-opts="--all" >/dev/null 2>&1 || { echo "secrets: FAIL (gitleaks, history)"; exit 1; }
  fi
fi
echo "secrets: ok"
# Licenses: dependencies named in THIRD-PARTY.md, LICENSE is the AGPL, SPDX lines use a stated license.
PY=python3; [ -x host/.venv/bin/python ] && PY=host/.venv/bin/python
"$PY" scripts/license-check.py || exit 1

bash scripts/leak-sweep.sh
"$PY" scripts/docs-claims-check.py
python3 scripts/captions-check.py || exit 1
python3 scripts/funding-check.py || exit 1
python3 scripts/docs-grade.py --max 7 >/dev/null || { python3 scripts/docs-grade.py --max 7 | grep -B1 "long:"; echo "docs-grade: a user page reads above grade 7; shorten its long sentences"; exit 1; }
echo "docs-grade: ok"
"$PY" scripts/choices-check.py || exit 1
python3 scripts/make-doc-indexes.py --check || exit 1
python3 scripts/repo-map.py --check || exit 1  # docs/design/INDEX.md and docs/design/index/*.md are current
for r in .claude/rules/*.md; do [ "$(wc -l < "$r")" -le 20 ] || { echo "rules: $r is over 20 lines. Shorten it or split it by path; path-scoped rules stay short so they get read."; exit 1; }; done
python3 scripts/make-app-map.py --check || exit 1  # docs/design/app-map.md matches app.py
python3 scripts/make-script-index.py --check || exit 1  # scripts/INDEX.md is current and every script says what it is for
if git grep -nI -E '^(<<<<<<< |>>>>>>> )' -- . ':!host/tests/fixtures' ':!*.patch' >/tmp/conflict-markers.$$ 2>/dev/null; then cat /tmp/conflict-markers.$$; rm -f /tmp/conflict-markers.$$; echo "conflict markers: a tracked file still holds merge conflict markers. Resolve them (keep one coherent text) and commit."; exit 1; fi
rm -f /tmp/conflict-markers.$$
echo "conflict markers: none"
python3 scripts/virtual-unit/tools_extract.py --check

python3 scripts/make-vu-screenshots.py --check
python3 scripts/readiness.py --check
"$PY" scripts/dashboard-words-check.py
"$PY" scripts/feature-ledger.py --check   # the host environment is the one source for the ledger (python3 on the Mac is 3.9 and can render it differently); regenerate with: cd host && uv run python ../scripts/feature-ledger.py

echo "== standards core ($STD_TAG)"
bash "$STANDARDS_DIR/standards/bin/check-core.sh" "$(pwd)"
