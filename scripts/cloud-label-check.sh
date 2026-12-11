#!/usr/bin/env bash
# Intent: keep "Cloud" off brain-option labels (one shared rule for every bot). Zero model tokens.
# Fails when a tracked source or page file under host/ (not host/tests) has "Cloud" as a whole word inside a quoted string or tag text
# (a label a person sees). Allowed: lines that mention uses_cloud_service or cloud_notice (the one flag and the notices it drives), and the
# files listed in docs/design/cloud-label-allow.txt (one repo path per line; it may only shrink).
set -eu
cd "$(dirname "$0")/.."
ALLOW=docs/design/cloud-label-allow.txt
bad=0
while IFS= read -r f; do
  [ -f "$f" ] || continue
  grep -qxF "$f" "$ALLOW" 2>/dev/null && continue
  hit="$(grep -nE "([\"'\`>]|[[:space:]])Cloud([[:space:]\"'\`<.,:;!?)]|\$)" "$f" | grep -E "[\"'\`>][^\"'\`<>]*Cloud|Cloud[^\"'\`<>]*[\"'\`<]" | grep -vE 'uses_cloud_service|cloud_notice' | head -1 || true)"
  if [ -n "$hit" ]; then
    echo "cloud-label: $f shows \"Cloud\" as a label ($hit). A brain option is named for what it is (this robot, your Home hub, your own stack), never \"Cloud\". Only the uses_cloud_service flag and the notices it drives may say it; see AGENTS.md, Commons first." >&2
    bad=1
  fi
done < <(git ls-files -co --exclude-standard host 2>/dev/null | grep -vE '^host/tests/' | grep -E '\.(py|json|toml|html|js|md|txt)$' || true)
[ $bad -eq 0 ] && echo "cloud-label: ok"
exit $bad
