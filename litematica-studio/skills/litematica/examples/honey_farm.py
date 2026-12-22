"""Honeycomb farm: a dispenser shears the hive when it is full. Measured in game, see the sheet."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from litebuild import Build

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "honey_farm.litematic")
S, G = "smooth_stone", "glass"
BEES = 3

b = Build("Honeycomb farm", mc="1.21.11")
b.spec(kind="farm")
b.fill(-2, 0, 0, 2, 0, 4, S)
b.fill(0, 0, -6, 2, 0, -1, S)
b.walls(-2, 1, 0, 2, 3, 4, G)                            # closed room: a bee flies out over a comparator or a repeater
b.fill(-2, 4, 0, 2, 4, 4, G)
b.fill(-1, 0, 1, 1, 0, 3, "grass_block")
for x in (-1, 0, 1):
    b.set(x, 1, 3, "poppy")
b.set(0, 1, 0, "beehive", facing="south")
b.set(0, 0, 0, "hopper", facing="west")                  # a hopper takes items through a hive
b.set(-1, 0, 0, "chest", facing="north")
b.container(1, 1, 0, "dispenser", [("shears", 1)] * 9, facing="west")
# the comparator gives the honey level (0 to 5): five dusts let only level 5 through
b.set(0, 1, -1, "comparator", facing="south")
for z in range(-6, -1):
    b.set(0, 1, z, "redstone_wire")
b.set(1, 1, -6, "repeater", facing="west")
for z in range(-6, 0):
    b.set(2, 1, z, "redstone_wire")
b.set(2, 1, 0, S)
for i in range(BEES):
    b.entity("bee", .5, 2, 2.5)

b.farm(rate="18 honeycombs/h, one hive, 3 bees", criterion="honeycombs per hour per hive", bottleneck="trips of the bees, only by day and in fair weather",
       source="https://minecraft.wiki/w/Tutorial:Honey_farming for the mechanics, layout from theory", compared=["comparator inside the room: 0/h, the bees escape", "comparator behind the hive: 18/h"],
       conditions="loaded chunk; replace the shears when they are worn; repeat the cell for more", status="tried for 8 game days on a 1.21.11 server")
b.save(OUT)
