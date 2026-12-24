# Composing a building with presence

Contents: 1. Volumes · 2. Facade on three planes · 3. Proportions · 4. Materials · 5. Roofs · 6. Openings · 7. Light · 8. Interior · 9. Anchoring to the ground · 10. Cities · 11. Order of work

## 1. Volumes
- Start from 2 to 4 masses of clearly different sizes: a dominant one, a secondary one (about 60 %), a vertical accent (tower, chimney, antenna). Masses of the same size cancel each other out.
- Shift, turn or interlock the masses: perpendicular wing, corner tower, projecting porch, jettied floor.
- High-rise: base, shaft, crown. Reduce the footprint at least twice on the way up. A prism of constant section remains a box, whatever its cladding.
- "Wrap a farm or an existing volume" constraint: keep the required empty interior, and look for the silhouette outwards (buttresses, wider base, crown, walkways).

## 2. Facade on three planes
| Plane | Content | Offset |
|---|---|---|
| +1 (or +2) | posts, ribs, cornices, sills, balconies, shutters | in front |
| 0 | wall | reference |
| −1 | glass, recesses, doors | behind |

- A vertical break every 3 to 5 blocks, a horizontal one at each floor (`kit.cornice`).
- No flat, uniform rectangle larger than 5×7. The audit reports beyond 45 blocks.
- Relief costs 1 block. Thin wall: create it outwards. 2-block wall: set the glass back (`kit.window(..., recess=1)`).
- Repeat a regular module, then break the repetition at a chosen place (entrance, corner, top floor).

## 3. Proportions (player: 1.8 blocks)
- Floor to floor: 4 intimate, 5 common, 6 to 7 noble or commercial. Ground floor 1 block higher than the upper floors.
- Door 1×2 or 2×2, in a frame 3 to 5 high for an important entrance.
- Windows 1×2, 2×2, 2×3 or 3×2, spaced by at least their width. Solids and voids: 60/40 for old buildings, the reverse for modern ones.
- Odd widths for a centered door or ridge.
- Enlarge before detailing: under 9 blocks wide, there is no room for relief. If the size is imposed, choose fewer but readable elements.

## 4. Materials
- 60 % main, 30 % structure (clear contrast of **lightness** with the main one), 10 % accent. Five to seven families in total.
- The main one is a mix of 2 to 4 blocks close in color: `mix({...}, scale=3)`. Blocks that are too different look dirty.
- `gradient([...], y0, y1)`: darker and worn at the bottom, lighter at the top. Moss and cracks at the foot and corners, not everywhere.
- Stairs, slabs, walls and trapdoors must come from the same family as the neighboring full block (`variant("stone_bricks", "stairs")`).
- Trapdoors, buttons, barrels, bars and chains serve as small details: three or four well-chosen places are better than a scattering.

## 5. Roofs
- The roof makes half of the silhouette. Overhang of 1 at least, 2 on large volumes.
- Contrasting verges (`trim`): the line of the gable reads from afar.
- Pitch: 0.5 farm or modern, 1 classic, 1.5 to 2 gothic and Nordic, curve `lambda d: .05*d*d + .4*d` for Asia.
- Break up any slope longer than 10: dormer, chimney, hip, change of height. Dormer: `kit.roof(..., axis="z", ends="hi")` with a ridge lower than the main one.
- Roofs that cross (dormer, wing, turret): the second one pierces the first. Keep the first and put it back at the joints:
  ```python
  slope = dict(b.solid())                      # after the main roof
  kit.roof(b, 4, 6, 8, 9, 12, ROOF, axis="z", ends="hi")
  for (x, y, z), st in slope.items():
      if b.get(x, y, z) is not st:
          b.set(x, y, z, st)
  ```
- Flat roof: parapet, small structures, railing, vegetation or machinery. Never a bare slab.

## 6. Openings
- Frame, sill and lintel give the scale: `kit.window(b, 2, 3, sill=..., lintel=..., shutters=...)`.
- The entrance is the richest place: steps, surround, canopy, light, sign.
- Behind a window, put something: light, curtain, shelf. A black void shows.

## 7. Light
- Integrate the sources: lanterns under an overhang, `sea_lantern` or `pearlescent_froglight` behind stained glass, line of light in a re-entrant corner, candles in windows.
- The night must reveal the structure (base, rhythm of the floors, crown). A dark half shows in `night-SE`.
- Avoid a regular grid of torches or lanterns on the ground or on a roof.

## 8. Interior
- By default: floors, access between floors (stairs or ladder), lighting. Furnish if requested or if the size allows it, by zones (sleeping, cooking, storing) and not along the walls.
- Check on the `_inside.png` image, or with `lb.py render f.litematic -v floor=1 floor=6 cut=7` (`floor` = height of the feet): 2-block circulation, 3 free blocks under the ceiling.
- Attics, towers and cellars count: give them a ladder and a light, or fill them.

## 9. Anchoring to the ground
- Base wider by one block, or darker plinth. The wall does not grow out of the grass.
- For a scene: terrain (`kit.terrain` with `flat=` under the house), path, 1 or 2 off-center trees, flower beds. For a building to insert into an existing world, deliver **without** terrain, unless requested.

## 10. Cities
- A plan first: axes, a square, irregular blocks. Streets of 5 to 9, alleys of 2 to 3.
- Three or four functions `house(m, width, floors, palette, seed)` returning modules, placed with `b.stamp(m, x, y, z, facing=...)`, with varying width, height, shade and roof. A single landmark (steeple, tower) dominates.
- One palette for the ground and street furniture unifies different buildings.

## 11. Order of work
Volumes → image → structure and floors → openings → roof → image → materials and wear → light → surroundings → image of each side → audit.
