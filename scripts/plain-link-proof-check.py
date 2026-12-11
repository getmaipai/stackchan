#!/usr/bin/env python3
"""Release gate step (decision 39): a real release is refused while the plain-link first-frame proof is missing.
The host verifies the proof (built, host/tests/test_link_proof.py). Until the unit sends an HMAC of the session id keyed with the pairing key and the bench run agrees,
a paired unit on the plain link may be authorized by Device-Id and Client-Id alone. The host flag is PLAIN_LINK_PROOF in xiaozhi/link_security.py.
Usage: plain-link-proof-check.py [PATH_TO_link_security.py]
Placement: repo release tool (host). Upstream: none."""

from __future__ import annotations

import re
import sys
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[1] / "host" / "maipai_body" / "bodies" / "stackchan" / "xiaozhi" / "link_security.py"


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    text = path.read_text(encoding="utf-8")
    found = re.search(r"^PLAIN_LINK_PROOF\s*=\s*(True|False)\b", text, re.M)
    if found and found.group(1) == "True":
        print("plain-link-proof: ok")
        return 0
    print(
        "The host checks the plain-link first-frame proof, but PLAIN_LINK_PROOF is still False: the unit half (firmware patch SF130) is not shipped or its bench run has not agreed, "
        "so a paired robot that does not send the proof is trusted by its Device-Id and Client-Id alone (decision 39, docs/design/decisions.md). A real release is refused until then. "
        "Finish the unit half and the bench run, set PLAIN_LINK_PROOF = True in "
        "host/maipai_body/bodies/stackchan/xiaozhi/link_security.py, then run the release again.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
