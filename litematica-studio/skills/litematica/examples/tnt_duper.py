"""TNT duplicator, designed from the mechanism and run in game. One lit TNT per cycle, the block stays."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from litebuild import Build

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "tnt_duper.litematic")
S = "smooth_stone"
# How it works: the TNT must be powered WITHOUT having received an update, then get one during the push, before the piston moves it.
# 1. The dust behind the relay block is always powered, but a target block diverts it: the TNT is not powered.
# 2. The downward piston removes the target: the dust now points at the relay, and the TNT gets no update from a mere change of shape.
# 3. The main piston moves the slime: the coral fan loses its support, breaks, and updates the TNT, which lights. The block is already on the list
#    of moved blocks, so it stays.
# 4. The target comes back before the TNT does (repeater on the main piston only): it arrives unpowered.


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


b = Build("TNT duplicator", mc="1.21.11")
b.spec(kind="duplication")
clock(b, delay=4, repeaters=2)
b.set(-1, 0, 0, S)
b.set(-1, 1, 0, "repeater", facing="west", delay=2)
b.set(0, 1, 0, "sticky_piston", facing="east")
b.set(1, 1, 0, "slime_block")
b.set(1, 0, 0, "slime_block")
b.set(1, 1, 1, "dead_tube_coral_wall_fan", facing="south", waterlogged=False)
b.set(1, 0, 1, "tnt")
# nothing below the relay block nor below the TNT: the lit TNT would land there and blow up the machine
b.set(0, 0, 1, S)                                         # relay: the dust powers it, it powers the TNT
b.set(-1, -1, 1, "glass")
b.set(-1, 0, 1, "redstone_wire", west="side", south="side", power=15)
b.set(-2, 0, 1, "redstone_block")
b.set(-1, 0, 2, "target")
b.set(-1, 1, 2, "sticky_piston", facing="down")
for x, z in ((-3, 1), (-3, 2), (-2, 2)):                  # the clock drives this piston directly, the main one 4 ticks later
    b.set(x, 0, z, S)
    b.set(x, 1, z, "redstone_wire")

b.farm(rate="1 lit TNT per cycle of 36 game ticks (2,000/h)", criterion="lit TNT per cycle", bottleneck="clock period",
       source="mechanism: https://minecraft.wiki/w/Tutorial:Block_and_item_duplication, shape found by trying 2,800 shapes in game",
       compared=["2 slime blocks (this one): same yield as the shapes with 3 to 5"],
       conditions="at least 10 blocks above anything you want to keep, nothing below the TNT (at 5 blocks it damages itself); place the TNT last, lever down (clock stopped)", status="tried on a 1.21.11 server; 55 TNT in a row, machine intact; blocked on Paper servers by default")
b.save(OUT)
