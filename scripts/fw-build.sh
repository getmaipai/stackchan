#!/usr/bin/env bash
# Intent: build one firmware image from a patched tree. Usage: bash scripts/fw-build.sh TREE devgap|devidle|plain|bench|gate|talkover|linkpsk|aec|heap|avatar|cam640|full|irnfc|nofont|nofontbench|lean|leanbench|cloudtest [JOBS]
#   plain = the shipped image; bench = serial tools and face bench plus the memory line; gate = the plain image plus the memory line;
#   talkover = bench plus the MIC3 reading (patch SF15); linkpsk = bench plus the link key calls (patch SF21); aec = bench plus the echo canceller and wake-word interruption (patch SF29).
# The compiler cache (ccache) is on when installed: object files are reused across trees under the same parent folder. MAIPAI_FW_CCACHE=off turns it off.
# TREE is the folder scripts/fw-rebuild.sh made (it holds firmware/). Output: TREE/firmware/build-<kind>/ and a line "BUILD OK" or a failure.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
TREE=${1:?Usage: fw-build.sh TREE devgap|devidle|plain|bench|gate|talkover|linkpsk|aec|heap|avatar|cam640|full|irnfc|nofont|nofontbench|lean|leanbench|cloudtest [JOBS]}
KIND=${2:-nofont}   # decision 37: the shipped image is the nofont kind (asset store on); plain (no store) is a bench and development kind
NCPU=$(sysctl -n hw.ncpu 2>/dev/null || nproc 2>/dev/null || echo 4)
JOBS=${3:-$(( NCPU * 2 / 3 < 2 ? 2 : NCPU * 2 / 3 ))}   # two thirds of the cores (the build runs at nice 15, so other work stays usable); pass a number to override
FW="$TREE/firmware"
[ -d "$FW" ] || { echo "$FW is missing. Run scripts/fw-rebuild.sh first." >&2; exit 1; }
# The committed overlay files are copied in so the tree always builds from what the repo holds.
cp "$ROOT/firmware/configs/sdkconfig.bench.defaults" "$ROOT/firmware/configs/sdkconfig.gate.defaults" "$ROOT/firmware/configs/sdkconfig.talkover.defaults" "$ROOT/firmware/configs/sdkconfig.linkpsk.defaults" "$ROOT/firmware/configs/sdkconfig.aec.defaults" "$ROOT/firmware/configs/sdkconfig.heaptrace.defaults" "$ROOT/firmware/configs/sdkconfig.devdebug.defaults" "$ROOT/firmware/configs/sdkconfig.avatar.defaults" "$ROOT/firmware/configs/sdkconfig.cam640.defaults" "$ROOT/firmware/configs/sdkconfig.full.defaults" "$ROOT/firmware/configs/sdkconfig.irnfc.defaults" "$ROOT/firmware/configs/sdkconfig.nofont.defaults" "$ROOT/firmware/configs/sdkconfig.scantest.defaults" "$ROOT/firmware/configs/sdkconfig.lean.defaults" "$ROOT/firmware/configs/sdkconfig.cloudtest.defaults" "$ROOT/firmware/configs/sdkconfig.cloudtest.late.defaults" "$ROOT/firmware/configs/sdkconfig.idlestream.defaults" "$FW/"
case "$KIND" in
    plain) OVERLAYS="" ;;
    nofont) OVERLAYS="sdkconfig.nofont.defaults" ;;
    devcapture) OVERLAYS="sdkconfig.nofont.defaults;sdkconfig.devcapture.defaults" ;;  # patch SF177: the shipped kind plus the development screen capture (a bench image, never released; the overlay file comes with the patch)
    devaec) OVERLAYS="sdkconfig.nofont.defaults;sdkconfig.devcapture.defaults;sdkconfig.talkover.defaults;sdkconfig.aec.defaults" ;;  # the dev capture image plus the echo reference (MIC3) and the echo canceller, so the unit hears itself less while it speaks
    devidle) OVERLAYS="sdkconfig.nofont.defaults;sdkconfig.devcapture.defaults;sdkconfig.idlestream.defaults" ;;  # patch IS01: the dev capture image plus idle streaming of voiced Opus over the microphone lease and its bench counters (a bench image, never released)
    devgap) OVERLAYS="sdkconfig.nofont.defaults;sdkconfig.devcapture.defaults;sdkconfig.gaptrace.defaults" ;;  # patch SF290: the dev capture image plus one GAP line per reply and a GAPWHO line per gap (a bench image, never released)
    devdebug) OVERLAYS="sdkconfig.nofont.defaults;sdkconfig.devcapture.defaults;sdkconfig.devdebug.defaults" ;;  # the dev capture image plus comprehensive heap poisoning (foundation 60): soaks only, never released
    scantest) OVERLAYS="sdkconfig.nofont.defaults;sdkconfig.scantest.defaults" ;;  # patch SF158: the shipped kind with the cable Wi-Fi scan on, for the bench only
    nofontbench) OVERLAYS="sdkconfig.bench.defaults;sdkconfig.gate.defaults;sdkconfig.nofont.defaults" ;;  # the bench image without the stock text font: snapshots and captions can be checked
    lean) OVERLAYS="sdkconfig.lean.defaults" ;;  # patch SF85: no stock text font and no stock apps' pictures
    cloudtest) OVERLAYS="sdkconfig.cloudtest.defaults" ;;  # patch SF96: the cloud brain test image (never the default, never released)
    leanbench) OVERLAYS="sdkconfig.bench.defaults;sdkconfig.gate.defaults;sdkconfig.lean.defaults" ;;  # patch SF80: the plain image without the stock text font in the assets partition
    bench) OVERLAYS="sdkconfig.bench.defaults;sdkconfig.gate.defaults" ;;
    gate)  OVERLAYS="sdkconfig.gate.defaults" ;;
    talkover) OVERLAYS="sdkconfig.bench.defaults;sdkconfig.gate.defaults;sdkconfig.talkover.defaults" ;;
    linkpsk) OVERLAYS="sdkconfig.bench.defaults;sdkconfig.gate.defaults;sdkconfig.linkpsk.defaults" ;;
    aec) OVERLAYS="sdkconfig.bench.defaults;sdkconfig.gate.defaults;sdkconfig.aec.defaults" ;;
    avatar) OVERLAYS="sdkconfig.bench.defaults;sdkconfig.gate.defaults;sdkconfig.linkpsk.defaults;sdkconfig.avatar.defaults" ;;
    cam640) OVERLAYS="sdkconfig.bench.defaults;sdkconfig.gate.defaults;sdkconfig.cam640.defaults" ;;
    irnfc) OVERLAYS="sdkconfig.bench.defaults;sdkconfig.gate.defaults;sdkconfig.irnfc.defaults" ;;
    full) OVERLAYS="sdkconfig.full.defaults" ;;
    heap) OVERLAYS="sdkconfig.bench.defaults;sdkconfig.gate.defaults;sdkconfig.aec.defaults;sdkconfig.heaptrace.defaults" ;;
    *) echo "Unknown image kind $KIND. Use nofont (the shipped kind), plain, bench or gate; see the usage line at the top of this file." >&2; exit 1 ;;
