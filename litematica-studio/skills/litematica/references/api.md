# litebuild API

Coordinates: x = east, y = up, z = south. Bounds are always included. A "block" is a name (`"oak_stairs"`), a name with a state (`"oak_stairs[facing=east]"`), or a **material**: a function `(x, y, z) -> block`. Properties can also be passed as keywords: `b.set(0, 1, 0, "oak_stairs", facing="east", half="top")`.

For stairs, `facing` is the **high** side: a south roof rising towards the north is written `facing="north"`.

## Build
| Call | Effect |
|---|---|
| `Build(name, mc="1.21.11", author=, description=, seed=0)` | new build |
| `Build.load(path)` | opens a `.litematic` (lowest corner brought to 0,0,0; several regions accepted) |
| `with b.part("roof"):` | names the placed blocks; `b.rng` is specific to the part |
| `b.spec(...)` | requirements checked when saving, see below |
| `b.set(x, y, z, block, keep=False, **props)` | places; `keep=True` overwrites nothing; `"air"` carves |
| `b.get(x, y, z)` | state: `.name`, `.props`, `.is_air`, `.opaque` |
| `b.fill(x0, y0, z0, x1, y1, z1, block)` | solid box |
| `b.walls(...)` | four walls, without floor or ceiling |
| `b.clear(x0, y0, z0, x1, y1, z1)` | empties |
| `b.cylinder(cx, y0, cz, r, y1, block, hollow=False)` | vertical cylinder |
| `b.line(p, q, block)` | segment |
| `b.tube(points, radius, block, smooth=True)` | curved tube; radius: number, `(start, end)` or `lambda t:` |
| `b.sdf(shape, block, hollow=0)` | fills a shape; `hollow=2` keeps a shell of 2 |
| `b.replace(old, new, box=, part=, chance=)` | replaces and keeps the orientation; patterns `"*_planks"` |
| `b.cover(top, on=, below=, depth=3, part=)` | covers surfaces open to the sky (grass, snow) |
| `b.mirror(axis="x", at=10, part=)` | copies the `< at` side to the other side; `at=10.5` for an even width |
| `m = b.module()` then `b.stamp(m, x, y, z, facing="east", flip=False)` | reusable module |
| `b.sign(x, y, z, "oak_sign", ["line 1"], rotation=8)` | sign with text; on a wall: `"oak_wall_sign", facing="south"` |
| `b.container(x, y, z, "hopper", [("cactus", 41), ("stick", 1)], facing="west")` | filled container, one slot per item |
| `b.entity("villager", x, y, z)` | entity; pasted in creative only |
| `b.expect(name, changes, on=[...], off=[...])` | reaction required from a circuit, see `redstone.md` |
| `b.farm(rate=, criterion=, bottleneck=, source=, compared=[...], conditions=, status=)` | required data sheet of a farm |
| `b.tops()` | `{(x, z): y}` of the highest full block |
| `t = b.site(capture)` | anchors in the world: absolute coordinates; returns the terrain, read it with `t.get`, `t.tops()` |
| `b.protect(x0, y0, z0, x1, y1, z1)` | existing area where placing a block is an error |
| `b.move(dx, dy, dz)` | shifts everything |
| `b.bounds()`, `b.size()`, `b.materials()` | measures |
| `b.save(path, preview=True, materials=True)` | connects, audits, writes, reads back, renders the image |

The images show the textures of the Minecraft installed on this PC (version of the build, or the closest one). Without the game, in views where a block is under 6 pixels wide, and for chests, beds, signs, banners, heads, pistons, dispensers and fluids, blocks have a plain color: this is not a flaw of the build.

**Modules**: draw the piece as seen from the south, origin at the bottom left, wall at z = 0, outside at z > 0, inside at z < 0. `stamp(facing=...)` turns everything, block orientation included. Air placed explicitly (`m.set(x, y, 0, "air")`) pierces the receiving wall. Careful: on the north face, "to the right" goes west; on the east, north; on the west, south.

