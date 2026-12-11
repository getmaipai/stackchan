#!/usr/bin/env bash
# Intent: ONE landing command. From your worktree branch with everything committed: fetch origin, rebase onto origin/main, push the branch to origin main (fast-forward only), print ONE line.
# Usage: bash scripts/land.sh        Exit 0 landed (or nothing to land), 1 refused with the reason and the fix on the one line.
# Run the verify mode for your change first (bash scripts/verify.sh host|ui|fw|docs); this script lands, it does not test. Removing the worktree is a separate step (scripts/wt.sh done, or git worktree remove from the main checkout).
# Placement: repo helper. Upstream: none.
set -u
cd "$(dirname "$0")/.."
G="bash scripts/gitx.sh"
[ -z "$($G status --porcelain --untracked-files=no)" ] || { echo "land: REFUSED, uncommitted changes. Commit them by file name first (git commit <files> -m ...), then run this again."; exit 1; }
BR=$($G rev-parse --abbrev-ref HEAD)
[ "$BR" != "main" ] && [ "$BR" != "HEAD" ] || { echo "land: REFUSED, run this from your own branch, not $BR. Create one: git switch -c <name> origin/main."; exit 1; }
$G fetch -q origin main || { echo "land: REFUSED, could not fetch origin. Check the network and run this again."; exit 1; }
AHEAD=$($G rev-list --count origin/main..HEAD)
[ "$AHEAD" -gt 0 ] || { echo "land: nothing to land, $BR has no commits beyond origin/main ($($G rev-parse --short origin/main))."; exit 0; }
if ! $G rebase -q origin/main >/dev/null 2>&1; then
  $G rebase --abort >/dev/null 2>&1
  echo "land: REFUSED, rebase onto origin/main conflicts. Run: git rebase origin/main, resolve the files it names, git rebase --continue, then run this again."; exit 1
fi
# Other sessions land between your check and this push: regenerate the generated indexes on the rebased tree and land them with the change (a stale index fails check.sh on main).
python3 scripts/make-script-index.py >/dev/null 2>&1; python3 scripts/repo-map.py >/dev/null 2>&1
[ -x host/.venv/bin/python ] && (cd host && .venv/bin/python ../scripts/feature-ledger.py >/dev/null 2>&1)
GEN="scripts/INDEX.md docs/design/INDEX.md docs/design/index docs/dev/feature-ledger.md docs/dev/feature-ledger.html"
if [ -n "$($G status --porcelain -- $GEN)" ]; then
  $G add -- $GEN && $G commit -q -m "Regenerate the script, repo and feature indexes after the rebase

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" || { echo "land: REFUSED, the generated indexes are stale and could not be committed. Run bash scripts/repo-map.sh and python3 scripts/make-script-index.py, commit them by name, then run this again."; exit 1; }
fi
$G push -q origin HEAD:main 2>/dev/null || { echo "land: REFUSED, origin/main moved or the push failed. Run this again; if it repeats, run: git fetch origin main and read git log origin/main -3."; exit 1; }
echo "land: $AHEAD commit(s) on origin/main at $($G rev-parse --short HEAD) from $BR"
