#!/usr/bin/env bash
# Intent: keep the debug file of one build so a later crash can be decoded against the exact image: copies the ELF, map and sdkconfig to ~/stackchan-builds/<elf>/ (foundation 60, U40-1).
# Usage: bash scripts/fw-save-elf.sh BUILD_DIR     Prints one line: the elf id (first 9 hex of the ELF SHA-256, the id the unit reports) and the folder.
# Placement: repo dev tool (host). Upstream: scripts/fw-build.sh calls it after every build.
set -euo pipefail
B=${1:?Usage: fw-save-elf.sh BUILD_DIR}
ELF="$B/maipai-stackchan.elf"
[ -f "$ELF" ] || { echo "No ELF at $ELF. Build the image first (scripts/fw-build.sh), then save it." >&2; exit 1; }
ID=$(shasum -a 256 "$ELF" | cut -c1-9)
STORE=${MAIPAI_BUILD_STORE:-$HOME/stackchan-builds}
D="$STORE/$ID"
mkdir -p "$D"
cp -f "$ELF" "$D/"
cp -f "$B/maipai-stackchan.map" "$D/" 2>/dev/null || true
for f in "$B/../sdkconfig.f"*; do [ -f "$f" ] && cp -f "$f" "$D/" || true; done
echo "elf $ID saved in $D"
