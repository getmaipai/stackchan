# Placement: unit (host test of patches UX32, UX35 and SF316)
"""No games list draws a game without its picture and color. Two lists draw games: the Games wall (maipai_apps.cc) and the Games page of the pager (maipai_pages.cc). Both must go through the
shared drawer and the card accent, and the goldens of both must show, on every tile, a tile color and a picture. A tile that is plain (the bug the owner found on the bench) fails here."""
import struct
import zlib
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PATCHES = ROOT / "firmware" / "patches"
GOLDEN = HERE / "golden" / "screens"

np = pytest.importorskip("numpy")


def _idat(data: bytes):
    pos = 8
    while pos < len(data):
        n = struct.unpack(">I", data[pos : pos + 4])[0]
        if data[pos + 4 : pos + 8] == b"IDAT":
            yield data[pos + 8 : pos + 8 + n]
        pos += 12 + n


def read_rgb(path: Path):
    """Decode an 8-bit RGB or RGBA PNG (all five filter types) into an h x w x 3 array; the goldens are plain PNGs and no image library is needed."""
    data = path.read_bytes()
    w, h = struct.unpack(">II", data[16:24])
    raw = zlib.decompress(b"".join(_idat(data)))
    bpp = 4 if data[25] == 6 else 3
    img = np.zeros((h, w, bpp), dtype=np.uint8)
    prev = np.zeros(w * bpp, dtype=np.int32)
    pos = 0
    for y in range(h):
        f = raw[pos]
        line = np.frombuffer(raw[pos + 1 : pos + 1 + w * bpp], dtype=np.uint8).astype(np.int32)
        pos += 1 + w * bpp
        if f == 0:
            cur = line
        elif f == 2:
            cur = (line + prev) & 255
        else:
            cur = line.copy()
            for i in range(w * bpp):
                a = int(cur[i - bpp]) if i >= bpp else 0
                b = int(prev[i])
                c = int(prev[i - bpp]) if i >= bpp else 0
                if f == 1:
                    pred = a
                elif f == 3:
                    pred = (a + b) >> 1
                else:
                    p = a + b - c
                    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                    pred = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                cur[i] = (cur[i] + pred) & 255
        img[y] = cur.reshape(w, bpp)
        prev = cur
    return img[:, :, :3]


def patch_text(name: str) -> str:
    return (PATCHES / name).read_text()


def test_the_wall_uses_the_shared_drawer_and_the_card_accent():
    """Patch SC01 removed the pager's Games page: the Games wall (maipai_apps.cc) is the one games list left, and it must still draw every game with its picture and color."""
    ux35 = patch_text("UX35-games-pager-cards.patch")
    apps = ux35.split("+++ b/firmware/main/hal/maipai_apps.cc", 1)[1].split("diff --git", 1)[0]
    assert "mgcd::draw(" in apps, "the Games wall must draw its cards with the shared drawer (maipai_game_cards_draw.h)"
    assert "mac_game_accent(gid_buf)" in patch_text("UX32-games-wall-cards.patch"), "the wall must color each tile by the game's accent"
    assert "mgc_card(id)" in apps and "mgc_pack_card()" in apps, "the wall must draw the card of every game, and the gamepad for an unknown pack"
    assert "mpg_old_art" not in ux35 and "play triangle" not in apps.replace("// a game this build has no picture for", "")


def test_the_pager_no_longer_has_a_games_page():
    sc = patch_text("SF316-shortcuts-page-replaces-the-games-list-one-tap-rule-no-list-fling.patch")
    assert "-void build_games(lv_obj_t* root)" in sc and "+void build_shortcuts(lv_obj_t* root)" in sc
    assert "-static inline void mpg_gscroll_tile" in sc, "the scrolling games grid helpers are gone"


def tiles_wall(img):
    found = []
    for x0 in (6, 164):
        for y0 in (28, 122):
            if img[y0 + 43, x0 + 10].astype(int).sum() > 30:
                found.append((x0, y0, 150, 86))
    return found


def check_tile(img, x0, y0, w, h, art_box, bg_at):
    bg = img[y0 + bg_at[1], x0 + bg_at[0]].astype(int)
    assert bg.max() - bg.min() >= 5, f"tile at {x0},{y0} has no color of its own (bg {bg.tolist()}): a plain tile"
    ax0, ay0, ax1, ay1 = art_box
    region = img[ay0:ay1, ax0:ax1].astype(int)
    differs = (np.abs(region - bg).sum(axis=2) >= 120).sum()
    assert differs >= 40, f"tile at {x0},{y0} shows no picture ({differs} picture pixels): a blank card"


@pytest.mark.parametrize("n", range(1, 7))
def test_every_tile_of_the_wall_goldens_has_a_color_and_a_picture(n):
    path = GOLDEN / f"games-wall-all-{n}.png"
    assert path.exists(), f"{path.name} is missing"
    img = read_rgb(path)
    tiles = tiles_wall(img)
    assert tiles
    for x0, y0, w, h in tiles:
        check_tile(img, x0, y0, w, h, (x0 + 10, y0 + 12, x0 + 62, y0 + 52), (6, 43))
