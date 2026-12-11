#!/usr/bin/env bash
# Intent: run only the host tests the change can affect (see scripts/test-changed.py). Usage: bash scripts/test-changed.sh [--list] [paths...]
# Placement: repo gate helper. Upstream: none.
exec python3 "$(dirname "$0")/test-changed.py" "$@"
