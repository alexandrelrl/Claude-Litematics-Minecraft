---
name: litematica
description: Generates, edits, checks and previews .litematic files (Litematica mod, Minecraft Java) with an engine that validates every block, connects stairs and fences, and renders images to inspect before delivery. Use it as soon as the user wants a Minecraft construction, build or litematic (house, tower, castle, city, statue, dragon, tree, island, terrain), block pixel art, the conversion of an image or a 3D model (OBJ, STL, GLB) into blocks, or wants to touch up, analyze, compare or improve an existing .litematic, even if they do not name Litematica and whatever language they write in (construction, maison, tour, château, schéma Minecraft...).
---

# Litematica Studio

A Minecraft build fails for two reasons: Claude writes it **without seeing it**, and it loses requirements along the way. This skill solves both: the request becomes a list of requirements checked by the code, and each step is judged on an image.

Answer in the user's language.

The engine is in `scripts/litebuild` (next to this file, that is `${CLAUDE_PLUGIN_ROOT}/skills/litematica/scripts`). Python 3.9+, no dependency. Do not rewrite an NBT encoder or a renderer: everything is there and tested.

Python on Windows: if `python` opens the Microsoft Store, try `py`, then `%LOCALAPPDATA%\Programs\Python\Python3*\python.exe`. If it is really missing, suggest `winget install Python.Python.3.13 --scope user`.

## Method

### 1. Requirements
List **every** requirement of the request: dimensions, style, elements mentioned, blocks wanted or refused, version, orientation, constraints of the place (existing interior, farm to wrap). Each becomes a `b.spec(...)` check, a named `b.part(...)`, or a point to check by eye.

- "21 by 15" usually means the walls, not the roof overhang: check it with `part_size={"walls": (21, None, 15)}`. `size` measures the whole file.
- Only ask what changes the volume or the style and that nothing indicates (2 or 3 questions at most, grouped). Otherwise choose, and state the choices in one line.
- Default version: 1.21.11. If the user plays another one, pass `mc="..."`: blocks differ between versions and the engine refuses the ones that do not exist.
- If a photo or a drawing is provided, note its proportions (width/height, number of bays, roof pitch) before coding.

### 1b. Building in the player's world
If the request mentions an existing place ("around my cactus farm") and Python runs on the player's PC, with Minecraft open and the Litematica AI Builder mod installed:

1. `lb.py world where`: position, dimension, targeted block. `lb.py world find cactus hopper`: groups of blocks with coordinates. Between several groups, prefer the densest one, surrounded by blocks placed by a player.
2. `lb.py world capture farm.json X0 Y0 Z0 X1 Y1 Z1`: copies the zone and shows it. Plan a margin of 15 to 25 blocks, ten below the ground, and the height of the future building (1.2 million blocks at most).
3. In the script, right after `Build(...)`: `t = b.site("farm.json")`. The coordinates become those of the world; `t.tops()` gives the ground. `b.protect(...)` forbids touching what exists. `save()` adds a `_site.png` image of the building in its terrain.
4. After `install`, `lb.py holo load file.litematic --at X Y Z` shows it at the right place, with the origin `b.bounds()[0]`.

Without the mod, ask the player to save the area with Litematica ("Save area as schematic") and start from that file with `Build.load`.

### 2. Read the right reference
- Building, city, interior: `references/composition.md`, then the wanted style in `references/styles.md`
- Creature, statue, tree, terrain, island: `references/organic.md`
- Image or 3D model: `references/pixelart-3d.md`
- Function signatures: `references/api.md`

There is no model building to imitate: the composition comes from the request and from these principles. `examples/` only contains farms and redstone machines, whose mechanism must be exact.

### 3. Volumes first
Write `build.py` in the user's working folder, with the volumes alone (full blocks, no detail), and render an image. The silhouette must be interesting **before** any detail: if it is a box, no ornament will save it. Correcting here costs ten lines; later, the whole script.

```python
import sys
sys.path.insert(0, r"PATH/TO/skills/litematica/scripts")
from litebuild import Build, kit, mix, gradient

b = Build("Inn", mc="1.21.11", description="...")
b.spec(kind="building", part_size={"walls": (21, None, 15)}, must_have={"*_door": 1, "lantern": 6},
       forbid=["*_wool"], parts=["walls", "roof", "sign"])

STONE = mix({"stone_bricks": 6, "andesite": 2, "cracked_stone_bricks": 1}, scale=3)
with b.part("walls"):
    b.walls(0, 0, 0, 20, 4, 14, STONE)
with b.part("roof"):
    kit.roof(b, 0, 0, 20, 14, 5, "dark_oak_planks", axis="x", overhang=1, trim="spruce_planks", gable="calcite")
b.save("inn.litematic")      # reports here the door, the lanterns and the sign still missing
```

Axes: x = east, y = up, z = south. The main facade faces south unless asked otherwise.

### 4. Detail, look, correct
`b.save()` writes the `.litematic`, reads it back to verify it, prints the audit and produces a `.png` sheet: two angles, two elevations, the plan, and the night if there are lights. A building with an interior gets a second one, `_inside.png`: the plan of the floors, the building opened, and the north and west facades. On the plans, red = no player can get there, blue = no light. **Open these images at every pass**: the audit only sees measurable flaws, not ugliness. For a detail: `lb.py render file.litematic -v iso-SW south y=6 --box x0 y0 z0 x1 y1 z1`.

