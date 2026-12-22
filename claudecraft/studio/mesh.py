"""Rewrites a 3D file (OBJ, STL, GLB, glTF) as plain triangles, for the mod to draw.

Usage: python -I -B mesh.py MODEL OUTPUT
Big-endian: number of textures, then for each its size and the original picture file; number of triangles, then for each
9 floats (corners, y up), 6 floats (texture coordinates, 0 to 1), the texture (-1 = none) and the RGB color.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
from litebuild import voxel  # noqa: E402

MAX_TRIANGLES = 1_000_000


class Picture:
    """The mod decodes the textures itself: much faster than in Python."""

    def __init__(self, src):
        self.data = bytes(src) if isinstance(src, (bytes, bytearray)) else Path(src).read_bytes()


def main(source, output):
    voxel.load_image = Picture
    mesh = voxel.load_mesh(source)
    if len(mesh.tris) > MAX_TRIANGLES:
        raise ValueError(f"This model has {len(mesh.tris)} triangles; the maximum is {MAX_TRIANGLES}. Simplify it first.")
    ids, pictures, rows = {}, [], bytearray()
    pack = struct.Struct(">15fiI").pack
    for a, b, c, uv, (rgb, picture) in mesh.tris:
        if picture is not None and id(picture) not in ids:
            ids[id(picture)] = len(pictures)
            pictures.append(picture)
        if mesh.up == "z":
            a, b, c = ((p[0], p[2], -p[1]) for p in (a, b, c))
        flat = [v for t in uv for v in t[:2]] if uv else [0.0] * 6
        rows += pack(*a, *b, *c, *flat, ids[id(picture)] if picture is not None and uv else -1, rgb[0] << 16 | rgb[1] << 8 | rgb[2])
    with open(output, "wb") as f:
        f.write(struct.pack(">i", len(pictures)))
        for p in pictures:
            f.write(struct.pack(">i", len(p.data)) + p.data)
        f.write(struct.pack(">i", len(mesh.tris)) + rows)
    print(len(mesh.tris))


if __name__ == "__main__":
    try:
        main(*sys.argv[1:3])
    except Exception as e:
        print(f"{e}" or type(e).__name__)
        sys.exit(1)
