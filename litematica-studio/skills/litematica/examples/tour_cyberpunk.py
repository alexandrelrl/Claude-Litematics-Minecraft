"""Exemple grande hauteur : tour cyberpunk. Methode : fut en gradins, travees repetees par stamp(), profondeur sur 3 plans, neon qui structure."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from litebuild import Build, gradient, kit, mix, rand

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "tour_cyberpunk.litematic")
b = Build("Tour cyberpunk", mc="1.21.11", seed=7)
b.spec(kind="building", max_size=(27, 98, 27), must_have={"sea_lantern|*froglight": 60, "*_stained_glass*": 200, "lightning_rod": 1},
       parts=["podium", "fut", "couronne", "enseignes", "technique"])

HULL = mix({"black_concrete": 5, "gray_concrete": 2, "polished_blackstone": 2}, 4, seed=1)
RIB = "polished_deepslate"
FRAME = "deepslate_tiles"
C = 13                                      # centre du plan 27 x 27
SIDES = ("south", "north", "east", "west")


def facade(mod, y, half, u=0):
    """Pose un module centre sur les quatre faces d'un carre de demi-cote `half`."""
    for f, (dx, dz) in zip(SIDES, ((0, 1), (0, -1), (1, 0), (-1, 0))):
        a = {"south": (u, 0), "north": (-u, 0), "east": (0, -u), "west": (0, u)}[f]
        b.stamp(mod, C + dx * half + a[0], y, C + dz * half + a[1], f)


# Travee type : 5 de large, 6 de haut, trois plans (nervure z=1, allege z=0, vitre z=-1)
def bay(glass, lit, light):
    m = b.module("travee")
    for x in range(-2, 3):
        m.set(x, 0, 0, FRAME)
        m.set(x, 0, 1, "deepslate_tile_stairs", facing="north", half="top")
        m.set(x, 1, 0, "polished_blackstone_slab", type="bottom")
        m.set(x, 5, 0, "deepslate_tile_stairs", facing="north", half="top")
        for y in range(1, 6):
            m.set(x, y, -1, glass if y < 5 else FRAME)
            if y < 5 and y > 1:
                m.set(x, y, 0, "air")
        if lit:
            m.set(x, 3, -2, light)
    return m


BAYS = [bay("gray_stained_glass", False, None), bay("cyan_stained_glass", True, "sea_lantern"), bay("magenta_stained_glass", True, "pearlescent_froglight"), bay("light_blue_stained_glass", True, "sea_lantern")]


