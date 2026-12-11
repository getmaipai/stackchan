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
behind=$(git rev-list --count HEAD..origin/main)
base=$(git merge-base HEAD origin/main)
age=$(( ( $(git log -1 --format=%ct origin/main) - $(git log -1 --format=%ct "$base") ) / 3600 ))
if [ "$behind" -gt 20 ] || [ "$age" -gt 12 ]; then
  echo "fresh-check: STALE, this checkout is $behind commits and ${age}h behind origin/main. Fast-forward (git merge --ff-only origin/main) or start a new worktree from origin/main before reading code."
  exit 1
fi
echo "fresh-check: ok, $behind commits and ${age}h behind origin/main"
