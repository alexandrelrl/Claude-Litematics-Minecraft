"""Crop farm with a farmer villager who throws his surplus to a second villager. Measured in game, see the sheet."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from litebuild import Build

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "crop_farm.litematic")
S, G = "smooth_stone", "glass"
CROP, ITEM = "carrots", "carrot"         # or "potatoes", "potato"
CX, CZ = 12, 10                         # composter; the field is a diamond, the largest that one farmer covers

b = Build("Crop farm", mc="1.21.11")
b.spec(kind="farm")
for x in range(CX - 10, CX + 11):
    for z in range(CZ - 10, CZ + 11):
        dx, dz = abs(x - CX), abs(z - CZ)
        if dx + dz > 11 or (x < 3 and dz < 2):
            continue
        b.set(x, -1, z, S)
        if dx + dz <= 10 and dx < 10 and dz < 10:
            b.set(x, 0, z, "farmland", moisture=7)
            b.set(x, 1, z, CROP, age=0)
        else:
            water = dx + dz == 11 and dz in (4, 7)
            b.set(x, 0, z, "water" if water else S)
            b.set(x, 1, z, "sea_lantern" if water else S)
            b.set(x, 2, z, S)
b.set(CX, 0, CZ, "water")
b.set(CX, 1, CZ, "composter")
b.set(CX, 2, CZ, "sea_lantern")
# collection: the farmer throws food to the villager he sees, two hopper minecarts take it on the way
b.fill(0, -1, CZ - 1, 2, 2, CZ + 1, S)
b.set(1, 0, CZ, "sea_lantern")
b.clear(1, 1, CZ, 2, 2, CZ)
b.set(2, 0, CZ, "hopper", facing="down")
b.set(2, -1, CZ, "chest", facing="north")
b.set(2, -2, CZ, S)
b.set(2, 2, CZ, "oak_trapdoor", half="bottom")
for y in (1, 1.7):
    b.entity("hopper_minecart", 2.5, y, CZ + .5)
job = lambda name: {"profession": "minecraft:" + name, "level": 2, "type": "minecraft:plains"}
# CanPickUpLoot: without it, a villager created by a command or a paste leaves everything on the ground
b.entity("villager", 1.5, 1, CZ + .5, VillagerData=job("fletcher"), Xp=10, CanPickUpLoot=1)
b.entity("villager", 15.5, 1, CZ - 1.5, VillagerData=job("farmer"), Xp=10, CanPickUpLoot=1, Inventory=[{"id": "minecraft:" + ITEM, "count": 64}])

b.farm(rate="350 to 430 carrots/h from day 4, about 100/h before", criterion="items per hour for one farmer", bottleneck="the farmer: ripe plants wait for him",
       source="https://minecraft.wiki/w/Tutorial:Crop_farming", compared=["carrots: 342 and 369/h on day 5", "potatoes: 265 in 1.4 days from ripe plants", "wheat: 18 in 1.5 days, he keeps the seeds"],
       conditions="loaded chunk; add a roof (lightning); trade once with each villager to lock his job; no bed or village within 48 blocks; slow start, about 4 days", status="carrots and potatoes tried on a 1.21.11 server")
b.save(OUT)
