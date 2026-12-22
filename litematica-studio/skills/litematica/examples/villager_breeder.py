"""Villager breeder: 6 farmers feed themselves, babies leave through a gap one block high and fall into a moat. Measured in game, see the sheet."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from litebuild import Build, mix

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "villager_breeder.litematic")

N = 17                                            # field 17 x 17
COMP = [(5, 5), (11, 5), (5, 11), (11, 11), (8, 1), (8, 15)]   # 6 composters = 6 farmers

b = Build("Villager breeder", mc="1.21.11")
b.spec(kind="farm", must_have={"*_bed": 17, "composter": 6, "iron_door": 1},
       parts=["moat", "cell", "field", "ceiling", "beds", "roof"])
X1 = Z1 = N - 1
WX0, WX1, WZ0, WZ1 = -1, N, -3, N                 # wall line: 1-high gap at y=2, babies only
OX0, OX1, OZ0, OZ1 = -4, N + 3, -6, N + 3         # outer wall of the baby moat
WATER = [(x, z) for x in range(3, N, 5) for z in range(3, N, 5)]
WALL = mix({"stone_bricks": 6, "andesite": 2, "cracked_stone_bricks": 1}, scale=3)

with b.part("moat"):
    b.fill(OX0, -1, OZ0, OX1, -1, OZ1, "glass")                # golems never spawn on glass
    for x in range(OX0, OX1 + 1):
        for z in range(OZ0, OZ1 + 1):
            if (x + 2 * z) % 6 == 0:
                b.set(x, -1, z, "sea_lantern")
    b.walls(OX0, 0, OZ0, OX1, 5, OZ1, WALL)
    b.walls(OX0, 2, OZ0, OX1, 3, OZ1, "glass")
    for x, z in ((OX0, OZ0), (OX0, OZ1), (OX1, OZ0), (OX1, OZ1)):
        b.fill(x, 0, z, x, 5, z, "polished_andesite")
    d = N // 2
    b.set(d, 0, OZ1, "iron_door", facing="north", half="lower")
    b.set(d, 1, OZ1, "iron_door", facing="north", half="upper")
    b.set(d + 1, 1, OZ1 + 1, "stone_button", face="wall", facing="south")
    b.set(d + 1, 1, OZ1 - 1, "stone_button", face="wall", facing="north")

with b.part("cell"):
    b.fill(WX0, 0, WZ0, WX1, 1, WZ1, "stone_bricks")          # core + floor of the baby gap
    b.walls(WX0, 3, WZ0, WX1, 3, WZ1, "stone_bricks")         # lintel: adults (1.95) stay in
    b.walls(WX0, 4, WZ0, WX1, 5, WZ1, "glass")
    for x, z in ((WX0, WZ0), (WX0, WZ1), (WX1, WZ0), (WX1, WZ1)):
        b.fill(x, 2, z, x, 5, z, "polished_andesite")

with b.part("field"):
    b.fill(0, 0, 0, X1, 0, Z1, "dirt")
    for x in range(N):
        for z in range(N):
            if (x, z) in WATER:
                b.set(x, 1, z, "smooth_stone_slab", type="top", waterlogged=True)
            elif (x, z) in COMP:
                b.set(x, 1, z, "stone_bricks")
                b.set(x, 2, z, "composter")
            else:
                b.set(x, 1, z, "farmland", moisture=7)
                b.set(x, 2, z, "carrots", age=0)

with b.part("ceiling"):
    # 2 blocks of air over the field: adults fit, an iron golem (2.7) cannot appear inside
    for x in range(N):
        for z in range(N):
            b.set(x, 4, z, "ochre_froglight" if (x % 5 == 1 and z % 5 == 1) else "glass")

with b.part("beds"):
    # beds sunk one block: villagers step down onto them, no jump under the low ceiling
    b.fill(0, 0, -2, X1, 0, -1, "stone_bricks")
    b.clear(0, 1, -2, X1, 1, -1)
    colors = ["red", "white", "light_blue", "yellow", "lime", "orange", "cyan"]
    for x in range(N):
        c = colors[x % len(colors)]
        b.set(x, 1, -2, f"{c}_bed", part="head", facing="north")
        b.set(x, 1, -1, f"{c}_bed", part="foot", facing="north")
        b.set(x, 4, -2, "glass")
        b.set(x, 4, -1, "ochre_froglight" if x % 4 == 1 else "glass")

with b.part("roof"):
    b.fill(OX0, 6, OZ0, OX1, 6, OZ1, "glass")
    b.set(OX0, 7, OZ0, "lightning_rod")                        # far from the villagers: no witch

# for a creative paste; in survival, bring 6 adult villagers into the cell
job = {"profession": "minecraft:farmer", "level": 2, "type": "minecraft:plains"}
for x, z in COMP:
    b.entity("villager", x + 1.5, 2, z + .5, VillagerData=job, Xp=10, CanPickUpLoot=1,
             Inventory=[{"id": "minecraft:carrot", "count": 12}])

b.farm(rate="measured 5 then 7 babies on days 4 and 5, i.e. about 18/h (6 per game day); ceiling 1 baby per adult per day",
       criterion="babies per hour",
       bottleneck="5 min breeding cooldown and the night (breeding only by day); food has a surplus at day 5",
       source="theory (12 food points, 5 min cooldown, reachable free bed), measured on a 1.21.11 server",
       compared=["13x13, 4 farmers: 4 babies/day = 12/h", "17x17, 6 farmers: 6/day = 18/h", "13x13, 6 farmers: 4/day, short of food", "ceiling 2 high above raised beds: 0 babies (beds unreachable)"],
       conditions="loaded chunk, no player needed; slow start: field planted at age 0, 2 to 3 days before full rate; no other bed or village within 48 blocks",
       status="tried 5 game days on a 1.21.11 server, no golem, all babies in the moat")
b.save(OUT)
