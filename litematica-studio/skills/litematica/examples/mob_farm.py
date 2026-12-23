"""Automatic mob farm: dark floors, water flush on a clock, lethal drop, hoppers. Measured in game, see the sheet."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from litebuild import Build

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "mob_farm.litematic")

FLOORS, STICKS, DELAY, W, DROP = 5, 64, 14, 15, 26      # DELAY: repeaters between "water out" and "water back" (8 game ticks each)
S, BASE = "smooth_stone", "smooth_stone"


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


b = Build("Mob farm", mc="1.21.11")
b.spec(kind="farm")
top = 3 * FLOORS
side = lambda z, m: 19 - z if m else z                   # the south half mirrors the north half
b.walls(-1, 0, -1, W, top - 1, 20, S)
for f in range(FLOORS):
    y = 3 * f
    b.fill(0, y, 0, W - 1, y, 8, S)
    b.fill(0, y, 11, W - 1, y, 19, S)
    for m in (0, 1):
        for x in range(W):
            b.container(x, y + 1, side(0, m), "dispenser", [("water_bucket", 1)], facing="north" if m else "south")
            b.set(x, y + 2, side(0, m), "redstone_wire")
b.fill(-1, top, -1, W, top, 20, "smooth_stone_slab", type="bottom")       # slabs: nothing spawns on the roof
for z in (0, 19):
    b.fill(0, top, z, W - 1, top, z, S)
    b.fill(0, top + 1, z, W - 1, top + 1, z, "smooth_stone_slab")

# drop shaft and collection
b.walls(-1, -DROP, 8, W, -1, 11, S)
for x in range(W):
    b.set(x, -DROP, 9, "hopper", facing="south")
    b.set(x, -DROP, 10, "hopper", facing="west")
b.set(-1, -DROP, 10, "chest", facing="west")

# one signal riser per side: dust on glass climbs, a repeater enters each floor
for m in (0, 1):
    for y in range(top + 1):
        for x, z in ((-3, -2), (-3, -1), (-3, 0), (-3, 1), (-2, -2), (-2, 1), (-1, -2)):
            b.set(x, y, side(z, m), S)
    for x in (-3, -2, -1):
        for z in (-2, -1, 0, 1):
            if (x, z) != (-1, 1):
                b.set(x, top + 1, side(z, m), "smooth_stone_slab")
    for z in (-1, 0):
        b.set(-2, top, side(z, m), S)
    for y in range(1, top):
        z = side(-1 if y % 2 else 0, m)
        b.set(-2, y - 1, z, "glass")
        b.set(-2, y, z, "redstone_wire")
        if y % 3 == 2:
            b.set(-1, y - 1, z, S)
            b.set(-1, y, z, "repeater", facing="west")
    b.set(-4, 0, side(-1, m), S)
    b.set(-4, 1, side(-1, m), "repeater", facing="west")

# trunk, direct branch (z = 10), delayed branch (z = 12)
for z in range(-1, 21):
    b.set(-5, 0, z, S)
    b.set(-5, 1, z, "redstone_wire")
for x in range(-20, -5):
    for z in (10, 12):
        b.set(x, 0, z, S)
        slow = z == 12 and -20 < x <= -20 + DELAY
        if slow or x == -6 or (z == 10 and x == -12):
            b.set(x, 1, z, "repeater", facing="west", delay=4 if slow else 1)
        else:
            b.set(x, 1, z, "redstone_wire")
b.set(-20, 0, 11, S)
b.set(-20, 1, 11, "redstone_wire")
b.set(-20, 1, 9, "observer", facing="north")             # watches the hopper lock: one pulse per half period
b.stamp(clock(b, STICKS), -20, 0, 8)

b.farm(rate="about 6200 items/h (bones, arrows, gunpowder, rotten flesh, string)", criterion="items per hour, player standing still", bottleneck="mob cap and flush period", source="theory, measured on a 1.21.11 server",
       compared=["5 floors, 64 sticks: 6200 to 6400/h", "4 floors, 50 sticks: 4100 to 5200/h", "4 floors, 27 sticks: 2700 to 4000/h", "2 floors, 27 sticks: 1700 to 2100/h"],
       conditions="player 28 blocks below the first floor, all other dark places within 128 blocks lit or out of range (build it high above an ocean); not peaceful",
       status="tried on a 1.21.11 server in an empty world with a simulated player; a normal world gives less")
b.save(OUT)
