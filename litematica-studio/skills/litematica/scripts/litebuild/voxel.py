"""Image -> pixel art and 3D model (OBJ, STL, GLB) -> voxels, with perceptual colors (OKLab)."""
import base64
import json
import math
import os
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path

from .blocks import BLOCKS, DEFAULT_MC, dist2, oklab, solid_blocks
from .canvas import Build

DEFAULT_FAMILIES = ("concrete", "terracotta", "wool")


# --- images -------------------------------------------------------------------

class Image:
    """Linear RGBA pixels as a list; get(x, y) -> (r, g, b, a)."""

    def __init__(s, w, h, px):
        s.w, s.h, s.px = w, h, px

    def get(s, x, y):
        return s.px[y * s.w + x]

    def resize(s, w, h):
        """Area average in linear light: no moire, no darkened edges."""
        L = [(i / 255) ** 2.2 for i in range(256)]
        out = []
        for j in range(h):
            y0, y1 = j * s.h / h, (j + 1) * s.h / h
            for i in range(w):
                x0, x1 = i * s.w / w, (i + 1) * s.w / w
                r = g = b = a = t = 0.0
                for y in range(int(y0), min(s.h, math.ceil(y1))):
                    wy = min(y + 1, y1) - max(y, y0)
                    for x in range(int(x0), min(s.w, math.ceil(x1))):
                        k = wy * (min(x + 1, x1) - max(x, x0))
                        p = s.px[y * s.w + x]
                        q = k * p[3] / 255
                        r += L[p[0]] * q
                        g += L[p[1]] * q
                        b += L[p[2]] * q
                        a += q
                        t += k
                inv = lambda v: min(255, round(255 * (v / a) ** (1 / 2.2))) if a else 0
                out.append((inv(r), inv(g), inv(b), round(255 * a / t)))
        return Image(w, h, out)

    def crop_alpha(s):
        """Removes the transparent margins."""
        ys = [i // s.w for i, p in enumerate(s.px) if p[3] > 127]
        xs = [i % s.w for i, p in enumerate(s.px) if p[3] > 127]
        if not xs:
            return s
        x0, x1, y0, y1 = min(xs), max(xs) + 1, min(ys), max(ys) + 1
        return Image(x1 - x0, y1 - y0, [s.px[y * s.w + x] for y in range(y0, y1) for x in range(x0, x1)])


def _png(d):
    pos, idat, plte, trns, w = 8, b"", None, None, 0
    while pos < len(d):
        n, t = struct.unpack_from(">I4s", d, pos)
        c = d[pos + 8:pos + 8 + n]
        pos += 12 + n
        if t == b"IHDR":
            w, h, bd, ct, _, _, il = struct.unpack(">IIBBBBB", c)
            if il:
                raise ValueError("interlaced PNG")
        elif t == b"PLTE":
            plte = [tuple(c[i:i + 3]) for i in range(0, n, 3)]
        elif t == b"tRNS":
            trns = c
        elif t == b"IDAT":
            idat += c
    ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ct]
    raw, bpp, st = zlib.decompress(idat), max(1, ch * bd // 8), (w * ch * bd + 7) // 8
    prev, px, o = bytearray(st), [], 0
    clear = None                                # the only transparent color of an image without alpha channel
    if trns and ct in (0, 2):
        clear = tuple(q >> 8 if bd == 16 else q * 255 // ((1 << bd) - 1) for q in struct.unpack(f">{ch}H", trns[:2 * ch]))
    for _ in range(h):
        f, ln = raw[o], bytearray(raw[o + 1:o + 1 + st])
        o += st + 1
        for i in range(st):
            a, b = ln[i - bpp] if i >= bpp else 0, prev[i]
            if f == 1:
                ln[i] = (ln[i] + a) & 255
            elif f == 2:
                ln[i] = (ln[i] + b) & 255
            elif f == 3:
                ln[i] = (ln[i] + (a + b) // 2) & 255
            elif f == 4:
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                ln[i] = (ln[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        prev = ln
        if bd == 8:
            v = ln
        elif bd == 16:
            v = ln[::2]
        else:
            v = [(ln[i * bd // 8] >> (8 - bd - i * bd % 8)) & ((1 << bd) - 1) for i in range(w)]
            if ct == 0:
                v = [q * 255 // ((1 << bd) - 1) for q in v]
        for x in range(w):
            q = v[x * ch:x * ch + ch]
            if ct == 3:
                px.append(plte[q[0]] + ((trns[q[0]] if trns and q[0] < len(trns) else 255),))
            elif ct == 0:
                px.append((q[0], q[0], q[0], 0 if (q[0],) == clear else 255))
            elif ct == 4:
                px.append((q[0], q[0], q[0], q[1]))
            else:
                px.append(tuple(q) if ct == 6 else (*q, 0 if tuple(q) == clear else 255))
    return Image(w, h, px)


def load_image(src):
    """Path or bytes. PNG is read natively; JPG/WebP/GIF through Pillow, otherwise through Windows."""
    data = src if isinstance(src, (bytes, bytearray)) else Path(src).read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        try:
            return _png(bytes(data))
        except (ValueError, KeyError):
            pass
    try:
        import io
        from PIL import Image as P
        im = P.open(io.BytesIO(data)).convert("RGBA")
        im.thumbnail((1024, 1024))
        raw = im.tobytes()
        return Image(im.width, im.height, [tuple(raw[i:i + 4]) for i in range(0, len(raw), 4)])
    except ImportError:
        if os.name != "nt":
            raise ValueError("Format not readable without Pillow: convert to PNG, or `pip install pillow`.")
    with tempfile.TemporaryDirectory() as t:
        a, b = Path(t) / "in.img", Path(t) / "out.png"
        a.write_bytes(data)
        cmd = ("Add-Type -AssemblyName System.Drawing; $i=[Drawing.Image]::FromFile($env:LB_IN); $k=[Math]::Min(1,1024/[Math]::Max($i.Width,$i.Height)); "
               "$b=New-Object Drawing.Bitmap($i,[int]($i.Width*$k),[int]($i.Height*$k)); $b.Save($env:LB_OUT,[Drawing.Imaging.ImageFormat]::Png); $b.Dispose(); $i.Dispose()")
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd], env={**os.environ, "LB_IN": str(a), "LB_OUT": str(b)}, capture_output=True, text=True, timeout=60)
        if not b.exists():
            raise ValueError("Windows cannot read this image: convert it to PNG. " + r.stderr[-200:])
        return _png(b.read_bytes())


# --- color matching --------------------------------------------------------------

class Matcher:
    """Color -> block. families: see blocks.FAMILIES, or an explicit list of names/patterns."""

    def __init__(s, families=DEFAULT_FAMILIES, mc=DEFAULT_MC, face="side"):
        names = solid_blocks(list(families), mc)
        if not names:
            raise ValueError(f"Empty palette: {families}")
        i = 0 if face == "up" else 1
        s.pal = [(n, oklab(BLOCKS[n]["c"][i])) for n in names]
        s.rgb = {n: BLOCKS[n]["c"][i] for n in names}
        s.memo = {}

    def lab(s, q):
        k = (round(q[0] * 256), round(q[1] * 512), round(q[2] * 512))
        r = s.memo.get(k)
        if r is None:
            r = s.memo[k] = min(s.pal, key=lambda e: dist2(q, e[1]))
        return r

    def __call__(s, rgb):
        return s.lab(oklab(rgb))[0]


def pixel_art(src, width=None, height=None, name="Pixel art", orient="wall", families=DEFAULT_FAMILIES, dither=0.0, colors=None, background=None, mc=DEFAULT_MC, crop=True):
    """Image -> wall (orient="wall", facing south) or floor (orient="floor", north at the top).

    dither: 0 for logos, sprites and drawings; 0.5 to 0.8 for photos and gradients.
    colors: maximum number of different blocks (the least useful are removed).
    background: filler block for transparent areas, otherwise empty."""
    im = src if isinstance(src, Image) else load_image(src)
    if crop:
        im = im.crop_alpha()
    if not width and not height:
        width = min(96, im.w)
    width = width or max(1, round(height * im.w / im.h))
    height = height or max(1, round(width * im.h / im.w))
    if (im.w, im.h) != (width, height):
        im = im.resize(width, height)
    m = Matcher(families, mc, "up" if orient == "floor" else "side")
    if colors:
        from collections import Counter
        use = Counter(m(p[:3]) for p in im.px if p[3] > 127)
        while len(use) > colors:                    # removes the block whose absence costs the least
            labs = {n: l for n, l in m.pal if n in use}
            cost = lambda n: use[n] * min(dist2(labs[n], labs[o]) for o in use if o != n)
            m.pal = [(n, labs[n]) for n in use if n != min(use, key=cost)]
            m.memo = {}
            use = Counter(m(p[:3]) for p in im.px if p[3] > 127)
    lab = [list(oklab(p[:3])) if p[3] > 127 else None for p in im.px]
    b = Build(name, mc)
    for y in range(height):
        rng = range(width) if y % 2 == 0 else range(width - 1, -1, -1)
        d = 1 if y % 2 == 0 else -1
        for x in rng:
            q = lab[y * width + x]
            blk = background
            if q is not None:
                blk, c = m.lab(q)
                if dither:
                    e = [(a - o) * dither for a, o in zip(q, c)]
                    for dx, dy, k in ((d, 0, 7 / 16), (-d, 1, 3 / 16), (0, 1, 5 / 16), (d, 1, 1 / 16)):
                        if 0 <= x + dx < width and y + dy < height and lab[(y + dy) * width + x + dx]:
                            t = lab[(y + dy) * width + x + dx]
                            for i in range(3):
                                t[i] += e[i] * k
            if blk:
                b.set(x, 0, y, blk) if orient == "floor" else b.set(x, height - 1 - y, 0, blk)
    b.checks = {"kind": "pixelart", "size": (width, 1, height) if orient == "floor" and not any(p is None for p in lab) else None}
    return b


# --- 3D models ------------------------------------------------------------------------

class Mesh:
    """Triangles: [(p0, p1, p2, uv or None, material)]; material = (rgb, Image or None)."""

    def __init__(s, tris, up="y"):
        s.tris, s.up = tris, up


def _obj(path):
    V, T, tris, mats, cur = [], [], [], {}, ((200, 200, 200), None)
    for line in Path(path).read_text("utf-8", "replace").splitlines():
        a = line.split()
        if not a:
            continue
        if a[0] == "v":
            V.append(tuple(map(float, a[1:4])))
        elif a[0] == "vt":
            T.append((float(a[1]), 1 - float(a[2])))
        elif a[0] == "mtllib":
            f = Path(path).parent / line.split(None, 1)[1].strip()
            if f.exists():
                n = None
                for l in f.read_text("utf-8", "replace").splitlines():
                    q = l.split()
                    if not q:
                        continue
                    if q[0] == "newmtl":
                        n = l.split(None, 1)[1].strip()
                        mats[n] = ((200, 200, 200), None)
                    elif q[0] == "Kd" and n:
                        mats[n] = (tuple(min(255, round(255 * float(v) ** (1 / 2.2))) for v in q[1:4]), mats[n][1])
                    elif q[0] == "map_Kd" and n and (f.parent / q[-1]).exists():
                        mats[n] = (mats[n][0], load_image(f.parent / q[-1]))
        elif a[0] == "usemtl":
            cur = mats.get(line.split(None, 1)[1].strip(), cur)
        elif a[0] == "f":
            ix = []
            for w in a[1:]:
                p = w.split("/")
                i = int(p[0])
                t = int(p[1]) if len(p) > 1 and p[1] else None
                ix.append((V[i - 1 if i > 0 else i], T[t - 1 if t > 0 else t] if t else None))
            for i in range(1, len(ix) - 1):
                t = (ix[0], ix[i], ix[i + 1])
                tris.append((*(p for p, _ in t), [u for _, u in t] if all(u for _, u in t) else None, cur))
    return Mesh(tris)


def _stl(path):
    d = Path(path).read_bytes()
    g = ((190, 190, 190), None)
    n = struct.unpack_from("<I", d, 80)[0] if len(d) > 84 else 0
    if len(d) == 84 + 50 * n and n:
        tris = []
        for i in range(n):
            v = struct.unpack_from("<9f", d, 84 + 50 * i + 12)
            tris.append((v[:3], v[3:6], v[6:9], None, g))
    else:
        v = [tuple(map(float, l.split()[1:4])) for l in d.decode("utf-8", "replace").splitlines() if l.strip().startswith("vertex")]
        tris = [(v[i], v[i + 1], v[i + 2], None, g) for i in range(0, len(v) - 2, 3)]
    return Mesh(tris, "z")


def _glb(path):
    d = Path(path).read_bytes()
    if d[:4] == b"glTF":
        n = struct.unpack_from("<I", d, 12)[0]
        js, binary = json.loads(d[20:20 + n]), d[28 + n:]
    else:
        js, binary = json.loads(d), b""

    def buf(i):
        u = js["buffers"][i].get("uri")
        return binary if not u else base64.b64decode(u.split(",", 1)[1]) if u.startswith("data:") else (Path(path).parent / u).read_bytes()

    def view(i):
        v = js["bufferViews"][i]
        o = v.get("byteOffset", 0)
        return buf(v["buffer"])[o:o + v["byteLength"]], v.get("byteStride")

    def acc(i):
        a = js["accessors"][i]
        raw, st = view(a["bufferView"])
        f, k = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}[a["componentType"]]
        n = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        o, st = a.get("byteOffset", 0), st or k * n
        return [struct.unpack_from(f"<{n}{f}", raw, o + st * j) for j in range(a["count"])]

    texs = {}

    def mat(i):
        m = (js.get("materials", [])[i] if i is not None else {}).get("pbrMetallicRoughness", {})
        c = m.get("baseColorFactor", [1, 1, 1, 1])
        t = m.get("baseColorTexture", {}).get("index")
        if t is not None and t not in texs:
            im = js["images"][js["textures"][t]["source"]]
            texs[t] = load_image(view(im["bufferView"])[0] if "bufferView" in im else base64.b64decode(im["uri"].split(",", 1)[1]) if im["uri"].startswith("data:") else Path(path).parent / im["uri"])
        return (tuple(min(255, round(255 * max(0, v) ** (1 / 2.2))) for v in c[:3]), texs.get(t))

    mul = lambda a, b: [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]
    tris = []

    def node(i, M):
        n = js["nodes"][i]
        if "matrix" in n:
            m = n["matrix"]
            L = [[m[c * 4 + r] for c in range(4)] for r in range(4)]
        else:
            x, y, z, w = n.get("rotation", (0, 0, 0, 1))
            sc, t = n.get("scale", (1, 1, 1)), n.get("translation", (0, 0, 0))
            R = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
            L = [[R[r][c] * sc[c] for c in range(3)] + [t[r]] for r in range(3)] + [[0, 0, 0, 1]]
        M = mul(M, L)
        if "mesh" in n:
            for p in js["meshes"][n["mesh"]]["primitives"]:
                if p.get("mode", 4) != 4:
                    continue
                P = [tuple(sum(M[r][c] * (*v, 1)[c] for c in range(4)) for r in range(3)) for v in acc(p["attributes"]["POSITION"])]
                U = acc(p["attributes"]["TEXCOORD_0"]) if "TEXCOORD_0" in p["attributes"] else None
                I = [v[0] for v in acc(p["indices"])] if "indices" in p else range(len(P))
                m = mat(p.get("material"))
                for a, b, c in zip(I[::3], I[1::3], I[2::3]):
                    tris.append((P[a], P[b], P[c], [U[a], U[b], U[c]] if U else None, m))
        for ch in n.get("children", []):
            node(ch, M)

    E = [[float(i == j) for j in range(4)] for i in range(4)]
    for r in js["scenes"][js.get("scene", 0)]["nodes"]:
        node(r, E)
    return Mesh(tris)


def load_mesh(path):
    ext = Path(path).suffix.lower()
    if ext not in (".obj", ".stl", ".glb", ".gltf"):
        raise ValueError(f"Unsupported 3D format: {ext}. Use OBJ, STL, GLB or glTF.")
    m = {".obj": _obj, ".stl": _stl}.get(ext, _glb)(path)
    if not m.tris:
        raise ValueError("No triangle in this model.")
    return m


def voxelize(mesh, height=48, name="3D model", families=DEFAULT_FAMILIES, up=None, turn=0, solid=False, block=None, mc=DEFAULT_MC):
    """Mesh -> blocks. height: final height. up: vertical axis of the model (y or z). turn: quarter turns.
    solid fills the inside (useful to carve it afterwards). block: single material instead of the colors."""
    if not isinstance(mesh, Mesh):
        mesh = load_mesh(mesh)
    up = up or mesh.up

    def conv(p):
        x, y, z = p if up == "y" else (p[0], p[2], -p[1])
        for _ in range(turn % 4):
            x, z = -z, x
        return x, y, z
    T = [([conv(p) for p in t[:3]], t[3], t[4]) for t in mesh.tris]
    lo = [min(p[i] for t in T for p in t[0]) for i in range(3)]
    hi = [max(p[i] for t in T for p in t[0]) for i in range(3)]
    k = (height - .02) / max(1e-9, hi[1] - lo[1])
    vox = {}
    for ps, uv, (rgb, tex) in T:
        a, b, c = ([(p[i] - lo[i]) * k for i in range(3)] for p in ps)
        n = max(1, math.ceil(max(math.dist(a, b), math.dist(b, c), math.dist(a, c)) / .45))
        for i in range(n + 1):
            for j in range(n + 1 - i):
                u, v = i / n, j / n
                w = 1 - u - v
                q = tuple(int(w * a[d] + u * b[d] + v * c[d]) for d in range(3))
                col = rgb
                if tex and uv:
                    s, t = (w * uv[0][d] + u * uv[1][d] + v * uv[2][d] for d in (0, 1))
                    px = tex.get(int(s % 1 * tex.w) % tex.w, int(t % 1 * tex.h) % tex.h)
                    if px[3] < 100:
                        continue
                    col = tuple(x * y // 255 for x, y in zip(px, rgb))
                e = vox.setdefault(q, {}).setdefault((rgb, id(tex)), [0, 0, 0, 0])
                for d in range(3):
                    e[d] += col[d]
                e[3] += 1
    m = None if block else Matcher(families, mc)
    b = Build(name, mc)
    b.checks = {"kind": "model"}
    for p, by in vox.items():
        e = max(by.values(), key=lambda v: v[3])          # dominant material: no muddy mix at the joints
        b.set(*p, block or m(tuple(v / e[3] for v in e[:3])))
    if solid:
        size = [int((hi[i] - lo[i]) * k) + 1 for i in range(3)]
        out, st = {(-1, -1, -1)}, [(-1, -1, -1)]
        while st:
            x, y, z = st.pop()
            for q in ((x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z), (x, y, z + 1), (x, y, z - 1)):
                if q not in out and q not in vox and all(-1 <= q[i] <= size[i] for i in range(3)):
                    out.add(q)
                    st.append(q)
        core = block if isinstance(block, str) else "stone"
        for x in range(size[0]):
            for y in range(size[1]):
                for z in range(size[2]):
                    if (x, y, z) not in out and (x, y, z) not in vox:
                        b.set(x, y, z, core)
    return b
