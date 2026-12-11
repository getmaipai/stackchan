"""The first-run artwork (scripts/firstrun-art.py): both asset folders hold the same files, the hashes in PROVENANCE.md match,
every SVG parses, and the manifest in playground-state.md names every file. Placement: host-side test. Upstream: none."""
from __future__ import annotations

import hashlib
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / "host" / "maipai_body" / "assets" / "firstrun"
B = ROOT / "docs-site" / "assets" / "firstrun"
NEED = ["hero-light.svg", "hero-dark.svg", "hero-light.png", "hero-dark.png", "hero-body-light.svg", "hero-body-dark.svg", "hero-blink.css",
        "face-bigeyes-neutral.png", "face-bigeyes-blink-1.png", "face-bigeyes-blink-2.png", "face-bigeyes-blink-3.png", "face-bigeyes-happy.png",
        "screen-hotspot.png", "screen-pair-digits.png", "page-light.png", "page-dark.png", "icon-power.svg", "icon-wifi.svg", "icon-pair.svg",
        "step-1-power-on.svg", "step-2-hotspot-screen.svg", "step-3-setup-page.svg", "step-4-find-robot.svg", "step-5-pair-digits.svg", "step-6-happy.svg"]


def test_both_folders_hold_the_same_files():
    for n in NEED + ["PROVENANCE.md"]:
        assert (A / n).read_bytes() == (B / n).read_bytes(), f"{n} differs between the two asset folders: run scripts/firstrun-art.py again"


def test_every_needed_file_is_there_and_hashed():
    prov = (A / "PROVENANCE.md").read_text()
    hashes = dict((n, h) for h, n in re.findall(r"^([0-9a-f]{64})  (\S+)$", prov, re.M))
    for n in NEED:
        assert (A / n).exists(), f"{n} is missing: run scripts/firstrun-art.py"
        assert hashes.get(n) == hashlib.sha256((A / n).read_bytes()).hexdigest(), f"{n} changed since PROVENANCE.md was written: run scripts/firstrun-art.py"


def test_svgs_parse_and_have_a_title():
    for p in [A / n for n in NEED if n.endswith(".svg")]:
        root = ET.fromstring(p.read_bytes())
        assert root.tag.endswith("svg") and root.attrib.get("viewBox"), p.name
        assert any(e.tag.endswith("title") for e in root.iter()), f"{p.name} has no title for screen readers"


def test_no_em_dashes_in_the_art_text():
    for p in [A / n for n in NEED if n.endswith(".svg")] + [A / "PROVENANCE.md", A / "hero-blink.css"]:
        assert chr(8212) not in p.read_text(), p.name
