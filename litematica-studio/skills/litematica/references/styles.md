# Styles : palettes et signatures

Tous les blocs cités existent en 1.21.11. Ce sont des points de départ : adapter à la demande, et ne pas empiler toutes les signatures d'un style sur un petit bâtiment. Format des palettes : principal / structure / toit / accents.

Sommaire : Médiéval · Château et gothique · Nordique · Fantastique, elfique · Cyberpunk · Moderne · Industriel, steampunk · Japonais · Désert, oriental · Classique, haussmannien · Ruines · Nether, sinistre

## Médiéval
- **Palette** : bas `cobblestone`, `stone_bricks`, `andesite` ; haut `calcite`, `white_wool`, `diorite` / `stripped_dark_oak_log`, `dark_oak_planks` / `dark_oak_planks`, `spruce_planks` ou `deepslate_tiles` / `spruce_trapdoor`, `lantern`, `barrel`, `bricks`
- **Signatures** : étage en encorbellement sur corbeaux, colombage qui suit une logique de charpente, toit pentu à rives contrastées, cheminée haute, lucarne, soubassement irrégulier.
- **À éviter** : poutres posées au hasard, toit trop bas, murs de `oak_planks` nus.

## Château et gothique
- **Palette** : `stone_bricks`, `andesite`, `cracked_stone_bricks` ; version sombre `deepslate_bricks`, `polished_blackstone_bricks`, `tuff_bricks` / `polished_andesite`, `chiseled_stone_bricks` / `dark_prismarine`, `deepslate_tiles` / `iron_bars`, `red_wool`, `soul_lantern`
- **Signatures** : tours rondes de hauteurs inégales (`b.cylinder`, `kit.cone`), créneaux portés par des corbeaux, base talutée plus large, meurtrières, arcs brisés (`kit.arch(kind="pointed")`), contreforts à ressaut, rosace.
- **À éviter** : courtines d'une seule matière, quatre tours identiques, créneaux posés au ras du mur.

## Nordique
- **Palette** : `spruce_planks`, `stripped_spruce_log` / `dark_oak_log`, `cobbled_deepslate` / `deepslate_tiles`, `spruce_planks`, `moss_block` par plaques / `campfire`, `white_wool`, `iron_chain`, `red_terracotta`
- **Signatures** : toit très raide (1,5 à 2) descendant presque au sol, faîtage courbé, têtes sculptées aux pignons, socle de pierre brute, bouclier et drakkar en décor.

## Fantastique, elfique
- **Palette** : `calcite`, `smooth_quartz`, `diorite` / `stripped_birch_log`, `cherry_planks` / `oxidized_cut_copper`, `warped_planks`, `purpur_block` / `amethyst_block`, `pearlescent_froglight`, `flowering_azalea_leaves`
- **Signatures** : tours élancées à toit évasé (`kit.cone(flare=1.6)`), ponts en arc, courbes en SDF, végétation intégrée, cristaux lumineux, plans circulaires.

## Cyberpunk
- **Palette** : `black_concrete`, `gray_concrete`, `polished_blackstone_bricks` / `polished_deepslate`, `deepslate_tiles` / (toit technique) / `cyan_stained_glass`, `magenta_stained_glass`, `sea_lantern`, `pearlescent_froglight`, `waxed_oxidized_copper_grate`, `waxed_copper_grate`, `end_rod`, `iron_trapdoor`
- **Signatures** : gradins, nervures verticales continues, étages allumés par groupes, enseignes en drapeau (`kit.text(vertical=True)`), écrans, gaines et climatiseurs apparents, passerelles, base commerçante plus dense et plus lumineuse que le haut.
- **À éviter** : rayures de `magenta_concrete` peintes sur un prisme. Le néon est une **source de lumière**, en retrait ou en saillie, et il souligne une arête.

