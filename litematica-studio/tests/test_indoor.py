"""Life inside a building: access, doors, light, roof.  py -m unittest discover litematica-studio/tests"""
import contextlib
import io
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "skills" / "litematica"
sys.path.insert(0, str(ROOT / "scripts"))
from litebuild import Build, audit, indoor, kit  # noqa: E402


def house(y=0, ladder=True, lights=True):
    """Two floors, 9 x 9, door to the south."""
    b = Build("house")
    b.spec(kind="building")
    b.fill(0, y - 1, 0, 8, y - 1, 8, "cobblestone")
    b.walls(0, y, 0, 8, y + 7, 8, "stone_bricks")
    b.fill(1, y + 3, 1, 7, y + 3, 7, "oak_planks")
    b.fill(0, y + 8, 0, 8, y + 8, 8, "oak_planks")
    b.stamp(kit.door(b), 4, y, 8, "south")
    if ladder:
        b.fill(1, y, 4, 1, y + 3, 4, "ladder", facing="east")
    if lights:
        b.set(4, y, 2, "lantern").set(4, y + 4, 2, "lantern")
    return b.finalize()


def warnings(b):
    r = indoor.check(b)
    return " | ".join(r["warnings"]) if r else None


class IndoorTest(unittest.TestCase):
    def test_a_good_house_is_silent(self):
        for y in (0, 1, -3, 64):
            self.assertEqual(warnings(house(y)), "", y)
        self.assertEqual([y for y, _ in indoor.check(house())["floors"]], [0, 4])

    def test_upper_floor_without_access(self):
        w = warnings(house(ladder=False))
        self.assertIn("1 indoor area(s) a player cannot reach: 49 cells at y=4", w)

    def test_stairs_and_slabs_lead_up(self):
        for block, step in (("oak_stairs", 1), ("oak_slab", .5)):
            b = house(ladder=False)
            if step == 1:
                for i in range(4):
                    b.set(2 + i, i, 6, block, facing="east")
                    b.clear(2 + i, i + 1, 6, 2 + i, i + 3, 6)
            else:
                for i in range(7):
                    b.clear(1, i // 2, 1 + i, 1, i // 2 + 3, 1 + i)
                    b.set(1, i // 2, 1 + i, block, type="top" if i % 2 else "bottom")
            self.assertNotIn("cannot reach", warnings(b.finalize()), block)

    def test_ceiling_too_low_over_the_stairs(self):
        b = house(ladder=False)
        for i in range(3):
            b.set(2 + i, i, 6, "oak_stairs", facing="east")
        b.set(5, 3, 6, "air")                              # hole of a single block: the head hits the floor above
        self.assertIn("cannot reach", warnings(b.finalize()))

    def test_ladder_under_a_closed_hatch(self):
        b = house()
        b.set(1, 3, 4, "oak_trapdoor", half="top", facing="east")
        self.assertEqual(warnings(b.finalize()), "")

    def test_blocked_door(self):
        b = house()
        b.fill(4, 0, 7, 4, 1, 7, "bookshelf")
        self.assertIn("door blocked: (4, 0, 8) on its north side", warnings(b.finalize()))

    def test_upper_door_onto_nothing(self):
        b = house()
        b.stamp(kit.door(b), 4, 4, 0, "north")
        self.assertIn("drop: (4, 4, 0) on its north side", warnings(b.finalize()))
        b.stamp(kit.balcony(b, 3), 5, 3, 0, "north")
        self.assertEqual(warnings(b.finalize()), "")

    def test_dark_floor(self):
        self.assertIn("without any light", warnings(house(lights=False)))

    def test_hole_in_the_roof(self):
        b = house()
        b.clear(4, 8, 4, 5, 8, 5)
        self.assertIn("4 cells at y=4, x 4 to 5, z 4 to 5", warnings(b.finalize()))
        b.fill(4, 8, 4, 5, 8, 5, "glass")
        self.assertEqual(warnings(b.finalize()), "")

    def test_no_interior(self):
        b = Build("wall")
        b.fill(0, 0, 0, 20, 6, 0, "stone_bricks")
        for x in range(0, 21, 5):
            b.fill(x, 0, 1, x, 6, 2, "stone_bricks")
        b.fill(0, 7, 0, 20, 7, 3, "oak_planks")            # recesses of a facade under an overhang
        self.assertIsNone(warnings(b))

    def test_can_be_turned_off(self):
        b = house(ladder=False)
        for checks in ({"kind": "building", "habitable": False}, {"kind": "organic"}, {"kind": "farm"}):
            b.spec(**checks)
            self.assertIsNone(audit.audit(b)["indoor"], checks)

    def test_views(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            b = house(ladder=False)
            b.save(Path(d) / "x")
            self.assertTrue((Path(d) / "x_inside.png").exists())
            b.spec(habitable=False)
            b.save(Path(d) / "x")
            self.assertFalse((Path(d) / "x_inside.png").exists())


class RoofTest(unittest.TestCase):
    def test_crossing_roofs_as_in_the_composition_guide(self):
        """The snippet of composition.md, run as written: the dormer does not pierce the main slope."""
        guide = (ROOT / "references" / "composition.md").read_text("utf-8")
        code = textwrap.dedent(guide.split("```python\n")[1].split("```")[0])
        b = Build("inn")
        b.walls(0, 0, 0, 12, 9, 8, "stone_bricks")
        kit.roof(b, 0, 0, 12, 8, 10, "dark_oak_planks", axis="x")
        before = dict(b.solid())
        b.walls(4, 11, 7, 8, 11, 9, "calcite")
        exec(code, {"b": b, "kit": kit, "ROOF": "spruce_planks"})
        self.assertGreater(len(dict(b.solid())), len(before))
        for p, st in before.items():
            if p[1] > 11:
                self.assertIs(b.get(*p), st, p)
