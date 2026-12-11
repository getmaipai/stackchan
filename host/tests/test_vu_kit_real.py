"""Integration checks for scripts/fw-face-render's real firmware kit-face mode."""
from __future__ import annotations

import importlib.util
import json
import os
import re
import struct
import time
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KIT_REAL_SPEC = importlib.util.spec_from_file_location("kit_real", ROOT / "scripts/virtual-unit/kit_real.py")
KIT_REAL_MODULE = importlib.util.module_from_spec(KIT_REAL_SPEC)
KIT_REAL_SPEC.loader.exec_module(KIT_REAL_MODULE)
KitReal = KIT_REAL_MODULE.KitReal


RENDERER = Path(os.environ.get("MAIPAI_RENDER", ROOT / ".runs/kitreal-build/render"))
PACK = ROOT / "docs/design/base-kit.mpk2"
RECIPES = json.loads((ROOT / "docs/design/base-kit-recipes.json").read_text())
STOCK = next(row for row in RECIPES["calm"] if row["name"] == "bigeyes")
IDS = ",".join(str(value) for value in STOCK["ids"][:13])


def rgb565_hex(value: int) -> str:
    r, g, b = (value >> 11) & 31, (value >> 5) & 63, value & 31
    return f"{((r << 3) | (r >> 2)):02x}{((g << 2) | (g >> 4)):02x}{((b << 3) | (b >> 2)):02x}"


PALETTE = ",".join(rgb565_hex(value) for value in STOCK["palette565"])


