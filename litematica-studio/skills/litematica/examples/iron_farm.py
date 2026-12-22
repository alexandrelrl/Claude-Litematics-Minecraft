"""Iron farm: three villagers who see a zombie through a shutter, golems washed to a lava blade. Measured in game, see the sheet."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from litebuild import Build

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "iron_farm.litematic")

STICKS, DEPTH = 14, 60          # DEPTH: extra blocks of shaft; the farther the golem dies from the villagers, the sooner the next one comes
S, BASE = "smooth_stone", "glass"             # golems never spawn on glass: roof, floor and rims are made of it


def clock(b, sticks):
    """Two-hopper clock. The redstone block goes from (0, 2, 0) to (1, 2, 0) and back, about 7.5 game ticks per stick each way."""
    c = b.module()
    c.fill(-2, 0, 0, 3, 0, 0, BASE)
    c.set(0, 1, 0, "hopper", facing="east", enabled=False)
    c.container(1, 1, 0, "hopper", [("stick", sticks)], facing="west")
    c.set(-1, 1, 0, "comparator", facing="east")
    c.set(2, 1, 0, "comparator", facing="west", powered=True)
    for x in (-2, 3):
        c.set(x, 1, 0, "smooth_stone")
        c.set(x, 2, 0, "redstone_wire")
    c.set(-1, 2, 0, "sticky_piston", facing="east")
    c.set(0, 2, 0, "redstone_block")
    c.set(1, 2, 0, "piston_head", facing="west", type="sticky")
    c.set(2, 2, 0, "sticky_piston", facing="west", extended=True)
    return c


b = Build("Iron farm", mc="1.21.11")
b.spec(kind="farm")
# villager room, 3 blocks high so that they can climb on the beds
b.fill(-1, 0, -1, 3, 0, 4, "glass")
b.walls(-1, 1, -1, 3, 3, 7, "glass")
b.fill(-1, 4, -1, 3, 4, 7, "glass")
for x in range(3):
    b.set(x, 1, 1, "white_bed", part="foot", facing="north")
    b.set(x, 1, 0, "white_bed", part="head", facing="north")
    b.entity("villager", x + .5, 1, 2.5)
# zombie cell and its shutter: hidden, the villagers sleep; seen, they panic and call a golem
b.fill(-1, 0, 5, 3, 0, 7, S)
b.fill(-1, 1, 5, 3, 3, 7, S)
b.fill(0, 4, 5, 2, 4, 7, S)
b.clear(1, 1, 6, 1, 2, 6)
b.entity("zombie", 1.5, 1, 6.5, PersistenceRequired=1, IsBaby=0)   # a baby would slip through the opening and die
b.set(1, 3, 5, "piston_head", facing="down", type="sticky")
b.set(1, 4, 5, "sticky_piston", facing="down", extended=True)
b.set(1, 5, 5, "redstone_wire")
b.stamp(clock(b, STICKS), 1, 4, 2)
b.set(1, 5, 3, "glass")
b.set(1, 6, 3, "repeater", facing="north", powered=True)
b.set(1, 5, 4, S)
b.set(1, 6, 4, "redstone_wire")
b.fill(-2, 7, -1, 4, 7, 7, "glass")
# spawn platform: two streams to a trench, two streams to the shaft
b.fill(-7, -4, -7, 10, -4, 0, "glass")                   # glass along the walls: a golem born there would be caught in them
b.fill(-7, -4, 3, 10, -4, 10, "glass")
b.fill(-6, -4, -6, 9, -4, 0, S)
b.fill(-6, -4, 3, 9, -4, 9, S)
b.walls(-8, -4, -8, 11, -1, 11, "glass")                 # 3 high: a golem climbs one block
b.walls(-8, -7, 0, 11, -5, 3, S)
b.fill(-7, -7, 1, 10, -7, 2, "glass")
b.clear(1, -7, 1, 2, -7, 2)
for x in range(-7, 11):
    b.set(x, -3, -7, "water")
    b.set(x, -3, 10, "water")
for z in (1, 2):
    b.set(-7, -6, z, "water")
    b.set(10, -6, z, "water")
# killing chamber: lava at head height, held by signs, the ingots stay below it
y = -13 - DEPTH
b.walls(0, y, 0, 3, -8, 3, S)
for x in (1, 2):
    for z in (1, 2):
        b.set(x, y + 3, z, "lava")
        b.set(x, y + 2, z, "oak_wall_sign", facing="east" if x == 1 else "west")
        b.set(x, y, z, "hopper", facing="south" if (x, z) == (1, 1) else "west")
b.set(0, y, 2, "chest", facing="west")

b.farm(rate="340 to 390 ingots/h, 3 villagers", criterion="ingots per hour for one cell", bottleneck="30 s between golems, plus the time a golem stays alive nearby",
       source="theory, measured on a 1.21.11 server",
       compared=["shaft 60 blocks deeper: 343 to 393/h", "short shaft: 232/h (earlier version of the platform)"],
       conditions="player or chunk loader keeps it loaded; ADULT zombie with a name tag (a baby escapes); no other village, bed or villager within 48 blocks; no other solid block at the height of the room within 9 blocks",
       status="three runs of 4 game days on a 1.21.11 server, without a player")
b.save(OUT)
