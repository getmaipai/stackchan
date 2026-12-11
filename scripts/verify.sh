#!/usr/bin/env bash
# Intent: ONE command that proves a change. Prints one result line; the exit code is the verdict (0 pass, 1 fail). Full output goes to .runs/verify-<mode>.log, never to the screen.
# Usage: bash scripts/verify.sh <host|ui|fw|docs>
#   host  lint (scripts/lint-check.py), the tests the change can affect (scripts/test-changed.py), then scripts/check.sh
#   ui    the screen goldens (scripts/virtual-unit/scenarios.py) and the dashboard tests and words check; FAILS when virtual-unit tests were skipped
#   fw    patch apply check and list drift check (scripts/fw-patch-check.py), then the tools schema drift check, then replay of firmware/patches/ORDER on a clean tree and its bench build (the build is the long background step: run verify with scripts/run-bg.sh) (scripts/fw-ref-tree.sh), then the firmware and reference-tree tests
#   docs  the documentation checks of scripts/check.sh (hygiene on changed files, claims, captions, funding, reading grade, indexes, screenshots)
# Name the mode you passed in the commit message or the lane result (`Test: bash scripts/verify.sh host`). The full suite (scripts/test-all.sh) still runs before landing.
# Placement: repo gate. Upstream: none.
set -u
MODE="${1:-}"
cd "$(dirname "$0")/.."
case "$MODE" in host|ui|fw|docs) ;; *) echo "verify: pass one mode: host, ui, fw or docs. Example: bash scripts/verify.sh host"; exit 2 ;; esac
mkdir -p .runs
LOG=".runs/verify-$MODE.log"; : > "$LOG"
PY=python3; [ -x host/.venv/bin/python ] && PY=host/.venv/bin/python
SUMMARY=""; BEGAN=$SECONDS
step() {  # step NAME COMMAND...  : runs it with output to the log; stops the run on failure
  local name="$1"; shift; local t=$SECONDS
  echo "=== $name: $*" >> "$LOG"
  if "$@" >> "$LOG" 2>&1; then
    SUMMARY="$SUMMARY $name $((SECONDS - t))s,"
  else
    echo "verify $MODE: FAIL at $name ($((SECONDS - BEGAN))s). Last lines:"; tail -n 12 "$LOG" | cut -c1-240
    echo "verify $MODE: FAIL at $name. Full log: $LOG"
    exit 1
  fi
}
skips() {  # the skip line of the junit files named; fails the step when any virtual-unit test skipped
  local out; out=$($PY scripts/skip_report.py "$@"); echo "$out" >> "$LOG"; SKIPLINE="$out"
  case "$out" in "SKIPPED 0 "*) return 0 ;; *) return 1 ;; esac
}
SKIPLINE="SKIPPED 0 virtual-unit tests (none run in this mode)"
case "$MODE" in
  host)
    step lint $PY scripts/lint-check.py
    step typecheck $PY scripts/typecheck.py
    step i18n-ratchet $PY scripts/i18n-gaps.py --max file
    step tests python3 scripts/test-changed.py
    step check bash scripts/check.sh
    SKIPLINE=$($PY scripts/skip_report.py .runs/test-changed.xml)
    ;;
  ui)
    step ref-tree python3 scripts/ref-tree.py   # fails at once, with the fix, when the reference firmware tree is missing or old
    step scenarios $PY scripts/virtual-unit/scenarios.py
    step dashboard-words $PY scripts/dashboard-words-check.py
    step dashboard-tests bash -c "cd host && .venv/bin/python -m pytest -q -p no:cacheprovider --junitxml=../.runs/verify-ui.xml tests/test_dashboard*.py tests/test_screen_audit.py tests/test_qa_screens.py tests/test_virtual_unit.py"
    step skips skips .runs/verify-ui.xml
    ;;
  fw)
    step patch-check python3 scripts/fw-patch-check.py   # every ORDER patch applies in order, lists agree: about 5 seconds, no build
    step tools-schema python3 scripts/virtual-unit/tools_extract.py --check
    step ref-tree bash scripts/fw-ref-tree.sh
    step fw-tests bash -c "cd host && .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_firmware*.py tests/test_reference_tree.py"
    ;;
  docs)
    CHANGED=$( { git diff --name-only origin/main...HEAD; git diff --name-only HEAD; git ls-files -o --exclude-standard; } | sort -u | while read -r f; do [ -f "$f" ] && echo "$f"; done)
    step hygiene bash scripts/hygiene-check.sh $CHANGED   # changed files only (the whole tree takes about 2 minutes: scripts/check.sh does that)
    step how-it-works python3 scripts/gen-how-it-works.py --check   # the map of how the robot works is current and whole
    step claims python3 scripts/docs-claims-check.py
    step captions python3 scripts/captions-check.py
    step funding python3 scripts/funding-check.py
    step grade python3 scripts/docs-grade.py --max 7
    step indexes python3 scripts/make-doc-indexes.py --check
    step screenshots python3 scripts/make-vu-screenshots.py --check
    ;;
esac
echo "verify $MODE: PASS in $((SECONDS - BEGAN))s (${SUMMARY%,})"
echo "$SKIPLINE"
exit 0
