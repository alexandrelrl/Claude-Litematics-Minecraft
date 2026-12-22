# Formes organiques : créatures, statues, arbres, terrain

## Méthode : squelette, chair, peau, détails
1. **Squelette** : une dizaine de points 3D, posés selon une ligne d'action (courbe en S ou en C). Une créature droite et symétrique a l'air morte : tourner la tête, décaler les hanches, varier les membres.
2. **Chair** : SDF fondus. `capsule(a, b, r1, r2)` pour les membres, `ellipsoid` pour les masses, `union(..., k=2)` pour lisser les jonctions. `b.tube(points, rayon)` pour queue, cou, tentacule, racine.
3. **Peau** : matière choisie selon la position **relative au corps** (dos sombre, ventre clair), anneaux ou taches de 3 à 6 blocs, pas de bruit fin.
4. **Détails** : yeux, dents, griffes, cornes, crête. Ils portent l'expression ; leur donner un fort contraste.

`examples/dragon_ile.py` montre tout cela : corps le long d'une `spline`, tête en repère local, ailes en éventail à bord creusé, pattes posées sur le sol réel.

```python
from litebuild import Build, capsule, ellipsoid, union, mix
corps = union(ellipsoid((0, 10, 0), (6, 5, 8)), capsule((0, 12, 6), (0, 20, 11), 3, 2), k=3)
b.sdf(corps, mix({"stone": 4, "andesite": 2}, 3))
b.sdf(corps - ellipsoid((0, 10, 0), (4, 3, 6)), "stone")   # a - b creuse ; a & b garde l'intersection
```

## Échelle
- Une tête lisible demande au moins 7 blocs de large ; un œil, 1 à 2 blocs et une arcade. Sous cette taille, exagérer tête, mains et accessoires.
- Largeur minimale : bras 3, jambe 4, cou 3. Mains : un bloc par doigt n'est possible qu'au-dessus de 40 de haut.
- Statue humaine : hauteur = 7 à 8 têtes. Repères depuis le sol : genou 27 %, bassin 52 %, épaules 82 %.
- Placer le repère local (avant, haut, côté) et y poser chaque élément : la tête pivote alors d'un bloc.

## Vérifier
Rendre les **quatre** angles (`-v iso-SE iso-SW iso-NW iso-NE`) : une forme organique lisible d'un seul côté est ratée. Regarder la silhouette, puis le visage de face (`south` si la tête regarde le sud). Passer `kind="organic"` dans `b.spec` pour couper les alertes propres aux bâtiments.

## Arbres
- `kit.tree(b, x, y, z, kind, h, seed=..., spread=...)` : `oak`, `birch`, `spruce`, `dark_oak`, `cherry`, `jungle`, `acacia`, `willow`, `dead`. Au-dessus de 14 de haut, le tronc s'épaissit et prend des racines.
- Arbre monumental : tronc en `union` de capsules torsadées, branches maîtresses en `b.tube` avec rayon décroissant, feuillage en plusieurs masses **séparées** par du vide. Une boule unique fait sucette.
- Mélanger deux feuillages proches (`mix({"oak_leaves": 4, "azalea_leaves": 1}, 3)`) donne du volume.

## Terrain
- `kit.terrain(b, x0, z0, x1, z1, y, height=, scale=, mask=, flat=, bottom=)` renvoie `{(x, z): hauteur}` pour poser arbres et chemins au bon niveau. `scale` doit valoir 2 à 4 fois `height` pour des collines, 1 fois pour des falaises.
- `mask=kit.blob_mask(cx, cz, rx, rz)` : contour naturel. `flat=[(x0, z0, x1, z1, y)]` : replat raccordé en douceur sous un bâtiment.
- Falaises et rochers : `ellipsoid(...).rough(amp=2, scale=6)`, en strates `layers((0, "deepslate"), (8, "tuff"), (14, "stone"))`.
- Île flottante : dessous profond au centre et déchiqueté, au moins aussi haut que la moitié de la largeur.
- Finir par `kit.scatter(b, {"short_grass": 8, "fern": 2, "poppy": 1}, .3)`. Ne pas dépasser deux espèces de fleurs.
