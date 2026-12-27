"""PNG rendering without dependency: isometric views, elevations, plans, sections, night.
This is what lets Claude SEE the build before delivering it."""
import math
import struct
import zlib
from collections import deque
from pathlib import Path

from .blocks import AIR, light
from .geometry import rand
from .textures import TO_UV, pack

SKY = (206, 222, 238)
NIGHT = (16, 18, 34)
SIGNATURE = b"Software\0litebuild"       # marks our PNGs: only those may be replaced without asking
_FONT = {c: v for c, v in zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-=+.:/x ", (
    0b010101111101101, 0b110101110101110, 0b011100100100011, 0b110101101101110, 0b111100110100111, 0b111100110100100, 0b011100101101011, 0b101101111101101,
    0b111010010010111, 0b001001001101010, 0b101101110101101, 0b100100100100111, 0b101111111101101, 0b110101101101101, 0b010101101101010, 0b110101110100100,
    0b010101101111011, 0b110101110101101, 0b011100010001110, 0b111010010010010, 0b101101101101111, 0b101101101101010, 0b101101111111101, 0b101101010101101,
    0b101101010010010, 0b111001010100111, 0b111101101101111, 0b010110010010111, 0b111001111100111, 0b111001011001111, 0b101101111001001, 0b111100111001111,
    0b111100111101111, 0b111001010010010, 0b111101111101111, 0b111101111001111, 0b000000111000000, 0b000111000111000, 0b000010111010000, 0b000000000000010,
    0b000010000010000, 0b001001010100100, 0b000101010101000, 0))}


class Img:
    """Image in three planes: filling or blending a row stays a byte operation."""

    def __init__(s, w, h, bg):
        s.w, s.h = w, h
        s.c = [bytearray([v]) * (w * h) for v in bg]

    def row(s, y, x0, x1, col, alpha=None):
        if 0 <= y < s.h:
            a, b = y * s.w + max(0, x0), y * s.w + min(s.w, x1)
            if b > a:
                for ch, v in zip(s.c, col):
                    ch[a:b] = bytes((v,)) * (b - a) if alpha is None else ch[a:b].translate(_blend(v, alpha))

    def texels(s, y, x0, idx, paint):
        """A row of a textured face. idx: texel number of each pixel."""
        if 0 <= y < s.h:
            a, b = max(0, x0), min(s.w, x0 + len(idx))
            if b <= a:
                return
            idx, o = idx[a - x0:b - x0], y * s.w + a
            if paint.solid:
                for ch, t in zip(s.c, paint.tables):
                    ch[o:o + b - a] = idx.translate(t)
            else:
                for i, q in enumerate(idx, o):
                    k = paint.alpha[q]
                    if k:
                        for ch, t in zip(s.c, paint.tables):
                            ch[i] = t[q] if k == 255 else (ch[i] * (255 - k) + t[q] * k) // 255

    def rect(s, x0, y0, x1, y1, col, alpha=None):
        for y in range(y0, y1):
            s.row(y, x0, x1, col, alpha)

    def text(s, x, y, t, col=(30, 30, 40), k=2):
        for ch in t.upper().replace("É", "E").replace("È", "E").replace("×", "x"):
            g = _FONT.get(ch, 0)
            for i in range(15):
                if g >> (14 - i) & 1:
                    s.rect(x + i % 3 * k, y + i // 3 * k, x + i % 3 * k + k, y + i // 3 * k + k, col)
            x += 4 * k

    def paste(s, o, x, y):
        for j in range(max(0, -y), min(o.h, s.h - y)):
            for a, b in zip(s.c, o.c):
                a[(y + j) * s.w + x:(y + j) * s.w + x + o.w] = b[j * o.w:(j + 1) * o.w]

    def png(s, path):
        raw = bytearray(3 * s.w * s.h)
        for i in range(3):
            raw[i::3] = s.c[i]
        rows = b"".join(b"\0" + raw[y * s.w * 3:(y + 1) * s.w * 3] for y in range(s.h))
        ck = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
        Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + ck(b"IHDR", struct.pack(">IIBBBBB", s.w, s.h, 8, 2, 0, 0, 0)) + ck(b"tEXt", SIGNATURE) + ck(b"IDAT", zlib.compress(rows, 6)) + ck(b"IEND", b""))


