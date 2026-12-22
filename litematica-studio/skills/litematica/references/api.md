# API de litebuild

Coordonnées : x = est, y = haut, z = sud. Bornes toujours incluses. Un « bloc » est un nom (`"oak_stairs"`), un nom avec état (`"oak_stairs[facing=east]"`), ou une **matière** : fonction `(x, y, z) -> bloc`. Les propriétés se passent aussi en mots-clés : `b.set(0, 1, 0, "oak_stairs", facing="east", half="top")`.

Pour un escalier, `facing` désigne le côté **haut** : un toit au sud qui monte vers le nord s'écrit `facing="north"`.

## Build
| Appel | Effet |
|---|---|
| `Build(name, mc="1.21.11", author=, description=, seed=0)` | nouvelle construction |
| `Build.load(chemin)` | ouvre un `.litematic` (coin minimal ramené à 0,0,0 ; plusieurs régions acceptées) |
| `with b.part("toit"):` | nomme les blocs posés ; `b.rng` y est propre à la partie |
| `b.spec(...)` | exigences vérifiées à l'enregistrement, voir plus bas |
| `b.set(x, y, z, bloc, keep=False, **props)` | pose ; `keep=True` n'écrase rien ; `"air"` creuse |
| `b.get(x, y, z)` | état : `.name`, `.props`, `.is_air`, `.opaque` |
| `b.fill(x0, y0, z0, x1, y1, z1, bloc)` | pavé plein |
| `b.walls(...)` | quatre murs, sans sol ni plafond |
| `b.clear(x0, y0, z0, x1, y1, z1)` | vide |
| `b.cylinder(cx, y0, cz, r, y1, bloc, hollow=False)` | cylindre vertical |
| `b.line(p, q, bloc)` | segment |
| `b.tube(points, rayon, bloc, smooth=True)` | tube courbe ; rayon : nombre, `(début, fin)` ou `lambda t:` |
| `b.sdf(forme, bloc, hollow=0)` | remplit une forme ; `hollow=2` garde une coque de 2 |
| `b.replace(ancien, nouveau, box=, part=, chance=)` | remplace en gardant l'orientation ; motifs `"*_planks"` |
| `b.cover(dessus, on=, below=, depth=3, part=)` | recouvre les surfaces à ciel ouvert (herbe, neige) |
| `b.mirror(axis="x", at=10, part=)` | copie le côté `< at` de l'autre côté ; `at=10.5` pour une largeur paire |
| `m = b.module()` puis `b.stamp(m, x, y, z, facing="east", flip=False)` | module réutilisable |
| `b.sign(x, y, z, "oak_sign", ["ligne 1"], rotation=8)` | panneau écrit ; mural : `"oak_wall_sign", facing="south"` |
| `b.tops()` | `{(x, z): y}` du bloc plein le plus haut |
| `t = b.site(capture)` | ancre dans le monde : coordonnées absolues ; renvoie le terrain, à lire avec `t.get`, `t.tops()` |
| `b.protect(x0, y0, z0, x1, y1, z1)` | zone existante où poser un bloc est une erreur |
| `b.move(dx, dy, dz)` | décale tout |
| `b.bounds()`, `b.size()`, `b.materials()` | mesures |
| `b.save(chemin, preview=True, materials=True)` | connecte, audite, écrit, relit, rend l'image |

**Modules** : dessiner la pièce vue du sud, origine en bas à gauche, mur à z = 0, extérieur à z > 0, intérieur à z < 0. `stamp(facing=...)` tourne le tout, orientation des blocs comprise. L'air posé explicitement (`m.set(x, y, 0, "air")`) perce le mur d'accueil. Attention : sur la face nord, « à droite » part vers l'ouest ; sur l'est, vers le nord ; sur l'ouest, vers le sud.

## Cahier des charges : `b.spec(...)`
`kind` ("building", "organic", "pixelart", "model"), `size=(x, y, z)` du fichier entier avec `None` si libre, `part_size={"murs": (21, None, 15)}` pour une partie (sans le débord du toit), `tolerance`, `max_size`, `min_size`, `must_have={"*_door": 1, "sea_lantern|*froglight": 20}`, `forbid=["*_wool"]`, `only=[...]` pour une palette imposée, `max_blocks`, `parts=[...]` éléments exigés, `symmetric="x"` (et `symmetric_at`), `floating_ok=True`.