## Moderne
- **Palette** : `white_concrete`, `smooth_quartz`, `calcite` / `gray_concrete`, `polished_deepslate` / toit plat `smooth_stone_slab` / `stripped_oak_log`, `spruce_planks`, `light_gray_stained_glass`, `azalea_leaves`
- **Signatures** : volumes glissés les uns sur les autres, porte-à-faux de 3 à 5, grandes baies d'angle, un seul matériau chaud, lignes horizontales, piscine et terrasse, éclairage encastré sous dalle.
- **À éviter** : cube blanc percé de carrés. Compenser le peu d'ornement par le jeu des masses et des ombres.

## Industriel, steampunk
- **Palette** : `bricks`, `granite`, `mud_bricks` / `waxed_cut_copper`, `waxed_weathered_cut_copper`, `iron_block` / `deepslate_tiles`, `waxed_oxidized_cut_copper` / `waxed_copper_bulb`, `iron_bars`, `lightning_rod`, `campfire`, `iron_chain`
- **Signatures** : verrières, toits en sheds, tuyaux de 1 à 2 blocs (`b.tube`), cheminées annelées, grandes horloges, passerelles, engrenages en saillie.

## Japonais
- **Palette** : `white_terracotta`, `calcite`, `birch_planks` / `dark_oak_log`, `stripped_dark_oak_log` / `deepslate_tiles`, `dark_prismarine` ou `cherry_planks` / `red_terracotta`, `lantern`, `bamboo_mosaic`, `cherry_leaves`
- **Signatures** : toits superposés à pente courbe et débord de 2 ou 3, coins relevés d'un bloc, engawa sur pilotis, cloisons en trame fine, soubassement de pierre, jardin asymétrique, torii.
- **Toit** : `kit.roof(b, ..., "deepslate_tiles", kind="hip", pitch=lambda d: .05*d*d + .4*d, overhang=3)`

## Désert, oriental
- **Palette** : `smooth_sandstone`, `cut_sandstone`, `sandstone`, `terracotta` / `stripped_acacia_log`, `chiseled_sandstone` / dômes `waxed_oxidized_cut_copper`, `light_blue_terracotta`, `gold_block` / `orange_wool`, `cyan_glazed_terracotta`, `lantern`
- **Signatures** : dômes et coupoles (`ellipsoid`), arcs en série, murs épais à petites ouvertures, moucharabiehs, cours intérieures, toiles tendues, terrasses.
- `sand` et `red_sand` tombent : préférer `sandstone` dès qu'il n'y a pas de sol dessous.

## Classique, haussmannien
- **Palette** : `smooth_sandstone`, `calcite`, `white_terracotta` / `smooth_quartz`, `chiseled_quartz_block`, `quartz_pillar` / `deepslate_tiles`, `polished_deepslate` / `iron_bars`, `dark_oak_door`, `lantern`
- **Signatures** : travées strictes, rez-de-chaussée à refends, étage noble à balcon filant, corniche marquée, toit mansardé `pitch=lambda d: min(d*3, 9 + (d-3)*.5)` à lucarnes, souches de cheminées.

## Ruines
- Construire d'abord l'édifice **complet**, puis l'abîmer : retirer par SDF ou bruit (`noise(...) > .6`) en partant du haut, laisser les gravats au pied, puis `mossy_stone_bricks`, `mossy_cobblestone`, `vine`, `moss_carpet` et des arbres dans les brèches. Une ruine bâtie directement en morceaux ne se lit pas.

## Nether, sinistre
- **Palette** : `blackstone`, `polished_blackstone_bricks`, `basalt` / `crimson_planks`, `red_nether_bricks`, `nether_bricks` / `gilded_blackstone`, `crying_obsidian`, `shroomlight`, `soul_lantern`, `magma_block`, `iron_chain`
- **Signatures** : pointes et dents verticales, asymétrie agressive, lumière basse qui éclaire vers le haut, chaînes, crânes, coulées de `lava`.
