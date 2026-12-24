#!/usr/bin/env bash
# Intent: pack the host program as the bundle MaiPai Home downloads and starts: bot-<platform>.tar.gz holding a standalone Python,
# the locked packages, the host wheel and the launcher bot/bin/maipai-bot-host (Home runs `bot/bin/maipai-bot-host run ...`).
# Usage: bash scripts/build-hub-bundle.sh <release-tag> <darwin-arm64> <host-wheel> <stage-dir>
#   The wheel is the one scripts/release.sh put in the release folder, so the bundle and the signed list carry the same program.
#   The archive hash is added to <stage-dir>/SHA256SUMS as a plain `hash  name` line, the form Home checks.
#   Only darwin-arm64 is built: host/uv.lock resolves for macOS only. Another platform needs its own locked export first.
# Placement: repo release tool (host). Upstream: none.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [ "$#" -ne 4 ]; then
  echo "usage: $0 <release-tag> <darwin-arm64> <host-wheel> <stage-dir>" >&2
  exit 2
fi
TAG="$1"; PLATFORM="$2"; WHEEL="$3"; STAGE="$4"
case "$PLATFORM" in
  # av ships macOS arm64 wheels for 14.0 and newer only, so the bundle targets macOS 14.
  darwin-arm64) TRIPLE=aarch64-apple-darwin; export MACOSX_DEPLOYMENT_TARGET=14.0 ;;
  *) echo "Platform '$PLATFORM' is not built here. Use darwin-arm64 (host/uv.lock resolves for macOS only)." >&2; exit 2 ;;
esac
[[ "$TAG" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "Release tag '$TAG' is not like v1.2.3. Pass the tag of this release." >&2; exit 2; }
VERSION="${TAG#v}"
[ -f "$WHEEL" ] || { echo "The host wheel $WHEEL does not exist. Run scripts/release.sh first and pass the wheel in its output folder." >&2; exit 2; }
case "$(basename "$WHEEL")" in
  "maipai_bot-$VERSION-py3-none-any.whl") ;;
  *) echo "The wheel $(basename "$WHEEL") is not version $VERSION. Pass the wheel of release $TAG." >&2; exit 2 ;;
