#!/usr/bin/env bash
# Intent: print the NAME of the environment variable the lab robot.toml reads its model key from (api_key_env) when the household key file exists, else nothing.
# The lab host starts with an empty environment, so without this the model answers 401 and the robot says it could not reach the model.
# Usage: bash scripts/lab-key-env.sh <robot.toml> [key file]      The value is never printed here; run-host-lab.sh reads the file itself.
# Placement: host tooling. Upstream: none.
set -euo pipefail
toml="${1:-}"; keyfile="${2:-$HOME/.config/maipai/stackchan-home-key}"
[ -f "$toml" ] && [ -r "$keyfile" ] && [ -s "$keyfile" ] || exit 0
name="$(sed -nE 's/^[[:space:]]*api_key_env[[:space:]]*=[[:space:]]*"([A-Za-z_][A-Za-z0-9_]*)".*/\1/p' "$toml" | head -1)"
[ -n "$name" ] && echo "$name"
exit 0
