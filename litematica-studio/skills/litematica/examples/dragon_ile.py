"""Exemple organique : dragon enroule sur une ile flottante. Methode : squelette (points), chair (SDF fondus), peau (matiere selon la position), details."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from litebuild import Build, capsule, ellipsoid, kit, mix, noise, rand, spline, union

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "dragon_ile.litematic")
b = Build("Dragon sur ile flottante", mc="1.21.11", seed=12)
b.spec(kind="organic", max_size=(80, 80, 80), parts=["ile", "corps", "tete", "ailes", "pattes"], must_have={"*froglight|shroomlight": 2})

ROCK = mix({"stone": 5, "andesite": 3, "tuff": 2, "cobblestone": 1}, 4, seed=1)

with b.part("ile"):
    top = kit.terrain(b, -24, -20, 24, 20, 0, height=5, scale=16, seed=4, mask=kit.blob_mask(0, 0, 22, 18, seed=3, soft=.5), rock=ROCK, bottom=-1)
    R = max(math.hypot(x, z * 1.2) for x, z in top)
    for (x, z), h in top.items():                      # dessous en stalactites : profond au centre, dechiquete
        d = 1 - math.hypot(x, z * 1.2) / R
        deep = 26 * d ** 1.5 * (.55 + .9 * noise(x, 0, z, 5, 8, 2)) + 2 * rand(x, 0, z)
        for y in range(-1 - int(deep), 0):
            b.set(x, y, z, ROCK if y < -3 else "dirt", keep=True)


def ground(x, z):
    return top.get((round(x), round(z)), 0) + 1


# Squelette : la queue descend dans le vide, le corps s'enroule, le cou se dresse
bones = [(21, -9, 10), (23, -1, 5), (19, 4, -3), (10, 5, -10), (-3, 5, -11), (-12, 6, -4), (-10, 7, 5), (-1, 9, 8), (7, 15, 5), (9, 22, 0), (6, 27, -4)]
body = spline(bones, .5)
N = len(body)


def thick(t):
    """Fin a la queue, large au ventre, resserre au cou."""
    return .6 + 4.3 * math.sin(math.pi * min(1, t * 1.02) ** 1.25) ** .85 if t < .62 else max(2.1, 4.75 - (t - .62) * 9)


def frame(i):
    p, q = body[max(0, i - 2)], body[min(N - 1, i + 2)]
    d = [v - u for u, v in zip(p, q)]
    n = math.sqrt(sum(v * v for v in d))
    return [v / n for v in d]


SCALE = mix({"cyan_terracotta": 3, "warped_planks": 3, "dark_prismarine": 4}, 2.6, seed=5)
BELLY = mix({"end_stone_bricks": 3, "sandstone": 2, "end_stone": 2}, 2, seed=6)

with b.part("corps"):
    owner = {}
    for i, (px, py, pz) in enumerate(body):
        r = thick(i / N)
        k = math.ceil(r)
        for x in range(math.floor(px - k), math.ceil(px + k) + 1):
            for y in range(math.floor(py - k), math.ceil(py + k) + 1):
                for z in range(math.floor(pz - k), math.ceil(pz + k) + 1):
                    d = math.dist((x, y, z), (px, py, pz)) / r
                    if d <= 1.03 and d < owner.get((x, y, z), (9,))[0]:
                        owner[(x, y, z)] = (d, i)
    for (x, y, z), (d, i) in owner.items():
        h = (y - body[i][1]) / thick(i / N)            # -1 ventre, +1 dos
        ring = (i // 5) % 2                             # anneaux : lisibles meme de loin
        b.set(x, y, z, BELLY if h < -.45 else ("dark_prismarine" if h > .55 else SCALE if ring else "prismarine_bricks"))
    for i in range(8, N - 6, 6):                       # crete dorsale
        px, py, pz = body[i]
        r = thick(i / N)
        for q in range(max(1, round(r * .45))):
            b.set(px, py + r + .6 + q, pz, "purpur_block" if q == 0 else "purpur_pillar")
        b.set(px, py + r + .6 + max(1, round(r * .45)), pz, "purpur_slab", type="bottom")

with b.part("tete"):
    hx, hy, hz = body[-1]
    f = (-.72, -.18, -.67)                              # direction du regard
    s = (f[2], 0, -f[0])                                # cote
    at = lambda a, u, v: (hx + f[0] * a + s[0] * v, hy + 1 + f[1] * a + u, hz + f[2] * a + s[2] * v)
    skull = union(ellipsoid(at(1, .6, 0), (3.5, 2.9, 3.5)), capsule(at(2, .4, 0), at(8.5, -.4, 0), 2.3, 1.45), ellipsoid(at(8.6, .1, 0), (1.7, 1.3, 1.7)), k=1.6)
    b.sdf(skull, SCALE)
    b.sdf(capsule(at(1.5, -2.6, 0), at(7.6, -4.3, 0), 1.6, 1.0), BELLY)         # machoire ouverte
    b.sdf(capsule(at(3, -1.7, 0), at(7, -2.6, 0), .7, .7), "shroomlight")       # braise dans la gueule
    for v in (-1, 1):
        b.sdf(capsule(at(2.2, 2.6, v * 1.6), at(4.6, 1.9, v * 1.7), 1.0, .7), "dark_prismarine")   # arcade
        b.set(*at(3.7, 1.1, v * 2.35), "ochre_froglight")
        b.tube([at(-.5, 2.4, v * 1.5), at(-3.5, 4.6, v * 2.8), at(-6.2, 5.2, v * 3.4), at(-8.4, 7.2, v * 3.2)], (1.15, .45), "bone_block")  # cornes
        b.tube([at(-.6, -.2, v * 2.4), at(-3.4, .4, v * 4.4)], (.9, .45), "purpur_block", smooth=False)
        for a in (4.4, 6, 7.6):
            b.set(*at(a, -1.7, v * 1.3), "bone_block")
        b.set(*at(9.8, .8, v * .9), "black_concrete")

with b.part("ailes"):
    i0 = int(N * .57)
    sx, sy, sz = body[i0]
    d = frame(i0)
    side = (d[2], 0, -d[0])
    n = math.hypot(side[0], side[2])
    side = (side[0] / n, 0, side[2] / n)
    for v in (-1, 1):
        w = lambda out, up, back: (sx + side[0] * out * v - d[0] * back, sy + up, sz + side[2] * out * v - d[2] * back)
        root, elbow, wrist = w(3, 2, 0), w(9, 13, -1), w(15, 21, 3)
        tips = [w(29, 20, 5), w(28, 10, 12), w(20, 3, 17), w(10, 1, 14)]
        edge = [wrist] + tips + [w(3, 1, 7)]
        # Membrane : eventail tendu entre les doigts, bord creuse en feston
        for p, q in zip([wrist] + tips, tips + [w(3, 1, 7)]):
            m = 46
            for a in range(m + 1):
                for c in range(m + 1 - a):
                    u, t = a / m, c / m
                    e = 1 - u - t
                    if min(u, t) > .16 and u + t > .86 - .1 * abs(u - t):       # feston
                        continue
                    o = wrist if p is not wrist else elbow
                    pt = [o[j] * e + p[j] * u + q[j] * t for j in range(3)]
                    b.set(*pt, "purple_terracotta" if u + t < .5 else "magenta_terracotta" if noise(*pt, 3, 4) > .45 else "purple_terracotta", keep=True)
        b.tube([root, elbow, wrist], (1.7, 1.0), SCALE)
        for t in tips:
            mid = [(p + q) / 2 for p, q in zip(wrist, t)]
            mid[1] += 1.5
            b.tube([wrist, mid, t], (.8, .45), "dark_prismarine")
        b.set(*w(15, 23, 2), "bone_block").set(*w(15, 24, 1.4), "bone_block")

with b.part("pattes"):
    for i, v, reach in ((int(N * .60), 1, 7), (int(N * .60), -1, 6), (int(N * .36), 1, 7), (int(N * .36), -1, 7)):
        p = body[i]
        d = frame(i)
        o = (d[2] * v, -d[0] * v)
        foot = (p[0] + o[0] * reach + d[0] * 2, p[2] + o[1] * reach + d[2] * 2)
        if (round(foot[0]), round(foot[1])) not in top:
            continue
        g = ground(*foot)
        knee = (p[0] + o[0] * reach * .75 - d[0] * 1.5, max(g + 4, p[1]), p[2] + o[1] * reach * .75 - d[2] * 1.5)
        b.sdf(capsule((p[0] + o[0] * 2, p[1], p[2] + o[1] * 2), knee, 2.5, 1.5).smooth(capsule(knee, (foot[0], g + .6, foot[1]), 1.5, 1.0), 1.5), SCALE)
        for a in (-.6, 0, .6):
            c, s_ = math.cos(a), math.sin(a)
            u = (d[0] * c - d[2] * s_, d[2] * c + d[0] * s_)
            b.tube([(foot[0], g + .3, foot[1]), (foot[0] + u[0] * 3, g, foot[1] + u[1] * 3)], (.8, .5), SCALE, smooth=False)
            b.set(foot[0] + u[0] * 4, g, foot[1] + u[1] * 4, "bone_block")

with b.part("vegetation"):
    for x, z, k, h in ((3, 1, "cherry", 8), (-17, 9, "cherry", 9), (13, 9, "cherry", 7)):
        if (x, z) in top:
            kit.tree(b, x, ground(x, z), z, k, h, seed=x + 40)
    kit.scatter(b, {"short_grass": 8, "fern": 2, "pink_tulip": 1, "allium": 1}, .3, seed=5)

b.save(OUT)