esac
# shellcheck disable=SC1091
. "$ROOT/scripts/fw-env.sh"
export MAIPAI_TAILNET=y
if [ "${MAIPAI_FW_CCACHE:-on}" != off ] && command -v ccache >/dev/null 2>&1; then
    export IDF_CCACHE_ENABLE=1 CCACHE_BASEDIR="$(dirname "$TREE")" CCACHE_NOHASHDIR=1
    ccache --zero-stats >/dev/null 2>&1 || true
fi
# The private-network client is downloaded into the tree (pinned commit plus both library patches), never the shared folder,
# so a build here cannot be changed by another session's copy.
if [ ! -d "$TREE/deps/microlink/.git" ]; then MAIPAI_DEPS="$TREE/deps" bash "$ROOT/scripts/fw-tailnet.sh"; fi
export MAIPAI_MICROLINK_DIR="$TREE/deps/microlink"
cd "$FW"
# Generated inputs (the CMake rule for the language header runs too late for the first build, and the bench clips need macOS say and ffmpeg).
python3 xiaozhi-esp32/scripts/gen_lang.py --language en-US --output xiaozhi-esp32/main/assets/lang_config.h
if { [ "$KIND" = bench ] || [ "$KIND" = talkover ] || [ "$KIND" = linkpsk ] || [ "$KIND" = aec ] || [ "$KIND" = heap ] || [ "$KIND" = avatar ] || [ "$KIND" = cam640 ] || [ "$KIND" = irnfc ] || [ "$KIND" = nofontbench ] || [ "$KIND" = leanbench ]; } && [ ! -f main/hal/maipai_bench_clips.c ]; then python3 "$ROOT/scripts/fw-bench-clips.py" "$FW"; fi
D="$PWD/sdkconfig.defaults"
if [ -n "$OVERLAYS" ]; then IFS=';' read -ra X <<< "$OVERLAYS"; for f in "${X[@]}"; do D="$D;$PWD/$f"; done; fi
if [ -n "${FW_BUILD:-}" ]; then printf 'CONFIG_MAIPAI_FW_BUILD=%s\n' "$FW_BUILD" > sdkconfig.build.defaults; D="$D;$PWD/sdkconfig.build.defaults"; fi  # the signed-update build number of this image
B="build-$KIND"
# Developer update key (patch-free, build option only): FW_DEV_PUBKEY=<64 hex> puts that Ed25519 public key into this build so signed assets and updates signed
# with the matching dev private key are accepted on a bench or owner dev robot. It is never in a release: the build folder gets a DEV-KEY-BUILD marker and
# scripts/release.sh refuses a folder that has it. A release build leaves FW_DEV_PUBKEY unset and keeps the key empty until the real release key exists.
rm -f "$FW/sdkconfig.devkey.defaults" "$FW/$B/DEV-KEY-BUILD"
# Release update key (FW_RELEASE_PUBKEY=<64 hex>): the real release public key, built into a release image so the unit accepts updates signed with it.
# Unlike FW_DEV_PUBKEY it adds no dev trial, logs or look options and no DEV-KEY-BUILD marker; the two options cannot be mixed.
if [ -n "${FW_RELEASE_PUBKEY:-}" ]; then
    [[ "$FW_RELEASE_PUBKEY" =~ ^[0-9a-f]{64}$ ]] || { echo "FW_RELEASE_PUBKEY must be 64 lowercase hex characters (an Ed25519 public key). Fix it and build again." >&2; exit 1; }
    [ -z "${FW_DEV_PUBKEY:-}" ] || { echo "Set FW_RELEASE_PUBKEY or FW_DEV_PUBKEY, not both. Unset one and build again." >&2; exit 1; }
    printf 'CONFIG_STACKCHAN_UPDATE_PUBKEY="%s"\n' "$FW_RELEASE_PUBKEY" > "$FW/sdkconfig.devkey.defaults"
    D="$D;$FW/sdkconfig.devkey.defaults"
    if [ -f "$B/build.ninja" ] && ! grep -q "CONFIG_STACKCHAN_UPDATE_PUBKEY=\"$FW_RELEASE_PUBKEY\"" "sdkconfig.f$KIND" 2>/dev/null; then rm -rf "$B"; fi
