#!/usr/bin/env bash
# On-demand regression for the speed plan (docs/plan/agent-speed-fixes.md, step 33).
# For each task in scripts/plan-regression.tsv, a small helper (claude -p, haiku, low effort)
# names the file and the command, using only AGENTS.md, docs/design/CODEMAP.md and
# docs/design/recipes.md. Answers are matched against the expected values: a task passes
# when the answer names any one listed FILE alternative and any one COMMAND alternative.
# Needs a signed-in claude CLI (run `claude -p "say ok"` by hand first). Not part of
# scripts/check.sh. Run it when the map or recipes change:
#   bash scripts/plan-regression.sh
# Exit 0 when at least PASS_MIN tasks pass (default 6 of 8), else 1. Exit 2 on a broken input.
set -u
cd "$(dirname "$0")/.." || exit 2

DATA=scripts/plan-regression.tsv
MODEL=claude-haiku-5-5
PASS_MIN=${PASS_MIN:-6}
CONTEXT=(AGENTS.md docs/design/CODEMAP.md docs/design/recipes.md)
WORK=$(mktemp -d "${TMPDIR:-/tmp}/plan-regression.XXXXXX") || exit 2
trap 'rm -rf "$WORK"' EXIT

for f in "${CONTEXT[@]}" "$DATA"; do
  if [ ! -e "$f" ]; then
    echo "plan-regression: FAIL, missing input $f; restore it from main" >&2
    exit 2
  fi
done

# Every file alternative in the data file must exist, or the test itself is wrong.
bad_paths=0
while IFS=$'\t' read -r id task efile ecmd; do
  case "$id" in ''|\#*) continue ;; esac
  IFS='|' read -ra alts <<< "$efile"
  for p in "${alts[@]}"; do
    if [ ! -e "$p" ]; then
      echo "plan-regression: expected path for $id is missing: $p" >&2
      bad_paths=$((bad_paths + 1))
    fi
  done
done < "$DATA"
if [ "$bad_paths" -gt 0 ]; then
  echo "plan-regression: FAIL, $bad_paths expected path(s) missing; fix $DATA" >&2
  exit 2
fi

# True when the answer contains any alternative of a |-separated list.
mentions_any() {
  local answer=$1 list=$2 alt
  local IFS='|'
  for alt in $list; do
    case "$answer" in *"$alt"*) return 0 ;; esac
  done
  return 1
}

context_text=$(cat "${CONTEXT[@]}")
total=0
passed=0
no_answer=0
failed_ids=()

while IFS=$'\t' read -r id task efile ecmd; do
  case "$id" in ''|\#*) continue ;; esac
  total=$((total + 1))
  prompt=$(printf '%s\n\n---\nUsing ONLY the documents above, answer the task below with exactly two lines and nothing else:\nFILE: <repo-relative path of the file to change>\nCOMMAND: <the one shell command to run the check>\n\nTask: %s\n' "$context_text" "$task")
  answer=$(printf '%s' "$prompt" | command claude -p --model "$MODEL" --effort low 2>"$WORK/$id.err")
  case "$answer" in *FILE:*) : ;; *) no_answer=$((no_answer + 1)) ;; esac
  if mentions_any "$answer" "$efile" && mentions_any "$answer" "$ecmd"; then
    passed=$((passed + 1))
  else
    failed_ids+=("$id")
    printf '%s\n' "$answer" > "$WORK/$id.out"
  fi
done < "$DATA"

if [ "$passed" -ge "$PASS_MIN" ]; then verdict=PASS; code=0; else verdict=FAIL; code=1; fi
if [ "$no_answer" -eq "$total" ]; then
  summary="helper gave no answer for any task (check claude sign-in: run claude -p by hand); not map gaps"
elif [ "${#failed_ids[@]}" -gt 0 ]; then
  summary="failures (map or recipe gaps): ${failed_ids[*]}"
else
  summary="no failures"
fi
echo "plan-regression $verdict: $passed of $total passed (need $PASS_MIN); $summary"
exit "$code"
