#!/usr/bin/env bash
# Intent: turn one finished firmware build into a signed release folder: the images, flash-manifest.json (signed), a detached signature
# over the app image (`.sig`, for units that check the whole image), the signed update header (`.hdr` and `.hdr.sig`, with the build number), the public key, and a key scan. Never builds firmware.
# Usage: bash scripts/release.sh --build-dir BUILD --version 1.0.0 --date YYYY-MM-DD --build-number N (--signing-key PATH | --test-key) [--output DIR] [--app-image NAME] [--board-id ID]
#   --board-id: the board the image is built for (default m5cores3, the unit's CONFIG_MAIPAI_BOARD_ID); the unit refuses a header for another board.
#   --build-number: a whole number that only ever goes up; the unit refuses an update whose number is not higher than its own. A real release must be
#   higher than the number in --last-build-file (default dist/last-build-number.txt, written after a real release); a test release does not touch it.
#   --dev-key PATH signs a test release with the owner's DEV key (scripts/make-dev-release.sh makes it); the folder is marked DEV TEST and TEST, and the real key and the real gate are untouched.
#   --test-key makes a throwaway key and a folder marked TEST: a test release can never be mistaken for a real one.
#   The real key is the owner's; it is never a command-line value, only a file path.
#   The unit firmware version (the app version the image reports, e.g. 1.6.2-maipai.1) is read from the build's project_description.json (project_version), or
#   given with --unit-version. It goes into unit-version.json, signed with the release key and listed in SHA256SUMS: the host reads it as the firmware it expects.
#   (The pinned flash-manifest schema refuses extra fields, so the version cannot ride in flash-manifest.json itself.)
#   The host wheel (cd host; uv build --wheel --offline) goes into the folder and the signed list; its version must equal --version.
# Placement: repo release tool (host). Upstream: none.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
GATE=auto; MINISIGN_KEY=""; BUILD=""; VERSION=""; DATE=""; KEY=""; DEV=""; TEST=0; OUT=""; APP="xiaozhi.bin"; NUMBER=""; LAST=""; BOARD="m5cores3"; UNIT_VERSION=""
while (($#)); do
  case "$1" in
    --build-dir) BUILD="$2"; shift 2 ;;
    --version) VERSION="$2"; shift 2 ;;
    --date) DATE="$2"; shift 2 ;;
    --signing-key) KEY="$2"; shift 2 ;;
    --test-key) TEST=1; shift ;;
    --dev-key) TEST=1; DEV="$2"; shift 2 ;;
    --output) OUT="$2"; shift 2 ;;
    --app-image) APP="$2"; shift 2 ;;
    --build-number) NUMBER="$2"; shift 2 ;;
    --board-id) BOARD="$2"; shift 2 ;;
    --unit-version) UNIT_VERSION="$2"; shift 2 ;;
    --with-gate) GATE=1; shift ;;
    --minisign-key) MINISIGN_KEY="$2"; shift 2 ;;
    --last-build-file) LAST="$2"; shift 2 ;;
    *) echo "Usage: release.sh --build-dir BUILD --version X --date YYYY-MM-DD (--signing-key PATH | --test-key) [--output DIR] [--app-image NAME] [--board-id ID] [--unit-version V] --build-number N [--last-build-file FILE]" >&2; exit 2 ;;
  esac
done
[ -n "$BUILD" ] && [ -f "$BUILD/flasher_args.json" ] || { echo "Pass --build-dir with the finished build (it holds flasher_args.json)." >&2; exit 2; }
[ ! -e "$BUILD/DEV-KEY-BUILD" ] || { echo "This build carries the developer update key (marker $BUILD/DEV-KEY-BUILD). A release uses the release key only: build again without FW_DEV_PUBKEY." >&2; exit 2; }
[ -n "$VERSION" ] && [ -n "$DATE" ] || { echo "Pass --version and --date YYYY-MM-DD." >&2; exit 2; }
[[ "$NUMBER" =~ ^[1-9][0-9]{0,9}$ ]] && [ "$NUMBER" -lt 2147483648 ] || { echo "Pass --build-number N, a whole number from 1 up, below 2147483648, that is higher than the last release's." >&2; exit 2; }
if [ -z "$UNIT_VERSION" ] && [ -f "$BUILD/project_description.json" ]; then
  UNIT_VERSION=$(python3 -c 'import json,sys; v=json.load(open(sys.argv[1])).get("project_version"); print(v if isinstance(v,str) else "")' "$BUILD/project_description.json" 2>/dev/null || true)
