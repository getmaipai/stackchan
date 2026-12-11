#!/usr/bin/env bash
# Intent: print the path of the vendored spec snapshot (host/spec-vendor/spec).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
printf '%s\n' "$ROOT/host/spec-vendor/spec"
