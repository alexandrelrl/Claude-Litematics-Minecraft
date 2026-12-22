"""Slimes in a 2 x 2 group of slime chunks below Y 40: 8 floors, water flush into a central shaft, lit campfires over hoppers that kill the slimes and keep the slimeballs. Measured in game, see the sheet."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from litebuild import Build

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "slime_farm.litematic")

MODS, FLOORS, STICKS, DELAY, W, SP = 2, 4, 40, 14, 30, 4
S = "smooth_stone"
D = 4
b = Build("Slime farm", mc="1.21.11")
b.spec(kind="farm")
top = SP * FLOORS
side = lambda z, m: 20 - z if m else z
X = lambda x: W - 1 - x


# FLOORS platforms with their flush water, signal tower and clock
def module(o, last):
    b.walls(-1, o, -1, W, o + top - 1, 21, S)
    for f in range(FLOORS):
        y = o + SP * f
        b.fill(0, y, 0, W - 1, y, 8, S)
        b.fill(0, y, 12, W - 1, y, 20, S)
        for m in (0, 1):
            for x in range(2, W, 5):
                for z in (3, 7):
                    b.set(x, y, side(z, m), "sea_lantern")
            for x in range(W):
                if x == 15:
                    b.set(x, y + 1, side(0, m), S)
                    b.set(x, y + 2, side(0, m), "repeater", facing="east")
                    continue
                b.container(x, y + 1, side(0, m), "dispenser", [("water_bucket", 1)], facing="north" if m else "south")
                b.set(x, y + 2, side(0, m), "redstone_wire")
    if last:
        b.fill(-1, o + top, -1, W, o + top, 21, "smooth_stone_slab", type="bottom")
        for z in (0, 20):
            b.fill(0, o + top, z, W - 1, o + top, z, S)
            b.fill(0, o + top + 1, z, W - 1, o + top + 1, z, "smooth_stone_slab")
    for m in (0, 1):
        for y in range(top + 1):
            for x, z in ((-3, -2), (-3, -1), (-3, 0), (-3, 1), (-2, -2), (-2, 1), (-1, -2)):
                b.set(X(x), o + y, side(z, m), S)
        for x in (-3, -2, -1):
            for z in (-2, -1, 0, 1):
                if (x, z) != (-1, 1):
                    b.set(X(x), o + top + 1, side(z, m), "smooth_stone_slab")
        for z in (-1, 0):
            b.set(X(-2), o + top, side(z, m), S)
        for y in range(1, top):
            z = side(-1 if y % 2 else 0, m)
            b.set(X(-2), o + y - 1, z, "glass")
            b.set(X(-2), o + y, z, "redstone_wire")
            if y % SP == 2:
                b.set(X(-1), o + y - 1, z, S)
                b.set(X(-1), o + y, z, "repeater", facing="east")
        b.set(X(-4), o, side(-1, m), S)
        b.set(X(-4), o + 1, side(-1, m), "repeater", facing="east")
    for z in range(-1, 22):
        b.set(X(-5), o, z, S)
        b.set(X(-5), o + 1, z, "redstone_wire")
    for x in range(-20, -5):
        for z in (10, 12):
            b.set(X(x), o, z, S)
            slow = z == 12 and -20 < x <= -20 + DELAY
            if slow or x == -6 or (z == 10 and x == -12):
                b.set(X(x), o + 1, z, "repeater", facing="east", delay=4 if slow else 1)
            else:
                b.set(X(x), o + 1, z, "redstone_wire")
    b.set(X(-20), o, 11, S)
    b.set(X(-20), o + 1, 11, "redstone_wire")
    b.set(X(-20), o + 1, 9, "observer", facing="north")
    cx = lambda c: X(-20 + c)
    b.fill(cx(3), o, 8, cx(-2), o, 8, S)
    b.set(cx(0), o + 1, 8, "hopper", facing="west", enabled=False)
    b.container(cx(1), o + 1, 8, "hopper", [("stick", STICKS)], facing="east")
    b.set(cx(-1), o + 1, 8, "comparator", facing="west")
    b.set(cx(2), o + 1, 8, "comparator", facing="east", powered=True)
    for c in (-2, 3):
        b.set(cx(c), o + 1, 8, S)
        b.set(cx(c), o + 2, 8, "redstone_wire")
    b.set(cx(-1), o + 2, 8, "sticky_piston", facing="west")
    b.set(cx(0), o + 2, 8, "redstone_block")
    b.set(cx(1), o + 2, 8, "piston_head", facing="east", type="sticky")
    b.set(cx(2), o + 2, 8, "sticky_piston", facing="east", extended=True)


for k in range(MODS):
    module(k * top, k == MODS - 1)

# kill chamber: lit campfires over hoppers (campfires hurt only living mobs, not items)
b.walls(-1, -D, 8, W, -1, 12, S)
for x in range(W):
    for z in (9, 10, 11):
        b.set(x, -D, z, "hopper", facing="west" if z == 11 else "south")
        b.set(x, -D + 1, z, "campfire", lit=True, facing="north")
b.set(-1, -D, 11, "chest", facing="west")

b.farm(rate="about 4000/h measured with 8 floors (2 modules), one run of 10 minutes", criterion="slimeballs per hour", bottleneck="spawn attempts in slime chunks",
       compared=["4 floors: 2700/h measured", "8 floors: 3900-4200/h measured"], source="theory + flush of mob_farm, campfire kill",
       conditions="farm inside a 2x2 slime chunk group, whole farm below Y 40; player AFK about 30 blocks above the roof", status="tried on a 1.21.11 server, void world, simulated player")
b.save(OUT)
