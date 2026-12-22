"""Chicken farm: eggs are thrown under a block, the chicks fit there, the adults suffocate. Measured in game, see the sheet."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from litebuild import Build

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "chicken_farm.litematic")
S, G = "smooth_stone", "glass"
HENS, UP = 20, 6                # UP: the hens stay more than 4 blocks above the chicks, which would jump to join them

b = Build("Chicken farm", mc="1.21.11")
b.spec(kind="farm")
b.fill(-1, 0, 0, 2, 0, 2, S)
b.set(2, 0, 0, "hopper", facing="east")
b.set(3, 0, 0, "chest", facing="east")
# growing cell: half a block high. A chick (0.35) fits, a grown chicken (0.7) has its head in the block above.
# No lava: a chick is born with its head at 1.0 and burns at once.
b.set(2, 1, 0, "smooth_stone_slab", type="bottom")
b.set(2, 2, 0, S)
for x, z in ((2, 1), (2, -1), (3, 0)):
    b.set(x, 1, z, G)
# eggs: a column of hoppers fills the dispenser, a comparator loop fires as long as it holds an egg
b.set(1, 1, 0, "dispenser", facing="east")
for y in range(2, 2 + UP):
    b.set(1, y, 0, "hopper", facing="down")
b.set(0, 1, 0, "comparator", facing="east")
b.set(-1, 1, 0, "redstone_wire")
b.set(-1, 1, 1, "repeater", facing="north")
for x, z in ((-1, 2), (0, 2), (1, 2), (1, 1)):
    b.set(x, 1, z, "redstone_wire")
# hens
top = 2 + UP
for y in (top, top + 1):
    for x, z in ((1, 1), (1, -1), (0, 0), (2, 0)):
        b.set(x, y, z, G)
b.set(1, top + 2, 0, G)
for i in range(HENS):
    b.entity("chicken", 1.5, top, .5)

b.farm(rate="6 to 15 raw chickens/h, 10 on average, and as many feathers, 20 hens", criterion="chickens per hour for one cell", bottleneck="eggs laid, 1 chick in 8 eggs, 20 min to grow",
       source="theory, measured on a 1.21.11 server", compared=["lava above a slab: 0/h, the chicks burn", "block above a slab: 6 to 15/h"],
       conditions="loaded chunk; first chicken after 25 minutes; at most 23 hens (entity cramming); cook the meat in a smoker", status="tried on a 1.21.11 server")
b.save(OUT)
