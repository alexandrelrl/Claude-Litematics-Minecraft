---
name: litematica
description: Génère, modifie, contrôle et prévisualise des fichiers .litematic (mod Litematica, Minecraft Java) avec un moteur qui valide chaque bloc, connecte escaliers et clôtures, et rend des images à inspecter avant livraison. À utiliser dès que l'utilisateur veut une construction, un build, un schéma ou un schematic Minecraft (maison, tour, château, ville, statue, dragon, arbre, île, terrain), un pixel art en blocs, la conversion d'une image ou d'un modèle 3D (OBJ, STL, GLB) en blocs, ou veut retoucher, analyser, comparer ou améliorer un .litematic existant, même s'il ne nomme pas Litematica. Use for any Minecraft build, schematic, voxel or block pixel-art request.
---

# Litematica Studio

Une construction Minecraft échoue pour deux raisons : Claude l'écrit **sans la voir**, et il perd des exigences en route. Ce skill règle les deux : la demande devient un cahier des charges vérifié par le code, et chaque étape se juge sur une image.

Le moteur est dans `scripts/litebuild` (à côté de ce fichier, soit `${CLAUDE_PLUGIN_ROOT}/skills/litematica/scripts`). Python 3.9+, aucune dépendance. Ne pas réécrire un encodeur NBT ni un moteur de rendu : tout est là et testé.

Python sous Windows : si `python` ouvre le Microsoft Store, essayer `py`, puis `%LOCALAPPDATA%\Programs\Python\Python3*\python.exe`. S'il manque vraiment, proposer `winget install Python.Python.3.13 --scope user`.

## Méthode

### 1. Cahier des charges
Relever **chaque** exigence de la demande : dimensions, style, éléments cités, blocs voulus ou refusés, version, orientation, contraintes du lieu (intérieur existant, ferme à envelopper). Chacune devient une vérification `b.spec(...)`, une partie nommée `b.part(...)`, ou un point à contrôler à l'œil.

- « 21 par 15 » désigne en général les murs, pas le débord du toit : le vérifier avec `part_size={"murs": (21, None, 15)}`. `size` mesure le fichier entier.
- Demander seulement ce qui change le volume ou le style et que rien n'indique (au plus 2 ou 3 questions, groupées). Sinon choisir, et dire les choix en une ligne.
- Version par défaut : 1.21.11. Si l'utilisateur joue ailleurs, passer `mc="..."` : les blocs diffèrent d'une version à l'autre et le moteur refuse ceux qui n'existent pas.
- Si une photo ou un dessin est fourni, en noter les proportions (largeur/hauteur, nombre de travées, pente du toit) avant de coder.

### 1 bis. Construire dans le monde du joueur
Si la demande cite un lieu existant (« autour de ma farm à cactus ») et que Python tourne sur le PC du joueur, Minecraft ouvert avec le mod ClaudeCraft 1.2 :

1. `lb.py world where` : position, dimension, bloc visé. `lb.py world find cactus hopper` : groupes de blocs avec coordonnées. Entre plusieurs groupes, préférer le plus dense, entouré de blocs posés par un joueur.
2. `lb.py world capture ferme.json X0 Y0 Z0 X1 Y1 Z1` : copie la zone et la montre. Prévoir 15 à 25 blocs de marge, dix sous le sol, et la hauteur du futur bâtiment (1,2 million de blocs au plus).
3. Dans le script, juste après `Build(...)` : `t = b.site("ferme.json")`. Les coordonnées deviennent celles du monde ; `t.tops()` donne le sol. `b.protect(...)` interdit de toucher à l'existant. `save()` ajoute une image `_site.png` du bâtiment dans son terrain.
4. Après `install`, `lb.py holo load fichier.litematic --at X Y Z` l'affiche au bon endroit, avec l'origine `b.bounds()[0]`. Avec une version plus ancienne du mod, donner cette origine au joueur.

Sans le mod, demander au joueur d'enregistrer la zone avec Litematica (« Save area as schematic ») et partir de ce fichier avec `Build.load`.

