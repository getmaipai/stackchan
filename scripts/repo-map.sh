#!/usr/bin/env bash
# Intent: regenerate the repo index (docs/design/INDEX.md front page and docs/design/index/<area>.md); `--check` exits 1 when any file is stale. Zero model tokens.
# Usage: repo-map.sh [--check]   (the generator is scripts/repo-map.py; check.sh runs --check and the pre-commit hook regenerates)
exec python3 "$(dirname "$0")/repo-map.py" "$@"
