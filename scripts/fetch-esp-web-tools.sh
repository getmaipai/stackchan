#!/usr/bin/env bash
# Intent: download ESP Web Tools (the /install page's install button) as pinned in flasher/esp-web-tools.PIN, and keep a file only after its SHA-256 matches.
# Usage: bash scripts/fetch-esp-web-tools.sh
# Files land in host/maipai_body/_download/esp-web-tools/ (git-ignored), or in $MAIPAI_DOWNLOAD_DIR/esp-web-tools/ when that is set (the host reads the same place).
# Each file goes to a temporary name first, is checked, then moved into place. A mismatch deletes it and stops. A file already in place and correct is skipped.
# The same job in Python, used by the /install page's button: host/maipai_body/fetch_assets.py.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
PIN="$ROOT/flasher/esp-web-tools.PIN"
DEST=${MAIPAI_DOWNLOAD_DIR:-$ROOT/host/maipai_body/_download}/esp-web-tools
fail() { echo "$1" >&2; exit 1; }
[[ -f "$PIN" ]] || fail "The pin file $PIN is missing. Restore it from the project repository, then run this script again."
sha256() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi; }
setting() { sed -n "s/^$1=//p" "$PIN" | head -n 1; }
PACKAGE=$(setting package); VERSION=$(setting version); LICENSE_NAME=$(setting license)
[[ -n "$PACKAGE" && -n "$VERSION" && -n "$LICENSE_NAME" ]] || fail "$PIN is missing its package=, version= or license= line. Fix the file, then run this script again."
echo "Fetching $PACKAGE $VERSION ($LICENSE_NAME) into $DEST"
mkdir -p "$DEST" || fail "Could not create $DEST. Set MAIPAI_DOWNLOAD_DIR to a folder you can write to, then run this script again."
TEMP=""
trap '[[ -z "$TEMP" ]] || rm -f "$TEMP"' EXIT
got=0; kept=0; count=0
while read -r kind digest name url; do
  case "$kind" in ""|"#"*|package=*|version=*|license=*) continue;; esac
  [[ "$kind" == file || "$kind" == license ]] || fail "$PIN has a line that is not understood: $kind $digest $name. Fix the line, then run this script again."
  [[ "$digest" =~ ^[0-9a-f]{64}$ ]] || fail "$PIN: the checksum for $name is not 64 lowercase hex characters. Fix the line, then run this script again."
  [[ "$name" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || fail "$PIN: $name is not a plain file name. Fix the line, then run this script again."
  [[ "$url" == https://* ]] || fail "$PIN: the address for $name must start with https://. Fix the line, then run this script again."
  count=$((count + 1))
  if [[ -f "$DEST/$name" && "$(sha256 "$DEST/$name")" == "$digest" ]]; then kept=$((kept + 1)); continue; fi
  rm -f "$DEST/$name"  # a wrong file is never kept
  TEMP="$DEST/.$name.part"
  curl -fsSL --max-time 60 --max-filesize 8388608 "$url" -o "$TEMP" || fail "Could not download $name from $url. Check the internet connection, then run this script again."
  if [[ "$(sha256 "$TEMP")" != "$digest" ]]; then
    rm -f "$TEMP"; TEMP=""
    fail "$name from $url does not match the pinned SHA-256 (expected ${digest:0:12}...). The file was deleted and not used. Run this script again; if it fails again the file at that address changed, so report it at the project page."
  fi
  mv "$TEMP" "$DEST/$name"; TEMP=""
  got=$((got + 1))
done < <(grep -E '^(file|license) ' "$PIN")
[[ "$count" -gt 0 ]] || fail "$PIN lists no files. Fix the file by restoring its file lines, then run this script again."
echo "Done: $got downloaded, $kept already correct, every SHA-256 matched ($count files in $DEST)."
