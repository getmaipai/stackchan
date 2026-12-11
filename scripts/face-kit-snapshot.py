#!/usr/bin/env python3
"""The vendored snapshot of the face kit recipes the host reads (the install wizard and Personalize).

The golden recipes file (host/tests/golden/face-kit/recipes.json) is owned by the playground track and
carries everything: the part tables, the emotions, the palettes as hex colors and as RGB565. The host
keeps only the keys the gallery and the install record need, in host/maipai_body/face_kit_recipes.json,
and the drift test (host/tests/test_face_kit_snapshot.py) fails when the snapshot and the golden file
disagree. Nothing here imports from the playground.

  python3 scripts/face-kit-snapshot.py          write the snapshot (a no-op when it is current)
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "host" / "tests" / "golden" / "face-kit" / "recipes.json"
SNAPSHOT = ROOT / "host" / "maipai_body" / "face_kit_recipes.json"

# the keys each entry of the recipes, calm and ladder lists keeps in the snapshot (the ones it has)
ENTRY_KEYS = ("name", "kind", "character", "level", "ids", "palette", "palette565")


def snapshot(data: dict) -> dict:
    """The golden recipes reduced to the keys the host reads."""

    def keep(entry: dict) -> dict:
        return {k: entry[k] for k in ENTRY_KEYS if k in entry}

    return {
        "recommended_default": data["recommended_default"],
        "palettes": {name: list(values) for name, values in data["palettes"].items()},  # name -> 17 RGB565 values (a recipe names its palette)
        "recipes": [keep(entry) for entry in data["recipes"]],
        "calm": [keep(entry) for entry in data["calm"]],
        "ladder": [keep(entry) for entry in data["ladder"]],
        "emotions": list(data["emotions"].keys()),
        "emotion_aliases": data["emotion_aliases"],
        "host_names": data["host_names"],
    }


def render(data: dict) -> str:
    """The snapshot as committed: sorted keys, indent 1, one trailing newline."""
    return json.dumps(snapshot(data), indent=1, sort_keys=True) + "\n"


def main() -> None:
    data = json.loads(GOLDEN.read_text())
    text = render(data)
    if SNAPSHOT.exists() and SNAPSHOT.read_text() == text:
        print("up to date:", SNAPSHOT.relative_to(ROOT))
        return
    SNAPSHOT.write_text(text)
    print("wrote %s" % SNAPSHOT.relative_to(ROOT))


if __name__ == "__main__":
    main()
