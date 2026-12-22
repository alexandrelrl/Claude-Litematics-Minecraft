"""Gunpowder only: top trapdoors leave 1.81 blocks of height, water flush, 26-block drop. 12 floors in 3 towers, each tower with its own clock since a signal only climbs 15 blocks. Measured in game, see the sheet."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from litebuild import Build

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "creeper_farm.litematic")

TOWERS, FLOORS, STICKS, DELAY, W, DROP = 3, 4, 64, 14, 15, 26
S, BASE = "smooth_stone", "smooth_stone"

# two-hopper clock with a redstone block moved by two pistons
def clock(b, sticks):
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

b = Build("Creeper farm", mc="1.21.11")
b.spec(kind="farm")
side = lambda z, m: 19 - z if m else z
SEP = lambda x: x % 3 == 2

# FLOORS floors of corridors on both sides of a central shaft, with their flush water, signal tower and clock
def tower(Y, last):
    top = 3 * FLOORS
    b.walls(-1, Y, -1, W, Y + top - 1, 20, S)
    for f in range(FLOORS):
        y = Y + 3 * f
        b.fill(0, y, 0, W - 1, y, 8, S)
        b.fill(0, y, 11, W - 1, y, 19, S)
        for m in (0, 1):
            for x in range(W):
                if SEP(x):
                    for z in range(0, 9):
                        b.set(x, y + 1, side(z, m), S)
                        if z:
                            b.set(x, y + 2, side(z, m), S)
                else:
                    b.container(x, y + 1, side(0, m), "dispenser", [("water_bucket", 1)], facing="north" if m else "south")
                    for z in range(1, 9):
                        b.set(x, y + 2, side(z, m), "spruce_trapdoor", half="top", facing="north")
                b.set(x, y + 2, side(0, m), "redstone_wire")
    if last:
        b.fill(-1, Y + top, -1, W, Y + top, 20, "smooth_stone_slab", type="bottom")
        for z in (0, 19):
            b.fill(0, Y + top, z, W - 1, Y + top, z, S)
            b.fill(0, Y + top + 1, z, W - 1, Y + top + 1, z, "smooth_stone_slab")
    for m in (0, 1):
        for y in range(top + 1):
            for x, z in ((-3, -2), (-3, -1), (-3, 0), (-3, 1), (-2, -2), (-2, 1), (-1, -2)):
                b.set(x, Y + y, side(z, m), S)
        if last:
            for x in (-3, -2, -1):
                for z in (-2, -1, 0, 1):
                    if (x, z) != (-1, 1):
                        b.set(x, Y + top + 1, side(z, m), "smooth_stone_slab")
        for z in (-1, 0):
            b.set(-2, Y + top, side(z, m), S)
        for y in range(1, top):
            z = side(-1 if y % 2 else 0, m)
            b.set(-2, Y + y - 1, z, "glass")
            b.set(-2, Y + y, z, "redstone_wire")
            if y % 3 == 2:
                b.set(-1, Y + y - 1, z, S)
                b.set(-1, Y + y, z, "repeater", facing="west")
        b.set(-4, Y, side(-1, m), S)
        b.set(-4, Y + 1, side(-1, m), "repeater", facing="west")
    for z in range(-1, 21):
        b.set(-5, Y, z, S)
        b.set(-5, Y + 1, z, "redstone_wire")
    for x in range(-20, -5):
        for z in (10, 12):
            b.set(x, Y, z, S)
            slow = z == 12 and -20 < x <= -20 + DELAY
            if slow or x == -6 or (z == 10 and x == -12):
                b.set(x, Y + 1, z, "repeater", facing="west", delay=4 if slow else 1)
            else:
                b.set(x, Y + 1, z, "redstone_wire")
    b.set(-20, Y, 11, S)
    b.set(-20, Y + 1, 11, "redstone_wire")
    b.set(-20, Y + 1, 9, "observer", facing="north")
    b.stamp(clock(b, STICKS), -20, Y, 8)

for t in range(TOWERS):
    tower(3 * FLOORS * t, t == TOWERS - 1)

b.walls(-1, -DROP, 8, W, -1, 11, S)
for x in range(W):
    b.set(x, -DROP, 9, "hopper", facing="south")
    b.set(x, -DROP, 10, "hopper", facing="west")
b.set(-1, -DROP, 10, "chest", facing="west")

b.farm(rate="1612 gunpowder/h measured (12 floors, 15 min, player 28 below)", criterion="gunpowder per hour", bottleneck="spawn area (cap never full)", source="theory: spawn AABB check, top trapdoors leave 1.81 blocks; trial 1.21.11",
       compared=["5 floors: 650/h measured", "8 floors: 1174/h measured (2 runs)", "12 floors: 1612/h"], conditions="player 28 blocks below the first floor, high above an ocean", status="tried on a 1.21.11 server, void world")
b.save(OUT)