fi
if [ -n "${FW_DEV_PUBKEY:-}" ]; then
    [[ "$FW_DEV_PUBKEY" =~ ^[0-9a-f]{64}$ ]] || { echo "FW_DEV_PUBKEY must be 64 lowercase hex characters (an Ed25519 public key). Fix it and build again." >&2; exit 1; }
    printf 'CONFIG_STACKCHAN_UPDATE_PUBKEY="%s"\n' "$FW_DEV_PUBKEY" > "$FW/sdkconfig.devkey.defaults"
    if grep -q "^config MAIPAI_DEV_TRIAL" "$FW/main/Kconfig.projbuild" 2>/dev/null; then DEVTRIAL=1; printf 'CONFIG_MAIPAI_DEV_TRIAL=y\n' >> "$FW/sdkconfig.devkey.defaults"; else DEVTRIAL=0; fi   # patch FM06: a dev image is kept only after the host answered (release builds never set it)
    if grep -q "^config MAIPAI_DEV_LOGS" "$FW/main/Kconfig.projbuild" 2>/dev/null; then DEVLOGS=1; printf 'CONFIG_MAIPAI_DEV_LOGS=y\n' >> "$FW/sdkconfig.devkey.defaults"; else DEVLOGS=0; fi   # patch FM07: the dev log ring and the tool that reads it (release builds never set it)
    if grep -q "^config MAIPAI_DEV_LOOK" "$FW/main/Kconfig.projbuild" 2>/dev/null; then DEVLOOK=1; printf 'CONFIG_MAIPAI_DEV_LOOK=y\n' >> "$FW/sdkconfig.devkey.defaults"; else DEVLOOK=0; fi   # patch FM08: the dev camera snapshot tool (release builds never set it)
    D="$D;$FW/sdkconfig.devkey.defaults"
    # a key change needs a fresh configure; the same key rebuilds incrementally
    if [ -f "$B/build.ninja" ] && { ! grep -q "CONFIG_STACKCHAN_UPDATE_PUBKEY=\"$FW_DEV_PUBKEY\"" "sdkconfig.f$KIND" 2>/dev/null || { [ "$DEVTRIAL" = 1 ] && ! grep -q "CONFIG_MAIPAI_DEV_TRIAL=y" "sdkconfig.f$KIND" 2>/dev/null; } || { [ "$DEVLOGS" = 1 ] && ! grep -q "CONFIG_MAIPAI_DEV_LOGS=y" "sdkconfig.f$KIND" 2>/dev/null; } || { [ "$DEVLOOK" = 1 ] && ! grep -q "CONFIG_MAIPAI_DEV_LOOK=y" "sdkconfig.f$KIND" 2>/dev/null; }; }; then rm -rf "$B"; fi
    echo "DEV KEY BUILD: the update key is the developer key; never release this image." >&2
