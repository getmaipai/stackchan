#!/usr/bin/env bash
# Intent: make a DEV TEST release folder from a finished firmware build and sign it with the owner's DEV key, so the lab host can flash a robot
# before the real release key exists. The dev key lives outside the repo (~/.config/maipai/dev-release/, folder mode 700, key mode 600) and is never the
# release key. The folder is marked DEV TEST and TEST. The real release gate is untouched: a real release still needs the owner's key.
# Usage: bash scripts/make-dev-release.sh --build-dir BUILD [--app-image maipai-stackchan.bin] [--version X] [--board-id ID]
# Writes: ~/.config/maipai/dev-release/release/ (the folder; replaced on each run) and prints the two lines the lab host needs ([update] source and trusted_key).
# Placement: repo release tool (host). Upstream: none.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
BUILD=""; APP="maipai-stackchan.bin"; VERSION=""; BOARD=""
while (($#)); do
  case "$1" in
    --build-dir) BUILD="$2"; shift 2 ;;
    --app-image) APP="$2"; shift 2 ;;
    --version) VERSION="$2"; shift 2 ;;
    --board-id) BOARD="$2"; shift 2 ;;
    *) echo "Usage: make-dev-release.sh --build-dir BUILD [--app-image NAME] [--version X] [--board-id ID]" >&2; exit 2 ;;
  esac
done
[ -n "$BUILD" ] && [ -f "$BUILD/flasher_args.json" ] || { echo "Pass --build-dir with the finished firmware build (it holds flasher_args.json)." >&2; exit 2; }
PY="$ROOT/host/.venv/bin/python"; [ -x "$PY" ] || PY=python3
[ -n "$VERSION" ] || VERSION=$(sed -n 's/^version *= *"\(.*\)"/\1/p' "$ROOT/host/pyproject.toml" | head -1)
HOME_DIR="${MAIPAI_DEV_RELEASE_DIR:-$HOME/.config/maipai/dev-release}"
mkdir -p "$HOME_DIR"; chmod 700 "$HOME_DIR"
KEY="$HOME_DIR/dev-release-key.pem"
if [ ! -f "$KEY" ]; then
  (umask 077; PYTHONPATH="$ROOT/host" "$PY" - "$KEY" <<'PYEOF'
import subprocess, sys
from maipai_body.bodies.stackchan.firmware.openssl_cli import openssl_cli
subprocess.run([openssl_cli(), "genpkey", "-algorithm", "Ed25519", "-out", sys.argv[1]], check=True, capture_output=True)
PYEOF
  )
  chmod 600 "$KEY"; echo "made the dev signing key at $KEY (keep it out of the repo; it is not the release key)"
fi
COUNT="$HOME_DIR/build-number.txt"; N=$(( $(cat "$COUNT" 2>/dev/null || echo 0) + 1 )); printf '%s\n' "$N" > "$COUNT"
OUT="$HOME_DIR/release"
if [ -e "$OUT" ]; then mv "$OUT" "$HOME_DIR/release.old-$(date +%Y%m%d-%H%M%S)"; fi
ARGS=(--build-dir "$BUILD" --version "$VERSION" --date "$(date +%Y-%m-%d)" --build-number "$N" --dev-key "$KEY" --app-image "$APP" --output "$OUT")
[ -z "$BOARD" ] || ARGS+=(--board-id "$BOARD")
MAIPAI_RELEASE_NO_HOST_WHEEL=1 bash "$ROOT/scripts/release.sh" "${ARGS[@]}"
"$PY" "$ROOT/scripts/sign-kit-assets.py" --key "$KEY" --out "$OUT/kits" --kit "$ROOT/host/maipai_body/face_kit.mpk2"  # the vendored face kit pack, signed by the same dev key (the robot trusts it only when its build carries the dev public key)
echo
echo "DEV TEST release ready (build number $N, version $VERSION):"
echo "  [update] source = \"$OUT\""
echo "  [update] trusted_key = \"$OUT/release-key.pub.pem\""
echo "Use it on the lab host only: bash scripts/run-host-lab.sh --keep-data picks both up."
