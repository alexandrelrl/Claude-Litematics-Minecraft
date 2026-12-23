"""Wool farm, one sheep per cell: shears fire when the sheep eats the grass. Measured in game, see the sheet."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from litebuild import Build

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "wool_farm.litematic")

COLORS = ["white", "light_gray", "gray", "black"]        # one cell per color; 16 colors make a full farm
G = "glass"

b = Build("Wool farm", mc="1.21.11")
b.spec(kind="farm")
for i, color in enumerate(COLORS):
    z = 4 * i
    b.fill(0, 0, z - 1, 3, 0, z + 1, "grass_block")      # the neighbors make the eaten block grow back
    b.set(-1, 0, z, "smooth_stone")
    b.set(0, 0, z, "observer", facing="east")
    b.container(0, 1, z, "dispenser", [("shears", 1)] * 9, facing="east")
    b.set(-1, 1, z, "redstone_wire")
    for x, k in ((1, 1), (1, -1), (2, 0)):
        b.fill(x, 1, z + k, x, 2, z + k, G)
    b.set(0, 2, z, G)
    b.set(0, -1, z, "smooth_stone")
    b.set(2, -1, z, "smooth_stone")
    b.set(1, -1, z, "rail", shape="east_west")           # the minecart stays there: it takes the wool through the grass
    b.set(1, -2, z, "hopper", facing="east")
    b.set(2, -2, z, "chest", facing="north")
    b.entity("hopper_minecart", 1.5, -.9375, z + .5)
    b.entity("sheep", 1.5, 1, z + .5, Color=["white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray", "light_gray", "cyan", "purple", "blue",
                                             "brown", "green", "red", "black"].index(color))
b.farm(rate="40 to 47 wool/h per sheep", criterion="rate per sheep", bottleneck="how often the sheep eats", source="https://minecraft.wiki/w/Tutorial:Wool_farming",
       compared=["measured with 16 sheep: 45 to 47/h", "measured with 4 sheep: 41 to 46/h"], conditions="loaded chunk, light for the grass; replace the shears when they are worn",
       status="tried on a 1.21.11 server")
b.save(OUT)
