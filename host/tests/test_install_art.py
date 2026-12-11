"""The install-flow artwork (scripts/install-art.py): both folders match, hashes match, SVGs parse with a title, no em dashes.
Placement: host-side test. Upstream: none."""
from __future__ import annotations

import hashlib
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / "host" / "maipai_body" / "assets" / "install"
B = ROOT / "docs-site" / "assets" / "install"
NEED = ["route-this-computer", "route-another-computer", "route-already-installed", "step-1-cable-and-port", "step-2-hold-reset", "step-3-flashing",
        "step-4-wifi-and-lock", "step-5-qr-join", "qr-card-on-computer", "robot-screen-qr-draft", "error-no-cable", "error-port-busy", "error-driver"]


def test_files_exist_match_and_are_hashed():
    prov = (A / "PROVENANCE.md").read_text()
    hashes = {n: h for h, n in re.findall(r"^([0-9a-f]{64})  (\S+)$", prov, re.M)}
    assert (A / "PROVENANCE.md").read_bytes() == (B / "PROVENANCE.md").read_bytes()
    for n in NEED:
        f = f"{n}.svg"
        assert (A / f).read_bytes() == (B / f).read_bytes(), f"{f} differs between the folders: run scripts/install-art.py"
        assert hashes.get(f) == hashlib.sha256((A / f).read_bytes()).hexdigest(), f"{f} changed since PROVENANCE.md: run scripts/install-art.py"


def test_svgs_parse_have_a_title_and_no_em_dash():
    for n in NEED:
        t = (A / f"{n}.svg").read_text()
        root = ET.fromstring(t)
        assert root.attrib.get("viewBox") and any(e.tag.endswith("title") for e in root.iter()), n
        assert chr(8212) not in t, n
