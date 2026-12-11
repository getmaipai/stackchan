#!/usr/bin/env bash
# Intent: build the three arcade-spike demos with strict flags, run them (full 320 x 240 view and 320 x 192 and 320 x 160 windows), write PPM frames and counters to .runs/arcade-spike/.
# Placement: host-side feasibility spike. Usage: bash scripts/arcade-spike/build.sh [OUTDIR]
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../.." && pwd)"
out="${1:-$root/.runs/arcade-spike}"
bin="$out/bin"
mkdir -p "$bin"
for d in road runner raycast; do
  cc -std=c99 -Wall -Wextra -Werror -O2 -I"$here" -o "$bin/${d}_demo" "$here/${d}_demo.c" -lm
  for vh in 240 192 160; do
    mkdir -p "$out/${d}_${vh}"
    "$bin/${d}_demo" "$out" "$vh"
  done
done
python3 "$here/frames_to_png.py" "$out"
echo "arcade-spike: built and ran 3 demos, frames and counters in $out"