## Requirements: `b.spec(...)`
`kind` ("building", "organic", "pixelart", "model", "redstone", "farm", "duplication": the last three make circuit flaws block the delivery, see `redstone.md`), `size=(x, y, z)` of the whole file with `None` when free, `part_size={"walls": (21, None, 15)}` for a part (without the roof overhang), `tolerance`, `max_size`, `min_size`, `must_have={"*_door": 1, "sea_lantern|*froglight": 20}`, `forbid=["*_wool"]`, `only=[...]` for an imposed palette, `max_blocks`, `parts=[...]` required elements, `symmetric="x"` (and `symmetric_at`), `floating_ok=True`, `habitable=False` for a ruin, a facade or a decorative building: no check of the interior.

For a building, the audit walks through it like a player, from the ground outside: rooms out of reach, doors blocked or opening onto a drop, indoor cells without light, open sky above an indoor floor. Doors, gates and hatches above a ladder count as open.

## Materials
- `mix({"stone_bricks": 6, "andesite": 2}, scale=3, seed=1)`: irregular patches. Weights are approximate.
- `gradient([a, b, c], y0, y1, axis="y", dither=.6)`: each element may be a `mix`.
- `layers((0, "deepslate"), (8, "stone"))`: strata by height.
- Free material: `lambda x, y, z: "gray_concrete" if (x + z) % 4 else "stone"`.
- `variant("stone_bricks", "stairs")`, `nearest("#aa3344", n=5)`, `ramp("deepslate_tiles", "calcite", 5)`.
- `noise(x, y, z, scale, seed, octaves)` and `rand(x, y, z, seed)`: 0 to 1, stable.

## SDF shapes
`ellipsoid(center, r or (rx, ry, rz))`, `sphere`, `capsule(a, b, ra, rb)`, `box(lo, hi, round_=2)`, `torus(center, R, r, axis="y")`, `union(a, b, c, k=2)`.
Operators: `a | b`, `a & b`, `a - b`, `a.smooth(b, k)`, `a.rough(amp, scale, seed)`, `a.shell(t)`, `a.move(dx, dy, dz)`. `spline(points, step=.5)` returns the points of a smooth curve.

## kit
| Function | Notes |
|---|---|
| `roof(b, x0, z0, x1, z1, y, block, kind="gable", axis="x", pitch=1, overhang=1, trim=, gable=, ends="both", ridge=)` | rectangle = the walls; `y` = row above the walls; `kind`: gable, hip, shed; `pitch`: number or function; returns the height of the ridge; `ridge="block"` makes it full, needed to place an ornament on top |
| `cone(b, cx, cz, r, y, h, block, flare=1, tip=[...])` | roof of a round tower |
| `window(b, w, h, glass=, sill=, lintel=, shutters=, box=, recess=0)` | module; origin = bottom left corner of the opening |
| `door(b, "oak_door", double=False, frame=, step=)` | module |
| `arch(b, w, h, block, depth=1, kind="round")` | module; `kind="pointed"` for gothic |
| `balcony(b, w, d=2, floor=, rail=, support=)` | module |
| `column(b, x, y0, z, y1, block, base=)`, `cornice(b, x0, z0, x1, z1, y, block)` | structure |
| `chimney(b, x, y0, z, y1, block)`, `lamp_post(b, x, y, z, h=4, arm="east")` | details |
| `text(b, "OPEN", block, back=, vertical=False)` | module; 3×5 letters, A-Z 0-9 `- = + . : /` |
| `tree`, `terrain`, `blob_mask`, `scatter`, `path(b, [(x, z), ...], width, block)` | nature, see `organic.md` |

Everything marked "module" is placed with `b.stamp(module, x, y, z, facing)`.

## Tools: `python lb.py <command>`
`info f` · `render f [-o png] [-v iso-SE iso-SW iso-NW iso-NE night-SE south north east west top y=12 floor=5 cut=7] [--box x0 y0 z0 x1 y1 z1]` · `diff before after [--allowed area] [-o png]` · `blocks words... [--mc v]` · `color #hex` or `color block1 block2 -n 6` · `image` · `model` · `dirs` · `install f [--to folder]` · `versions name` · `restore name [n]` · `holo list` · `holo load f [--at x y z] [--rotate 90]` · `holo unload f` · `holo delete f` · `holo recover [n]` · `world where` · `world find blocks...` · `world capture f.json zone`

Every version from 1.20 to 26.4.1 has its exact registry. A more recent one uses the last known registry. Before 1.20, the list of blocks is not checked: stick to old blocks and say so.
