#!/usr/bin/env bash
# Intent: build the docs site (docs/site) with the Pages base path and publish it to the gh-pages branch of
# getmaipai/stackchan. Dry run by default; --push publishes a fresh gh-pages commit over https.
# Usage: bash scripts/publish-site.sh [--push]   Needs bun and the https git settings (data-scratch/bin/https-git.env).
# Never runs in CI; publishing is a local build and push, with no workflow.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
PUSH=0; [ "${1:-}" = "--push" ] && PUSH=1
if [ -n "${GITHUB_ACTIONS:-}" ] || [ -n "${CI:-}" ]; then echo "publish-site: refusing to run in CI. Publish from a Mac." >&2; exit 2; fi
BASE=/stackchan; REMOTE_URL=https://github.com/getmaipai/stackchan.git; PAGES_URL=https://getmaipai.github.io/stackchan/
WORK="$(mktemp -d "${TMPDIR:-/tmp}/stackchan-site.XXXXXX")"; trap 'rm -rf "$WORK"' EXIT
echo "== build (base path $BASE)"
cd docs/site
bun install >/dev/null
DOCS_BASE_PATH="$BASE" bun run build >"$WORK/build.log" 2>&1 || { tail -30 "$WORK/build.log"; echo "publish-site: build failed (log above). Fix the page named in the log." >&2; exit 1; }
mkdir -p "$WORK/out"; cp -R out/. "$WORK/out/"; rm -rf out .next
touch "$WORK/out/.nojekyll"
# The in-browser playground (built by scripts/virtual-unit/wasm/site-build.sh) is served at /playground/ as it is: relative links, no outside address.
PG=docs-site/playground
if [ ! -f "$ROOT/$PG/index.html" ]; then echo "publish-site: $PG is not built, and a publish without it would remove /playground/. Run: bash scripts/virtual-unit/wasm/site-build.sh all" >&2; exit 1; fi
mkdir -p "$WORK/out/playground"; cp -R "$ROOT/$PG/." "$WORK/out/playground/"
rm -rf "$WORK/out/playground/vendor/mujoco-4.0.1" "$WORK/out/playground/test.html" "$WORK/out/playground/test.js" "$WORK/out/playground/.gitignore"   # the physics engine is not part of the browser build
outside=$(grep -rIlE 'https?://(cdnjs|cdn\.|unpkg|fonts\.g)' "$WORK/out/playground" --include='*.html' --include='*.js' --exclude-dir=pyodide || true)   # pyodide.js names a fallback CDN it never uses: the page passes its own indexURL (parity.js counts real outside requests: 0)
if [ -n "$outside" ]; then echo "publish-site: the playground names an outside host in: $outside. It must make no outside request." >&2; exit 1; fi
pages=$(find "$WORK/out" -name '*.html' | wc -l | tr -d ' ')
echo "built $pages pages"
# Every root-relative link or image must carry the base path (a project site lives under it).
bad=$(grep -rhoE '(src|href)="/[^"]*"' "$WORK/out" --include='*.html' --exclude-dir=playground | grep -vE "=\"/(stackchan|_next)[/\"]|=\"//" | sort -u | head -5 || true)
if [ -n "$bad" ]; then echo "publish-site: root links without $BASE:" >&2; echo "$bad" >&2; exit 1; fi
if [ "$PUSH" = 0 ]; then echo "dry run ok. Add --push to publish to $PAGES_URL"; exit 0; fi
cd "$WORK/out"
git init -q -b gh-pages
git add -A
git -c user.name="Jesse Torres" -c user.email="jessetorres@users.noreply.github.com" commit -q -m "Publish docs site from $(git -C "$ROOT" rev-parse --short HEAD)"
# A first publish is a plain push; later ones replace only the previous gh-pages commit.
if git ls-remote --exit-code --heads "$REMOTE_URL" gh-pages >/dev/null 2>&1; then
  prev="$(git ls-remote --heads "$REMOTE_URL" gh-pages | cut -f1)"
  git push -q --force-with-lease=gh-pages:"$prev" "$REMOTE_URL" gh-pages
else
  git push -q "$REMOTE_URL" gh-pages
fi
echo "pushed gh-pages. Live at $PAGES_URL once Pages is enabled for the gh-pages branch."