fi
if [ -n "$UNIT_VERSION" ] && ! [[ "$UNIT_VERSION" =~ ^[0-9]+(\.[0-9]+)*([-+][0-9A-Za-z.+-]*)?$ ]]; then
  echo "The unit firmware version '$UNIT_VERSION' is not a version like 1.6.2-maipai.1. Fix project_version in $BUILD/project_description.json or pass --unit-version, then run again." >&2; exit 2
fi
[ -n "$LAST" ] || LAST="$ROOT/dist/last-build-number.txt"
if [ "$TEST" = 0 ] && [ -f "$LAST" ]; then
  case "$(tr -d '[:space:]' < "$LAST")" in
    ''|*[!0-9]*) echo "The last-build file '$LAST' holds no build number. Fix it to the last released number (digits only), then run again." >&2; exit 2 ;;
  esac
fi
if [ "$TEST" = 0 ] && [ -f "$LAST" ] && [ "$NUMBER" -le "$(tr -dc 0-9 < "$LAST")" ]; then echo "Build number $NUMBER is not higher than the last release ('$(cat "$LAST")'). Use a higher number." >&2; exit 2; fi
if [ "$TEST" = 1 ] && [ -n "$KEY" ]; then echo "Use --test-key (or --dev-key) or --signing-key, not both." >&2; exit 2; fi
if [ -n "$DEV" ] && [ ! -f "$DEV" ]; then echo "The dev signing key file $DEV does not exist. Run scripts/make-dev-release.sh, which makes it." >&2; exit 2; fi
if [ "$TEST" = 0 ] && [ -z "$KEY" ]; then echo "Pass --signing-key PATH (the owner's release key file), or --test-key for a dry run." >&2; exit 2; fi
[ -n "$OUT" ] || OUT="$ROOT/dist/stackchan-release-$DATE$(if [ "$TEST" = 1 ]; then echo -TEST; fi)"
PY=python3; [ -x "$ROOT/host/.venv/bin/python" ] && PY="$ROOT/host/.venv/bin/python"
export PYTHONPATH="$ROOT/host${PYTHONPATH:+:$PYTHONPATH}"
if [ -d "$OUT" ] && [ -n "$(ls -A "$OUT" 2>/dev/null)" ]; then echo "The output folder '$OUT' already holds files. Use an empty folder or remove it, so nothing from an earlier release is published with this one." >&2; exit 2; fi
# The release gate (decision 23): the checks, the security scan, the exposure suite and the tests all run first, and any failure stops the release.
# A step the scan or the suite could not run counts as a failure too. A real release always runs it; a --test-key dry run runs it only with --with-gate.
if [ "$GATE" = auto ]; then if [ "$TEST" = 0 ]; then GATE=1; else GATE=0; fi; fi
EVIDENCE=$(mktemp -d)
if [ "$GATE" = 1 ]; then
  cd "$ROOT"
  gate() { local name="$1"; shift; echo "release gate: $name ..."; if ! "$@" > "$EVIDENCE/$name.txt" 2>&1; then echo "release gate: $name FAILED. Nothing was built. Read $EVIDENCE/$name.txt, fix it, then run the release again." >&2; exit 1; fi; }
  gate check bash scripts/check.sh
  gate host-env bash scripts/build-clean-host-env.sh
  gate security-scan python3 scripts/security-scan.py
  gate exposure python3 scripts/exposure-test.py
  gate tests bash scripts/test-all.sh
  if grep -h -E '^\[(NOT RUN|FAIL)\]' "$EVIDENCE/security-scan.txt" "$EVIDENCE/exposure.txt" > "$EVIDENCE/not-run.txt" && [ -s "$EVIDENCE/not-run.txt" ]; then
    echo "release gate: a scan step did not run or failed:" >&2; cat "$EVIDENCE/not-run.txt" >&2; echo "Install the missing tool or fix the finding, then run the release again." >&2; exit 1
  fi
  # The web flasher trusts only the keys pinned in flasher/trusted-keys.json: an empty list, or one without this signing key, stops a real release.
  if [ "$TEST" = 0 ]; then  # a test release is flashed with the "test release" box, so it carries no pinned key
  "$PY" scripts/pinned-key-check.py flasher/trusted-keys.json "$KEY" || { echo "release gate: pinned-key FAILED. Nothing was built. Fix flasher/trusted-keys.json as said above, then run the release again." >&2; exit 1; }
  "$PY" scripts/plain-link-proof-check.py || { echo "release gate: plain-link proof FAILED. Nothing was built. Read the message above, then run the release again." >&2; exit 1; }
  fi
  echo "release gate: passed"
