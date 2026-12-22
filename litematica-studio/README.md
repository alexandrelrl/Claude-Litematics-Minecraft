# Litematica Studio

Plugin Claude pour créer, retoucher et contrôler des fichiers `.litematic` (Minecraft Java, mod Litematica).

## Ce qu'il change
- **Claude voit ce qu'il construit.** Chaque version produit une planche d'images (deux angles, façades, plan, nuit) qu'il examine avant de corriger.
- **Ta demande devient un contrôle.** Dimensions, éléments exigés, blocs interdits et symétrie sont vérifiés par le code à chaque enregistrement.
- **Aucun bloc inventé.** Les noms et propriétés viennent des registres officiels de Minecraft 1.21.3 à 26.3.
- **Il voit ton monde.** Minecraft ouvert avec le mod ClaudeCraft 1.2, Claude cherche un lieu (« ma farm à cactus »), copie le terrain et construit autour, aux bonnes coordonnées.
- **Un seul fichier, toutes les versions.** Une nouvelle version remplace l'ancienne dans Litematica ; l'ancienne reste récupérable.
- **Retouches sans dégâts.** Une comparaison signale tout bloc modifié hors de la zone demandée.

## Utilisation
Demande simplement, par exemple :
- « Fais-moi une auberge médiévale de 21 par 15 avec une écurie, pour la 1.21.11 »
- « Améliore cette tour : garde l'intérieur, refais les façades » (avec le fichier `.litematic`)
- « Crée une tour cyberpunk autour de ma farm à cactus » (jeu ouvert, avec ClaudeCraft)
- « Reviens à la version d'avant »
- « Décharge tout et affiche l'auberge » ou « supprime maison.litematic » (jeu ouvert, avec ClaudeCraft 1.5)
- « Transforme ce logo en pixel art de 64 blocs de large, seulement en béton »
- « Convertis ce modèle GLB en statue de 60 blocs de haut »

Pour l'appeler explicitement dans l'onglet Code : `/litematica-studio:litematica`.

## Prérequis
Python 3.9 ou plus, sans autre installation. Le chat Claude doit avoir l'exécution de code activée.

## Limites
Le plugin vérifie le fichier, les blocs et leurs connexions, mais ne lance pas le jeu. Les mécanismes de redstone sont à tester en partie.
