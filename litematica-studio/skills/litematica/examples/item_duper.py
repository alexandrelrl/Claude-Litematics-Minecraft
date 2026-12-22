"""Carpet or rail duplicator with its collection, designed from the mechanism and run in game."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from litebuild import Build

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "item_duper.litematic")
S = "smooth_stone"
KIND = "carpet"                 # "carpet" or "rail"
ITEM = "red_carpet" if KIND == "carpet" else "rail"      # any color of carpet; rail, powered_rail, activator_rail, detector_rail
G = "white_glazed_terracotta"   # the only cheap block that slime does not pull: glass next to the slime would be torn off
# How it works: during the push, the coral fan loses its support, breaks and updates the carpet (or rail) that rests on it or beside it. That one
# drops as an item, but it is already on the list of moved blocks, so it stays. A piston moves 12 blocks at most.


def clock(b, delay, repeaters):
    """Torch clock with a lever that stops it. Output: dust at (-2, 1, 0). Period: 4 game ticks x (1 + delay x repeaters)."""
    b.fill(-4, 0, -2, -2, 0, 0, S)
    b.set(-4, 1, 0, S)
    b.set(-4, 2, 0, "lever", face="floor", facing="west", powered=True)       # delivered stopped
    b.set(-3, 1, 0, "redstone_wall_torch", facing="east", lit=False)
    b.set(-4, 1, -1, "repeater", facing="north", delay=delay)                 # enters the torch block straight: dust would run past it
    if repeaters == 2:
        b.set(-3, 1, -2, "repeater", facing="east", delay=delay)
    else:
        b.set(-3, 1, -2, "redstone_wire")
    for x, z in ((-2, 0), (-2, -1), (-2, -2), (-4, -2)):
        b.set(x, 1, z, "redstone_wire")


b = Build(f"{KIND} duplicator", mc="1.21.11")
b.spec(kind="duplication")
clock(b, delay=2 if KIND == "carpet" else 3, repeaters=1)
b.set(-1, 0, 0, S)
b.set(-1, 1, 0, "redstone_wire")
b.set(0, 1, 0, "sticky_piston", facing="east")
if KIND == "carpet":            # 4 slimes + 2 fans + 6 carpets = 12
    top = 6
    b.fill(1, 1, 0, 1, 4, 0, "slime_block")
    for z in (-1, 1):
        b.set(1, 1, z, "dead_tube_coral_wall_fan", facing="south" if z > 0 else "north", waterlogged=False)
        for y in (2, 3, 4):
            b.set(1, y, z, ITEM)
else:
    top = 4
    b.fill(1, 1, -1, 2, 1, 1, "slime_block")
    b.set(2, 2, 0, "dead_tube_coral_fan", waterlogged=False)
    for z in (-1, 1):
        b.set(2, 2, z, ITEM, shape="east_west")
# collection: one row of hoppers and one barrel per z, because a hopper only passes 9,000 items/h
for z in range(-2, 3):
    for x in (1, 2, 3):
        b.set(x, 0, z, "hopper", facing="east")
    b.set(4, 0, z, "barrel", facing="up")
b.fill(0, 1, -2, 0, top, 2, G, keep=True)
b.fill(5, 1, -2, 5, top, 2, G)
b.fill(4, 1, -2, 4, 1, 2, G)
for z in (-3, 3):
    b.fill(0, 1, z, 5, top, z, "glass")
b.fill(0, top + 1, -3, 5, top + 1, 3, "glass")

b.farm(rate="21,600 carpets/h" if KIND == "carpet" else "3,000 rails/h", criterion="items per hour in the barrels, one piston", bottleneck="push limit of 12 blocks, then clock period",
       source="mechanism: https://minecraft.wiki/w/Tutorial:Block_and_item_duplication, shapes found by trying them in game",
       compared=["6 carpets, delay 2: 23,500/h", "6 carpets, delay 3: 17,000/h", "4 carpets, delay 2: 15,100/h", "4 carpets, delay 1: 7,900/h, too fast", "2 rails: 3,700/h", "1 rail: 2,900/h"],
       conditions="loaded chunk; empty the barrels, items on the ground slow the game down", status="tried for 20 minutes on a 1.21.11 server; blocked on Paper servers by default")
b.save(OUT)