esac
[[ "$STAGE" == /* ]] || STAGE="$PWD/$STAGE"
command -v uv >/dev/null 2>&1 || { echo "uv is not installed, so the bundle cannot be built. Install it (brew install uv), then run again." >&2; exit 1; }
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$STAGE"

# The standalone Python (python-build-standalone 20260901, CPython 3.13.15) and its pinned hash; another download is refused.
# The program needs Python 3.13 or later: the robot's encrypted link uses ssl.SSLContext.set_psk_server_callback, which 3.12 lacks.
URL="https://github.com/astral-sh/python-build-standalone/releases/download/20260901/cpython-3.13.15+20260901-aarch64-apple-darwin-install_only.tar.gz"
EXPECTED="b9054a9d3d54f4cb5573d44907fddb29874b08909bde73f29f2868cf872223ee"
curl --fail --silent --show-error --location --retry 3 "$URL" -o "$WORK/python.tar.gz"
ACTUAL="$(shasum -a 256 "$WORK/python.tar.gz" | awk '{print $1}')"
[ "$ACTUAL" = "$EXPECTED" ] || { echo "The standalone Python download has hash $ACTUAL, not the pinned $EXPECTED. Nothing was built; check the pin at the top of this script and the network, then run again." >&2; exit 1; }
mkdir -p "$WORK/python"
tar -xzf "$WORK/python.tar.gz" -C "$WORK/python"
[ -x "$WORK/python/python/bin/python3" ] || { echo "The standalone Python archive holds no python/bin/python3. Check the pinned address in this script." >&2; exit 1; }

BOT="$WORK/bot"
SITE="$BOT/app/site-packages"
mkdir -p "$BOT/bin" "$BOT/app"
cp -R "$WORK/python/python" "$BOT/python"
cp "$WHEEL" "$BOT/app/"

# The locked runtime, exactly as host/uv.lock holds it. Registry packages install as prebuilt wheels only, with their hashes;
# the pinned commons package (a git commit) and the packages named in SDIST_ONLY (source archive only, pure Python) are built here.
SDIST_ONLY="docopt"
(cd "$ROOT/host" && uv export --frozen --no-dev --no-emit-project --format requirements-txt --output-file "$WORK/requirements.txt" >/dev/null)
python3 - "$WORK/requirements.txt" "$WORK/wheels.txt" "$WORK/git.txt" "$SDIST_ONLY" <<'PY'
import pathlib, re, sys
source, wheels, git = map(pathlib.Path, sys.argv[1:4])
built_here = set(sys.argv[4].split())
blocks, current = [], []
for line in source.read_text().splitlines():
    if not line.strip() or line.lstrip().startswith("#"):
        continue
    if line[0] not in " \t" and current:
        blocks.append(current)
        current = []
    current.append(line)
if current:
    blocks.append(current)
picked = {True: [], False: []}
for block in blocks:
    name = re.split(r"[<=>!~; \[@]", block[0].strip(), maxsplit=1)[0].strip().lower().replace("_", "-")
    picked[" @ git+" in block[0] or name in built_here].append("\n".join(block))
wheels.write_text("\n".join(picked[False]) + "\n")
git.write_text("\n".join(picked[True]) + "\n")
PY
uv pip install --quiet --python-platform "$TRIPLE" --python-version 3.13 --target "$SITE" --only-binary :all: --no-deps --require-hashes -r "$WORK/wheels.txt"
if grep -q . "$WORK/git.txt"; then
  uv pip install --quiet --python-platform "$TRIPLE" --python-version 3.13 --target "$SITE" --no-deps -r "$WORK/git.txt"
fi
uv pip install --quiet --python-platform "$TRIPLE" --python-version 3.13 --target "$SITE" --no-deps "$BOT/app/$(basename "$WHEEL")"
rm -f "$SITE"/bin/pip "$SITE"/bin/pip3 "$SITE"/bin/pip-* "$SITE"/bin/pip3.* 2>/dev/null || true

cat > "$BOT/bin/maipai-bot-host" <<'SH'
#!/bin/sh
BASE="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
export PYTHONPATH="$BASE/app/site-packages"
exec "$BASE/python/bin/python3" -m maipai_body.hub_host "$@"
SH
chmod +x "$BOT/bin/maipai-bot-host"
# The bundle must start by itself: the launcher answers --help with the bundled Python and packages only.
env -i PATH=/usr/bin:/bin "$BOT/bin/maipai-bot-host" run --help >/dev/null || { echo "The bundle's launcher does not start (bot/bin/maipai-bot-host run --help failed). Nothing was packed; read the error above." >&2; exit 1; }
find "$BOT" -name __pycache__ -type d -prune -exec rm -rf {} +

ARCHIVE="$STAGE/bot-$PLATFORM.tar.gz"
COPYFILE_DISABLE=1 tar -czf "$ARCHIVE" -C "$WORK" bot
python3 - "$ARCHIVE" <<'PY'
import pathlib, sys, tarfile
with tarfile.open(sys.argv[1], "r:gz") as tar:
    for member in tar.getmembers():
        path = pathlib.PurePosixPath(member.name)
        if path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0] != "bot":
            raise SystemExit(f"The bundle holds an unsafe path ({member.name}). Nothing usable was built.")
        if member.islnk():
            raise SystemExit(f"The bundle holds a hard link ({member.name}), which Home refuses. Nothing usable was built.")
        if member.issym():
            target = pathlib.PurePosixPath(member.linkname)
            resolved = target if target.is_absolute() else path.parent / target
            stack = []
            for part in resolved.parts:
                if part in ("", ".", "/"):
                    continue
                if part == "..":
                    if not stack:
                        raise SystemExit(f"The bundle holds a link that leaves it ({member.name}).")
                    stack.pop()
                else:
                    stack.append(part)
            if not stack or stack[0] != "bot":
                raise SystemExit(f"The bundle holds a link that leaves it ({member.name}).")
PY
# The packed bundle must serve, not only answer --help: start it as Home does and require the voice port to stay up 30 seconds.
python3 "$ROOT/scripts/check-hub-bundle-runs.py" "$ARCHIVE" || { rm -f "$ARCHIVE"; echo "The bundle was removed because it does not run. Fix the error above, then build again." >&2; exit 1; }
SUMS="$STAGE/SHA256SUMS"
if [ -f "$SUMS" ]; then
  awk -v name="$(basename "$ARCHIVE")" '$2 != name && $2 != "*" name { print }' "$SUMS" > "$SUMS.tmp"
  mv "$SUMS.tmp" "$SUMS"
fi
(cd "$STAGE" && shasum -a 256 "$(basename "$ARCHIVE")" >> SHA256SUMS)
echo "Built $ARCHIVE"