At each pass, with the image in front of you, ask:
1. Is the silhouette recognizable, or is it a box?
2. Does each facade have three planes (projecting structure, wall, recessed openings)? The elevation darkens what is further back: a facade with a single shade is flat.
3. Are the back and the sides as careful as the front?
4. Are the materials readable (main, structure, accent), without noise or flat areas?
5. Does the night view flatter the shape?
6. Could a 1.8-block player live there? The audit walks through the building and reports closed rooms, blocked doors, dark floors and holes in the roof; judge the layout and the furniture on `_inside.png`.
7. Is every requested element visible and recognizable?

Name the two or three most visible flaws, fix them, run again. Plan at least two passes after the first complete render; stop when the list only contains matters of taste.

### 5. Deliver
No `ERROR` line may remain. A `warning` is fixed or accepted, and mentioned. Then go through the original request point by point.

- On the user's PC: `lb.py dirs` finds their `schematics` folders and `lb.py install file.litematic` installs it there. Keep the same name from one version to the next: the old file goes to the history, outside Litematica's list. With the game open and Litematica AI Builder: the hologram being shown is refreshed automatically. Otherwise, tell the player to unload the old one (M key, "Loaded Schematics") and then load the file again. Do it if the user asked for it, otherwise suggest it.
- In the chat: give the `.litematic`, the image and the list of materials as downloads.
- Show the image. Give the size, version and number of blocks. Remind them how to load it: M key, then "Load Schematics".
- Do not claim to have tested in game: the engine checks the file, the blocks and their connections, not how they behave in a world.

## Managing the player's files and holograms
Game open with Litematica AI Builder: `lb.py holo list` shows what is loaded and where, `holo load inn.litematic [--at X Y Z] [--rotate 90]` shows or moves, `holo unload inn.litematic` (or `--all`) removes the hologram and keeps the file, `holo delete inn.litematic` deletes the file and its hologram (the player must click Yes in a popup in game: tell them, put everything in a single command, and do not insist if they refuse), `holo recover` undoes it.

Only delete the files the player points out; if several could match, ask. Go through `holo delete`, which has a trash, rather than erasing the file directly. Game closed: deleting a file remains possible on explicit request, but it is permanent, so confirm it first.

## Going back
`lb.py versions inn` lists the installed versions, `lb.py restore inn` puts back the previous one and `lb.py restore inn 2` version 2. Nothing is lost: the version you leave stays in the history. Also keep a copy of `build.py` for each delivered version, to start again from the right script.

## Changing without breaking
This is where requests get lost. Keep `build.py` next to the file: change one part and run it again. Each `part()` has its own randomness (`b.rng`), so changing the roof does not reshuffle the walls.

1. Keep the old version under another name.
2. Change only the part concerned.
3. `lb.py diff before.litematic after.litematic --allowed x0 y0 z0 x1 y1 z1 -o diff.png`: the command fails if something moved outside the requested area.

File without a script (made by the user or downloaded): `b = Build.load("x.litematic")`, edit, `b.save("x_v2.litematic")`. Only the touched blocks and their neighbors are recomputed; chests, signs and entities are kept. Always start with `lb.py info` and `lb.py render` to see what you are changing.

## Pitfalls
- **Guessed block**: `lb.py blocks copper stairs` lists the real names. Example: `black_concrete_stairs` does not exist in 1.21.11, only from 26.3 on.
- **Guessed color**: `lb.py color "#c0392b"` gives the closest blocks, `lb.py color deepslate_tiles white_concrete -n 6` a gradient.
- **Block-by-block randomness**: "salt and pepper" effect. `mix(..., scale=3)` makes believable patches of wear.
- **Copy-pasted facade**: repeat a module with `stamp()`, then vary it (dark window, balcony, shutter) by groups, never completely at random.
- **Piece placed half a block too high**: above a bottom slab, the next block floats. The audit does not see it, the `south` or `east` elevation does.
- **Crossing roofs** (dormer, turret, wing): the second one replaces blocks of the first and can pierce it. The audit only sees a hole straight above an enclosed floor: look for spots of sky in the roof on the image, and put the blocks of the first roof back at the joints (snippet in `references/composition.md`, Roofs).
- **Preview**: if an image that does not come from the plugin is already named `x.png`, the preview is named `x_preview.png`. Read the "Files:" line to open the right one.
- **States by hand**: no need to compute the shape of a corner stair, a pane or a wall, `save()` takes care of it.
- **Redstone and farms**: read `references/method.md` (understand, search, try, find a failure, optimize) then `references/redstone.md` (facts) before starting, and look up `references/catalog.md` for a farm you do not know. The `trial` tool it mentions exists only in Litematica AI Builder. `save()` checks connections, range, filters, supports and `b.expect` scenarios, without simulating anything over time. Warn that the mechanism has to be tried in game.
- **Very large volumes**: 1 million blocks takes about 10 s. Beyond 2 million, hollow out the interiors.
