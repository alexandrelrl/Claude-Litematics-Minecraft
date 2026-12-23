"""Row farms with observers, pistons and a hopper minecart: bamboo, pumpkin or melon. Measured in game, see the sheets."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from litebuild import Build

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "plant_farm.litematic")

CROP, L = "bamboo", 8           # "bamboo", "pumpkin" or "melon"; 8 plants per row
S, G = "smooth_stone", "glass"


def collect(b, y, z):
    """Hopper minecart that runs under the row, and its chest."""
    for x in range(L):
        fast = x in (0, L // 2, L - 1)
        b.set(x, y, z, "powered_rail" if fast else "rail", shape="east_west")
        b.set(x, y - 1, z, "redstone_block" if fast else S)
    b.set(2, y - 1, z, "hopper", facing="down")
    b.set(2, y - 2, z, "chest", facing="north")
    b.entity("hopper_minecart", .5, y + .0625, z + .5)


b = Build(f"{CROP} farm", mc="1.21.11")
b.spec(kind="farm")
if CROP == "bamboo":
    b.fill(-1, 0, -1, L, 1, 1, S)
    b.clear(0, 0, 0, L - 1, 1, 0)
    collect(b, 0, 0)
    b.fill(0, 2, 1, L - 1, 2, 1, S)
    b.fill(0, 1, 2, L - 1, 3, 2, S)
    b.fill(-1, 2, -1, L, 5, -1, G)
    for x in (-1, L):
        b.fill(x, 2, 0, x, 5, 0, G)
    for x in range(L):
        b.set(x, 1, 0, "dirt")
        b.set(x, 2, 0, "bamboo")
        b.set(x, 3, 1, "piston", facing="north")
        b.set(x, 4, 1, "observer", facing="north")       # watches the third block of the stalk
        b.set(x, 4, 2, "redstone_wire")
    b.farm(rate="141/h for 8 plants", criterion="rate per plant", bottleneck="growth", source="theory, measured on a 1.21.11 server",
           compared=["measured: 127 to 146/h", "computed with rates.growth: 141/h, so nothing is lost"], conditions="loaded chunk, light", status="tried on a 1.21.11 server")
else:
    b.fill(-1, -1, -2, L, 0, 2, S)
    for z in (-1, 1):                                    # a fruit can grow on both sides of the stem
        b.clear(0, -1, z, L - 1, 0, z)
        collect(b, -1, z)
    for x in (-1, L):
        b.set(x, 0, 0, "water")
        b.set(-2 if x < 0 else L + 1, 0, 0, S)
        b.fill(x, 1, -1, x, 1, 1, G)
    for x in range(L):
        b.set(x, 0, 0, "farmland", moisture=7)
        b.set(x, 1, 0, CROP + "_stem", age=7)
        b.set(x, 2, 0, "observer", facing="down")        # watches the stem, never the fruit: a piston head there would loop forever
        b.set(x, 3, 0, S)
        for z in (-1, 1):
            b.set(x, 0, z, "dirt")
            b.set(x, 2, z, "piston", facing="down")
            b.set(x, 3, z, "redstone_wire")
            b.set(x, 1, 2 * z, G)
    b.farm(rate="34/h for 8 stems (pumpkins; melons not tried)", criterion="rate per stem", bottleneck="growth, then the free sides of the stem", source="theory, measured on a 1.21.11 server",
           compared=["fruit on two sides: 33 to 36/h", "fruit on one side: 14 to 17/h"], conditions="loaded chunk, light 9 on the stems", status="pumpkins tried on a 1.21.11 server")
b.save(OUT)
