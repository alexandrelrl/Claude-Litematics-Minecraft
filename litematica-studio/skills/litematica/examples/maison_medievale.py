"""Exemple batiment : maison a colombages. A lire pour la methode (volumes, cadre, retraits, usure), pas pour la recopier."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from litebuild import Build, gradient, kit, mix

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "maison_medievale.litematic")

b = Build("Maison medievale", mc="1.21.11", seed=4)
# Cahier des charges : chaque exigence de la demande devient une ligne verifiee par save()
b.spec(kind="building", max_size=(32, 32, 30), must_have={"*_door": 2, "lantern": 4, "glass_pane": 12},
       parts=["rez-de-chaussee", "etage", "toit", "tourelle", "cheminee", "jardin"])

# Palette : principal / structure / accent / usure
STONE = gradient([mix({"cobblestone": 5, "mossy_cobblestone": 3, "andesite": 2}, seed=1), mix({"stone_bricks": 5, "andesite": 2, "cracked_stone_bricks": 1}, seed=2)], 0, 5)
PLASTER = mix({"calcite": 7, "white_wool": 2, "diorite": 1}, 3, seed=3)
WOOD, BEAM, ROOF, TRIM = "spruce_planks", "stripped_dark_oak_log", "dark_oak_planks", "spruce_planks"

# Volumes : corps principal 13x9, etage en encorbellement (+1), aile perpendiculaire a l'est, tourelle au coin
X0, Z0, X1, Z1 = 0, 0, 12, 8

with b.part("jardin"):
    kit.terrain(b, -6, -6, 22, 17, -2, height=2, scale=9, seed=3, mask=kit.blob_mask(8, 5.5, 14.5, 11.5, seed=7, soft=.2),
                    flat=[(X0 - 1, Z0 - 1, 19, Z1 + 2, -1)], bottom=-3)

with b.part("rez-de-chaussee"):
    b.fill(X0, -1, Z0, X1, -1, Z1, "cobblestone")
    b.fill(X0 + 1, -1, Z0 + 1, X1 - 1, -1, Z1 - 1, "spruce_planks")
    b.walls(X0, 0, Z0, X1, 3, Z1, STONE)
    b.clear(X0 + 1, 0, Z0 + 1, X1 - 1, 3, Z1 - 1)
    # Socle en saillie et contreforts : le mur n'est jamais un plan nu
    for x in (X0, 4, 8, X1):
        for z, f in ((Z1 + 1, "north"), (Z0 - 1, "south")):
            b.fill(x, 0, z, x, 1, z, STONE)
            b.set(x, 2, z, "stone_brick_stairs", facing=f)

with b.part("etage"):
    # Encorbellement : l'etage depasse d'un bloc au sud et au nord, porte par des corbeaux
    a, c = Z0 - 1, Z1 + 1
    b.fill(X0, 4, a, X1, 4, c, WOOD)
    b.walls(X0, 5, a, X1, 8, c, PLASTER)
    b.clear(X0 + 1, 5, a + 1, X1 - 1, 8, c - 1)
    for x in range(X0, X1 + 1):
        for z, f in ((c, "north"), (a, "south")):
            b.set(x, 4, z, BEAM, axis="x")
            if x % 4 == 0:
                b.set(x, 3, z, "dark_oak_stairs", facing=f, half="top")
                b.fill(x, 5, z, x, 8, z, BEAM, axis="y")
            b.set(x, 9, z, BEAM, axis="x")
    for z in range(a, c + 1):
        for x in (X0, X1):
            b.set(x, 4, z, BEAM, axis="z")
            b.set(x, 9, z, BEAM, axis="z")
            if z in (a, 4, c):
                b.fill(x, 5, z, x, 8, z, BEAM, axis="y")
    b.fill(X0 + 1, 9, a + 1, X1 - 1, 9, c - 1, WOOD)
    # Croix de Saint-Andre : la colombage raconte la structure
    for x, y, f, h in ((9, 5, "east", "bottom"), (11, 5, "west", "bottom"), (9, 8, "east", "top"), (11, 8, "west", "top")):
        b.set(x, y, c, "dark_oak_stairs", facing=f, half=h)

with b.part("ouvertures"):
    haut = kit.window(b, 3, 2, sill="spruce_planks", lintel="spruce_planks")
    for x in (1, 5):
        b.stamp(haut, x, 6, Z1 + 1, "south")
        b.stamp(haut, x + 2, 6, Z0 - 1, "north")
    b.stamp(haut, X0, 6, 1, "west")
    basse = kit.window(b, 1, 2, sill="stone_bricks")
    b.stamp(basse, 2, 1, Z1, "south").stamp(basse, 10, 1, Z1, "south")
    b.stamp(kit.window(b, 2, 2, sill="stone_bricks"), X0, 1, 3, "west")
    # Porte dans une arche de pierre, avec auvent
    b.stamp(kit.arch(b, 3, 3, "stone_bricks"), 5, 0, Z1, "south")
    b.set(5, 0, Z1, "stone_bricks").set(5, 1, Z1, "stone_bricks").set(7, 0, Z1, "stone_bricks").set(7, 1, Z1, "stone_bricks")
    b.stamp(kit.door(b, "spruce_door", step="stone_bricks"), 6, 0, Z1, "south")
    b.set(6, 2, Z1, "chiseled_stone_bricks")

with b.part("toit"):
    peak = kit.roof(b, X0, Z0 - 1, X1, Z1 + 1, 10, ROOF, axis="x", pitch=1, overhang=1, trim=TRIM, gable=PLASTER, ridge=None)
    for x in (X0, X1):                      # poteau et entrait du pignon
        b.fill(x, 10, 4, x, 14, 4, BEAM, axis="y")
    # Lucarne : casse le grand pan sud
    pan = dict(b.solid())
    b.walls(4, 11, 7, 8, 11, 9, PLASTER)
    b.set(4, 11, 9, BEAM).set(8, 11, 9, BEAM)
    b.stamp(kit.window(b, 3, 1, sill="spruce_planks"), 5, 11, 9, "south")
    kit.roof(b, 4, 6, 8, 9, 12, ROOF, axis="z", pitch=1, overhang=1, trim=TRIM, gable=PLASTER, ends="hi")
    for (x, y, z), st in pan.items():       # la ou les deux toits se croisent, le grand pan reste entier : sinon il est perce
        if b.get(x, y, z) is not st:
            b.set(x, y, z, st)

with b.part("tourelle"):
    cx, cz, r = 16, 4, 3.3
    b.cylinder(cx, -1, cz, r, 12, STONE)
    b.cylinder(cx, 0, cz, r - 1, 12, "air")
    b.cylinder(cx, 6, cz, r, 11, PLASTER, hollow=True)
    b.cylinder(cx, 5, cz, r + .8, 5, WOOD, hollow=True)
    b.cylinder(cx, 12, cz, r + .8, 12, WOOD)
    for x, z in ((19, 4), (16, 7), (16, 1)):
        b.fill(x, 8, z, x, 9, z, "glass_pane")
        b.fill(x, 2, z, x, 3, z, "glass_pane")
    kit.cone(b, cx, cz, 4.8, 13, 9, ROOF, flare=1.25, tip=["dark_oak_fence", "lightning_rod"])

    b.set(12, 14, 4, ROOF)                  # raccord plein entre le faitage et le cone

with b.part("cheminee"):
    kit.chimney(b, 2, 0, Z0, peak + 2, mix({"bricks": 4, "granite": 1}, 2, seed=8))

with b.part("jardin"):
    kit.path(b, [(6, 10), (7, 13), (4, 17)], 2.4, "dirt_path")
    kit.lamp_post(b, 9, 0, 12, 4)
    kit.tree(b, -2, 0, 11, "oak", 7, seed=11, spread=.8)
    for x in range(1, 5):
        b.set(x, 0, 10, "azalea" if x % 2 else "flowering_azalea", keep=True)
    b.fill(14, 0, 9, 16, 0, 9, "barrel", facing="up").set(14, 1, 9, "barrel", facing="south")
    kit.scatter(b, {"short_grass": 8, "fern": 2, "oxeye_daisy": 1, "poppy": 1}, .3, seed=2)

with b.part("lumiere"):
    for x, y, z in ((4, 3, 10), (8, 3, 10)):
        b.set(x, y, z, "lantern", hanging=True)
        b.set(x, y + 1, z, "spruce_slab", type="top", keep=True)
    for x, y, z in ((3, 0, 3), (9, 0, 5), (3, 5, 3), (9, 5, 5), (16, 0, 4)):
        b.set(x, y, z, "lantern", hanging=False)

b.save(OUT)
