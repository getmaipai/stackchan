#!/usr/bin/env bash
# Download the vision models a lab host needs (face detector YuNet, person detector YOLOX-nano)
# from their official sources into <data dir>/models, and check each against the pinned sha256 in
# host/spec-vendor/spec/assets/robot-assets.json. The models are never committed to the repo.
# A paired host gets the same files from Home; this is for a lab host that is not paired.
# Usage: bash scripts/fetch-models.sh <data dir>   (for example ~/stackchan-models/hostdata-lab)
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
data="${1:-}"
if [ -z "$data" ]; then
  echo "Say which host data folder to fill: bash scripts/fetch-models.sh <data dir>" >&2
  exit 2
fi
mkdir -p "$data/models"
python3 - "$here/host/spec-vendor/spec/assets/robot-assets.json" "$data/models" <<'PY'
import hashlib, json, os, sys, urllib.request

manifest, dest = sys.argv[1], sys.argv[2]
failed = 0
for item in json.load(open(manifest)):
    if item["id"] not in ("yunet-2026may", "yolox-nano-0_1_1rc0"):
        continue
    path = os.path.join(dest, item["file"])
    digest = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
    if os.path.isfile(path) and digest(path) == item["sha256"]:
        print(f"ok      {item['file']} (already there)")
        continue
    tmp = path + ".part"
    urllib.request.urlretrieve(item["source_url"], tmp)
    if digest(tmp) != item["sha256"]:
        os.remove(tmp)
        print(f"FAILED  {item['file']}: the download did not match its pinned sha256; check {item['source_url']}", file=sys.stderr)
        failed += 1
        continue
    os.replace(tmp, path)
    print(f"fetched {item['file']} from {item['source_url']}")
sys.exit(1 if failed else 0)
PY
