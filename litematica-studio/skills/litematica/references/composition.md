# Composer un bâtiment qui a de l'allure

Sommaire : 1. Volumes · 2. Façade en trois plans · 3. Proportions · 4. Matières · 5. Toits · 6. Ouvertures · 7. Lumière · 8. Intérieur · 9. Ancrage au sol · 10. Villes · 11. Ordre de travail

## 1. Volumes
- Partir de 2 à 4 masses de tailles franchement différentes : une dominante, une secondaire (environ 60 %), un accent vertical (tour, cheminée, antenne). Des masses de même taille s'annulent.
- Décaler, tourner ou emboîter les masses : aile perpendiculaire, tour d'angle, porche avancé, étage en encorbellement.
- Grande hauteur : base, fût, couronne. Réduire l'emprise au moins deux fois en montant. Un prisme de hauteur constante reste une boîte, quel que soit son habillage.
- Contrainte « envelopper une ferme ou un volume existant » : garder l'intérieur vide exigé, et chercher la silhouette vers l'extérieur (contreforts, socle plus large, couronne, passerelles).

## 2. Façade en trois plans
| Plan | Contenu | Décalage |
|---|---|---|
| +1 (ou +2) | poteaux, nervures, corniches, appuis, balcons, volets | devant |
| 0 | mur | référence |
| −1 | vitres, renfoncements, portes | derrière |

- Une rupture verticale tous les 3 à 5 blocs, une horizontale à chaque étage (`kit.cornice`).
- Aucun rectangle plat et uniforme de plus de 5×7. L'audit signale au-delà de 45 blocs.
- Le relief coûte 1 bloc. Mur fin : le créer vers l'extérieur. Mur de 2 blocs : reculer la vitre (`kit.window(..., recess=1)`).
- Répéter un module régulier, puis casser la répétition à un endroit choisi (entrée, angle, dernier étage).

## 3. Proportions (joueur : 1,8 bloc)
- Étage, de sol à sol : 4 intime, 5 courant, 6 à 7 noble ou commercial. Rez-de-chaussée 1 bloc plus haut que les étages.
- Porte 1×2 ou 2×2, dans un cadre de 3 à 5 de haut pour une entrée importante.
- Fenêtres 1×2, 2×2, 2×3 ou 3×2, espacées d'au moins leur largeur. Pleins et vides : 60/40 en ancien, l'inverse en moderne.
- Largeurs impaires pour une porte ou un faîtage centré.
- Agrandir avant de détailler : sous 9 blocs de large, il n'y a pas la place pour du relief. Si la taille est imposée, choisir moins d'éléments mais lisibles.

## 4. Matières
- 60 % principal, 30 % structure (contraste de **clarté** net avec le principal), 10 % accent. Cinq à sept familles au total.
- Le principal est un mélange de 2 à 4 blocs proches en couleur : `mix({...}, scale=3)`. Des blocs trop éloignés font sale.
- `gradient([...], y0, y1)` : plus sombre et usé en bas, plus clair en haut. Mousse et fissures au pied et aux angles, pas partout.
- Escaliers, dalles, murets et trappes doivent venir de la même famille que le bloc plein voisin (`variant("stone_bricks", "stairs")`).
- Les trappes, boutons, tonneaux, grilles et chaînes servent de petits détails : trois ou quatre endroits bien choisis valent mieux qu'un semis.

## 5. Toits
- Le toit fait la moitié de la silhouette. Débord de 1 minimum, 2 sur les grands volumes.
- Rives contrastées (`trim`) : la ligne du pignon se lit de loin.
- Pente : 0,5 ferme ou moderne, 1 classique, 1,5 à 2 gothique et nordique, courbe `lambda d: .05*d*d + .4*d` pour l'Asie.
- Casser tout pan de plus de 10 de long : lucarne, cheminée, croupe, changement de hauteur. Lucarne : `kit.roof(..., axis="z", ends="hi")` avec un faîtage plus bas que le grand.
- Toit plat : acrotère, édicules, garde-corps, végétation ou machinerie. Jamais une dalle nue.

## 6. Ouvertures
- Cadre, appui et linteau donnent l'échelle : `kit.window(b, 2, 3, sill=..., lintel=..., shutters=...)`.
- L'entrée est l'endroit le plus riche : marches, encadrement, auvent, lumière, enseigne.
- Derrière une vitre, mettre quelque chose : lumière, rideau, étagère. Un vide noir se voit.

## 7. Lumière
- Intégrer les sources : lanternes sous débord, `sea_lantern` ou `pearlescent_froglight` derrière une vitre teintée, filet lumineux dans un angle rentrant, bougies aux fenêtres.
- La nuit doit révéler la structure (base, rythme des étages, couronne). Une moitié éteinte se voit dans `night-SE`.
- Éviter la grille régulière de torches ou de lanternes au sol ou sur un toit.

## 8. Intérieur
- Par défaut : planchers, accès entre étages (escalier ou échelle), éclairage. Meubler si c'est demandé ou si la taille s'y prête, par zones (dormir, cuisiner, stocker) et non le long des murs.
- Vérifier avec `lb.py render f.litematic -v y=1 y=6` : circulation de 2 blocs, 3 blocs libres sous plafond.

## 9. Ancrage au sol
- Socle plus large d'un bloc ou soubassement plus sombre. Le mur ne sort pas de l'herbe.
- Pour une scène : terrain (`kit.terrain` avec `flat=` sous la maison), chemin, 1 ou 2 arbres décentrés, massifs. Pour un bâtiment à insérer dans un monde existant, livrer **sans** terrain, sauf demande.

## 10. Villes
- Un plan d'abord : axes, une place, des îlots irréguliers. Rues de 5 à 9, ruelles de 2 à 3.
- Trois ou quatre fonctions `maison(m, largeur, etages, palette, graine)` renvoyant des modules, posées par `b.stamp(m, x, y, z, facing=...)`, avec largeur, hauteur, teinte et toit qui varient. Un repère unique (clocher, tour) domine.
- Une même palette de sol et de mobilier unifie des bâtiments différents.

## 11. Ordre de travail
Volumes → image → structure et étages → ouvertures → toit → image → matières et usure → lumière → abords → image de chaque côté → audit.
