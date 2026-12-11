#!/usr/bin/env bash
# Intent: start the StackChan host from this checkout with the environment saved in one private file, so a hand-started host and a login job run the same way.
# Usage: bash scripts/run-host.sh        (reads ~/.config/maipai/stackchan-host.env, or the file named in MAIPAI_HOST_ENV)
# Placement: host tooling. Upstream: none.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${MAIPAI_HOST_ENV:-$HOME/.config/maipai/stackchan-host.env}"
if [ ! -f "$ENV_FILE" ]; then
  echo "No host settings file at $ENV_FILE. Create it with one 'export NAME=value' line per setting (data folder, ports), then run this again." >&2
  exit 2
fi
if [ -n "$(find "$ENV_FILE" -perm +077 2>/dev/null)" ]; then
  echo "$ENV_FILE can be read by other users. Run: chmod 600 $ENV_FILE, then run this again." >&2
  exit 2
fi
set -a; . "$ENV_FILE"; set +a
if [ -z "${MAIPAI_DEV_KIT_SIGNING_KEY:-}" ]; then
  DEV_RELEASE_DIR="${MAIPAI_DEV_RELEASE_DIR:-$HOME/.config/maipai/dev-release}"
  if [ -f "$DEV_RELEASE_DIR/dev-release-key.pem" ]; then
    export MAIPAI_DEV_KIT_SIGNING_KEY="$DEV_RELEASE_DIR/dev-release-key.pem"
  fi
fi
export MAIPAI_FALLBACK_LINES_DIR="${MAIPAI_FALLBACK_LINES_DIR:-$HOME/stackchan-models/fallback-lines}"  # the canned lines the robot says when its speech server is down
cd "$ROOT/host"
if [ ! -x .venv/bin/python ]; then
  echo "There is no Python environment in $ROOT/host/.venv. Run: cd $ROOT/host && uv sync --frozen --extra kws,web-search, then run this again." >&2
  exit 2
fi
exec .venv/bin/python -m maipai_body.app
