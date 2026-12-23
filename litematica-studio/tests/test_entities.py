"""Entities written in the .litematic.  py -m unittest discover litematica-studio/tests"""
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "litematica" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from litebuild import Build, nbt  # noqa: E402


def written(b):
    region, = nbt.loads(b.to_bytes())["Regions"].values()
    return region["Entities"]


def build(**data):
    b = Build("test")
    b.set(0, 0, 0, "stone")
    b.entity("minecart", 0.5, 1, 0.5, **data)
    return b


class EntityTest(unittest.TestCase):
    """Litematica reads two floats in Rotation without checking: an entity without it crashes the world on paste."""

    def assertGaze(self, entity, yaw, pitch):
        self.assertEqual([float(v) for v in entity["Rotation"]], [yaw, pitch])
        self.assertTrue(all(isinstance(v, nbt.Float) for v in entity["Rotation"]))

    def test_rotation_is_always_written(self):
        self.assertGaze(written(build())[0], 0, 0)
        self.assertGaze(written(build(Rotation=[]))[0], 0, 0)

    def test_given_rotation_is_kept_as_floats(self):
        self.assertGaze(written(build(Rotation=[90, 10]))[0], 90, 10)

    def test_old_file_is_repaired_when_saved_again(self):
        root = nbt.loads(build().to_bytes())
        region, = root["Regions"].values()
        del region["Entities"][0]["Rotation"]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "old.litematic"
            path.write_bytes(nbt.dumps(root))
            self.assertGaze(written(Build.load(path))[0], 0, 0)


if __name__ == "__main__":
    unittest.main()
