"""Tests of the trial tool that need no Minecraft server.  py -m unittest discover litematica-ai-builder/tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "studio"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "litematica-studio" / "skills" / "litematica" / "scripts"))
import trial  # noqa: E402
from litebuild import Build  # noqa: E402


class Recorder:
    def __init__(s):
        s.sent, s.player = [], None

    def send(s, *commands):
        s.sent += commands
        return []


def prepared():
    t = trial.Trial(None, Path("."))
    t.o, t.pre, t.srv = (64, 110, 70), "execute in overworld positioned 64.0 110.0 70.0 run ", Recorder()
    return t


class TrialTest(unittest.TestCase):
    def test_needs_the_agreement_of_the_player(self):
        with tempfile.TemporaryDirectory() as d:
            for content in (None, {"java": sys.executable}, {"java": sys.executable, "eula": False}, {"java": "missing", "eula": True}):
                if content:
                    (Path(d) / "settings.json").write_text(json.dumps(content))
                with self.assertRaises(trial.TrialError):
                    trial.settings(Path(d))
            (Path(d) / "settings.json").write_text(json.dumps({"java": sys.executable, "eula": True}))
            self.assertTrue(trial.settings(Path(d))["eula"])

    def test_commands(self):
        t = prepared()
        t.order("/data get block ~1 ~0 ~2")
        self.assertEqual(t.srv.sent, [t.pre + "data get block ~1 ~0 ~2"])
        for c in ("stop", "op Tester", "tick rate 1", "say END1#", "kill @e\nstop", "use ~0 ~0 ~0"):
            with self.assertRaises(trial.TrialError):
                t.order(c)

    def test_answers_in_script_coordinates(self):
        t = prepared()
        self.assertEqual(t.local("Sheep has the following entity data: [65.5d, 111.0d, 70.5d]"), "Sheep: [1.50, 1.00, 0.50]")
        self.assertEqual(t.local("65, 111, 72 has the following block data: {}")[:7], "1, 1, 2")

    def test_fingerprint_is_about_blocks_not_about_the_sheet(self):
        def build(block, rate):
            b = Build("test")
            b.farm(rate=rate)
            b.set(0, 0, 0, block)
            return trial.fingerprint(b)
        self.assertEqual(build("stone", "designed"), build("stone", "measured"))
        self.assertNotEqual(build("stone", "designed"), build("dirt", "designed"))

    def test_nbt(self):
        self.assertEqual(trial.nbt({"Items": [{"id": "minecraft:egg", "count": 2}], "a": True}), '{Items:[{id:"minecraft:egg",count:2}],a:1b}')
        self.assertEqual(trial.unvarint(trial.varint(300)), (300, 2))


if __name__ == "__main__":
    unittest.main()
