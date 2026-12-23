"""Toolbox: roofs, openings, structure, signs, trees, terrain.

These are parametric starting pieces, not ready-made buildings: the composition
(volumes, rhythm, asymmetry) remains the job of the script's author."""
import math

from .blocks import AIR, BLOCKS, CW, DIRS, OPP, available, state, variant
from .geometry import noise, rand, seed_of
from .render import _FONT


# --- roofs ------------------------------------------------------------------

def roof(b, x0, z0, x1, z1, y, block, kind="gable", axis="x", pitch=1.0, overhang=1, trim=None, gable=None, ends="both", ridge=None, eaves=True):
    """Roof over the rectangle of the walls (x0,z0)-(x1,z1), first row at height y.

    kind  : gable (2 slopes, ridge along `axis`), hip (4 slopes), shed (1 slope rising towards +axis)
    block : full block of the family ("dark_oak_planks", "deepslate_tiles"); stairs and slabs are deduced
    pitch : slope in blocks per block (0.5 gentle, 1, 2 steep) or a function d -> height (curved roof, mansard)
            e.g. pagoda: lambda d: 0.05*d*d + 0.4*d   ; mansard: lambda d: min(d*3, 9 + (d-3)*.5)
    trim  : contrasting family for the verges (visible edges of the gable)
    ridge : full block for the ridge. The returned value is the height of the ridge: without ridge it is a bottom slab,
            so an ornament placed one row above would float by half a block.
    gable : material of the wall triangle under the roof; ends="hi"/"lo" makes only one (dormer: the hidden side would pierce the main roof). eaves: cornice of upside-down stairs under the overhang."""
    f = pitch if callable(pitch) else (lambda d: pitch * d)
    X0, Z0, X1, Z1 = x0 - overhang, z0 - overhang, x1 + overhang, z1 + overhang
    fam = lambda base: (base, variant(base, "stairs"), variant(base, "slab"))
    main, edge = fam(block), fam(trim or block)
    along_x = axis == "x"

    def dist(x, z):
        dx, dz = min(x - X0, X1 - x), min(z - Z0, Z1 - z)
        if kind == "hip":
            return min(dx, dz)
        if kind == "shed":
            return x - X0 if along_x else z - Z0
        return dz if along_x else dx

    def uphill(x, z):
        if kind == "shed":
            return "east" if along_x else "south"
        dx, dz = min(x - X0, X1 - x), min(z - Z0, Z1 - z)
        if kind == "hip" and dx < dz or kind == "gable" and not along_x:
            return "east" if x - X0 < X1 - x else "west"
        return "south" if z - Z0 < Z1 - z else "north"

    base = f(overhang)                                  # the roof rests at height y right above the wall
    span = (X1 - X0 + 1, Z1 - Z0 + 1)
    span = min(span) if kind == "hip" else span[1 if along_x else 0] if kind == "gable" else 2 * span[0 if along_x else 1]
    peak, paired = (span - 1) // 2, span % 2 == 0 and kind != "shed"
    H = lambda d: round(2 * (f(max(0, d)) - base))
    for x in range(X0, X1 + 1):
        for z in range(Z0, Z1 + 1):
            d = dist(x, z)
            rake = kind != "hip" and (x in (X0, X1) if along_x else z in (Z0, Z1))
            full, stair, slab = edge if (rake and trim) else main
            h, up = H(d), uphill(x, z)
            v = DIRS[up]
            top = d >= peak                                 # ridge
            rise = H(d + 1) - h if not top else 0
            lv, half = y + h // 2, h % 2
            if top and ridge and kind != "shed":
                b.set(x, lv, z, ridge)
            elif top or rise < 2:
                if top and paired and not half and H(d) - H(d - 1) >= 2:   # two slopes meet
                    b.set(x, lv, z, stair, facing=up)
                else:
                    b.set(x, lv, z, slab, type="top" if half else "bottom")
            else:
                n = (rise + half) // 2
                for i in range(n - 1):
                    b.set(x, lv + i, z, full)
                b.set(x, lv + n - 1, z, stair, facing=up)
            if eaves and d == 0 and kind != "shed" and overhang and not rake:
                b.set(x + v[0], lv, z + v[2], stair, facing=OPP[up], half="top", keep=True)
    if gable and kind == "gable":
        a, c = (x0, x1) if along_x else (z0, z1)
        for s in {"both": (a, c), "lo": (a,), "hi": (c,)}[ends]:
            for t in range(z0, z1 + 1) if along_x else range(x0, x1 + 1):
                x, z = (s, t) if along_x else (t, s)
                for q in range(y, y + H(dist(x, z)) // 2 + 1):
                    b.set(x, q, z, gable, keep=True)
    return y + H(max(dist(x, z) for x in range(X0, X1 + 1) for z in range(Z0, Z1 + 1))) // 2


def cone(b, cx, cz, r, y, h, block, flare=1.0, tip=None):
    """Conical roof of a round tower. flare > 1 widens the base (fairy-tale look), 1 = straight."""
    stair, slab = variant(block, "stairs"), variant(block, "slab")
    rad = lambda i: r * (1 - i / h) ** flare if i <= h else 0
    R = math.ceil(r)
    for i in range(h + 1):
        ri, rn = rad(i), rad(i + 1)
        for x in range(math.floor(cx) - R, math.ceil(cx) + R + 1):
            for z in range(math.floor(cz) - R, math.ceil(cz) + R + 1):
                d = math.hypot(x - cx, z - cz)
                if d > ri + .3:
                    continue
                if d <= rn + .3:
                    if d > rn - 1.2:
                        b.set(x, y + i, z, block)
                    continue
                dx, dz = cx - x, cz - z
                fac = ("east" if dx > 0 else "west") if abs(dx) > abs(dz) else ("south" if dz > 0 else "north")
                b.set(x, y + i, z, stair, facing=fac)
    if tip:
        for i, t in enumerate(tip):
            b.set(round(cx), y + h + 1 + i, round(cz), t)
    return y + h


# --- structure and openings (modules facing south) ----------------------------

def window(b, w=2, h=3, glass="glass_pane", frame="spruce", sill=None, lintel=None, shutters=None, recess=0, box=None, back=None):
    """Window module. Origin: bottom left corner of the opening, z=0 = face of the wall, +z = outside.
    recess=1 sets the glass back and places a `frame` behind the wall: beautiful shadow, use it if the room has space.
    On a thin wall, keep recess=0 and create the relief with sill, lintel and shutters. sill/lintel: family of stairs/slabs. shutters: family of trapdoors. box: flower box (leaves)."""
    m = b.module("window")
    if recess:
        full = frame if frame in BLOCKS else frame + "_planks"
        m.fill(-1, -1, -recess, w, h, -recess, full)
    for x in range(w):
        for y in range(h):
            m.set(x, y, 0, AIR)
            m.set(x, y, -recess, glass)
            if back:
                m.set(x, y, -recess - 1, back)
    if lintel:
        s = variant(lintel, "stairs")
        for x in range(-1, w + 1):
            m.set(x, h, 1, s if x in (-1, w) else variant(lintel, "slab"), **({"facing": "east" if x < 0 else "west", "half": "top"} if x in (-1, w) else {"type": "bottom"}))
    if sill:
        for x in range(w):
            m.set(x, -1, 1, variant(sill, "stairs"), facing="north", half="top")
    if shutters:
        t = variant(shutters, "trapdoor")
        for y in range(h):
            m.set(-1, y, 1, t, facing="south", open=True, half="bottom")
            m.set(w, y, 1, t, facing="south", open=True, half="bottom")
    if box:
        for x in range(w):
            m.set(x, -1, 1, "rooted_dirt" if "leaves" not in box else box)
            m.set(x, -1, 2, variant(shutters or frame, "trapdoor"), facing="south", open=True)
    return m


def door(b, block="oak_door", double=False, frame=None, step=None):
    """Door module (origin: bottom left). frame: full frame around it; step: family of the doorstep."""
    m = b.module("door")
    w = 2 if double else 1
    for x in range(w):
        m.set(x, 0, 0, block, facing="north", half="lower", hinge="left" if x == 0 else "right")
        m.set(x, 1, 0, block, facing="north", half="upper", hinge="left" if x == 0 else "right")
    if frame:
        for y in range(3):
            m.set(-1, y, 0, frame)
            m.set(w, y, 0, frame)
        for x in range(w):
            m.set(x, 2, 0, frame)
    if step:
        for x in range(-1, w + 1):
            m.set(x, -1, 1, variant(step, "stairs"), facing="north")
    return m


def arch(b, w, h, block, depth=1, kind="round"):
    """Carving arch module (origin: bottom left of the opening). kind: round or pointed (gothic). Stairs soften the curve."""
    m = b.module("arch")
    st = variant(block, "stairs")
    c = (w - 1) / 2
    r = w / 2
    top = {}
    for x in range(w):
        dx = abs(x - c)
        top[x] = h - 1 - (round(r - math.sqrt(max(0, r * r - dx * dx))) if kind == "round" else round(dx * 1.25))
    for x in range(w):
        for z in range(-depth + 1, 1):
            for y in range(top[x] + 1):
                m.set(x, y, z, AIR)
            for y in range(top[x] + 1, h + 1):
                low = y == top[x] + 1 and x != c
                m.set(x, y, z, st if low else block, **({"facing": "west" if x < c else "east", "half": "top"} if low else {}))
    return m


def column(b, x, y0, z, y1, block, base=None, wide=False):
    """Column with a base and a capital made of stairs all around."""
    b.fill(x, y0, z, x, y1, z, block)
    s = variant(base or block, "stairs")
    for d, v in DIRS.items():
        if v[1] == 0:
            b.set(x + v[0], y0, z + v[2], s, facing=OPP[d], keep=True)
            b.set(x + v[0], y1, z + v[2], s, facing=OPP[d], half="top", keep=True)
    return b


def cornice(b, x0, z0, x1, z1, y, block, half="top"):
    """Projecting band of stairs all around a volume: separates the storeys and catches the shadow."""
    s = variant(block, "stairs")
    for x in range(x0 - 1, x1 + 2):
        b.set(x, y, z0 - 1, s, keep=True, facing="south", half=half)
        b.set(x, y, z1 + 1, s, keep=True, facing="north", half=half)
    for z in range(z0, z1 + 1):
        b.set(x0 - 1, y, z, s, keep=True, facing="east", half=half)
        b.set(x1 + 1, y, z, s, keep=True, facing="west", half=half)
    return b


def balcony(b, w, d=2, floor="spruce_slab", rail="spruce_fence", support=None):
    """Balcony module (origin: left, at the level of the balcony floor, z=1 = first cell outside the wall)."""
    m = b.module("balcony")
    for x in range(w):
        for z in range(1, d + 1):
            m.set(x, 0, z, floor, **({"type": "top"} if floor.endswith("_slab") else {}))
            if z == d or x in (0, w - 1):
                m.set(x, 1, z, rail)
    if support:
        for x in (0, w - 1):
            m.set(x, -1, 1, variant(support, "stairs"), facing="north", half="top")
    return m


def chimney(b, x, y0, z, y1, block="bricks", smoke=True):
    b.fill(x, y0, z, x, y1, z, block)
    b.set(x, y1 + 1, z, "campfire" if smoke else variant(block, "wall"), **({"lit": True} if smoke else {}))
    if smoke:
        for d in ("north", "south", "east", "west"):
            v = DIRS[d]
            b.set(x + v[0], y1 + 1, z + v[2], "spruce_trapdoor", facing=d, open=True, keep=True)
    return b


def lamp_post(b, x, y, z, h=4, post="dark_oak_fence", arm="east", lamp="lantern"):
    b.set(x, y, z, "polished_andesite" if "fence" in post else post)
    b.fill(x, y + 1, z, x, y + h, z, post)
    v = DIRS[arm]
    b.set(x + v[0], y + h, z + v[2], post)
    b.set(x + v[0], y + h - 1, z + v[2], lamp, **({"hanging": True} if "lantern" in lamp and "hanging" in BLOCKS[lamp].get("p", {}) else {}))
    return b


def text(b, string, block, back=None, vertical=False, pad=1):
    """Text module in a 3x5 font (neon sign). Origin bottom left, letters at z=0, optional background at z=-1. vertical stacks the letters."""
    m = b.module("text")
    s = string.upper()
    W, H = (3, 6 * len(s) - 1) if vertical else (4 * len(s) - 1, 5)
    for i, ch in enumerate(s):
        g = _FONT.get(ch, 0)
        ox, oy = (0, H - 5 - 6 * i) if vertical else (4 * i, 0)
        for k in range(15):
            if g >> (14 - k) & 1:
                m.set(ox + k % 3, oy + 4 - k // 3, 0, block)
    if back:
        m.fill(-pad, -pad, -1, W - 1 + pad, H - 1 + pad, -1, back)
    return m


# --- nature ---------------------------------------------------------------------

def tree(b, x, y, z, kind="oak", h=9, seed=None, spread=1.0, leaves=None, log=None):
    """Organic tree: flared trunk, curved branches, foliage in irregular masses.
    kind: oak, birch, spruce, dark_oak, cherry, jungle, acacia, willow (style), dead (no leaves)."""
    s = seed if seed is not None else seed_of((x, z, kind))
    R = lambda i: rand(i, s, 7, s)
    wood = {"willow": "mangrove", "dead": "pale_oak" if available("pale_oak_log", b.mc) and b.mc not in ("1.21.2", "1.21.3") else "oak"}.get(kind, kind)
    log = log or f"{wood}_log"
    wd = log.replace("_log", "_wood") if log.endswith("_log") else log
    lf = leaves or {"willow": "oak_leaves", "dead": None}.get(kind, f"{wood}_leaves")

    def limb(p, q, r0, r1):
        n = max(2, int(math.dist(p, q) * 1.6))
        dy, dh = abs(q[1] - p[1]), math.hypot(q[0] - p[0], q[2] - p[2])
        ax = "y" if dy >= dh else "x" if abs(q[0] - p[0]) > abs(q[2] - p[2]) else "z"
        for i in range(n + 1):
            t = i / n
            c = [u + (v - u) * t for u, v in zip(p, q)]
            r = r0 + (r1 - r0) * t
            k = math.ceil(r - .5)
            for a in range(-k, k + 1):
                for e in range(-k, k + 1):
                    if a * a + e * e <= r * r:
                        b.set(c[0] + a, c[1], c[2] + e, wd, axis=ax)

    def blob(c, rx, ry):
        k = math.ceil(rx) + 1
        for i in range(-k, k + 1):
            for j in range(-math.ceil(ry) - 1, math.ceil(ry) + 2):
                for l in range(-k, k + 1):
                    d = math.sqrt((i / rx) ** 2 + (j / (ry if j > 0 else ry * .7)) ** 2 + (l / rx) ** 2)
                    px, py, pz = round(c[0]) + i, round(c[1]) + j, round(c[2]) + l
                    if d <= .72 + .5 * noise(px, py, pz, 2.2, s):
                        b.set(px, py, pz, lf, keep=True)

    if kind == "spruce":
        limb((x, y, z), (x, y + h, z), 1.0 if h > 14 else .5, .5)
        lo = max(2, h // 6)
        for i in range(lo, h + 2):
            t = (i - lo) / (h + 1 - lo)
            r = (1 - t) * h * .27 * spread * (1 if (i - lo) % 3 == 0 else .72 if (i - lo) % 3 == 1 else .42) + .5
            for a in range(-math.ceil(r), math.ceil(r) + 1):
                for e in range(-math.ceil(r), math.ceil(r) + 1):
                    if math.hypot(a, e) <= r + (rand(x + a, i, z + e, s) - .5) * .9:
                        b.set(x + a, y + i, z + e, lf, keep=True)
        b.set(x, y + h + 1, z, lf, keep=True)
        return b
    lean = ((R(1) - .5) * h * .22, (R(2) - .5) * h * .22)
    top = (x + lean[0], y + h * (.62 if kind != "acacia" else .8), z + lean[1])
    thick = 0.5 if h < 10 else 1.0 if h < 17 else 1.7
    mid = (x + lean[0] * .25, y + h * .3, z + lean[1] * .25)
    limb((x, y, z), mid, thick, thick * .85)
    limb(mid, top, thick * .85, .5)
    if h >= 8:                                     # roots
        for i in range(4 if h < 14 else 6):
            a = i * math.tau / (4 if h < 14 else 6) + R(20 + i)
            L = thick + .8 + R(30 + i)
            limb((x + math.cos(a) * thick * .7, y + 1 * (h > 12), z + math.sin(a) * thick * .7), (x + math.cos(a) * L, y, z + math.sin(a) * L), .5, .5)
    n = max(3, round(h / 2.6))
    tips = [top]
    for i in range(n):
        a = i * 2.4 + R(40 + i) * .9
        t = .45 + .55 * i / n
        o = [u + (v - u) * t for u, v in zip(mid, top)]
        L = h * (.27 + .17 * R(50 + i)) * spread * (1.35 if kind == "acacia" else 1)
        q = (o[0] + math.cos(a) * L, o[1] + L * (.35 + .5 * R(60 + i)) * (.5 if kind == "acacia" else 1), o[2] + math.sin(a) * L)
        limb(o, q, .5, .5)
        tips.append(q)
    if lf:
        flat = {"acacia": .45, "cherry": .62, "dark_oak": .6}.get(kind, .78)
        for i, q in enumerate(tips):
            r = h * (.21 + .07 * R(70 + i)) * spread + .8
            blob((q[0], q[1] + r * .3, q[2]), r, max(1.2, r * flat))
        if kind == "willow":
            for (px, py, pz), st in list(b.solid()):
                if st.name == lf and b.get(px, py - 1, pz).is_air and rand(px, 0, pz, s) < .33 and abs(px - x) < h and abs(pz - z) < h:
                    for i in range(1, 2 + int(rand(px, 1, pz, s) * h * .45)):
                        if py - i > y + 1:
                            b.set(px, py - i, pz, lf, keep=True)
    return b


def terrain(b, x0, z0, x1, z1, y, height=6, scale=18, seed=0, top="grass_block", soil="dirt", rock="stone", mask=None, bottom=None, flat=None):
    """Relief made of noise. mask(x,z)->0..1 modulates the height (0 = nothing). flat=[(x0,z0,x1,z1,y)]: areas leveled for building, blended smoothly.
    Returns {(x,z): ground height}."""
    H = {}
    for x in range(min(x0, x1), max(x0, x1) + 1):
        for z in range(min(z0, z1), max(z0, z1) + 1):
            m = mask(x, z) if mask else 1
            if m <= 0:
                continue
            h = y + height * noise(x, 0, z, scale, seed, 4) * m
            for a, c, d, e, fy in flat or ():
                dd = math.hypot(max(a - x, 0, x - d), max(c - z, 0, z - e))
                t = max(0, 1 - dd / 6)
                h += (fy - h) * t * t * (3 - 2 * t)
            H[(x, z)] = round(h)
    for (x, z), h in H.items():
        slope = max(abs(h - H.get((x + a, z + c), h)) for a, c in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        lo = (bottom if bottom is not None else y - 2) if not callable(bottom) else bottom(x, z)
        for q in range(lo, h + 1):
            b.set(x, q, z, rock if slope > 2 or q < h - 3 else top if q == h else soil, keep=True)
    return H


def blob_mask(cx, cz, rx, rz=None, seed=0, soft=.35):
    """Natural outline for terrain(): ellipse with wavy edges, height fading towards the edge."""
    rz = rz or rx

    def m(x, z):
        d = math.hypot((x - cx) / rx, (z - cz) / rz) + (noise(x, 0, z, max(3, min(rx, rz) * .6), seed, 2) - .5) * .5
        return max(0.0, min(1.0, (1 - d) / soft)) if d < 1 else 0
    return m


def scatter(b, items, density=.12, on=("grass_block",), box=None, seed=0, clump=5):
    """Sows plants and details on free ground. items: {"short_grass": 6, "poppy": 1}. clump groups them into patches."""
    tot = sum(items.values())
    for (x, y, z), st in list(b.solid()):
        if st.name not in on or not b.get(x, y + 1, z).is_air or (box and not (box[0] <= x <= box[2] and box[1] <= z <= box[3])):
            continue
        if rand(x, y, z, seed + 9) < density * 2 * noise(x, 0, z, clump, seed):
            r = (.6 * noise(x, 3, z, clump * 1.5, seed + 4) + .4 * rand(x, 5, z, seed)) * tot
            r = max(0, min(tot - 1e-6, (r - .2 * tot) / .6))
            for n, w in items.items():
                r -= w
                if r < 0:
                    b.set(x, y + 1, z, n)
                    break
    return b


def path(b, points, width=2.2, block="dirt_path", seed=0):
    """Winding path laid on the surface of the existing ground."""
    from .geometry import spline
    tops = b.tops()
    for px, pz in ((p[0], p[2]) for p in spline([(a, 0, c) for a, c in points])):
        r = width / 2 + (noise(px, 0, pz, 4, seed) - .5)
        for x in range(math.floor(px - r), math.ceil(px + r) + 1):
            for z in range(math.floor(pz - r), math.ceil(pz + r) + 1):
                if math.hypot(x - px, z - pz) <= r and (x, z) in tops and b.get(x, tops[(x, z)] + 1, z).is_air:
                    b.set(x, tops[(x, z)], z, block)
    return b