### 2. Lire la bonne référence
- Bâtiment, ville, intérieur : `references/composition.md`, puis le style voulu dans `references/styles.md`
- Créature, statue, arbre, terrain, île : `references/organique.md`
- Image ou modèle 3D : `references/pixelart-3d.md`
- Signatures des fonctions : `references/api.md`

`examples/` contient trois scripts complets et soignés (maison, tour, dragon). Lire le plus proche pour la méthode et le niveau de finition attendu, sans en recopier la composition.

### 3. Volumes d'abord
Écrire `build.py` dans le dossier de travail de l'utilisateur, avec les volumes seuls (blocs pleins, sans détail), et rendre une image. La silhouette doit être intéressante **avant** tout détail : si c'est une boîte, aucun ornement ne la sauvera. Corriger ici coûte dix lignes ; plus tard, tout le script.

```python
import sys
sys.path.insert(0, r"CHEMIN/VERS/skills/litematica/scripts")
from litebuild import Build, kit, mix, gradient

b = Build("Auberge", mc="1.21.11", description="...")
b.spec(kind="building", part_size={"murs": (21, None, 15)}, must_have={"*_door": 1, "lantern": 6},
       forbid=["*_wool"], parts=["murs", "toit", "enseigne"])

STONE = mix({"stone_bricks": 6, "andesite": 2, "cracked_stone_bricks": 1}, scale=3)
with b.part("murs"):
    b.walls(0, 0, 0, 20, 4, 14, STONE)
with b.part("toit"):
    kit.roof(b, 0, 0, 20, 14, 5, "dark_oak_planks", axis="x", overhang=1, trim="spruce_planks", gable="calcite")
b.save("auberge.litematic")      # signale ici la porte, les lanternes et l'enseigne encore absentes
```

Repère : x = est, y = haut, z = sud. La façade principale regarde le sud, sauf demande contraire.

### 4. Détailler, regarder, corriger
`b.save()` écrit le `.litematic`, le relit pour vérifier, imprime l'audit et produit une planche `.png` : deux angles, deux élévations, le plan, et la nuit s'il y a des lumières. **Ouvrir cette image à chaque passe** : l'audit ne voit que des défauts mesurables, pas la laideur. Pour un détail : `lb.py render fichier.litematic -v iso-SW south y=6 --box x0 y0 z0 x1 y1 z1`.

Se demander à chaque passe, image sous les yeux :
1. La silhouette se reconnaît-elle, ou est-ce un parallélépipède ?
2. Chaque façade a-t-elle trois plans (structure en saillie, mur, ouvertures en retrait) ? L'élévation assombrit ce qui recule : une façade d'un seul ton est plate.
3. L'arrière et les côtés sont-ils aussi soignés que l'avant ?
4. Les matières se lisent-elles (principal, structure, accent), sans bruit ni aplat ?
5. La vue de nuit met-elle la forme en valeur ?
6. Un joueur de 1,8 bloc y vit-il ? Portes, escaliers, plafonds, accès aux étages.
7. Chaque élément demandé est-il visible et reconnaissable ?

Nommer les deux ou trois défauts les plus visibles, les corriger, relancer. Prévoir au moins deux passes après le premier rendu complet ; s'arrêter quand la liste ne contient plus que des détails de goût.

### 5. Livrer
Aucune ligne `ERREUR` ne doit rester. Une `alerte` se corrige ou s'assume, en le disant. Reprendre ensuite la demande d'origine point par point.

- Sur le PC de l'utilisateur : `lb.py dirs` trouve ses dossiers `schematics` et `lb.py install fichier.litematic` l'y installe. Garder le même nom d'une version à l'autre : l'ancien fichier part dans l'historique, hors de la liste de Litematica. Jeu ouvert avec ClaudeCraft 1.5 : l'hologramme affiché est rafraîchi tout seul. Sinon, dire au joueur de décharger l'ancien (touche M, « Loaded Schematics ») puis de recharger le fichier. Le faire si l'utilisateur l'a demandé, sinon le proposer.
- Dans le chat : donner le `.litematic`, l'image et la liste des matériaux en téléchargement.
- Montrer l'image. Donner taille, version et nombre de blocs. Rappeler le chargement : touche M, puis « Load Schematics ».
- Ne pas prétendre avoir testé en jeu : le moteur vérifie le fichier, les blocs et leurs connexions, pas le comportement dans une partie.

