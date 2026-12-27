"""Textures of the images, with a small made-up game.  py -m unittest discover litematica-studio/tests"""
import json
import os
import struct
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1] / "skills" / "litematica"
sys.path.insert(0, str(ROOT / "scripts"))
from litebuild import Build, blocks, render, textures  # noqa: E402
from litebuild.voxel import load_image  # noqa: E402

RED, BLUE = (200, 0, 0), (0, 0, 200)


def png(rows, kind=2, clear=None):
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    raw = b"".join(b"\0" + b"".join(bytes(p) for p in r) for r in rows)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", len(rows[0]), len(rows), 8, kind, 0, 0, 0))
            + (chunk(b"tRNS", struct.pack(f">{len(clear)}H", *clear)) if clear else b"") + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def game(path):
    """Bricks red on the left and blue on the right, logs with a red end."""
    halves = png([[RED] * 8 + [BLUE] * 8] * 16)
    cube = {s: {"texture": "#" + s} for s in textures.AXIS}
    files = {"blockstates/bricks": {"variants": {"": {"model": "minecraft:block/bricks"}}},
             "blockstates/oak_log": {"variants": {"axis=y": {"model": "block/log"}, "axis=z": {"model": "block/log", "x": 90}, "axis=x": {"model": "block/log", "x": 90, "y": 90}}},
             "models/block/cube": {"elements": [{"from": [0, 0, 0], "to": [16, 16, 16], "faces": cube}]},
             "models/block/bricks": {"parent": "block/cube", "textures": {s: "block/halves" for s in cube}},
             "models/block/log": {"parent": "minecraft:block/cube", "textures": {s: "block/red" if s in ("up", "down") else "block/blue" for s in cube}}}
    with zipfile.ZipFile(path, "w") as z:
        for k, v in files.items():
            z.writestr(f"assets/minecraft/{k}.json", json.dumps(v))
        for k, v in {"halves": halves, "red": png([[RED] * 16] * 16), "blue": png([[BLUE] * 16] * 16)}.items():
            z.writestr(f"assets/minecraft/textures/block/{k}.png", v)


class Textures(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "game.jar"
        game(self.path)
        self.client(self.path)

    def tearDown(self):
        for p in textures._packs.values():
            if p:
                p.zip.close()
        textures._packs.clear()
        self.dir.cleanup()

    def client(self, path):
        textures._packs.clear()
        patch = mock.patch.dict(os.environ, {"LITEMATICA_CLIENT": str(path)})
        patch.start()
        self.addCleanup(patch.stop)

    def test_orientation(self):
        p = textures.pack(blocks.DEFAULT_MC)
        for side in ("north", "south", "east", "west"):
            t = p.tile(blocks.state("bricks"), side)
            self.assertEqual((t[0][:3], t[15][:3]), (RED, BLUE), side)
        for axis, ends in (("x", ("east", "west")), ("y", ("up", "down")), ("z", ("north", "south"))):
            for side in textures.AXIS:
                self.assertEqual(p.tile(blocks.state("oak_log", axis=axis), side)[0][:3], RED if side in ends else BLUE, (axis, side))

    def test_images(self):
        b = Build("wall")
        b.fill(0, 0, 0, 3, 3, 3, "bricks").set(0, 4, 0, "chest")          # the chest has no texture: plain color
        textured = [render.view(b, v).c for v in ("south", "iso-SE", "night-SE", "top")]
        self.client("")
        self.assertIsNone(textures.pack(b.mc))
        for v, before in zip(("south", "iso-SE", "night-SE", "top"), textured):
            self.assertNotEqual(render.view(b, v).c, before, v)

    def test_damaged_game(self):
        self.path.with_name("bad.jar").write_bytes(b"not a zip")
        self.client(self.path.with_name("bad.jar"))
        self.assertIsNone(textures.pack(blocks.DEFAULT_MC))

    def test_transparent_color(self):
        im = load_image(png([[RED, BLUE]], clear=BLUE))
        self.assertEqual([p[3] for p in im.px], [255, 0])
        self.assertEqual([p[3] for p in load_image(png([[(0,), (9,)]], kind=0, clear=(9,))).px], [255, 0])


if __name__ == "__main__":
    unittest.main()
