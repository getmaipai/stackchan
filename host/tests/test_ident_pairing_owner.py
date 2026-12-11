"""Identity and pairing owns the pairing record (component ident.pairing): in the unit's final source only maipai_ident_pairing.cc saves or removes the link key.

Link may read the key and may write its own setting (the enc byte) in the same flash namespace, but never the key itself."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _tree() -> Path:
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "ref-tree.py")], capture_output=True, text=True)
    if out.returncode != 0:
        pytest.skip(out.stderr.strip()[:200])
    return Path(out.stdout.strip())


def _sources(tree: Path):
    hal = tree / "firmware" / "main" / "hal"
    return [p for p in hal.rglob("*") if p.suffix in (".cc", ".cpp", ".c")]


def test_only_identity_writes_the_link_key():
    tree = _tree()
    writers = []
    for p in _sources(tree):
        text = p.read_text(errors="replace")
        if '"mp_link"' in text and ("nvs_set_blob" in text or "nvs_erase_all" in text):
            writers.append(p.name)
    assert writers == ["maipai_ident_pairing.cc"], f"the pairing record is written by {writers}; only maipai_ident_pairing.cc may save or erase the link key (move the write behind maipai_ident_pair_save and maipai_ident_pair_forget)"


def test_link_reads_the_key_through_identity():
    tree = _tree()
    link = (tree / "firmware" / "main" / "hal" / "maipai_linkpsk.cc").read_text()
    assert "maipai_ident_pair_load" in link and "maipai_ident_pair_save" in link and "maipai_ident_pair_forget" in link


def test_only_identity_writes_the_host_address():
    tree = _tree()
    writers = []
    for p in _sources(tree):
        text = p.read_text(errors="replace")
        if 'nvs_open("websocket", NVS_READWRITE' in text or 'Settings("websocket", true)' in text:
            writers.append(p.name)
    assert writers == ["maipai_ident_host.cc"], f"the saved host address is written by {writers}; only maipai_ident_host.cc may write it in main/hal (the stock client writes its own token elsewhere)"
