"""Gold farm in the Overworld: zombified piglins come out of Nether portals and fall. Measured in game, see the sheet."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from litebuild import Build

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "gold_farm.litematic")
S, G = "smooth_stone", "glass"
PORTALS, W, H, DROP = 8, 21, 21, 26      # 21 x 21 is the largest portal

b = Build("Gold farm", mc="1.21.11")
b.spec(kind="farm")
depth = 2 * PORTALS
for i in range(PORTALS):
    z = 2 * i + 1
    b.fill(0, 0, z, W + 1, H + 1, z, "obsidian")
    b.fill(1, 1, z, W, H, z, "nether_portal", axis="x")
for z in range(0, depth + 1, 2):         # gaps of one block between the portals; piglins take open trapdoors for a floor
    for x in range(1, W + 1):
        b.set(x, 0, z, "oak_trapdoor", facing="south", half="top", open=True)
    for x in (0, W + 1):
        b.fill(x, 0, z, x, 3, z, G)
for z in (-1, depth + 1):
    b.fill(0, 1, z, W + 1, 3, z, G)
b.walls(0, -DROP, -1, W + 1, -1, depth + 1, G)
for z in range(depth + 1):
    for x in range(1, W + 1):
        b.set(x, -DROP, z, "hopper", facing="west")
    b.set(0, -DROP, z, "barrel", facing="up")

b.farm(rate="about 100 gold nuggets/h and 80 rotten flesh/h, 8 portals", criterion="nuggets per hour, player standing still", bottleneck="number of portal blocks: 0.05 piglin/h each in normal",
       source="theory, measured on a 1.21.11 server", compared=["player within 25 blocks: 40 to 150/h", "player 60 blocks away: 6 to 30/h, the piglins stand still and despawn"],
       conditions="player within 32 blocks of every portal; normal or hard; light the portals after building; the piglins that fall are not angry", status="tried for 30 minutes on a 1.21.11 server with a simulated player")
b.save(OUT)