## Gérer les fichiers et hologrammes du joueur
Jeu ouvert avec ClaudeCraft 1.5 : `lb.py holo list` montre ce qui est chargé et où, `holo load auberge.litematic [--at X Y Z] [--rotate 90]` affiche ou déplace, `holo unload auberge.litematic` (ou `--all`) retire l'hologramme en gardant le fichier, `holo delete auberge.litematic` supprime le fichier et son hologramme (depuis le mod 1.6, le joueur doit cliquer Oui dans un popup en jeu : le prévenir, tout mettre dans une seule commande, et ne pas insister s'il refuse), `holo recover` annule.

Ne supprimer que les fichiers désignés par le joueur ; si plusieurs peuvent correspondre, demander. Passer par `holo delete`, qui a une corbeille, plutôt que d'effacer le fichier directement. Jeu fermé : supprimer un fichier reste possible sur demande explicite, mais c'est définitif, donc le confirmer avant.

## Revenir en arrière
`lb.py versions auberge` liste les versions installées, `lb.py restore auberge` remet la précédente et `lb.py restore auberge 2` la version 2. Rien n'est perdu : la version quittée reste dans l'historique. Garder aussi une copie de `build.py` par version livrée, pour repartir du bon script.

## Retoucher sans casser
C'est là que les demandes se perdent. Garder `build.py` à côté du fichier : on modifie une partie et on relance. Chaque `part()` a son propre aléatoire (`b.rng`), donc changer le toit ne remélange pas les murs.

1. Garder l'ancienne version sous un autre nom.
2. Ne modifier que la partie concernée.
3. `lb.py diff avant.litematic apres.litematic --allowed x0 y0 z0 x1 y1 z1 -o diff.png` : la commande échoue si quelque chose a bougé hors de la zone demandée.

Fichier sans script (créé par l'utilisateur ou téléchargé) : `b = Build.load("x.litematic")`, éditer, `b.save("x_v2.litematic")`. Seuls les blocs touchés et leurs voisins sont recalculés ; coffres, panneaux et entités sont conservés. Toujours commencer par `lb.py info` et `lb.py render` pour voir ce qu'on modifie.

## Pièges
- **Bloc deviné** : `lb.py blocks copper stairs` liste les vrais noms. Exemple : `black_concrete_stairs` n'existe pas en 1.21.11, seulement à partir de 26.3.
- **Couleur devinée** : `lb.py color "#c0392b"` donne les blocs les plus proches, `lb.py color deepslate_tiles white_concrete -n 6` un dégradé.
- **Aléatoire bloc par bloc** : effet « poivre et sel ». `mix(..., scale=3)` fait des plaques d'usure crédibles.
- **Copier-coller de façade** : répéter un module avec `stamp()`, puis varier (fenêtre éteinte, balcon, volet) par groupes, jamais au hasard complet.
- **Pièce posée une demi-hauteur trop haut** : au-dessus d'une dalle basse, le bloc suivant flotte. L'audit ne le voit pas, l'élévation `south` ou `east` si.
- **Toits qui se croisent** (lucarne, tourelle, aile) : le second remplace des blocs du premier et peut le percer. L'audit ne le voit pas : chercher des points de ciel dans le toit sur l'image, et remettre les blocs du premier toit aux raccords (voir la lucarne de `maison_medievale.py`).
- **Aperçu** : si une image étrangère au plugin porte déjà le nom `x.png`, l'aperçu s'appelle `x_apercu.png`. Lire la ligne « Fichiers : » pour ouvrir le bon.
- **États à la main** : inutile de calculer la forme d'un escalier d'angle, d'une vitre ou d'un muret, `save()` s'en charge.
- **Redstone** : le moteur place les blocs mais ne simule rien. Prévenir que le mécanisme est à tester en jeu.
- **Très gros volumes** : 1 million de blocs prend environ 10 s. Au-delà de 2 millions, creuser les intérieurs.
