# Pixel art and 3D models

## Image to blocks
```
python lb.py image logo.png logo.litematic --width 64
python lb.py image photo.jpg photo.litematic --width 128 --dither 0.6 --families concrete terracotta wool planks stone
```
or `pixel_art(src, width=, height=, orient=, families=, dither=, colors=, background=)`, which returns a `Build` to complete (frame, support, lighting).

The source image is never overwritten: here the preview is named `logo_preview.png`.

**Choose according to the image**
| Image | Settings |
|---|---|
| Sprite, existing pixel art | `width` = original width in pixels, one block per pixel, no `dither` |
| Logo, drawing, flat colors | 48 to 96 wide, `dither=0`, `colors=6` to `12` |
| Photo, portrait, landscape | 96 to 160 wide, `dither=0.5` to `0.7`, wide palette |

- Enlarged sprite (each original pixel is worth several): find the original size and pass that width, otherwise the edges smear.
- Families: `concrete`, `wool`, `terracotta`, `planks`, `stone`, `powder`, or precise names and patterns. `concrete` alone gives bold colors; add `terracotta` for skin and muted tones. `powder` falls without support.
- `orient="floor"` lays it flat (north at the top). `"wall"` makes a wall seen from the south. Transparent areas stay empty, unless `background` is given.
- Colors are compared in OKLab, hue first. Look at the rendered image: if a key color drifts (skin, brand logo), restrict `families` or correct with `b.replace("pink_wool", "pink_concrete")`.
- World height: a wall gets too high quickly. From sea level to the build limit, there are about 250 blocks.

## 3D model to blocks
```
python lb.py model statue.glb statue.litematic --height 60
python lb.py model part.stl part.litematic --height 40 --block stone
```
or `voxelize(src, height=, families=, up=, turn=, solid=, block=)`.

- OBJ (with MTL and textures), STL, GLB and glTF. FBX or BLEND: ask for a GLB export.
- `height` drives everything: try 40, look, then go up until the important details are at least 2 blocks.
- Model lying down: `--up z` (or `y`). Orientation: `--turn 1` to `3`.
- STL has no color: use `--block`, or repaint afterwards by height or by area with `b.replace(..., box=...)`.
- The result is a shell. `--solid` fills it, to cut it afterwards.
- A converted model looks raw. Rework by hand what matters: eyes, edges, base, and a mixed material (`mix`) instead of a flat color.

An image given as **inspiration** for a building is not pixel art: read it (proportions, bays, materials) and build with `composition.md`.
