#!/usr/bin/env bash
# Intent: tell a session at once when its checkout is stale, so nobody reads old code.
# Prints one line. Exit 0 when the checkout is within 20 commits and 12 hours of origin/main, exit 1 when not.
# Usage: bash scripts/fresh-check.sh   (FRESH_NO_FETCH=1 skips the fetch)
set -u
cd "$(dirname "$0")/.."
GITENV=/Users/jessetorres/Developer/github.com/getmaipai/home/data-scratch/bin/https-git.env
[ -f "$GITENV" ] && . "$GITENV" 2>/dev/null
if [ "${FRESH_NO_FETCH:-0}" != 1 ]; then
  git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=15 fetch -q origin main 2>/dev/null \
    || echo "fresh-check: could not fetch origin (using the last fetched main)"
fi
git rev-parse -q --verify origin/main >/dev/null || { echo "fresh-check: no origin/main here. Run: git fetch origin main"; exit 1; }
# A fix release cut on purpose from an older release (owner's word, 2026-12-25): name the release commit it builds on.
# It passes only when that commit is an ancestor of this checkout and at most 20 commits lie on top of it.
if [ -n "${FRESH_FIX_RELEASE_OF:-}" ]; then
  if git merge-base --is-ancestor "$FRESH_FIX_RELEASE_OF" HEAD 2>/dev/null && [ "$(git rev-list --count "$FRESH_FIX_RELEASE_OF"..HEAD)" -le 20 ]; then
    echo "fresh-check: ok, a fix release $(git rev-list --count "$FRESH_FIX_RELEASE_OF"..HEAD) commits on top of $FRESH_FIX_RELEASE_OF (not compared with origin/main)"
    exit 0
  fi
  echo "fresh-check: FRESH_FIX_RELEASE_OF=$FRESH_FIX_RELEASE_OF is not an ancestor of this checkout, or more than 20 commits lie on top of it. Name the release commit this fix release was cut from."
  exit 1
fi
behind=$(git rev-list --count HEAD..origin/main)
base=$(git merge-base HEAD origin/main)
age=$(( ( $(git log -1 --format=%ct origin/main) - $(git log -1 --format=%ct "$base") ) / 3600 ))
if [ "$behind" -gt 20 ] || [ "$age" -gt 12 ]; then
  echo "fresh-check: STALE, this checkout is $behind commits and ${age}h behind origin/main. Fast-forward (git merge --ff-only origin/main) or start a new worktree from origin/main before reading code."
  exit 1
fi
echo "fresh-check: ok, $behind commits and ${age}h behind origin/main"