@unittest.skipUnless(PACK.is_file(), "base kit pack is not present")
class TestVirtualUnitKitReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not RENDERER.is_file():
            raise unittest.SkipTest("build the renderer with MAIPAI_RENDER_KITREAL=1")
        cls.kit = KitReal(RENDERER)
        if not cls.kit.probe():
            cls.kit.close()
            raise unittest.SkipTest("renderer does not include MAIPAI_RENDER_KITREAL")

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "kit"):
            cls.kit.close()


    def test_bootframe_matches_committed_const_neutral(self):
        kit = KitReal(RENDERER)
        try:
            self.assertTrue(kit.probe())
            response = kit.bootframe()
            self.assertTrue(response["ok"], response)
            kit.advance(300)
            self.assertEqual(kit.status()["shown"], 0)
            snap = ROOT / ".runs" / "sf208-bootframe.png"
            kit.snap(snap)
        finally:
            kit.close()
        # The const first frame the image holds is the one in the data header as the whole of ORDER leaves it (SF208 added it, SF213 regenerated it for Big eyes), not the SF208 hunk alone.
        from test_basekit_embed import HDR, _final

        match = re.search(r"static const uint8_t MBK_FIRST_NEUTRAL\[\d+\] = \{(.*?)\n\};", _final(HDR), re.S)
        self.assertIsNotNone(match)
        blob = bytes(int(value, 16) for value in re.findall(r"0x([0-9a-f]{2})", match.group(1)))
        width = int.from_bytes(blob[2:4], "little")
        height = int.from_bytes(blob[4:6], "little")
        pixels = [0] * (width * height)
        for y in range(height):
            pos = int.from_bytes(blob[8 + 4 * y : 12 + 4 * y], "little")
            end = int.from_bytes(blob[8 + 4 * (y + 1) : 12 + 4 * (y + 1)], "little") if y + 1 < height else len(blob)
            x = 0
            while pos < end:
                count = blob[pos]
                color = int.from_bytes(blob[pos + 1 : pos + 3], "little")
                pixels[y * width + x : y * width + x + count] = [color] * count
                x += count
                pos += 3
            self.assertEqual(x, width)
        expected = [(((v >> 11) & 31) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31) for v in pixels]
        png = snap.read_bytes()
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        offset, compressed = 8, bytearray()
        while offset < len(png):
            length = struct.unpack(">I", png[offset : offset + 4])[0]
            kind = png[offset + 4 : offset + 8]
            data = png[offset + 8 : offset + 8 + length]
            if kind == b"IHDR":
                self.assertEqual(struct.unpack(">IIBBBBB", data), (width, height, 8, 2, 0, 0, 0))
            elif kind == b"IDAT":
                compressed.extend(data)
            elif kind == b"IEND":
                break
            offset += 12 + length
        raw = zlib.decompress(compressed)
        self.assertEqual(len(raw), height * (1 + width * 3))
        actual = []
        for y in range(height):
            row = raw[y * (1 + width * 3) : (y + 1) * (1 + width * 3)]
            self.assertEqual(row[0], 0)
            actual.extend(tuple(row[i : i + 3]) for i in range(1, len(row), 3))
        self.assertTrue(actual == expected, "the boot frame on screen is not the const first frame of the image")  # not assertEqual: a diff of two 76,800 item lists takes minutes

    def shot(self, tag):
        """The screen pixels now, as a bytes value (a diff of two 76,800 item lists takes minutes, so compare bytes)."""
        snap = ROOT / ".runs" / f"kitreal-{tag}.png"
        snap.parent.mkdir(exist_ok=True)
        snap.unlink(missing_ok=True)
        self.kit.snap(snap)
        for _ in range(30):
            if snap.exists() and snap.stat().st_size > 100:
                break
            time.sleep(0.1)
        time.sleep(0.1)
        return bytes(c for pixel in png_pixels(snap)[2] for c in pixel)

    def test_shown_by_name_each_frame_draws_its_own_pose(self):
        """Patch SF241: sleepy, speaking, listening and surprised drew the poses of other frames (the rows followed the playground order, the robot's frames do not). The Big eyes face
        shows them as the docs say: listening is the neutral face, surprised has the wide eyes, sleepy the half lids with no bright white, speaking the neutral eyes with the open mouth."""
        kit = self.kit
        self.assertTrue(kit.compose(PACK, IDS, PALETTE)["ok"])
        kit.advance(300)
        shots = {}
        for name in ("neutral", "sleepy", "speaking", "listening", "surprised"):
            kit.named(name, 20000)
            kit.advance(900)
            self.assertEqual(kit.status()["pose"], name)
            snap = ROOT / ".runs" / f"sf241-{name}.png"
            snap.parent.mkdir(exist_ok=True)
            snap.unlink(missing_ok=True)
            kit.snap(snap)
            for _ in range(30):
                if snap.exists() and snap.stat().st_size > 100:
                    break
                time.sleep(0.1)
            time.sleep(0.1)
            width, height, pixels = png_pixels(snap)
            shots[name] = (sum(1 for r, g, b in pixels if r > 200 and g > 200 and b > 200), pixels)
        # The live Big eyes drift their gaze a pixel or two (SF247), so listening is the neutral face within a few percent, not pixel for pixel.
        self.assertLess(abs(shots["listening"][0] - shots["neutral"][0]), shots["neutral"][0] * 0.05, "listening shows no change from neutral")
        self.assertGreater(shots["surprised"][0], shots["neutral"][0] * 1.5, "surprised has the wide eyes")
        self.assertEqual(shots["sleepy"][0], 0, "sleepy has the half lids, gray, not white")
        self.assertNotEqual(shots["sleepy"][1], shots["surprised"][1])
        self.assertNotEqual(shots["speaking"][1], shots["neutral"][1], "speaking has the open mouth")
        for name in ("neutral", "sleepy", "speaking", "listening", "surprised"):
            kit.named(name, 0)

    def test_real_kit_face_parity(self):
        kit = self.kit
        before = kit.objects()
        composed = kit.compose(PACK, IDS, PALETTE)
        self.assertTrue(composed["ok"], composed)
        self.assertEqual(composed["frames"], 39)
        self.assertGreater(composed["bytes"], 0)

        kit.advance(200)
        self.assertEqual(kit.status()["shown"], 0)
        after = kit.objects()
        # SF239: the avatar shell holds no drawn face parts (no eyes, mouth, extras or dots), so the kit only adds its own objects.
        self.assertLessEqual(before["objects"], 10)  # the screen, the panel, the zone, the speech bubble and the renderer's own picture: no eyes, mouth or dots
        self.assertGreater(after["objects"], before["objects"])

        kit.emotion(2)  # Emotion::Angry in the firmware enum
        kit.advance(150)
        self.assertEqual(kit.status()["want_name"], "angry")

        kit.speaking(True)
        kit.advance(150)
        self.assertEqual(kit.status()["pose"], "speaking")
        kit.speaking(False)
        kit.advance(150)
        self.assertEqual(kit.status()["pose"], "angry")
        kit.listening(True)
        kit.advance(150)
        self.assertEqual(kit.status()["pose"], "listening")
        kit.listening(False)
        kit.thinking(True)
        kit.advance(150)
        self.assertEqual(kit.status()["pose"], "thinking")
        kit.thinking(False)

        kit.privacy(1)  # kPrivMute = 1 in maipai_privacy.h
        kit.advance(150)
        self.assertEqual(kit.status()["pose"], "muted")
        kit.privacy(0)
        kit.advance(150)
        self.assertEqual(kit.status()["pose"], "angry")
        kit.timer(True)
        kit.advance(200)
        self.assertTrue(kit.status()["hidden"])
        kit.timer(False)
        kit.clock(True)
        kit.advance(200)
        self.assertTrue(kit.status()["hidden"])
        kit.clock(False)
        kit.advance(200)
        self.assertFalse(kit.status()["hidden"])
        self.assertEqual(kit.status()["pose"], "angry")

        kit.error(True)
        kit.advance(150)
        self.assertEqual(kit.status()["pose"], "error")
        kit.error(False)
        kit.advance(150)
        self.assertEqual(kit.status()["pose"], "angry")
        kit.emotion(0)
        kit.advance(150)
        blinks_before = kit.status()["blinks"]
        kit.advance(30000)
        status = kit.status()
        self.assertGreaterEqual(status["blinks"] - blinks_before, 5)
        self.assertLessEqual(status["blinks"] - blinks_before, 12)
        self.assertEqual(status["blink_why"], "ok")

        # Since the live Big eyes drawer (SF244 to SF248) the eyes move on their own layer objects, not as a whole-picture offset, so the reaction shows in the pixels.
        for name, duration in (("angry", 400), ("shocked", 450), ("laughing", 700), ("joy", 700), ("excited", 650)):
            kit.advance(800)
            rest = self.shot("rest")
            kit.named(name, duration + 500)
            moved = False
            for _ in range(duration // 50):
                kit.advance(50)
                moved = moved or self.shot(name) != rest
            self.assertTrue(moved, f"{name}: the face never changed during the reaction")
            kit.advance(800)
            self.assertEqual(kit.status()["offset"], [0, 0], name)

        kit.named("crying", 2600)
        # The live drawer draws the tears itself (SF244), so the pose stays "crying" and the tears show as changing pictures.
        pictures = set()
        for _ in range(10):
            kit.advance(200)
            self.assertEqual(kit.status()["pose"], "crying")
            pictures.add(self.shot("crying"))
        self.assertGreaterEqual(len(pictures), 3, "the tears do not move")
        kit.clear()
        self.assertEqual(kit.objects()["objects"], before["objects"])


def drop_part(pack: bytes, shelf: int, part_id: int, version: int | None = None) -> bytes:
    """The pack without one part: what a robot that kept an older pack has (the same version byte, fewer parts). Offsets are absolute u16 from the start of the pack."""
    count = pack[5]
    entries = [struct.unpack("<BBHHBB", pack[12 + 8 * i : 20 + 8 * i]) for i in range(count)]
    keep = [e for e in entries if (e[0], e[1]) != (shelf, part_id)]
    assert len(keep) == count - 1, "the part is not in the pack"
    gone = next(e for e in entries if (e[0], e[1]) == (shelf, part_id))
    index, body = b"", b""
    data_start = 12 + 8 * len(keep)
    for e in keep:
        index += struct.pack("<BBHHBB", e[0], e[1], data_start + len(body), e[3], e[4], e[5])
        body += pack[e[2] : e[2] + e[3]]
    out = bytearray(pack[:4] + bytes([pack[4], len(keep), pack[6] if version is None else version, pack[7]]) + struct.pack("<I", data_start + len(body)) + index + body)
    assert gone[3] > 0
    return bytes(out)


def png_pixels(path: Path):
    png = path.read_bytes()
    offset, compressed, width, height = 8, bytearray(), 0, 0
    while offset < len(png):
        length = struct.unpack(">I", png[offset : offset + 4])[0]
        kind = png[offset + 4 : offset + 8]
        data = png[offset + 8 : offset + 8 + length]
        if kind == b"IHDR":
            width, height = struct.unpack(">II", data[:8])
        elif kind == b"IDAT":
            compressed.extend(data)
        offset += 12 + length
    raw = zlib.decompress(compressed)
    stride = 1 + width * 3
    return width, height, [tuple(raw[y * stride + 1 + 3 * x : y * stride + 4 + 3 * x]) for y in range(height) for x in range(width)]


def lit_face(path: Path):
    """Count of bright pixels on the screen and in the eye band (rows 40 to 140): a face that is drawn has white eyes on the black screen."""
    width, height, pixels = png_pixels(path)
    bright = [i for i, (r, g, b) in enumerate(pixels) if r > 200 and g > 200 and b > 200]
    eyes = [i for i in bright if 40 <= i // width < 140]
    return len(bright), len(eyes)


@unittest.skipUnless(PACK.is_file(), "base kit pack is not present")
class TestBootFallback(unittest.TestCase):
    """The robot that kept an older kit in its store (SF240): the boot look must still draw, from the kit in the app image, and say why."""

    @classmethod
    def setUpClass(cls):
        if not RENDERER.is_file():
            raise unittest.SkipTest("build the renderer with MAIPAI_RENDER_KITREAL=1")
        probe = KitReal(RENDERER)
        try:
            ok = probe.probe() and probe.boot(None) is not None
        finally:
            probe.close()
        if not ok:
            raise unittest.SkipTest("renderer does not include the SF240 boot command")

    def _boot(self, store_pack, name):
        kit = KitReal(RENDERER)
        try:
            answer = kit.boot(store_pack)
            kit.advance(300)
            status = kit.status()
            snap = ROOT / ".runs" / f"sf240-{name}.png"
            snap.parent.mkdir(exist_ok=True)
            kit.snap(snap)
        finally:
            kit.close()
        return answer, status, lit_face(snap)

    def test_the_current_pack_in_the_store_composes_normally(self):
        answer, status, (bright, eyes) = self._boot(PACK, "current")
        self.assertEqual((answer["ok"], answer["source"], answer["used"], answer["error"]), (True, "default", "stored", ""), answer)
        self.assertEqual(status["frames_ready"], 39)
        self.assertGreater(eyes, 4000)

    def test_an_older_pack_without_the_new_parts_still_draws_the_face(self):
        old = Path(os.environ.get("TMPDIR", "/tmp")) / "sf240-old-pack.mpk2"
        # the owner's robot: the same version byte, the bigeye part (shelf 0, id 17) not in it, so the Big eyes recipe cannot compose
        old.write_bytes(drop_part(PACK.read_bytes(), 0, 17, version=11))
        try:
            answer, status, (bright, eyes) = self._boot(old, "old-pack")
        finally:
            old.unlink(missing_ok=True)
        self.assertEqual((answer["ok"], answer["source"], answer["used"]), (True, "fallback", "embedded"), answer)
        self.assertIn("lacks a part", answer["error"])
        self.assertEqual(answer["stored_version"], 11)  # status keeps the stored kit's version so the host sees it is older than its pack and installs the new one
        self.assertGreater(status["frames_ready"], 0)
        self.assertEqual(status["frames_ready"], 39)
        self.assertTrue(status["layers_on"])
        self.assertGreater(eyes, 4000, "the eyes must be lit on the screen")

    def test_no_kit_a_newer_kit_and_a_damaged_kit_all_fall_back(self):
        tmp = Path(os.environ.get("TMPDIR", "/tmp"))
        cases = {"none": None}
        newer = tmp / "sf240-newer.mpk2"
        newer.write_bytes(PACK.read_bytes()[:6] + bytes([99]) + PACK.read_bytes()[7:])
        damaged = tmp / "sf240-damaged.mpk2"
        damaged.write_bytes(b"MPK2" + bytes(200))
        cases["newer"], cases["damaged"] = newer, damaged
        try:
            for name, pack in cases.items():
                answer, status, (bright, eyes) = self._boot(pack, f"fallback-{name}")
                self.assertEqual((answer["ok"], answer["source"], answer["used"]), (True, "fallback", "embedded"), (name, answer))
                self.assertTrue(answer["error"], name)
                self.assertEqual(status["frames_ready"], 39, name)
                self.assertGreater(eyes, 4000, name)
        finally:
            newer.unlink(missing_ok=True)
            damaged.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
