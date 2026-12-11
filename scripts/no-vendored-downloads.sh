#!/usr/bin/env bash
# Intent: third-party downloads are fetched, never tracked (org rule docs/RELEASES-AND-DEPENDENCIES.md). Fails when a tracked file path is a copy of
# ESP Web Tools (flasher/vendor/esp-web-tools*) or sits in the download folder (host/maipai_body/_download/). Exit code only; zero model tokens.
# The files come from scripts/fetch-esp-web-tools.sh or the /install page's download button, pinned in flasher/esp-web-tools.PIN.
set -eu
cd "$(dirname "$0")/.."
bad=$(git ls-files -- 'flasher/vendor/esp-web-tools*' 'host/maipai_body/_download/*' || true)
if [ -n "$bad" ]; then
  echo "$bad" >&2
  echo "downloads: the files above are tracked, but downloaded files must never be committed. Remove them with: git rm -r --cached <path> (keep nothing under flasher/vendor/esp-web-tools* or host/maipai_body/_download/), then run bash scripts/fetch-esp-web-tools.sh to download them." >&2
  exit 1
fi
