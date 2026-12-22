# Pixel art et modèles 3D

## Image vers blocs
```
python lb.py image logo.png logo.litematic --width 64
python lb.py image photo.jpg photo.litematic --width 128 --dither 0.6 --families concrete terracotta wool planks stone
```
ou `pixel_art(src, width=, height=, orient=, families=, dither=, colors=, background=)`, qui renvoie un `Build` à compléter (cadre, support, éclairage).

L'image source n'est jamais écrasée : ici l'aperçu s'appelle `logo_apercu.png`.

**Choisir selon l'image**
| Image | Réglages |
|---|---|
| Sprite, pixel art existant | `width` = largeur d'origine en pixels, un bloc par pixel, sans `dither` |
| Logo, dessin, aplats | 48 à 96 de large, `dither=0`, `colors=6` à `12` |
| Photo, portrait, paysage | 96 à 160 de large, `dither=0.5` à `0.7`, palette large |

- Sprite agrandi (chaque pixel d'origine en vaut plusieurs) : retrouver la taille d'origine et passer cette largeur, sinon les bords bavent.
- Familles : `concrete`, `wool`, `terracotta`, `planks`, `stone`, `powder`, ou des noms et motifs précis. `concrete` seul donne des couleurs franches ; ajouter `terracotta` pour la peau et les tons sourds. `powder` tombe sans support.
- `orient="floor"` pose à plat (nord en haut). `"wall"` fait un mur vu du sud. Les zones transparentes restent vides, sauf `background`.
- Les couleurs sont comparées en OKLab, teinte en priorité. Regarder l'image rendue : si une couleur clé dévie (peau, logo de marque), restreindre `families` ou corriger avec `b.replace("pink_wool", "pink_concrete")`.
- Hauteur du monde : un mur dépasse vite. De la mer au plafond, il y a environ 250 blocs.

## Modèle 3D vers blocs
```
python lb.py model statue.glb statue.litematic --height 60
python lb.py model piece.stl piece.litematic --height 40 --block stone
```
ou `voxelize(src, height=, families=, up=, turn=, solid=, block=)`.

- OBJ (avec MTL et textures), STL, GLB et glTF. FBX ou BLEND : demander un export en GLB.
- `height` commande tout : essayer 40, regarder, puis monter jusqu'à ce que les détails importants fassent au moins 2 blocs.
- Modèle couché : `--up z` (ou `y`). Orientation : `--turn 1` à `3`.
- STL n'a pas de couleur : utiliser `--block`, ou repeindre ensuite par hauteur ou par zone avec `b.replace(..., box=...)`.
- Le résultat est une coque. `--solid` remplit, pour découper ensuite.
- Un modèle converti a l'air brut. Reprendre à la main ce qui compte : yeux, arêtes, socle, et une matière mélangée (`mix`) à la place d'un aplat.

Une image donnée comme **inspiration** d'un bâtiment n'est pas un pixel art : la lire (proportions, travées, matières) et construire avec `composition.md`.