_BL = {}


def _blend(v, a):
    k = (v, a)
    if k not in _BL:
        _BL[k] = bytes(round(o * (1 - a) + v * a) for o in range(256))
    return _BL[k]


def _shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


class _Paint:
    """A tile at a given size and brightness, ready for Img.texels."""

    def __init__(s, texels, k):
        pad = bytes(256 - len(texels))
        s.tables = [bytes(min(255, int(t[i] * k)) for t in texels) + pad for i in range(3)]
        s.alpha = [t[3] for t in texels]
        s.solid = min(s.alpha) == 255


class Skin:
    """What the faces look like: the textures of the game when it is installed, plain colors otherwise."""

    def __init__(s, b, px):
        s.pack = pack(b.mc) if px >= 6 else None         # smaller blocks: the texture would only be noise
        s.n = 16 if px >= 12 else 8                      # texels per side
        s.small, s.paints = {}, {}

    def _shrink(s, tile):
        if s.n == 16:
            return tile
        out = []
        for j in range(0, 16, 2):
            for i in range(0, 16, 2):
                q = [tile[(j + v) * 16 + i + u] for v in (0, 1) for u in (0, 1)]
                w = sum(p[3] for p in q)
                out.append(tuple(sum(p[c] * p[3] for p in q) // w for c in range(3)) + (w // 4,) if w else (0, 0, 0, 0))
        return out

    def _texels(s, st, side):
        plain, glass = tuple(st.color(side)), 120 if st.e.get("a") or st.type == "transparent" or "glass" in st.name else 0
        if side == "cross":
            t = s.pack.cross(st)
            return t and s._shrink(t)
        t = s.pack.tile(st, side)
        if t is None:
            return None
        if "leaves" in st.type:                          # the holes show the darkness of the foliage
            hole = (*(int(c * .55) for c in plain), 255)
        else:
            hole = (*plain, glass)                       # a pane must be seen
        return s._shrink([(*plain, glass or 255) if c is None else hole if c[3] < 20 else c if glass else (*c[:3], 255) for c in t])

    def paint(s, st, side, k):
        """None: use the plain color."""
        if s.pack is None:
            return None
        q = (st, side)
        if q not in s.small:
            s.small[q] = s._texels(st, side)
        if s.small[q] is None:
            return None
        k = round(k * 24)
        p = s.paints.get((st, side, k))
        if p is None:
            p = s.paints[(st, side, k)] = _Paint(s.small[q], k / 24)
        return p


def light_map(b, limit=400000):
    """Light level of the empty cells, spread from the sources."""
    lv, q = {}, deque()
    for p, st in b.blocks.items():
        n = st.lum
        if n:
            lv[p] = n
            q.append(p)
    get = b.blocks.get
    while q and len(lv) < limit:
        p = q.popleft()
        n = lv[p] - 1
        if n <= 0:
            continue
        x, y, z = p
        for r in ((x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z), (x, y, z + 1), (x, y, z - 1)):
            if lv.get(r, 0) < n and not get(r, AIR).opaque:
                lv[r] = n
                q.append(r)
    return lv


def _spans(poly):
    """Rows (dy, x0, x1) of a convex polygon in pixels."""
    ys = [p[1] for p in poly]
    out = []
    for y in range(math.floor(min(ys)), math.ceil(max(ys))):
        xs = []
        for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
            c = y + .5
            if y0 != y1 and min(y0, y1) <= c < max(y0, y1):
                xs.append(x0 + (x1 - x0) * (c - y0) / (y1 - y0))
        if len(xs) >= 2:
            a, e = round(min(xs)), round(max(xs))
            out.append((y, a, max(a + 1, e)))
    return out


def iso(b, view="SE", px=None, night=False, box=None, max_px=1100, highlight=None, lights=None):
    """Isometric view. view = corner we look from (SE, SW, NW, NE). box cuts the scene."""
    k = {"SE": 0, "SW": 1, "NW": 2, "NE": 3}[view]
    # camera frame: u and v grow towards the viewer
    T = [lambda x, z: (x, z), lambda x, z: (z, -x), lambda x, z: (-x, -z), lambda x, z: (-z, x)][k]
    U = {0: (1, 0), 1: (0, 1), 2: (-1, 0), 3: (0, -1)}[k]
    V = {0: (0, 1), 1: (-1, 0), 2: (0, -1), 3: (1, 0)}[k]
    name = {(1, 0): "east", (0, 1): "south", (-1, 0): "west", (0, -1): "north"}
    fu, fv = name[U], name[V]
    bl = b.blocks if box is None else {p: s for p, s in b.blocks.items() if all(box[i] <= p[i] <= box[i + 3] for i in range(3))}
    get = bl.get
    vis = []
    for (x, y, z), st in (b.shell() if box is None else bl).items():
        if st.type == "air":
            continue
        eu, ev, et = (x + U[0], y, z + U[1]), (x + V[0], y, z + V[1]), (x, y + 1, z)
        nu, nv, nt = get(eu, AIR), get(ev, AIR), get(et, AIR)
        hid = lambda n: n.opaque or (n is st and st.cube and not st.opaque and "leaves" not in st.type)
        f = (not hid(nu) or not st.cube, not hid(nv) or not st.cube, not hid(nt) or not st.cube)
        if (nu.opaque and nv.opaque and nt.opaque) or not any(f):
            continue
        u, v = T(x, z)
        vis.append((u + v + y, u, v, y, x, z, st, f))
    if not vis:
        return Img(40, 40, SKY)
    vis.sort(key=lambda t: t[0])
    a0, a1 = min(t[1] - t[2] for t in vis) - 1, max(t[1] - t[2] for t in vis) + 1
    flat_ = {(t[1] + t[2], t[3]) for t in vis}

    def ex(s_):
        h_ = round(s_ * 1.2)
        return (a1 - a0) * s_, max((d + 2) * s_ // 2 - y * h_ for d, y in flat_) - min(d * s_ // 2 - (y + 1) * h_ for d, y in flat_)
    if px is None:
        px = 16
        while px > 2 and max(ex(px)) > max_px:
            px -= 2
    H = round(px * 1.2)
    w, h = ex(px)
    m = 8
    ox = m - a0 * px
    oy = m - min(d * px // 2 - (y + 1) * H for d, y in flat_)
    img = Img(int(w) + 2 * m, int(h) + 2 * m, NIGHT if night else SKY)
    skin = Skin(b, px if highlight is None else 0)
    N = skin.n
    P = lambda u, y, v: ((u - v) * px, (u + v) * px / 2 - y * H)
    lv = (lights if lights is not None else light_map(b)) if night else None
    cache = {}
    rot = [lambda q: q, lambda q: (q[2], q[1], 16 - q[3], q[5], q[4], 16 - q[0]), lambda q: (16 - q[3], q[1], 16 - q[5], 16 - q[0], q[4], 16 - q[2]),
           lambda q: (16 - q[5], q[1], q[0], 16 - q[2], q[4], q[3])][k]

    def geo(q):
        g = cache.get(tuple(q))
        if g is None:
            r = [v / 16 for v in rot(q)]
            if len(q) == 7:
                r[0], r[2], r[3], r[5] = .5 + (r[0] - .5) * .55, .5 + (r[2] - .5) * .55, .5 + (r[3] - .5) * .55, .5 + (r[5] - .5) * .55
            a, y0, c, d, y1, e = r[:6]
            in_x = [lambda u, v: u, lambda u, v: 1 - v, lambda u, v: 1 - u, lambda u, v: v][k]
            in_z = [lambda u, v: v, lambda u, v: u, lambda u, v: 1 - v, lambda u, v: 1 - u][k]

            def tex(spans, face, at):
                """Texel under each pixel of a face, found from its place in the block."""
                out, uv = [], TO_UV[face]
                for dy, x0, x1 in spans:
                    row = bytearray()
                    for sx in range(x0, x1):
                        u, y, v = at(sx + .5, dy + .5)
                        u, y, v = min(d, max(a, u)), min(y1, max(y0, y)), min(e, max(c, v))
                        i, j = uv(16 * in_x(u, v), 16 * y, 16 * in_z(u, v))
                        row.append(min(N - 1, max(0, int(j * N / 16))) * N + min(N - 1, max(0, int(i * N / 16))))
                    out.append((dy, x0, bytes(row)))
                return out
            sp = (_spans([P(d, y0, c), P(d, y1, c), P(d, y1, e), P(d, y0, e)]), _spans([P(a, y0, e), P(a, y1, e), P(d, y1, e), P(d, y0, e)]),
                  _spans([P(a, y1, c), P(d, y1, c), P(d, y1, e), P(a, y1, e)]))
            tx = skin.pack and (tex(sp[0], fu, lambda X, Y: (d, ((2 * d - X / px) * px / 2 - Y) / H, d - X / px)),
                                tex(sp[1], fv, lambda X, Y: (e + X / px, ((2 * e + X / px) * px / 2 - Y) / H, e)),
                                tex(sp[2], "up", lambda X, Y: ((Y + y1 * H) / px + X / px / 2, y1, (Y + y1 * H) / px - X / px / 2)))
            g = cache[tuple(q)] = (a + c + y0, *sp, d == 1, e == 1, y1 == 1, tx)
        return g

    def sun(x, y, z):
        """Cast shadow: the sun comes from the left, high up."""
        for i in range(1, 15):
            j = i * 2 // 3
            if get((x + V[0] * j - U[0] * (i // 3), y + i, z + V[1] * j - U[1] * (i // 3)), AIR).opaque:
                return .72
        return 1.0

    for _, u, v, y, x, z, st, f in vis:
        bx, by = int(ox + (u - v) * px), int(oy + (u + v) * px / 2 - y * H)
        jit = .97 + .06 * rand(x, y, z, 3)
        lum = light(st)
        glass = .42 if st.e.get("a") or st.type in ("transparent",) else .75 if st.type == "liquid" else None
        plant = skin.pack and any(len(q) == 7 for q in st.boxes) and skin.paint(
            st, "cross", 1.12 if lum > 5 else sun(x, y, z) * (.27 + .8 * (lv.get((x, y, z), 0) / 15) ** 1.6 if night else 1))
        if plant:                                        # crossed planes: drawn facing the viewer
            wide = round(px * 1.4)
            cols = bytes(min(N - 1, int((i + .5) * N / wide)) for i in range(wide))
            for j in range(H):
                t = min(N - 1, int((j + .5) * N / H)) * N
                img.texels(by + px // 2 - H + j, bx - wide // 2, bytes(t + i for i in cols), plant)
            continue
        gs = sorted((geo(q) for q in st.boxes), key=lambda g: g[0])
        for g in gs:
            for i, (face, base, d) in enumerate(((fu, .66, (U[0], 0, U[1])), (fv, .86, (V[0], 0, V[1])), ("up", 1.06, (0, 1, 0)))):
                if not f[i] and g[4 + i]:
                    continue
                n = (x + d[0], y + d[1], z + d[2])
                # ambient occlusion: neighbors of the cell in front of the face
                a, c = [e for e in ((1, 0, 0), (0, 1, 0), (0, 0, 1)) if not (e[0] and d[0] or e[1] and d[1] or e[2] and d[2])]
                occ = sum(get((n[0] + s_ * e[0], n[1] + s_ * e[1], n[2] + s_ * e[2]), AIR).opaque for e in (a, c) for s_ in (1, -1))
                k_ = base * jit * (1 - .07 * occ)
                if i != 0:
                    k_ *= sun(*n) if g[4 + i] else sun(x, y, z)
                if night:
                    k_ *= .27 + .8 * (max(lv.get(n, 0), lv.get((x, y, z), 0)) / 15) ** 1.6
                if lum > 5:
                    k_ = 1.12
                paint = glass != .75 and skin.paint(st, face, k_)
                if paint:
                    for row in g[7][i]:
                        img.texels(by + row[0], bx + row[1], row[2], paint)
                    continue
                col = _shade(st.color(face), k_)
                if highlight and (x, y, z) in highlight:
                    hc = highlight[(x, y, z)]
                    col = tuple((p + 3 * q) // 4 for p, q in zip(col, hc))
                elif highlight is not None:
                    col = tuple((p + 2 * 200) // 3 for p in col)
                for dy, x0, x1 in g[1 + i]:
                    img.row(by + dy, bx + x0, bx + x1, col, glass)
                if px >= 8 and glass is None and g[1 + i] and i < 2:
                    dy, x0, x1 = g[1 + i][-1]
                    img.row(by + dy, bx + x0, bx + x1, _shade(col, .8))
    return img


_FACE = {"south": (lambda x, y, z: (x, y, z)), "north": (lambda x, y, z: (-x, y, -z)), "east": (lambda x, y, z: (-z, y, x)), "west": (lambda x, y, z: (z, y, -x)), "top": (lambda x, y, z: (x, -z, y))}


def flat(b, face="south", px=None, box=None, max_px=900, grid=True, marks=None):
    """Elevation (south, north, east, west) or plan seen from above (top). The further, the darker:
    a facade with a single shade of depth is a flat facade. marks={(x, y, z): color} tints cells."""
    M = _FACE[face]
    side = "up" if face == "top" else face
    cells = {}
    for p, st in b.solid() if box else b.shell().items():
        if box and not all(box[i] <= p[i] <= box[i + 3] for i in range(3)):
            continue
        a, c, d = M(*p)
        cells.setdefault((a, c), []).append((d, p, st))
    if not cells:
        return Img(40, 40, SKY)
    a0, a1 = min(k[0] for k in cells), max(k[0] for k in cells)
    c0, c1 = min(k[1] for k in cells), max(k[1] for k in cells)
    front = max(l[0] for v in cells.values() for l in v)
    low = min(l[1][1] for v in cells.values() for l in v)
    tall = max(1, max(l[1][1] for v in cells.values() for l in v) - low)
    px = px or max(2, min(16, max_px // max(a1 - a0 + 1, c1 - c0 + 1)))
    L = 22 if grid else 2
    img = Img((a1 - a0 + 1) * px + L + 4, (c1 - c0 + 1) * px + L, SKY)

    skin = Skin(b, px)
    N = skin.n
    cut_ = [min(N - 1, int((i + .5) * N / px)) for i in range(px)]
    runs = {}

    def proj(q):
        x0, y0, z0, x1, y1, z1 = q[:6]
        return {"south": (x0, y0, x1, y1), "north": (16 - x1, y0, 16 - x0, y1), "east": (16 - z1, y0, 16 - z0, y1), "west": (z0, y0, z1, y1), "top": (x0, 16 - z1, x1, 16 - z0)}[face]

    for (a, c), l in cells.items():
        l.sort(key=lambda t: -t[0])
        n = next((i for i, t in enumerate(l) if t[2].opaque), len(l) - 1)
        X, Y = L + (a - a0) * px, (c1 - c) * px + 2
        for d, p, st in reversed(l[:n + 1]):
            k = max(.5, 1 - .04 * (front - d)) if face != "top" else .6 + .5 * (p[1] - low) / tall
            col = _shade(st.color(side), (k if light(st) < 6 else 1.1) * (.97 + .06 * rand(*p, 3)))
            al = .4 if st.e.get("a") or st.type == "transparent" else None
            paint = st.type != "liquid" and skin.paint(st, side, (k if light(st) < 6 else 1.1))
            if side != "up" and skin.pack and any(len(q) == 7 for q in st.boxes) and skin.pack.cross(st):
                paint, whole = skin.paint(st, "cross", k), [(0, 0, 0, 16, 16, 16)]
            else:
                whole = st.boxes
            for q in whole:
                e, f, g, h = proj(q)
                if paint:
                    c0, c1_ = round(e * px / 16), max(round(g * px / 16), round(e * px / 16) + 1)
                    r0, r1 = round((16 - h) * px / 16), max(round((16 - f) * px / 16), round((16 - h) * px / 16) + 1)
                    for j in range(r0, min(px, r1)):
                        z = (cut_[j], c0, c1_)
                        if z not in runs:
                            runs[z] = bytes(cut_[j] * N + i for i in cut_[c0:c1_])
                        img.texels(Y + j, X + c0, runs[z], paint)
                    continue
                img.rect(X + round(e * px / 16), Y + round((16 - h) * px / 16), max(X + round(g * px / 16), X + round(e * px / 16) + 1), max(Y + round((16 - f) * px / 16), Y + round((16 - h) * px / 16) + 1), col, al)
    for p, col in (marks or {}).items():
        a, c, _ = M(*p)
        if a0 <= a <= a1 and c0 <= c <= c1:
            img.rect(L + (a - a0) * px, (c1 - c) * px + 2, L + (a - a0 + 1) * px, (c1 - c + 1) * px + 2, col, .45)
    if grid:
        step = 5 if (a1 - a0) < 60 else 10
        sg = -1 if face in ("north", "east") else 1
        for a in range(a0, a1 + 1):
            if a % step == 0:
                X = L + (a - a0) * px
                img.rect(X, img.h - L + 2, X + 1, img.h - L + 6, (60, 60, 70))
                img.text(X - 2, img.h - 12, str(a * sg), k=2 if px > 5 else 1)
        for c in range(c0, c1 + 1):
            if c % step == 0:
                img.text(0, (c1 - c) * px + 2, str(-c if face == "top" else c), k=2 if px > 5 else 1)
    return img


def slice_y(b, y, **kw):
    """Section plan at height y: shows rooms, thicknesses and circulation."""
    lo, hi = b.bounds()
    return flat(b, "top", box=(lo[0], y, lo[2], hi[0], y, hi[2]), **kw)


def floor(b, y, marks=None, **kw):
    """Plan of the floor where the feet are at height y: the ground, the furniture and the walls, without the ceiling."""
    lo, hi = b.bounds()
    return flat(b, "top", box=(lo[0], y - 1, lo[2], hi[0], y + 1, hi[2]), marks=marks, **kw)


def cut(b, y, view="SE", **kw):
    """The building opened at height y, seen from a corner: everything above is removed."""
    lo, hi = b.bounds()
    return iso(b, view, box=(*lo, hi[0], y, hi[2]), **kw)


def view(b, spec, **kw):
    """spec: iso-SE, iso-NW, night-SE, south, north, east, west, top, y=12 (section), floor=5 (plan of a floor), cut=7 (opened at this height)"""
    if spec.startswith("floor="):
        return floor(b, int(spec[6:]), **kw)
    if spec.startswith("cut="):
        return cut(b, int(spec[4:]), **kw)
    if spec.startswith("iso"):
        return iso(b, spec[4:] or "SE", **kw)
    if spec.startswith("night"):
        return iso(b, spec[6:] or "SE", night=True, **kw)
    if spec.startswith("y="):
        return slice_y(b, int(spec[2:]))
    return flat(b, spec, **kw)


def compose(images, bg=(244, 245, 248), gap=14, max_w=2000):
    """Sheet: images = [(title, Img)]."""
    rows, cur, w = [], [], gap
    for t, im in images:
        if cur and w + im.w + gap > max_w:
            rows.append(cur)
            cur, w = [], gap
        cur.append((t, im))
        w += im.w + gap
    rows.append(cur)
    W = max(sum(im.w + gap for _, im in r) + gap for r in rows)
    out = Img(W, sum(max(im.h for _, im in r) + gap + 18 for r in rows) + gap, bg)
    y = gap
    for r in rows:
        x = gap
        for t, im in r:
            out.text(x, y, t)
            out.paste(im, x, y + 16)
            x += im.w + gap
        y += max(im.h for _, im in r) + gap + 18
    return out


def preview_path(path):
    """Where to write the preview of a .litematic without overwriting an image that does not come from litebuild (logo.png converted to logo.litematic)."""
    path = Path(path)
    p, n = path.with_suffix(".png"), 1
    while p.exists() and SIGNATURE not in p.read_bytes()[:200]:
        p, n = path.with_name(f"{path.stem}_preview{'' if n == 1 else n}.png"), n + 1
    return p


def sheet(b, path, views=None):
    """Check sheet: two opposite angles, two elevations, plan, and night if there are lights."""
    lit = sum(1 for _, st in b.solid() if light(st) > 6)
    views = views or ["iso-SE", "iso-NW", "south", "east", "top"] + (["night-SE"] if lit else [])
    size = 760 if len(views) > 3 else 1000
    im = []
    for v in views:
        im.append((v.upper(), view(b, v) if "=" in v else view(b, v, max_px=size if "-" in v else 520)))
    compose(im).png(path)
    return Path(path)


RED, BLUE = (235, 40, 40), (40, 70, 255)


def inside_sheet(b, path, home):
    """What sheet() does not show: the floors, and the two other facades. home: result of indoor.check.
    On the plans, red = no access for a player, blue = no light."""
    ys = [y for y, _ in home["floors"]]
    if len(ys) > 4:                                      # the ends, and two floors in between
        ys = [ys[round(i * (len(ys) - 1) / 3)] for i in range(4)]
    im = []
    for y in ys:
        marks = {p: BLUE for p in home["dark"] if abs(p[1] - y) <= 2}
        marks.update({p: RED for p in home["closed"] if abs(p[1] - y) <= 2})
        im.append((f"FLOOR={y}", floor(b, y, marks, max_px=430)))
    top = max(home["floors"], key=lambda f: f[1])[0]
    im.append((f"CUT={top + 1}", cut(b, top + 1, max_px=600)))
    im += [(v.upper(), flat(b, v, max_px=430)) for v in ("north", "west")]
    compose(im).png(path)
    return Path(path)


def site_sheet(b, path, margin=10):
    """The build placed in the captured terrain: two angles, the plan from above and a section just above the ground."""
    lo, hi = b.bounds()
    box = (lo[0] - margin, lo[1] - 4, lo[2] - margin, hi[0] + margin, hi[1] + 4, hi[2] + margin)
    m = type(b)("site", b.mc)
    m.blocks = {p: st for p, st in b.terrain.blocks.items() if all(box[i] <= p[i] <= box[i + 3] for i in range(3))}
    m.blocks.update(b.solid())
    m.rev = 1
    cut = min(hi[1], lo[1] + 2)
    im = [(v.upper(), view(m, v, max_px=760 if "-" in v else 520)) for v in ("iso-SE", "iso-NW", "top")]
    im.append((f"Y={cut}", slice_y(m, cut, max_px=520)))
    compose(im).png(path)
    return Path(path)


def thumbnail(b, n=140):
    """ARGB thumbnail n x n for Litematica's litematic browser."""
    im = iso(b, "SE", max_px=600)
    s = max(im.w, im.h)
    out = []
    for j in range(n):
        for i in range(n):
            x0, x1 = (i * s // n) - (s - im.w) // 2, ((i + 1) * s // n) - (s - im.w) // 2
            y0, y1 = (j * s // n) - (s - im.h) // 2, ((j + 1) * s // n) - (s - im.h) // 2
            acc, c = [0, 0, 0], 0
            for y in range(max(0, y0), min(im.h, max(y1, y0 + 1))):
                for x in range(max(0, x0), min(im.w, max(x1, x0 + 1))):
                    o = y * im.w + x
                    for q in range(3):
                        acc[q] += im.c[q][o]
                    c += 1
            r, g, bl = (v // c for v in acc) if c else SKY
            v = 0xFF000000 | r << 16 | g << 8 | bl
            out.append(v - (1 << 32))
    return out
