#!/usr/bin/env bash
# Intent: keep Home-grade feature code out of this repo (docs/design/repo-boundaries.md). Zero model tokens.
# Fails when (1) a tracked file under host/maipai_body matches a Home-feature pattern and is not on the debt list,
# (2) a firmware patch outside the debt list has no "# Placement:" line. The pinned bot-host package enforces its own brain boundary.
# (3) a tracked file under host/maipai_body or a docs page that copies a commons bot-host module or page (scripts/shared-modules.txt, shared-docs.txt; "Commons first" in AGENTS.md).
# The debt list (docs/design/boundary-debt.txt) holds the old modules still waiting to leave; it may only shrink.
set -eu
cd "$(dirname "$0")/.."
DEBT=docs/design/boundary-debt.txt
bad=0
say() { echo "$1" >&2; bad=1; }
QUESTIONS="Ask three questions: does it need this robot's body or the loop to talk through it (stay here)? is it the same for every bot (definition: commons/spec; logic: Home)? is it about the household, other devices or policy (Home)? See docs/design/repo-boundaries.md."
PATTERN='(/vision/|presence_watch|companion|announce|routines|speaker_evidence|speaker_fusion|voiceprint|owner_levels|music_identify|ambient_vision|person_tracker|meeting_faces|/dashboard/|watch_mode|monitor_mode|alert|recogni|identity|mqtt|homeassistant|home_assistant)'
while IFS= read -r f; do
  case "$f" in host/tests/*) continue;; esac
  grep -qxF "$f" "$DEBT" 2>/dev/null && continue
  say "boundary: $f looks like Home feature logic and is not on the debt list. $QUESTIONS"
done < <(git ls-files -co --exclude-standard host/maipai_body | grep -E "$PATTERN" || true)
for p in $(git ls-files -co --exclude-standard firmware/patches 2>/dev/null | grep '\.patch$' || true); do
  grep -qxF "$p" "$DEBT" 2>/dev/null && continue
  grep -q '^# Placement:' "$p" || say "boundary: $p has no '# Placement: unit | host | home-preset (reason)' line. $QUESTIONS"
done
# Optional packages (decision 3 of 2026-11-18) live in host/maipai_packages/<name>/: no Home imports, no identity or household modules.
for f in $(git ls-files -co --exclude-standard host/maipai_packages | grep '\.py$' || true); do
  if grep -nE '^\s*(from|import)\s+maipai_body\.(hub_host|link|brain\.home|speaker_evidence|speaker_fusion|presence|vision|owner_levels|speech\.voiceprint)' "$f" >/dev/null 2>&1; then
    say "boundary: $f is a package and imports Home or identity code. Packages stay standalone (AGENTS.md, Scope)."
  fi
done
# (4) duplicated shared modules and docs pages
if [ -f scripts/shared-modules.txt ]; then
  while IFS= read -r rel; do
    case "$rel" in ''|'#'*) continue;; esac
    f="host/maipai_body/$rel"
    git ls-files -co --exclude-standard --error-unmatch "$f" >/dev/null 2>&1 || continue
    grep -qxF "$f" "$DEBT" 2>/dev/null && continue
    say "boundary: $f duplicates a commons bot-host module (maipai_bot_host/$rel). Delete it and import the shared one, or if this robot truly needs a different body, rename it and keep only the body-specific part. Commons first: see AGENTS.md. Waiting removals go on the debt list."
  done < scripts/shared-modules.txt
fi
if [ -f scripts/shared-docs.txt ]; then
  while IFS= read -r rel; do
    case "$rel" in ''|'#'*) continue;; esac
    f="docs/$rel"
    git ls-files -co --exclude-standard --error-unmatch "$f" >/dev/null 2>&1 || continue
    grep -qxF "$f" "$DEBT" 2>/dev/null && continue
    say "boundary: $f is a copy of a shared commons page (bot-host/docs/$rel). Delete it: shared pages are published from commons with this robot's name filled in. Keep only pages true for this robot alone, under another name."
  done < scripts/shared-docs.txt
fi
[ $bad -eq 0 ] && echo "boundary: ok"
exit $bad
