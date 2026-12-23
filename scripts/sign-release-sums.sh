#!/usr/bin/env bash
# Intent: sign the final SHA256SUMS of a staged release both ways: SHA256SUMS.sig.json for MaiPai Home (an Ed25519 signature over
# {"sha256": <hash of SHA256SUMS>}, checked against the keys Home pins) and SHA256SUMS.minisig for `stackchan service update`.
# Usage: bash scripts/sign-release-sums.sh --signing-key PATH --minisign-key PATH <stage-dir>
#   Run it last, after the bundle and the firmware asset added their lines. Keys are file paths only, never values.
#   It also checks every listed file against its hash and that no staged file is missing from the list.
# Placement: repo release tool (host). Upstream: none.
set -euo pipefail
if [[ $# -ne 5 || "$1" != "--signing-key" || "$3" != "--minisign-key" ]]; then
  echo "Usage: sign-release-sums.sh --signing-key PATH --minisign-key PATH <stage-dir>" >&2
  exit 2
fi
KEY="$2"; MINISIGN_KEY="$4"; STAGE="$5"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SUMS="$STAGE/SHA256SUMS"
[[ -f "$SUMS" ]] || { echo "There is no $SUMS. Run scripts/release.sh and the bundle and firmware asset scripts first." >&2; exit 1; }
[[ -f "$KEY" && -r "$KEY" ]] || { echo "The signing key file $KEY is missing or unreadable. Pass the release key file." >&2; exit 2; }
[[ -f "$MINISIGN_KEY" && -r "$MINISIGN_KEY" ]] || { echo "The minisign key file $MINISIGN_KEY is missing or unreadable. Pass the minisign secret key file." >&2; exit 2; }
command -v minisign >/dev/null 2>&1 || { echo "minisign is not installed (brew install minisign). Nothing was signed." >&2; exit 1; }
PY=python3; [ -x "$ROOT/host/.venv/bin/python" ] && PY="$ROOT/host/.venv/bin/python"
export PYTHONPATH="$ROOT/host${PYTHONPATH:+:$PYTHONPATH}"
(cd "$STAGE" && shasum -a 256 -c SHA256SUMS >/dev/null) || { echo "A staged file does not match its line in SHA256SUMS. Nothing was signed; stage the release again." >&2; exit 1; }
"$PY" - "$STAGE" "$KEY" <<'PY'
import base64, hashlib, json, pathlib, subprocess, sys, tempfile
from maipai_body.bodies.stackchan.firmware.openssl_cli import openssl_cli

stage, key = pathlib.Path(sys.argv[1]), sys.argv[2]
sums = stage / "SHA256SUMS"
skip = {"SHA256SUMS", "SHA256SUMS.sig.json", "SHA256SUMS.minisig", "release-evidence.tar.gz"}
listed = set()
for line in sums.read_text().splitlines():
    fields = line.split(None, 1)
    if len(fields) == 2:
        listed.add(fields[1].lstrip("*").removeprefix("./"))
staged = {str(p.relative_to(stage)) for p in stage.rglob("*") if p.is_file()} - skip
missing = sorted(staged - listed)
if missing:
    raise SystemExit("These staged files are not in SHA256SUMS: " + ", ".join(missing) + ". Nothing was signed; stage the release again.")
payload = json.dumps({"sha256": hashlib.sha256(sums.read_bytes()).hexdigest()}, sort_keys=True, separators=(",", ":")).encode()
with tempfile.TemporaryDirectory() as work:  # openssl signs raw input from a real file only
    (pathlib.Path(work) / "payload.json").write_bytes(payload)
    sig = subprocess.run([openssl_cli(), "pkeyutl", "-sign", "-rawin", "-inkey", key, "-in", f"{work}/payload.json"], check=True, capture_output=True).stdout
der = subprocess.run([openssl_cli(), "pkey", "-in", key, "-pubout", "-outform", "DER"], check=True, capture_output=True).stdout
envelope = {"signed": json.loads(payload), "signatures": [{"keyid": hashlib.sha256(der[-32:]).hexdigest()[:16], "sig": base64.b64encode(sig).decode("ascii")}]}
(stage / "SHA256SUMS.sig.json").write_text(json.dumps(envelope, separators=(",", ":")) + "\n")
PY
minisign -S -s "$MINISIGN_KEY" -m "$SUMS" -x "$STAGE/SHA256SUMS.minisig" >/dev/null
[ ! -f "$STAGE/minisign.pub" ] || minisign -V -p "$STAGE/minisign.pub" -m "$SUMS" -x "$STAGE/SHA256SUMS.minisig" >/dev/null || { echo "The new minisign signature does not verify against $STAGE/minisign.pub. The minisign key is not the one of this release." >&2; exit 1; }
if [ -d "$STAGE/evidence" ]; then
  (cd "$STAGE" && tar czf release-evidence.tar.gz evidence SHA256SUMS SHA256SUMS.minisig SHA256SUMS.sig.json minisign.pub 2>/dev/null)
fi
python3 "$ROOT/scripts/check-no-keys.py" "$STAGE" >/dev/null || { echo "A key-shaped value is in the staged release. Nothing may be published from $STAGE." >&2; exit 1; }
echo "signed: $SUMS (.sig.json for Home, .minisig for the host update)"
