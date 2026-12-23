"""Blocks of each Minecraft version.  py -m unittest discover litematica-studio/tests"""
import os
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "litematica" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from litebuild import Build, blocks, kit  # noqa: E402


class VersionTest(unittest.TestCase):
    def test_blocks_come_and_go(self):
        for name, mc, there in (("grass", "1.20.1", True), ("short_grass", "1.20.1", False), ("short_grass", "1.20.4", True), ("crafter", "1.20.4", False),
                                ("crafter", "1.21", True), ("chain", "1.21.8", True), ("iron_chain", "1.21.9", True), ("oak_shelf", "1.21.8", False),
                                ("cinnabar", "26.1.2", False), ("cinnabar", "26.2", True), ("snow_bricks", "26.3", False), ("snow_bricks", "26.4", True)):
            self.assertEqual(blocks.available(name, mc), there, (name, mc))

    def test_renamed_blocks_follow_the_version(self):
        for mc, grass, chain in (("1.20.1", "grass", "chain"), ("1.21.8", "short_grass", "chain"), ("26.4.1", "short_grass", "iron_chain")):
            b = Build("test", mc=mc)
            b.set(0, 0, 0, "short_grass")
            b.set(1, 0, 0, "iron_chain", axis="x")
            self.assertEqual([b.get(0, 0, 0).key, b.get(1, 0, 0).name, b.get(1, 0, 0).props["axis"]], [grass, chain, "x"])

    def test_every_state_has_a_shape(self):
        for name, e in blocks.BLOCKS.items():
            blocks.state(name)
            for k, values in e.get("p", {}).items():
                for v in values:
                    blocks.state(name, **{k: v})

    def test_kit_works_everywhere(self):
        for mc, _ in blocks.VERSIONS:
            b = Build("test", mc=mc)
            for i, kind in enumerate(("oak", "willow", "dead")):
                kit.tree(b, 30 * i, 0, 0, kind)

    def test_version_given_by_the_mod(self):
        for given, used in (("1.21.11", "1.21.11"), ("1.20.1", "1.20.1"), ("26.4", "26.4"), ("99.1", blocks.VERSIONS[-1][0])):
            r = subprocess.run([sys.executable, "-c", "from litebuild import Build; print(Build('x').mc)"], cwd=SCRIPTS, env={**os.environ, "LITEMATICA_MC": given},
                               capture_output=True, text=True)
            self.assertEqual(r.stdout.strip(), used, r.stderr)
