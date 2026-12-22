# Styles: palettes and signatures

All the blocks mentioned exist in 1.21.11. These are starting points: adapt them to the request, and do not pile up all the signatures of a style on a small building. Format of the palettes: main / structure / roof / accents.

Contents: Medieval · Castle and gothic · Nordic · Fantasy, elven · Cyberpunk · Modern · Industrial, steampunk · Japanese · Desert, oriental · Classical, Haussmann · Ruins · Nether, sinister

## Medieval
- **Palette**: bottom `cobblestone`, `stone_bricks`, `andesite`; top `calcite`, `white_wool`, `diorite` / `stripped_dark_oak_log`, `dark_oak_planks` / `dark_oak_planks`, `spruce_planks` or `deepslate_tiles` / `spruce_trapdoor`, `lantern`, `barrel`, `bricks`
- **Signatures**: jettied floor on corbels, timber framing that follows the logic of carpentry, steep roof with contrasting verges, tall chimney, dormer, irregular plinth.
- **Avoid**: beams placed at random, roof too low, bare walls of `oak_planks`.

## Castle and gothic
- **Palette**: `stone_bricks`, `andesite`, `cracked_stone_bricks`; dark version `deepslate_bricks`, `polished_blackstone_bricks`, `tuff_bricks` / `polished_andesite`, `chiseled_stone_bricks` / `dark_prismarine`, `deepslate_tiles` / `iron_bars`, `red_wool`, `soul_lantern`
- **Signatures**: round towers of unequal heights (`b.cylinder`, `kit.cone`), battlements carried by corbels, wider battered base, arrow slits, pointed arches (`kit.arch(kind="pointed")`), stepped buttresses, rose window.
- **Avoid**: curtain walls of a single material, four identical towers, battlements flush with the wall.

## Nordic
- **Palette**: `spruce_planks`, `stripped_spruce_log` / `dark_oak_log`, `cobbled_deepslate` / `deepslate_tiles`, `spruce_planks`, patches of `moss_block` / `campfire`, `white_wool`, `iron_chain`, `red_terracotta`
- **Signatures**: very steep roof (1.5 to 2) coming down almost to the ground, curved ridge, carved heads on the gables, rough stone base, shield and longship as decoration.

## Fantasy, elven
- **Palette**: `calcite`, `smooth_quartz`, `diorite` / `stripped_birch_log`, `cherry_planks` / `oxidized_cut_copper`, `warped_planks`, `purpur_block` / `amethyst_block`, `pearlescent_froglight`, `flowering_azalea_leaves`
- **Signatures**: slender towers with a flared roof (`kit.cone(flare=1.6)`), arched bridges, SDF curves, integrated vegetation, glowing crystals, circular plans.

## Cyberpunk
- **Palette**: `black_concrete`, `gray_concrete`, `polished_blackstone_bricks` / `polished_deepslate`, `deepslate_tiles` / (technical roof) / `cyan_stained_glass`, `magenta_stained_glass`, `sea_lantern`, `pearlescent_froglight`, `waxed_oxidized_copper_grate`, `waxed_copper_grate`, `end_rod`, `iron_trapdoor`
- **Signatures**: steps, continuous vertical ribs, floors lit by groups, blade signs (`kit.text(vertical=True)`), screens, visible ducts and air conditioners, walkways, commercial base denser and brighter than the top.
- **Avoid**: stripes of `magenta_concrete` painted on a prism. Neon is a **light source**, recessed or projecting, and it underlines an edge.

## Modern
- **Palette**: `white_concrete`, `smooth_quartz`, `calcite` / `gray_concrete`, `polished_deepslate` / flat roof `smooth_stone_slab` / `stripped_oak_log`, `spruce_planks`, `light_gray_stained_glass`, `azalea_leaves`
- **Signatures**: volumes slid over each other, cantilevers of 3 to 5, large corner windows, a single warm material, horizontal lines, pool and terrace, lighting recessed under a slab.
- **Avoid**: white cube pierced with squares. Make up for the lack of ornament with the play of masses and shadows.

## Industrial, steampunk
- **Palette**: `bricks`, `granite`, `mud_bricks` / `waxed_cut_copper`, `waxed_weathered_cut_copper`, `iron_block` / `deepslate_tiles`, `waxed_oxidized_cut_copper` / `waxed_copper_bulb`, `iron_bars`, `lightning_rod`, `campfire`, `iron_chain`
- **Signatures**: glass roofs, sawtooth roofs, pipes of 1 to 2 blocks (`b.tube`), ringed chimneys, large clocks, walkways, projecting gears.

## Japanese
- **Palette**: `white_terracotta`, `calcite`, `birch_planks` / `dark_oak_log`, `stripped_dark_oak_log` / `deepslate_tiles`, `dark_prismarine` or `cherry_planks` / `red_terracotta`, `lantern`, `bamboo_mosaic`, `cherry_leaves`
- **Signatures**: stacked roofs with a curved slope and an overhang of 2 or 3, corners raised by one block, engawa on stilts, partitions with a fine grid, stone base, asymmetrical garden, torii.
- **Roof**: `kit.roof(b, ..., "deepslate_tiles", kind="hip", pitch=lambda d: .05*d*d + .4*d, overhang=3)`

## Desert, oriental
- **Palette**: `smooth_sandstone`, `cut_sandstone`, `sandstone`, `terracotta` / `stripped_acacia_log`, `chiseled_sandstone` / domes `waxed_oxidized_cut_copper`, `light_blue_terracotta`, `gold_block` / `orange_wool`, `cyan_glazed_terracotta`, `lantern`
- **Signatures**: domes and cupolas (`ellipsoid`), rows of arches, thick walls with small openings, mashrabiyas, inner courtyards, stretched canvases, terraces.
- `sand` and `red_sand` fall: prefer `sandstone` whenever there is no ground below.

## Classical, Haussmann
- **Palette**: `smooth_sandstone`, `calcite`, `white_terracotta` / `smooth_quartz`, `chiseled_quartz_block`, `quartz_pillar` / `deepslate_tiles`, `polished_deepslate` / `iron_bars`, `dark_oak_door`, `lantern`
- **Signatures**: strict bays, rusticated ground floor, noble floor with a continuous balcony, strong cornice, mansard roof `pitch=lambda d: min(d*3, 9 + (d-3)*.5)` with dormers, chimney stacks.

## Ruins
- First build the **complete** edifice, then damage it: remove with SDFs or noise (`noise(...) > .6`) starting from the top, leave the rubble at the foot, then `mossy_stone_bricks`, `mossy_cobblestone`, `vine`, `moss_carpet` and trees in the gaps. A ruin built directly in pieces does not read as one.

## Nether, sinister
- **Palette**: `blackstone`, `polished_blackstone_bricks`, `basalt` / `crimson_planks`, `red_nether_bricks`, `nether_bricks` / `gilded_blackstone`, `crying_obsidian`, `shroomlight`, `soul_lantern`, `magma_block`, `iron_chain`
- **Signatures**: vertical spikes and teeth, aggressive asymmetry, low light shining upwards, chains, skulls, streams of `lava`.