elif [ -z "${FW_RELEASE_PUBKEY:-}" ] && [ -f "$B/build.ninja" ] && grep -q -E '^CONFIG_MAIPAI_DEV_TRIAL=y|^CONFIG_MAIPAI_DEV_LOGS=y|^CONFIG_MAIPAI_DEV_LOOK=y|^CONFIG_STACKCHAN_UPDATE_PUBKEY="[0-9a-f]' "sdkconfig.f$KIND" 2>/dev/null; then
    rm -rf "$B"   # the folder was last built as a dev image: configure fresh so no dev key or dev trial rule carries into this build
fi
rm -f "$FW/sdkconfig.late.defaults"; if [ "$KIND" = cloudtest ]; then cp "$FW/sdkconfig.cloudtest.late.defaults" "$FW/sdkconfig.late.defaults"; fi   # patch SF99: only the cloud brain test image reads the late file
SDK="sdkconfig.f$KIND"
# A fresh sdkconfig the first time; later calls on the same tree rebuild incrementally.
if [ ! -f "$B/build.ninja" ]; then
    rm -f "$SDK"
    nice -n 15 idf.py -B "$B" -DSDKCONFIG="$SDK" -DSDKCONFIG_DEFAULTS="$D" reconfigure
fi
nice -n 15 ninja -j"$JOBS" -C "$B"
if [ -n "${IDF_CCACHE_ENABLE:-}" ]; then echo "ccache: $(ccache --show-stats 2>/dev/null | grep -i -E 'hits|hit rate' | head -2 | tr -s ' ' | tr '\n' ';')"; fi
python3 "$ROOT/scripts/efuse-check.py" --build "$FW/$B" || { echo "BUILD REFUSED: this image or its config could burn an eFuse (owner decision 14). Remove it and build again." >&2; exit 1; }
if [ -n "${FW_DEV_PUBKEY:-}" ] || [ "$KIND" = devcapture ] || [ "$KIND" = devgap ] || [ "$KIND" = devaec ] || [ "$KIND" = devidle ]; then echo "development build (developer key or screen capture): refused by scripts/release.sh" > "$FW/$B/DEV-KEY-BUILD"; fi
# Size gate for over-the-air updates: a running unit takes an update image of at most slot - slot/5 (UpdateFitsSlot). The slot is 0x4f0000 = 5,177,344 B, so 4,141,876 B.
APP_BYTES=$(stat -f%z "$FW/$B/maipai-stackchan.bin" 2>/dev/null || stat -c%s "$FW/$B/maipai-stackchan.bin" 2>/dev/null || echo 0)
if [ "$KIND" != bench ] && [ "$APP_BYTES" -gt 4141876 ]; then echo "BUILD REFUSED: the app image is $APP_BYTES bytes, over the 4,141,876 bytes a unit accepts over the air (80 percent of its 5,177,344 byte update slot). Remove code or tools and build again." >&2; exit 1; fi
# Size line (always for shipped kinds) and a floor: under 64 KB left the build is refused, so a growing image is noticed while it can still be trimmed (owner rule 2026-11-24). MAIPAI_FW_SIZE_FLOOR overrides the floor in bytes.
if [ "$KIND" != bench ]; then
  LEFT=$((4141876 - APP_BYTES)); FLOOR=${MAIPAI_FW_SIZE_FLOOR:-65536}
  echo "SIZE: the app image is $APP_BYTES bytes; $LEFT bytes ($((LEFT / 1024)) KB) are left under the over-the-air limit of 4,141,876 (floor $((FLOOR / 1024)) KB)."
  case "$KIND" in nofont|lean|plain) SHIPPED=1 ;; *) SHIPPED=0 ;; esac   # development kinds (debug, capture) are bigger by design: only the shipped kinds are held to the floor
  if [ "$SHIPPED" = 1 ] && [ "$LEFT" -lt "$FLOOR" ]; then echo "BUILD REFUSED: only $((LEFT / 1024)) KB are left under the over-the-air limit, below the $((FLOOR / 1024)) KB floor. Free room first: see docs/design/firmware-memory.md, section Size floor (the stock parts that can be switched off)." >&2; exit 1; fi
fi
bash "$ROOT/scripts/fw-save-elf.sh" "$FW/$B" || echo "The debug file was not saved; crashes of this build cannot be decoded." >&2
echo "BUILD OK $FW/$B"
