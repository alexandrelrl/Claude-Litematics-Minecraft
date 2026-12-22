# Organic shapes: creatures, statues, trees, terrain

## Method: skeleton, flesh, skin, details
1. **Skeleton**: about ten 3D points, placed along a line of action (S or C curve). A straight, symmetrical creature looks dead: turn the head, shift the hips, vary the limbs.
2. **Flesh**: blended SDFs. `capsule(a, b, r1, r2)` for the limbs, `ellipsoid` for the masses, `union(..., k=2)` to smooth the joints. `b.tube(points, radius)` for tail, neck, tentacle, root.
3. **Skin**: material chosen by the position **relative to the body** (dark back, light belly), rings or spots of 3 to 6 blocks, no fine noise.
4. **Details**: eyes, teeth, claws, horns, crest. They carry the expression; give them a strong contrast.

`examples/dragon_island.py` shows all of this: body along a `spline`, head in a local frame, fan-shaped wings with a scalloped edge, legs resting on the real ground.

```python
from litebuild import Build, capsule, ellipsoid, union, mix
body = union(ellipsoid((0, 10, 0), (6, 5, 8)), capsule((0, 12, 6), (0, 20, 11), 3, 2), k=3)
b.sdf(body, mix({"stone": 4, "andesite": 2}, 3))
b.sdf(body - ellipsoid((0, 10, 0), (4, 3, 6)), "stone")   # a - b carves; a & b keeps the intersection
```

## Scale
- A readable head needs at least 7 blocks of width; an eye, 1 to 2 blocks and a brow ridge. Below this size, exaggerate the head, hands and accessories.
- Minimum width: arm 3, leg 4, neck 3. Hands: one block per finger is only possible above a height of 40.
- Human statue: height = 7 to 8 heads. Landmarks from the ground: knee 27 %, pelvis 52 %, shoulders 82 %.
- Set up the local frame (forward, up, side) and place each element in it: the head then turns as one piece.

## Checking
Render the **four** angles (`-v iso-SE iso-SW iso-NW iso-NE`): an organic shape readable from one side only is a failure. Look at the silhouette, then at the face from the front (`south` if the head looks south). Pass `kind="organic"` in `b.spec` to turn off the warnings specific to buildings.

## Trees
- `kit.tree(b, x, y, z, kind, h, seed=..., spread=...)`: `oak`, `birch`, `spruce`, `dark_oak`, `cherry`, `jungle`, `acacia`, `willow`, `dead`. Above a height of 14, the trunk thickens and grows roots.
- Monumental tree: trunk as a `union` of twisted capsules, main branches with `b.tube` and a decreasing radius, foliage in several masses **separated** by empty space. A single ball looks like a lollipop.
- Mixing two similar foliages (`mix({"oak_leaves": 4, "azalea_leaves": 1}, 3)`) gives volume.

## Terrain
- `kit.terrain(b, x0, z0, x1, z1, y, height=, scale=, mask=, flat=, bottom=)` returns `{(x, z): height}` to place trees and paths at the right level. `scale` should be 2 to 4 times `height` for hills, 1 time for cliffs.
- `mask=kit.blob_mask(cx, cz, rx, rz)`: natural outline. `flat=[(x0, z0, x1, z1, y)]`: smoothly blended flat area under a building.
- Cliffs and rocks: `ellipsoid(...).rough(amp=2, scale=6)`, in strata `layers((0, "deepslate"), (8, "tuff"), (14, "stone"))`.
- Floating island: underside deep in the center and jagged, at least as high as half of the width.
- Finish with `kit.scatter(b, {"short_grass": 8, "fern": 2, "poppy": 1}, .3)`. Do not go beyond two species of flowers.