fi
WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
# The host wheel (decision 38): the signed list must name exactly one wheel, and its version must be the release version. It is built before the
# output folder exists, so a wrong version or a missing tool leaves nothing behind. `--offline` keeps the build to what uv already has cached.
NO_WHEEL=0
if [ "${MAIPAI_RELEASE_NO_HOST_WHEEL:-}" = 1 ]; then
  # Test only: the flasher tests check the signing, not the wheel. A real release always carries the wheel.
  [ "$TEST" = 1 ] || { echo "MAIPAI_RELEASE_NO_HOST_WHEEL is for test releases only. Remove it, or add --test-key. Nothing was released." >&2; exit 2; }
  NO_WHEEL=1
else
  command -v uv >/dev/null 2>&1 || { echo "uv is not installed, so the host wheel cannot be built. Install it (brew install uv), then run the release again. Nothing was released." >&2; exit 1; }
  if ! (cd "$ROOT/host" && uv build --wheel --offline --out-dir "$WORK/wheel" . > "$WORK/wheel-build.txt" 2>&1); then
    echo "The host wheel could not be built (see the end of $WORK/wheel-build.txt: $(tail -n 1 "$WORK/wheel-build.txt")). Run \`uv build --wheel\` once in host/ while online so the build tool is cached, then run the release again. Nothing was released." >&2; exit 1
  fi
  WHEEL_FILES=("$WORK"/wheel/*.whl)
  if [ "${#WHEEL_FILES[@]}" != 1 ] || [ ! -f "${WHEEL_FILES[0]}" ]; then echo "The host build made ${#WHEEL_FILES[@]} wheel files and the release needs exactly one. Remove host/dist and any stray build output, then run the release again. Nothing was released." >&2; exit 1; fi
  WHEEL_NAME=$(basename "${WHEEL_FILES[0]}"); WHEEL_VERSION=$(echo "$WHEEL_NAME" | cut -d- -f2)
  "$PY" - "$VERSION" "$WHEEL_VERSION" <<'PY' || { echo "The release version is $VERSION but the host wheel is version $WHEEL_VERSION. Make host/pyproject.toml say $VERSION (or pass --version $WHEEL_VERSION), then run the release again. Nothing was released." >&2; exit 2; }
import sys
release, wheel = sys.argv[1:3]
try:
    from packaging.version import Version

    same = Version(release) == Version(wheel)
except Exception:
    same = release == wheel
raise SystemExit(0 if same else 1)
PY
fi
mkdir -p "$OUT"
if [ "$TEST" = 1 ] && [ -n "$DEV" ]; then
  # A development build: signed with the owner's DEV key (never the release key), for the lab host only. It still carries the TEST marker so it can never pass for a release.
  KEY="$DEV"
  printf 'DEV TEST release: signed with a development key, for a lab host only. It must never be published or installed on a robot that is not a test robot.\n' > "$OUT/DEV-TEST-RELEASE.txt"
  printf 'This folder was signed with a development test key. It must never be published or installed on a real robot.\n' > "$OUT/TEST-KEY-NOT-FOR-RELEASE.txt"
elif [ "$TEST" = 1 ]; then
  KEY="$WORK/test-key.pem"
  "$PY" - "$KEY" <<'PY'
import subprocess, sys
from maipai_body.bodies.stackchan.firmware.openssl_cli import openssl_cli
subprocess.run([openssl_cli(), "genpkey", "-algorithm", "Ed25519", "-out", sys.argv[1]], check=True, capture_output=True)
PY
  printf 'This folder was signed with a throwaway test key. It must never be published or installed on a real robot.\n' > "$OUT/TEST-KEY-NOT-FOR-RELEASE.txt"
fi
[ -f "$KEY" ] || { echo "The signing key file $KEY does not exist." >&2; exit 2; }
"$PY" -m maipai_body.bodies.stackchan.firmware.flash_manifest build --build-dir "$BUILD" --release-dir "$OUT" --version "$VERSION" --date "$DATE" --key "$KEY" --out "$OUT/flash-manifest.json"
# The unit firmware version, signed with the release key (same signing as the manifest), so the host can tell a robot's firmware is older than this release.
if [ -n "$UNIT_VERSION" ]; then
"$PY" - "$KEY" "$OUT" "$UNIT_VERSION" "$VERSION" <<'PY'
import json, sys
from pathlib import Path
from maipai_body.bodies.stackchan.firmware.flash_manifest import sign_manifest
key, out, unit, release = sys.argv[1], Path(sys.argv[2]), sys.argv[3], sys.argv[4]
signed = sign_manifest({"unit_version": unit, "release_version": release}, key)
(out / "unit-version.json").write_text(json.dumps(signed, sort_keys=True, indent=2) + "\n")
PY
else
  echo "release: no unit firmware version found (the build has no project_description.json project_version and --unit-version was not given). This release will not tell a host which firmware to expect, so no older-firmware line shows. Pass --unit-version, then run again to include it." >&2
fi
"$PY" - "$KEY" "$OUT" "$APP" <<'PY'
import subprocess, sys
from pathlib import Path
from maipai_body.bodies.stackchan.firmware.openssl_cli import openssl_cli
key, out, app = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
image = out / app
if not image.is_file():
    raise SystemExit(f"The app image {app} is not in the release folder. Pass --app-image with its file name.")
sig = subprocess.run([openssl_cli(), "pkeyutl", "-sign", "-rawin", "-inkey", key, "-in", str(image)], check=True, capture_output=True).stdout
(out / f"{app}.sig").write_bytes(sig)
pub = subprocess.run([openssl_cli(), "pkey", "-in", key, "-pubout"], check=True, capture_output=True).stdout
(out / "release-key.pub.pem").write_bytes(pub)
PY
# The signed update header (docs/plan/signed-update-anti-rollback.md): the build number, image length and image hash in 56 bytes, signed; the unit refuses a build number that is not higher.
"$PY" - "$KEY" "$OUT" "$APP" "$NUMBER" "$BOARD" <<'PY'
import sys
from pathlib import Path
from maipai_body.bodies.stackchan.firmware.update_header import HEADER_LEN, build_header, sign_package
key, out, app, number, board = sys.argv[1], Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]), sys.argv[5].encode()
package = sign_package(build_header(number, (out / app).read_bytes(), board), key)  # the board id is the unit's CONFIG_MAIPAI_BOARD_ID
(out / f"{app}.hdr").write_bytes(package[:HEADER_LEN])
(out / f"{app}.hdr.sig").write_bytes(package[HEADER_LEN:])
PY
# Verify what was just made, as the host's update path and `stackchan flash` do.
"$PY" - "$OUT" "$APP" "$BOARD" <<'PY'
import json, sys
from pathlib import Path
from maipai_body.bodies.stackchan.firmware.flash_manifest import verify_detached, verify_manifest
from maipai_body.bodies.stackchan.firmware.update_header import verify_package
out, app, board = Path(sys.argv[1]), sys.argv[2], sys.argv[3].encode()
pub = out / "release-key.pub.pem"
manifest = json.loads((out / "flash-manifest.json").read_text())
assert verify_manifest(manifest, pub), "the manifest signature does not verify"
if (out / "unit-version.json").is_file():
    assert verify_manifest(json.loads((out / "unit-version.json").read_text()), pub), "the unit-version.json signature does not verify"
assert verify_detached((out / app).read_bytes(), (out / f"{app}.sig").read_bytes(), pub), "the image signature does not verify"
verdict = verify_package((out / f"{app}.hdr").read_bytes() + (out / f"{app}.hdr.sig").read_bytes(), (out / app).read_bytes(), pub, installed_build=None, board_id=board)
assert verdict.ok, verdict.reason
print("release: manifest, image and update header signatures verify")
PY
[ "$NO_WHEEL" = 1 ] || cp "${WHEEL_FILES[0]}" "$OUT/$WHEEL_NAME"  # before the signed list, so SHA256SUMS names exactly this one wheel
# Evidence bundle: SBOM, the gate outputs, signed checksums of everything in the release folder.
if command -v syft >/dev/null 2>&1; then
  syft "dir:$ROOT/host" --exclude "./.venv" --exclude "./tests" --exclude "**/node_modules" -q -o cyclonedx-json="$EVIDENCE/sbom-host.cdx.json" >/dev/null 2>&1 || { echo "The SBOM could not be written (syft failed). Nothing was released." >&2; exit 1; }
elif [ "$TEST" = 0 ]; then
  echo "syft is not installed, so no SBOM can be written. Install it (brew install syft) and run again." >&2; exit 1
else
  echo "release: syft is not installed; this test release has no SBOM." >&2
fi
mkdir -p "$OUT/evidence"; cp "$EVIDENCE"/*.txt "$EVIDENCE"/*.json "$OUT/evidence/" 2>/dev/null || true
if [ "$TEST" = 0 ] && [ -z "$MINISIGN_KEY" ]; then echo "Pass --minisign-key PATH (the owner's minisign secret key file) for a real release." >&2; exit 2; fi
if ! command -v minisign >/dev/null 2>&1; then
  [ "$TEST" = 1 ] && echo "release: minisign is not installed; this test release has no signed checksums." >&2 || { echo "minisign is not installed (brew install minisign)." >&2; exit 1; }
else
if [ "$TEST" = 1 ]; then MINISIGN_KEY="$WORK/minisign.key"; minisign -G -W -f -p "$WORK/minisign.pub" -s "$MINISIGN_KEY" >/dev/null; fi
cp "${MINISIGN_KEY%.key}.pub" "$OUT/minisign.pub" 2>/dev/null || { [ "$TEST" = 1 ] && cp "$WORK/minisign.pub" "$OUT/minisign.pub"; }
(cd "$OUT" && find . -type f ! -name SHA256SUMS ! -name 'SHA256SUMS.minisig' | sort | xargs shasum -a 256 > SHA256SUMS)
minisign -S -s "$MINISIGN_KEY" -m "$OUT/SHA256SUMS" -x "$OUT/SHA256SUMS.minisig" >/dev/null
[ "$TEST" = 1 ] && minisign -V -p "$WORK/minisign.pub" -m "$OUT/SHA256SUMS" -x "$OUT/SHA256SUMS.minisig" >/dev/null
(cd "$OUT" && tar czf "release-evidence.tar.gz" evidence SHA256SUMS SHA256SUMS.minisig minisign.pub 2>/dev/null)
fi
python3 "$ROOT/scripts/check-no-keys.py" "$OUT" >/dev/null || { echo "A key-shaped value is in the release folder. Nothing was released." >&2; exit 1; }
if [ "$TEST" = 0 ]; then mkdir -p "$(dirname "$LAST")" && printf '%s\n' "$NUMBER" > "$LAST"; fi
echo "release: ok -> $OUT"