def shaft(y0, floors, half, slots, seed):
    """Fut carre : murs, travees choisies par etage, nervures verticales et angles chanfreines."""
    y1 = y0 + floors * 6 - 1
    b.walls(C - half, y0, C - half, C + half, y1, C + half, HULL)
    for q in range(floors):
        b.fill(C - half + 1, y0 + q * 6, C - half + 1, C + half - 1, y0 + q * 6, C + half - 1, "gray_concrete")
        for i, u in enumerate(slots):
            k = rand(q // 2, i, 3, seed)                  # allume par groupes d'etages, pas au hasard complet
            facade(BAYS[0 if k < .34 else 1 if k < .64 else 2 if k < .84 else 3], y0 + q * 6, half, u)
    ribs = sorted({u + s for u in slots for s in (-3, 3)})
    rib = b.module("nervure")
    rib.fill(0, 0, 1, 0, y1 - y0, 1, RIB)
    for y in range(3, y1 - y0, 6):
        rib.set(0, y, 1, "polished_deepslate_wall")
    for u in ribs:
        if abs(u) < half - 1:                             # garder l'angle ouvert, il porte le neon
            facade(rib, y0, half, u)
    for sx in (-1, 1):                                    # angles rentrants avec filet lumineux
        for sz in (-1, 1):
            x, z = C + sx * half, C + sz * half
            b.fill(x, y0, z, x, y1, z, "air")
            b.fill(x - sx, y0, z - sz, x - sx, y1, z - sz, "black_concrete")
            for y in range(y0, y1 + 1):
                if (y - y0) % 6 not in (0, 5):
                    b.set(x - sx, y, z, "air").set(x, y, z - sz, "air")
                    b.set(x - sx, y, z - sz, "pearlescent_froglight" if sx == sz else "sea_lantern")
    return y1


def ledge(y, half, block="polished_blackstone_bricks"):
    """Terrasse de retrait : corniche, garde-corps, dessous eclaire."""
    b.fill(C - half, y, C - half, C + half, y, C + half, block)
    kit.cornice(b, C - half, C - half, C + half, C + half, y, block)
    b.walls(C - half, y + 1, C - half, C + half, y + 1, C + half, "iron_bars")


with b.part("podium"):
    b.fill(1, 0, 1, 25, 0, 25, "polished_blackstone_bricks")
    b.walls(2, 1, 2, 24, 9, 24, gradient(["polished_blackstone_bricks", HULL], 1, 9, seed=3))
    shop = b.module("vitrine")
    for x in range(-2, 3):
        for y in range(1, 6):
            shop.set(x, y, 0, "air").set(x, y, -1, "black_stained_glass" if y < 4 else "magenta_stained_glass")
        shop.set(x, 6, 1, "polished_blackstone_slab", type="top").set(x, 6, 2, "waxed_oxidized_cut_copper_slab", type="top")
        shop.set(x, 5, -2, "pearlescent_froglight")
    for u in (-7, 7):
        facade(shop, 0, 11, u)
    pier = b.module("pile")
    pier.fill(0, 0, 1, 0, 9, 1, RIB).set(0, 0, 2, "polished_blackstone_brick_stairs", facing="north").set(0, 9, 2, "polished_blackstone_brick_stairs", facing="north", half="top")
    for u in (-11, -3, 3, 11):
        facade(pier, 1, 11, u)
    gate = b.module("entree")
    gate.fill(-2, 1, 0, 2, 5, 0, "air").fill(-2, 1, -1, 2, 5, -1, "cyan_stained_glass").fill(-1, 1, -1, 0, 2, -1, "air")
    for x, h in ((-1, "left"), (0, "right")):
        gate.set(x, 1, -1, "waxed_oxidized_copper_door", facing="north", hinge=h)
    gate.fill(-2, 6, 1, 2, 6, 1, "sea_lantern").fill(-2, 7, 1, 2, 7, 1, "polished_blackstone_slab")
    facade(gate, 0, 11)
    ledge(10, 11)

with b.part("fut"):
    y = shaft(11, 6, 9, (-6, 0, 6), 1)
    ledge(y + 1, 9)
    y = shaft(y + 2, 4, 7, (-3, 3), 2)
    ledge(y + 1, 7)

with b.part("couronne"):
    y0 = y + 2
    b.walls(C - 5, y0, C - 5, C + 5, y0 + 5, C + 5, HULL)
    b.fill(C - 5, y0 + 6, C - 5, C + 5, y0 + 6, C + 5, "polished_blackstone_bricks")
    fin = b.module("ailette")
    fin.fill(0, -4, 1, 0, 9, 1, RIB).fill(0, 7, 0, 0, 9, 0, RIB)
    fin.set(0, 10, 1, "end_rod").set(0, -5, 1, "polished_deepslate_stairs", facing="north", half="top")
    for u in (-4, 0, 4):
        facade(fin, y0, 5, u)
    band = b.module("bande")                              # bandeaux larges : visibles de biais, pas seulement de face
    band.fill(-1, 1, 0, 1, 5, 0, "magenta_stained_glass").fill(-1, 1, -1, 1, 5, -1, "pearlescent_froglight")
    for u in (-2, 2):
        facade(band, y0, 5, u)
    kit.cornice(b, C - 5, C - 5, C + 5, C + 5, y0 + 6, "polished_blackstone_bricks")
    b.fill(C - 2, y0 + 7, C - 2, C + 2, y0 + 9, C + 2, "gray_concrete")
    kit.cornice(b, C - 2, C - 2, C + 2, C + 2, y0 + 9, "polished_deepslate")
    b.fill(C, y0 + 10, C, C, y0 + 13, C, "polished_deepslate_wall").fill(C, y0 + 14, C, C, y0 + 17, C, "iron_bars").set(C, y0 + 18, C, "lightning_rod")

with b.part("enseignes"):
    # Enseigne verticale en drapeau, epaulee par deux bras, visible des deux cotes
    sx, z = C + 11, C + 5
    b.fill(C + 10, 18, z, C + 10, 42, z, RIB)
    b.fill(sx, 18, z - 1, sx + 2, 42, z + 1, "black_concrete")
    word = kit.text(b, "NEON", "magenta_concrete", vertical=True)
    glow = kit.text(b, "NEON", "pearlescent_froglight", vertical=True)
    b.stamp(glow, sx, 19, z + 1, "south").stamp(glow, sx + 2, 19, z - 1, "north")
    for y in (17, 43):
        b.fill(sx, y, z - 1, sx + 2, y, z + 1, "polished_blackstone_slab", type="bottom" if y == 43 else "top")
    b.stamp(kit.text(b, "24-7", "sea_lantern", back="black_concrete"), C - 7, 13, C + 10, "south")
    # Ecran geant sur le gradin haut
    m = b.module("ecran")
    m.fill(-5, 0, 0, 5, 8, 0, "black_concrete")
    for x in range(-4, 5):
        h = 2 + int(5 * rand(x, 1, 0, 9))
        for q in range(1, h + 1):
            m.set(x, q, 1, "cyan_concrete" if q < h else "sea_lantern")
    m.fill(-5, 9, 0, 5, 9, 1, "polished_deepslate_slab").fill(-5, -1, 0, 5, -1, 1, "polished_deepslate_slab", type="top")
    b.stamp(m, C, 56, C - 9, "north")

with b.part("technique"):
    for i, (x, z) in enumerate(((3, 5), (3, 20), (22, 3), (22, 21))):     # blocs de ventilation sur les terrasses
        b.fill(x, 11, z, x + 1, 12, z + 1, "waxed_weathered_cut_copper")
        b.set(x, 13, z, "iron_trapdoor", facing="south").set(x + 1, 13, z + 1, "iron_trapdoor", facing="north")
    for x, z, y0_, y1_ in ((C - 10, C - 4, 11, 47), (C - 10, C - 5, 11, 35)):  # gaines verticales
        b.fill(x - 1, y0_, z, x - 1, y1_, z, "waxed_oxidized_copper_grate" if z % 2 else "waxed_copper_grate")
        b.set(x, y1_, z, "waxed_copper_block")

print("hauteur", b.size())
b.save(OUT)
