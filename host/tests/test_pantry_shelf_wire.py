"""The shelves the host packs are the shelves the unit reads (patch SF125): every seed kind, packed by the host's shelf.pack, parses in the unit's own C reader."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from firmware_order_cores import cores_dir
from maipai_packages.pantry import seed_loader, shelf

C = r"""
#include <stdio.h>
#include "maipai_pantry_core.h"
int main(int argc, char** argv)
{
    (void)argc;
    FILE* f = fopen(argv[1], "rb");
    static unsigned char b[70000];
    size_t n = fread(b, 1, sizeof b, f);
    mpy_shelf_t s;
    const int r = mpy_parse(b, (uint32_t)n, &s);
    if (r != MPY_OK) { printf("parse %d\n", r); return 1; }
    int kinds[8] = {0};
    for (uint32_t i = 0; i < s.count; i++) { mpy_rec_t rec; mpy_get(&s, i, &rec); kinds[rec.kind]++; }
    printf("count %u joke %d riddle %d trivia %d story %d object %d line %d\n", (unsigned)s.count, kinds[MPY_JOKE], kinds[MPY_RIDDLE], kinds[MPY_TRIVIA], kinds[MPY_STORY], kinds[MPY_OBJECT], kinds[MPY_LINE]);
    return 0;
}
"""

SEED = Path(seed_loader.__file__).parent / "seed"


@pytest.mark.skipif(shutil.which("cc") is None, reason="no C compiler on this machine")
@pytest.mark.parametrize("kind", ["joke", "riddle", "trivia", "line", "object"])
def test_a_shelf_of_each_seed_kind_parses_on_the_unit_and_keeps_its_kind(kind, tmp_path_factory):
    path = SEED / f"en-{kind}.json"
    if not path.exists():
        pytest.skip(f"no seed file for {kind}")
    records = seed_loader.seed_records(path)[:30]
    body = shelf.pack(records, rating_ceiling="kid")
    work = tmp_path_factory.mktemp("shelfwire")
    (work / "shelf.bin").write_bytes(body)
    (work / "t.c").write_text(C)
    built = subprocess.run(["cc", "-std=gnu99", "-Wall", "-Wextra", "-Werror", f"-I{cores_dir(tmp_path_factory)}", str(work / "t.c"), "-o", str(work / "t"), "-lm"], capture_output=True, text=True)
    assert built.returncode == 0, built.stderr
    run = subprocess.run([str(work / "t"), str(work / "shelf.bin")], capture_output=True, text=True)
    assert run.returncode == 0, run.stdout
    words = run.stdout.split()
    counts = {words[i]: int(words[i + 1]) for i in range(2, len(words), 2)}
    assert counts[kind] == len(records), run.stdout
