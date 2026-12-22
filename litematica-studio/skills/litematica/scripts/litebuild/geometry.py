"""Bruit coherent, matieres procedurales, courbes et formes SDF (champs de distance)."""
import math
import zlib

_M = 0xFFFFFFFF


def _hash(x, y, z, seed):
    h = (x * 374761393 + y * 668265263 + z * 2147483647 + seed * 1274126177) & _M
    h = ((h ^ (h >> 13)) * 1274126177) & _M
    h = ((h ^ (h >> 16)) * 2246822519) & _M
    return ((h ^ (h >> 13)) & _M) / 4294967296


def seed_of(name):
    return zlib.crc32(str(name).encode("utf-8")) & 0xFFFF


def rand(x, y, z, seed=0):
    """Aleatoire stable 0..1 pour une position."""
    return _hash(int(x), int(y), int(z), seed)


def noise(x, y, z, scale=8.0, seed=0, octaves=1):
    """Bruit lisse 0..1. scale = taille des taches en blocs."""
    tot = amp = 0.0
    a, f = 1.0, 1.0 / scale
    for o in range(octaves):
        X, Y, Z = x * f, y * f, z * f
        i, j, k = math.floor(X), math.floor(Y), math.floor(Z)
        u, v, w = X - i, Y - j, Z - k
        u, v, w = u * u * (3 - 2 * u), v * v * (3 - 2 * v), w * w * (3 - 2 * w)
        s = seed + o * 101
        c = [_hash(i + (n & 1), j + (n >> 1 & 1), k + (n >> 2), s) for n in range(8)]
        c = [c[n] + (c[n + 1] - c[n]) * u for n in (0, 2, 4, 6)]
        c = [c[0] + (c[1] - c[0]) * v, c[2] + (c[3] - c[2]) * v]
        tot += a * (c[0] + (c[1] - c[0]) * w)
        amp += a
        a *= .5
        f *= 2
    return tot / amp


# --- matieres : fonctions (x, y, z) -> bloc ---------------------------------

def mix(weights, scale=2.5, seed=0):
    """Melange par taches : mix({"stone_bricks": 7, "cracked_stone_bricks": 1}).
    Un scale de 2 a 4 fait des plaques d'usure credibles ; 0 = tirage bloc par bloc."""
    if isinstance(weights, (list, tuple)):
        weights = {b: 1 for b in weights}
    items = list(weights.items())
    tot = sum(weights.values())

    def m(x, y, z):
        best, val = items[0][0], -1
        for i, (b, w) in enumerate(items):
            r = _hash(x, y, z, seed + 31 * i) if not scale else .72 * noise(x, y, z, scale, seed + 31 * i) + .28 * _hash(x, y, z, seed + 77 * i)
            r = max(1e-6, min(1 - 1e-6, (r - .18) / .64))
            r **= tot / w / len(items)
            if r > val:
                best, val = b, r
        return best
    return m


def gradient(blocks, lo, hi, axis="y", dither=.6, seed=0):
    """Degrade du premier au dernier bloc entre lo et hi. Chaque element peut etre une matiere."""
    ax = "xyz".index(axis)

    def m(x, y, z):
        t = ((x, y, z)[ax] - lo) / max(1, hi - lo) * (len(blocks) - 1)
        t += (_hash(x, y, z, seed) * .55 + noise(x, y, z, 3, seed + 5) * .45 - .5) * dither * 1.6
        b = blocks[max(0, min(len(blocks) - 1, round(t)))]
        return b(x, y, z) if callable(b) else b
    return m


def layers(*pairs):
    """layers((0, "dirt"), (5, "stone")) : bloc choisi selon y (seuil bas inclus)."""
    pairs = sorted(pairs)

    def m(x, y, z):
        out = pairs[0][1]
        for lo, b in pairs:
            if y >= lo:
                out = b
        return out(x, y, z) if callable(out) else out
    return m


# --- courbes ----------------------------------------------------------------

def spline(points, step=.5):
    """Courbe lisse (Catmull-Rom) passant par les points, echantillonnee tous les ~step blocs."""
    P = [points[0], *points, points[-1]]
    out = []
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1:i + 3]
        n = max(1, int(math.dist(b, c) / step))
        for k in range(n):
            t = k / n
            out.append(tuple(.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t + (3 * q - p - 3 * r + s) * t ** 3) for p, q, r, s in zip(a, b, c, d)))
    out.append(tuple(points[-1]))
    return out


# --- SDF : distance negative a l'interieur ------------------------------------

