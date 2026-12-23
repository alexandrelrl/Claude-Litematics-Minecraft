"""py -3 -m unittest discover litematica-studio/tests"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "litematica-studio/skills/litematica"
sys.path.insert(0, str(SKILL / "scripts"))
from litebuild import Build, audit, rates, redstone, render  # noqa: E402


def report(b):
    b.finalize()
    return audit.audit(b)


def line(n, **kw):
    b = Build("line")
    b.spec(kind="redstone")
    b.fill(0, 0, 0, n + 1, 0, 0, "stone")
    b.set(0, 1, 0, "lever", face="floor", facing="east")
    for x in range(1, n + 1):
        b.set(x, 1, 0, "redstone_wire")
    b.set(n + 1, 1, 0, "redstone_lamp")
    return b


def guide():
    text = (SKILL / "references/redstone.md").read_text("utf-8")
    return sorted((c for c in re.findall(r"```python\n(.*?)```", text, re.S) if "b.save()" in c), key=lambda c: "Sorter" not in c)


class Redstone(unittest.TestCase):
    def test_supports(self):
        for block in ("redstone_wire", "repeater", "comparator", "wheat", "nether_wart", "rail"):
            b = Build("x")
            b.set(0, 0, 0, "stone"); b.set(1, 0, 0, "water"); b.set(1, 1, 0, block)
            self.assertTrue(report(b)["errors"], block)
        b = Build("x")
        b.set(0, 0, 0, "sand"); b.set(0, 1, 0, "cactus"); b.set(1, 1, 0, "stone")
        self.assertTrue(report(b)["errors"])

    def test_range(self):
        ok = line(15); ok.expect("lever", {(0, 1, 0): {"powered": True}}, on=[(16, 1, 0)])
        self.assertEqual(report(ok)["errors"], [])
        long = line(16); long.expect("lever", {(0, 1, 0): {"powered": True}}, on=[(17, 1, 0)])
        self.assertEqual(len(report(long)["errors"]), 2)

    def test_reversed_repeater(self):
        for facing, good in (("west", True), ("east", False)):
            b = line(3); b.set(2, 1, 0, "repeater", facing=facing)
            b.expect("lever", {(0, 1, 0): {"powered": True}}, on=[(4, 1, 0)])
            self.assertEqual(not report(b)["errors"], good)

    def test_glass_goes_up_not_down(self):
        for lever, lamp, good in ((0, 3, True), (3, 0, False)):
            b = Build("glass"); b.spec(kind="redstone")
            b.fill(0, 0, 0, 1, 0, 0, "stone"); b.fill(2, 0, 0, 3, 1, 0, "glass")
            b.set(1, 1, 0, "redstone_wire"); b.set(2, 2, 0, "redstone_wire")
            pos = {0: (0, 1, 0), 3: (3, 2, 0)}
            b.set(*pos[lever], "lever", face="floor", facing="east"); b.set(*pos[lamp], "redstone_lamp")
            b.expect("lever", {pos[lever]: {"powered": True}}, on=[pos[lamp]])
            self.assertEqual(not report(b)["errors"], good)

    def test_connections(self):
        b = line(3); b.finalize()
        self.assertEqual({k: b.get(2, 1, 0).props[k] for k in redstone.H}, {"north": "none", "south": "none", "east": "side", "west": "side"})
        b = Build("frozen"); b.set(0, 0, 0, "stone"); b.set(0, 1, 0, "redstone_wire[north=side]"); b.finalize()
        self.assertEqual(b.get(0, 1, 0).props["south"], "none")

    def test_quasi_connectivity(self):
        b = Build("qc"); b.spec(kind="redstone")
        b.set(0, 0, 0, "piston", facing="east"); b.set(0, 1, 0, "stone"); b.set(0, 2, 0, "lever", face="floor", facing="east")
        b.set(0, 1, 1, "redstone_block")
        self.assertTrue(any("quasi" in w for w in report(b)["warnings"]))

    def test_lost_hopper(self):
        b = Build("e"); b.spec(kind="redstone")
        b.set(0, 1, 0, "hopper", facing="east"); b.set(-1, 1, 0, "chest"); b.set(0, 0, 0, "stone")
        self.assertTrue(report(b)["errors"])

    def test_guide_module(self):
        code = guide()
        self.assertTrue(code)
        for c in code:
            env = {"Build": Build}
            exec(c.replace("b.save()", ""), env)
            self.assertEqual(report(env["b"])["errors"], [])
            if "Sorter" not in c:
                continue
            self.assertEqual([env["b"].get(0, 2, z).props["power"] for z in (2, 3)], ["2", "1"])
            exec(c.replace("41", "30").replace("b.save()", ""), env)
            self.assertTrue(any("filter" in e for e in report(env["b"])["errors"]))

    def test_farm_examples(self):
        for name in ("mob_farm", "iron_farm", "plant_farm", "wool_farm", "chicken_farm", "honey_farm", "gold_farm", "crop_farm", "tnt_duper", "item_duper", "creeper_farm", "slime_farm", "villager_breeder"):
            code = (SKILL / f"examples/{name}.py").read_text("utf-8").replace("b.save(OUT)", "")
            for crop in {"plant_farm": ("bamboo", "pumpkin", "melon"), "item_duper": ("carpet", "rail")}.get(name, ("",)):
                env = {"__file__": str(SKILL / f"examples/{name}.py"), "__name__": "example"}
                exec(code.replace('CROP, L = "bamboo"', f'CROP, L = "{crop}"').replace('KIND = "carpet"  ', f'KIND = "{crop}"  '), env)
                self.assertEqual(report(env["b"])["errors"], [], name + crop)

    def test_dust_on_downward_piston(self):
        b = Build("p"); b.set(0, 0, 0, "stone"); b.set(0, 1, 0, "piston_head", facing="down"); b.set(0, 2, 0, "piston", facing="down", extended=True)
        b.set(0, 3, 0, "redstone_wire")
        self.assertFalse(any("not supported" in e for e in report(b)["errors"]))

    def test_copies(self):
        m = Build("m"); m.container(0, 0, 0, "hopper", [("cactus", 41)]); m.entity("villager", .25, 0, .5)
        b = Build("b"); b.stamp(m, 5, 0, 5, facing="west"); b.mirror("x", at=10)
        self.assertEqual((len(b.tiles), len(b.entities)), (2, 2))
        self.assertEqual([e["Pos"] for e in b.entities], [[5.5, 0, 5.25], [15.5, 0, 5.25]])
        self.assertEqual(b.materials()["cactus"], 82)

    def test_sheet(self):
        b = Build("f"); b.spec(kind="farm"); b.set(0, 0, 0, "stone")
        self.assertEqual(len(report(b)["errors"]), len(audit.SHEET))

    def test_orientations(self):
        for n in ("observer", "piston", "dropper"):
            seen = set()
            for f in ("north", "south", "east", "west", "up", "down"):
                b = Build("o"); b.set(0, 0, 0, n, facing=f)
                seen.add(tuple(b"".join(map(bytes, render.view(b, v).c)) for v in ("iso-SE", "iso-NW", "top")))
                self.assertIn(f"facing={f}", redstone.listing(b))
            self.assertGreaterEqual(len(seen), 5, n)

    def bench(self, *sets):
        b = Build("n"); b.spec(kind="redstone"); b.fill(0, 0, 0, 12, 0, 5, "stone")
        for x, y, z, n, kw in sets:
            b.set(x, y, z, n, **kw)
        return b

    def test_valid_machines(self):
        on, W = {"powered": True}, dict(face="wall", facing="west")
        c = ((2, 1, 1, "comparator", dict(facing="west")), (3, 1, 1, "redstone_wire", {}))
        for block, change in (("beehive", {"honey_level": 5}), ("copper_bulb", {"lit": True}), ("water_cauldron", {"level": 3}), ("jukebox", {"signal": 5})):
            b = self.bench((1, 1, 1, block, {}), *c)
            b.finalize(); b.blocks[(2, 1, 1)] = b.blocks[(2, 1, 1)].with_(powered="false") if block != "water_cauldron" else b.blocks[(2, 1, 1)].with_(powered="true")
            b.expect("measure", {(1, 1, 1): change}, on=[(3, 1, 1)])
            self.assertEqual(report(b)["errors"], [], block)
        b = self.bench((1, 1, 1, "lever", W), (2, 1, 1, "slime_block", {}), (3, 1, 1, "redstone_lamp", {})); b.expect("slime", {(1, 1, 1): on}, on=[(3, 1, 1)])
        self.assertEqual(report(b)["errors"], [])
        b = self.bench((2, 1, 1, "piston", dict(facing="east")), (3, 1, 1, "obsidian", {}), (1, 1, 1, "redstone_block", {}))
        self.assertEqual(report(b)["errors"], [])
        b = self.bench((1, 2, 1, "hopper", dict(facing="east")), (2, 1, 1, "stone", {}), (2, 2, 1, "rail", {}))
        self.assertEqual(report(b)["errors"], [])
        b = self.bench((3, 1, 1, "dispenser", dict(facing="east")), (3, 2, 1, "glass", {}), (2, 2, 1, "stone", {}), (1, 2, 1, "lever", W))
        b.expect("qc", {(1, 2, 1): on}, on=[(3, 1, 1)])
        self.assertEqual(report(b)["errors"], [])

    def test_faulty_machines(self):
        code = guide()[0].replace("b.save()", "")
        for a, z, good in (('ITEMS = [', 'ITEMS = ["ender_pearl"] #', False), ('41', '10', False)):
            env = {"Build": Build}; exec(code.replace(a, z), env); self.assertEqual(not report(env["b"])["errors"], good)
        env = {"Build": Build}; exec(code.replace('ITEMS = [', 'ITEMS = ["ender_pearl"] #').replace("41", "10").replace("42", "11"), env)
        self.assertEqual(report(env["b"])["errors"], [])
        m = Build("m")
        for x, z in ((0, 0), (0, 1), (1, 1)):
            m.set(x, 0, z, "stone"); m.set(x, 1, z, "rail")
        for f in ("south", "east", "north", "west"):
            b = Build("r"); b.stamp(m, 0, 0, 0, facing=f); b.finalize()
            self.assertEqual(sum("_" in st.props.get("shape", "") and st.props["shape"] not in ("north_south", "east_west") for _, st in b.solid()), 1, f)
        b = self.bench((1, 1, 1, "hopper", dict(facing="east")), (2, 1, 1, "ender_chest", {}))
        self.assertTrue(report(b)["errors"])
        b = self.bench(*((x, 1, 1, "powered_rail", {}) for x in range(12)), (0, 1, 2, "redstone_block", {}))
        report(b); self.assertEqual([b.get(x, 1, 1).props["powered"] for x in (0, 8, 9)], ["true", "true", "false"])
        b = Build("f"); b.spec(kind="farm"); b.set(0, 0, 0, "stone")
        b.farm(rate="999/h", criterion="x", bottleneck="x", source="me", compared=["a", "b"], conditions="x", status="guaranteed")
        self.assertEqual(len(report(b)["errors"]), 3)

    def test_steps(self):
        b = self.bench((3, 1, 2, "stone", {}), (6, 1, 2, "stone", {}), (4, 1, 2, "redstone_wall_torch", dict(facing="east")), (5, 1, 2, "redstone_wire", {}),
                       (5, 1, 3, "redstone_wire", {}), (2, 1, 2, "lever", dict(face="wall", facing="west")))
        b.expect("press then release", [{(2, 1, 2): {"powered": True}}, {(2, 1, 2): {"powered": False}}], on=[(4, 1, 2)])
        self.assertEqual(report(b)["errors"], [])

    def test_rates(self):
        self.assertAlmostEqual(60 / rates.growth(1), 18.2, 1)                              # wiki: 18 min per cane
        self.assertAlmostEqual(60 / rates.growth(1, 1, 15 / 256), 19.4, 1)                 # wiki: about 19 min per cauldron
        self.assertEqual(rates.hoppers(), 9000)                                         # wiki: 2.5 items per second
        self.assertLess(rates.cane(8, True), .85 * rates.cane(8))


class Sandbox(unittest.TestCase):
    def run_script(self, code):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d).resolve()
            (d / "s.py").write_text(code, "utf-8")
            work = d / "studio"
            work.mkdir()
            (work / "runner.py").write_bytes((ROOT / "litematica-ai-builder/studio/runner.py").read_bytes())
            shutil.copytree(SKILL / "scripts", work / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
            r = subprocess.run([sys.executable, "-I", "-B", str(work / "runner.py"), str(d / "s.py"), str(d / "p.litematic"), str(d), str(d), str(d)],
                               capture_output=True, text=True, encoding="utf-8")
            return r.returncode, r.stdout

    def test_internal_modules(self):
        for code in ("from litebuild import canvas\nprint(canvas.sys)", "from collections import abc\nprint(abc.sys)", "from litebuild import nbt"):
            self.assertEqual(self.run_script(code)[0], 2, code)

    def test_guide_module(self):
        code, out = self.run_script("from litebuild import Build, rates, kit, mix\nfrom collections import Counter\nprint(rates.growth(1))\n" + guide()[0])
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