## Matières
- `mix({"stone_bricks": 6, "andesite": 2}, scale=3, seed=1)` : plaques irrégulières. Les poids sont approximatifs.
- `gradient([a, b, c], y0, y1, axis="y", dither=.6)` : chaque élément peut être un `mix`.
- `layers((0, "deepslate"), (8, "stone"))` : strates par hauteur.
- Matière libre : `lambda x, y, z: "gray_concrete" if (x + z) % 4 else "stone"`.
- `variant("stone_bricks", "stairs")`, `nearest("#aa3344", n=5)`, `ramp("deepslate_tiles", "calcite", 5)`.
- `noise(x, y, z, scale, seed, octaves)` et `rand(x, y, z, seed)` : 0 à 1, stables.

## Formes SDF
`ellipsoid(centre, r ou (rx, ry, rz))`, `sphere`, `capsule(a, b, ra, rb)`, `box(lo, hi, round_=2)`, `torus(centre, R, r, axis="y")`, `union(a, b, c, k=2)`.
Opérateurs : `a | b`, `a & b`, `a - b`, `a.smooth(b, k)`, `a.rough(amp, scale, seed)`, `a.shell(t)`, `a.move(dx, dy, dz)`. `spline(points, step=.5)` renvoie les points d'une courbe lisse.

## kit
| Fonction | Notes |
|---|---|
| `roof(b, x0, z0, x1, z1, y, bloc, kind="gable", axis="x", pitch=1, overhang=1, trim=, gable=, ends="both", ridge=)` | rectangle = les murs ; `y` = rangée au-dessus des murs ; `kind` : gable, hip, shed ; `pitch` : nombre ou fonction ; renvoie la hauteur du faîtage ; `ridge="bloc"` le rend plein, nécessaire pour poser un ornement dessus |
| `cone(b, cx, cz, r, y, h, bloc, flare=1, tip=[...])` | toit de tour ronde |
| `window(b, w, h, glass=, sill=, lintel=, shutters=, box=, recess=0)` | module ; origine = coin bas gauche de l'ouverture |
| `door(b, "oak_door", double=False, frame=, step=)` | module |
| `arch(b, w, h, bloc, depth=1, kind="round")` | module ; `kind="pointed"` pour le gothique |
| `balcony(b, w, d=2, floor=, rail=, support=)` | module |
| `column(b, x, y0, z, y1, bloc, base=)`, `cornice(b, x0, z0, x1, z1, y, bloc)` | structure |
| `chimney(b, x, y0, z, y1, bloc)`, `lamp_post(b, x, y, z, h=4, arm="east")` | détails |
| `text(b, "OPEN", bloc, back=, vertical=False)` | module ; lettres 3×5, A-Z 0-9 `- = + . : /` |
| `tree`, `terrain`, `blob_mask`, `scatter`, `path(b, [(x, z), ...], largeur, bloc)` | nature, voir `organique.md` |

Tout ce qui est marqué « module » se pose avec `b.stamp(module, x, y, z, facing)`.

## Outils : `python lb.py <commande>`
`info f` · `render f [-o png] [-v iso-SE iso-SW iso-NW iso-NE night-SE south north east west top y=12] [--box x0 y0 z0 x1 y1 z1]` · `diff avant apres [--allowed zone] [-o png]` · `blocks mots... [--mc v]` · `color #hex` ou `color bloc1 bloc2 -n 6` · `image` · `model` · `dirs` · `install f [--to dossier]` · `versions nom` · `restore nom [n]` · `holo list` · `holo load f [--at x y z] [--rotate 90]` · `holo unload f` · `holo delete f` · `holo recover [n]` · `world where` · `world find blocs...` · `world capture f.json zone`

Versions connues avec registre exact : 1.21.3, 1.21.4, 1.21.5, 1.21.8, 1.21.11, 26.2, 26.3. Les versions voisines utilisent le registre précédent le plus proche. Avant 1.21.3, la liste des blocs n'est contrôlée qu'en partie : rester sur des blocs anciens et le signaler.
