#!/usr/bin/env bash
# Intent: block British spellings (American only), any mention of projects we studied (private word list), em dashes and filler words in
# staged files and in a commit message, with a one-line verdict. Zero model tokens.
# Usage: hygiene-check.sh [--msg FILE] [paths...]   (no paths: staged files)
# Word list: $NO_MENTION_WORDS or ~/.config/maipai/no-mention-words.txt (one word or phrase per line, never committed).
# Allowed places for factual notices: LICENSE, NOTICE, THIRD-PARTY*, lines starting "# Upstream:" in patches, and provenance records (source name, URL, commit, hashes) of vendored geometry under scripts/virtual-unit/model/.
set -u
WORDS="${NO_MENTION_WORDS:-$HOME/.config/maipai/no-mention-words.txt}"
MSG=""; PATHS=()
while [ $# -gt 0 ]; do
  case "$1" in --msg) MSG="$2"; shift 2;; *) PATHS+=("$1"); shift;; esac
done
if [ ${#PATHS[@]} -eq 0 ]; then
  while IFS= read -r f; do PATHS+=("$f"); done < <(git diff --cached --name-only --diff-filter=ACMR 2>/dev/null)
fi
bad=0; out=""
[ -f "$WORDS" ] || { echo "hygiene: FAIL word list missing ($WORDS); create it (one name per line, outside the repo)"; exit 2; }
scan() { # $1 label, stdin text
  local label="$1" text hits
  text="$(cat)"
  hits="$(printf '%s\n' "$text" | grep -n -i -F -f "$WORDS" | head -5)"
  [ -n "$hits" ] && { bad=1; out+="  mention in $label:"$'\n'"$(printf '%s\n' "$hits" | sed 's/^/    /')"$'\n'; }
  if printf '%s' "$text" | grep -q $'\xe2\x80\x94'; then bad=1; out+="  em dash in $label"$'\n'; fi
  hits="$(printf '%s\n' "$text" | grep -n -i -E '\b(delve|seamless(ly)?|robust|leverage|empower|streamline|game-changer)\b' | head -3)"
  [ -n "$hits" ] && { bad=1; out+="  filler word in $label:"$'\n'"$(printf '%s\n' "$hits" | sed 's/^/    /')"$'\n'; }
}
for f in ${PATHS[@]+"${PATHS[@]}"}; do
  [ -f "$f" ] || continue
  case "$(basename "$f")" in LICENSE*|NOTICE*|THIRD-PARTY*|hygiene-check.sh) continue;; esac
  case "$f" in host/spec-vendor/*) continue;; esac
  case "$f" in docs/design/game-names.md|schema/game-names.json|scripts/banned-game-names.txt) continue;; esac  # the rule's own doc and data name the marks on purpose (owner rule 2026-11-19); banned-names-check.py still guards every other file
  case "$f" in scripts/virtual-unit/model/source/*|scripts/virtual-unit/model/SOURCE.md|scripts/virtual-unit/model/MATCH.md) continue;; esac  # provenance records of vendored geometry (owner, 2026-11-18)  # verbatim snapshot of our commons spec; the drift check owns it
  case "$f" in *.png|*.jpg|*.webp|*.mp4|*.bin|*.gz|*.woff*|*.ico) continue;; esac
  scan "$f" < <(grep -v -E '^[+ ]?# Upstream:' "$f")
done
[ -n "$MSG" ] && [ -f "$MSG" ] && scan "commit message" < "$MSG"
# American spelling (owner rule 2026-11-16): scripts/spelling-check.py with the allow-list scripts/spelling-allow.txt.
HERE="$(cd "$(dirname "$0")" && pwd)"
existing=(); for f in ${PATHS[@]+"${PATHS[@]}"}; do [ -f "$f" ] && case "$f" in host/spec-vendor/*) ;; *) existing+=("$f");; esac; done
if [ ${#existing[@]} -gt 0 ]; then
  spell="$(python3 "$HERE/spelling-check.py" --root "$(cd "$HERE/.." && pwd)" "${existing[@]}" 2>&1)" || { bad=1; out+="$(printf '%s\n' "$spell" | grep -v '^spelling: FAIL' | head -8 | sed 's/^/  /')"$'\n'; }
fi
if [ -n "$MSG" ] && [ -f "$MSG" ]; then
  hit="$(grep -n -i -E 'colour|behaviour|centre|licence|favourite|cancelled|catalogue' "$MSG" | head -3)"
  [ -n "$hit" ] && { bad=1; out+="  British spelling in commit message (use American):"$'\n'"$(printf '%s\n' "$hit" | sed 's/^/    /')"$'\n'; }
fi
# Trademarked game names (owner rule 2026-11-19): scripts/banned-names-check.py, list scripts/banned-game-names.txt, exemptions scripts/banned-game-names-allow.txt.
if [ ${#existing[@]} -gt 0 ]; then
  names="$(python3 "$HERE/banned-names-check.py" "${existing[@]}" 2>&1)" || { bad=1; out+="$(printf '%s\n' "$names" | head -12 | sed 's/^/  /')"$'\n'; }
fi
if [ $bad -eq 0 ]; then echo "hygiene: ok (${#PATHS[@]} files)"; exit 0; fi
echo "hygiene: FAIL"; printf '%s' "$out"; exit 1
