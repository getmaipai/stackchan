#!/usr/bin/env bash
# Intent: no trace of the old face system anywhere (owner rule, 2026-11-21): the face is the embedded kit character and nothing else. This sweep looks for the names of the
# retired parts in every tracked or new file of firmware/, host/, docs/ and scripts/ and prints one line per hit; zero hits is exit 0. Zero model tokens.
# Names searched (case blind): the face_set word list file, the procedural face, face styles (face style, face_style), the Stock face, look, style, skin and recipe (also the stock
# entry of a recipe table), the big_eyes style word, legacy_face_words, the v10 pack and the MF_STYLE ids of the old setup record.
# Exclusions, kept short on purpose (each is a file set that cannot be edited without breaking something else):
#   firmware/patches/                 the replay history of ORDER: git apply needs the old lines to be there, and the deletion patches name what they delete in their Intent lines.
#   host/maipai_body/bodies/stackchan/firmware/patches/   the old base's patch folder, replayed the same way (release.sh reads it).
#   docs/design/INDEX.md, docs/dev/feature-ledger.md and .html   generated maps that quote the header line of every history patch above (scripts/repo-map.sh and scripts/feature-ledger.py write them).
#   scripts/face-trace-check.sh       this file holds the words.
# Usage: bash scripts/face-trace-check.sh. Placement: repo gate (called by scripts/check.sh). Upstream: none.
set -eu
cd "$(dirname "$0")/.."
PATTERN='\bface_set\b|procedural face|face[ _]styles?\b|stock (face|look|style|skin|recipe)|"(name|palette|title)": "stock"|\bbig_eyes\b|legacy_face_words|v10 pack|pack v10|MF_STYLE'
SKIP='^(firmware/patches/|host/maipai_body/bodies/stackchan/firmware/patches/|docs/design/INDEX\.md$|docs/design/index/|docs/dev/feature-ledger\.(md|html)$|scripts/face-trace-check\.sh$)'
hits=$(git ls-files -co --exclude-standard -- firmware host docs scripts | grep -vE "$SKIP" | while IFS= read -r f; do [ -f "$f" ] && printf '%s\0' "$f"; done | xargs -0 grep -InEi -e "$PATTERN" 2>/dev/null || true)
if [ -n "$hits" ]; then
    printf '%s\n' "$hits" | cut -c1-200
    n=$(printf '%s\n' "$hits" | wc -l | tr -d ' ')
    echo "face-trace: FAIL, $n line(s) still name the old face system. Delete or reword them (the face is the embedded kit character), then run this again."
    exit 1
fi
echo "face-trace: ok (no trace of the old face system)"