class Sdf:
    """Forme composable : a | b (union), a - b (creuse), a & b (intersection), a.smooth(b, 3) (fusion douce)."""

    def __init__(s, f, lo, hi):
        s.f, s.lo, s.hi = f, tuple(lo), tuple(hi)

    def __call__(s, x, y, z):
        return s.f(x, y, z)

    def _box(s, o):
        return [min(a, b) for a, b in zip(s.lo, o.lo)], [max(a, b) for a, b in zip(s.hi, o.hi)]

    def __or__(s, o):
        return Sdf(lambda x, y, z: min(s.f(x, y, z), o.f(x, y, z)), *s._box(o))

    def __and__(s, o):
        return Sdf(lambda x, y, z: max(s.f(x, y, z), o.f(x, y, z)), [max(a, b) for a, b in zip(s.lo, o.lo)], [min(a, b) for a, b in zip(s.hi, o.hi)])

    def __sub__(s, o):
        return Sdf(lambda x, y, z: max(s.f(x, y, z), -o.f(x, y, z)), s.lo, s.hi)

    def smooth(s, o, k=3.0):
        def f(x, y, z):
            a, b = s.f(x, y, z), o.f(x, y, z)
            h = max(k - abs(a - b), 0) / k
            return min(a, b) - h * h * k * .25
        lo, hi = s._box(o)
        return Sdf(f, [v - k / 2 for v in lo], [v + k / 2 for v in hi])

    def rough(s, amp=1.5, scale=6, seed=0, octaves=2):
        """Surface irreguliere : roche, ecorce, relief."""
        return Sdf(lambda x, y, z: s.f(x, y, z) + (noise(x, y, z, scale, seed, octaves) - .5) * 2 * amp if s.f(x, y, z) < amp * 2 else 99,
                   [v - amp for v in s.lo], [v + amp for v in s.hi])

    def shell(s, t=1.0):
        return Sdf(lambda x, y, z: max(s.f(x, y, z), -s.f(x, y, z) - t), s.lo, s.hi)

    def move(s, dx, dy, dz):
        d = (dx, dy, dz)
        return Sdf(lambda x, y, z: s.f(x - dx, y - dy, z - dz), [a + b for a, b in zip(s.lo, d)], [a + b for a, b in zip(s.hi, d)])


def ellipsoid(c, r):
    cx, cy, cz = c
    rx, ry, rz = r if isinstance(r, (tuple, list)) else (r, r, r)

    def f(x, y, z):
        a, b, d = (x - cx) / rx, (y - cy) / ry, (z - cz) / rz
        k0 = math.sqrt(a * a + b * b + d * d)
        k1 = math.sqrt((a / rx) ** 2 + (b / ry) ** 2 + (d / rz) ** 2)
        return k0 * (k0 - 1) / k1 if k1 else -min(rx, ry, rz)
    return Sdf(f, (cx - rx, cy - ry, cz - rz), (cx + rx, cy + ry, cz + rz))


sphere = ellipsoid


def capsule(a, b, ra, rb=None):
    """Membre conique arrondi entre deux points (bras, cou, tronc, corne)."""
    rb = ra if rb is None else rb
    d = [q - p for p, q in zip(a, b)]
    L = sum(v * v for v in d) or 1e-9

    def f(x, y, z):
        p = (x - a[0], y - a[1], z - a[2])
        t = max(0.0, min(1.0, (p[0] * d[0] + p[1] * d[1] + p[2] * d[2]) / L))
        return math.sqrt((p[0] - d[0] * t) ** 2 + (p[1] - d[1] * t) ** 2 + (p[2] - d[2] * t) ** 2) - (ra + (rb - ra) * t)
    m = max(ra, rb)
    return Sdf(f, [min(p, q) - m for p, q in zip(a, b)], [max(p, q) + m for p, q in zip(a, b)])


def box(lo, hi, round_=0.0):
    c = [(a + b) / 2 for a, b in zip(lo, hi)]
    h = [(b - a) / 2 + .5 - round_ for a, b in zip(lo, hi)]

    def f(x, y, z):
        q = [abs(v - m) - e for v, m, e in zip((x, y, z), c, h)]
        return math.sqrt(sum(max(v, 0) ** 2 for v in q)) + min(max(q), 0) - round_
    return Sdf(f, lo, hi)


def torus(c, R, r, axis="y"):
    ax = "xyz".index(axis)

    def f(x, y, z):
        p = [x - c[0], y - c[1], z - c[2]]
        h = p.pop(ax)
        return math.hypot(math.hypot(*p) - R, h) - r
    e = [R + r] * 3
    e[ax] = r
    return Sdf(f, [a - b for a, b in zip(c, e)], [a + b for a, b in zip(c, e)])


def union(*shapes, k=0.0):
    out = shapes[0]
    for s in shapes[1:]:
        out = out.smooth(s, k) if k else out | s
    return out
