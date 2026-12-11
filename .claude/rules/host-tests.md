---
paths:
  - "host/tests/**"
---
# Host tests
- File `host/tests/test_<area>.py`, function `test_<what>`. Share fakes from `host/tests/*_fakes.py` and `conftest.py`; do not copy them.
- Markers (declared in `host/pyproject.toml`): `unit_only` needs the real robot, `bundle` builds a hub bundle, `slow` takes minutes and is skipped by `scripts/test-fast.sh`.
- Goldens (`host/tests/golden/`) are made for one `firmware/patches/ORDER`. Never edit one by hand: regenerate, open the changed images and judge them, then commit with the stamp (`docs/design/recipes.md`).
- A real failure becomes a regression test first. A test that needs the network or wall-clock timing is marked `slow` or skipped.
- Run one file: `bash scripts/test-fast.sh -k <name>`; judge by exit code.
