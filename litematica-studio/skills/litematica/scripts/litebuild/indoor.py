"""Can a player live in this building? Walks through it from the outside: rooms nobody can reach,
doors that open onto nothing, dark floors where mobs appear, holes in the roof.

Heights are in sixteenths of a block, like the shapes. A player is 1.8 blocks high and jumps 1.25.
In doubt, the walk succeeds: a warning must be worth reading."""
import re
from bisect import bisect_left, bisect_right
from collections import Counter

from .blocks import AIR, DIRS, OPP

TALL, JUMP, DROP, FAR = 29, 20, 56, 10 ** 9
REACH = 32                # a wall further than this does not enclose a room
MAX_BLOCKS = 1_500_000
SIDES = ((1, 0), (-1, 0), (0, 1), (0, -1))
# A player goes through, opens it or slips past it
_PASS = re.compile(r"door$|gate$|button|torch|sign$|banner|rail$|vine|ladder|fire|wire$|lever|hook|plate$|fan$|liquid|bubble|portal|scaffolding|chain$|^lantern|_lantern$|rod$"
                   r"|candle$|flower|grass|pot$|skull|player_|bell$|pickle|egg$|frogspawn|vein$|multiface|lichen|spore|litter|web$|cocoa|crop|stem$")
_CLIMB = ("ladder", "vine", "cave_vines", "cave_vines_plant", "twisting_vines", "twisting_vines_plant", "weeping_vines", "weeping_vines_plant", "scaffolding", "water")


def _trap(st):
    return st.type in ("trapdoor", "weathering_copper_trap_door")


def _gate(st):
    return st.type == "fence_gate"


def _door(st):
    return st.type in ("door", "weathering_copper_door")


def _extent(st):
    """(bottom, top) of what stops a player in the middle of the cell, or None."""
    if st.opaque:
        return 0, 16
    if st.type != "jack_o_lantern" and not _trap(st) and _PASS.search(st.type):
        return None
    q = [e for e in st.boxes if len(e) == 6 and e[0] < 9 and e[3] > 7 and e[2] < 9 and e[5] > 7]
    if not q:
        return None
    return min(e[1] for e in q), 24 if st.type in ("fence", "wall") else max(e[4] for e in q)


class Walk:
    def __init__(s, b):
        s.b = b
        lo, hi = b.bounds()
        s.lo, s.hi = lo, hi
        cells = dict(b.solid())
        if b.terrain:
            for p, st in b.terrain.blocks.items():
                if p not in cells and lo[0] - 3 <= p[0] <= hi[0] + 3 and lo[2] - 3 <= p[2] <= hi[2] + 3 and lo[1] - 16 <= p[1] <= hi[1] + 3 and not st.is_air:
                    cells[p] = st
        s.cells = cells
        s.climb = {p for p, st in cells.items() if st.name in _CLIMB}
        cols, rows_x, rows_z, s.cover, s.sky = {}, {}, {}, {}, {}
        kinds = {}
        for p, st in cells.items():
            k = kinds.get(st)
            if k is None:
                e = _extent(st)
                k = kinds[st] = (e, (e is not None or _door(st) or _gate(st)) and "leaves" not in st.type, _trap(st))
            e, wall, trap = k
            x, y, z = p
            if y > s.sky.get((x, z), -FAR):
                s.sky[(x, z)] = y
            if trap and (x, y - 1, z) in s.climb:       # hatch at the top of a ladder
                s.climb.add(p)
                e = None
            if e:
                cols.setdefault((x, z), []).append((16 * y + e[0], 16 * y + e[1]))
            if wall:
                rows_x.setdefault((y, z), []).append(x)
                rows_z.setdefault((y, x), []).append(z)
                if y > s.cover.get((x, z), -FAR):
                    s.cover[(x, z)] = y
        for r in (rows_x, rows_z):
            for l in r.values():
                l.sort()
        s.rows_x, s.rows_z = rows_x, rows_z
        s.doors = [p for p, st in cells.items() if _door(st) and st.props["half"] == "lower" and p in b.blocks]
        s.ground = s._ground()
        # standing places of each column: {height of the feet: height of the ceiling}
        s.open = {} if b.terrain else {16 * s.ground: FAR}
        s.nodes, s.floor = {}, set()
        for (x, z), l in cols.items():
            l.sort()
            if not b.terrain and l[0][0] >= 16 * s.ground:
                l.insert(0, (-FAR, 16 * s.ground))
            out, top = {}, l[0][1]
            for a, e in l[1:] + [(FAR, FAR)]:
                if a - top >= TALL:
                    out[top] = a
                    s.floor.add((x, z, top))
                top = max(top, e)
            s.nodes[(x, z)] = out
        for x, y, z in s.climb:
            n = s.nodes.setdefault((x, z), dict(s.open))
            for f in (16 * y, 16 * y + 16):
                if f not in n:
                    a = max((g for g in n if g <= f), default=None)
                    if a is not None and n[a] - f >= TALL:
                        n[f] = n[a]

    def _ground(s):
        """Height of the ground around the building when no terrain tells it: the sill of its lowest outer door."""
        ys = [y for x, y, z in s.doors if any(not s.inside(x + DIRS[f][0], z + DIRS[f][2], 16 * y) for f in s.axis((x, y, z)))]
        return min(ys or [y for _, y, _ in s.doors] or [min(max(0, s.lo[1]), s.hi[1])])

    def axis(s, p):
        f = s.cells[p].props["facing"]
        return f, OPP[f]

    def walls(s, x, z, f):
        """On how many of the four sides a wall, a window or a door stands at eye level."""
        y = (f + 23) // 16
        n = 0
        for l, v in ((s.rows_x.get((y, z), ()), x), (s.rows_z.get((y, x), ()), z)):
            i, j = bisect_left(l, v), bisect_right(l, v)
            n += (i > 0 and v - l[i - 1] <= REACH) + (j < len(l) and l[j] - v <= REACH)
        return n

    def inside(s, x, z, f):
        return s.cover.get((x, z), -FAR) > (f + 23) // 16 and s.walls(x, z, f) >= 3

    def steps(s, x, z, f, c):
        for i, j in SIDES:
            q = (x + i, z + j)
            for g, d in s.nodes.get(q, s.open).items():
                if -DROP <= g - f <= JUMP and min(c, d) - max(f, g) >= TALL:
                    yield q[0], q[1], g, d
        n = s.nodes.get((x, z), s.open)
        y = f // 16
        for up, cell in ((16 * y + 16, y), (16 * ((f + 15) // 16) - 16, (f + 15) // 16 - 1)):
            if (x, cell, z) in s.climb:
                if up in n:
                    yield x, z, up, n[up]
                elif up < f:                            # last rung above a slab or a carpet
                    a = max((g for g in n if g < f), default=None)
                    if a is not None and f - a <= 16:
                        yield x, z, a, n[a]

    def reach(s):
        lo, hi = s.lo, s.hi
        x0, z0, x1, z1 = lo[0] - 1, lo[2] - 1, hi[0] + 1, hi[2] + 1
        todo = [(x, z) for x in range(x0, x1 + 1) for z in (z0, z1)] + [(x, z) for z in range(z0, z1 + 1) for x in (x0, x1)]
        todo = [(x, z, f, c) for x, z in todo for f, c in s.nodes.get((x, z), s.open).items() if c == FAR]
        for x, y, z in s.doors:                         # the terrain delivered with a building may be an island
            if y <= s.ground + 1 and not s.b.terrain:
                for d in s.axis((x, y, z)):
                    q = x + DIRS[d][0], z + DIRS[d][2]
                    todo += [(*q, f, c) for f, c in s.nodes.get(q, s.open).items() if abs(f - 16 * y) <= JUMP and not s.inside(*q, f)]
        seen = {t[:3] for t in todo}
        while todo:
            x, z, f, c = todo.pop()
            for t in s.steps(x, z, f, c):
                if t[:3] not in seen and x0 <= t[0] <= x1 and z0 <= t[1] <= z1:
                    seen.add(t[:3])
                    todo.append(t)
        return seen


def _groups(nodes):
    """Neighboring places of similar height."""
    left, cols = set(nodes), {}
    for x, z, f in nodes:
        cols.setdefault((x, z), []).append(f)
    out = []
    while left:
        todo = [left.pop()]
        g = list(todo)
        while todo:
            x, z, f = todo.pop()
            for i, j in SIDES:
                for h in cols.get((x + i, z + j), ()):
                    n = (x + i, z + j, h)
                    if n in left and abs(h - f) <= JUMP:
                        left.remove(n)
                        todo.append(n)
                        g.append(n)
        out.append(g)
    return sorted(out, key=lambda g: (-len(g), min(g)))


def _room(w, g):
    """Not a ledge or the top of a shelf: mostly 2 x 2 areas. Not a recess of the facade either: mostly closed on four sides."""
    s = {(x, z) for x, z, _ in g}
    wide = {(x + i, z + j) for x, z in s if (x + 1, z) in s and (x, z + 1) in s and (x + 1, z + 1) in s for i in (0, 1) for j in (0, 1)}
    return len(g) >= 9 and 2 * len(wide) >= len(s) and 2 * sum(w.walls(*n) == 4 for n in g) >= len(g)


def _ledge(w, g, seen):
    """Small and overlooking a room the player walks in: the top of a cupboard or of a shop window."""
    return len(g) < 25 and any((x + i, z + j, h) in seen and h < f and c >= f + TALL for x, z, f in g for i, j in SIDES
                               for h, c in w.nodes.get((x + i, z + j), {}).items())


def _feet(f):
    return -(-f // 16)


def _where(g):
    xs, zs = [n[0] for n in g], [n[1] for n in g]
    y = Counter(_feet(n[2]) for n in g).most_common(1)[0][0]
    return f"{len(g)} cells at y={int(y)}, x {min(xs)} to {max(xs)}, z {min(zs)} to {max(zs)}"


def _list(l, n=4):
    return "; ".join(l[:n]) + (f"; and {len(l) - n} more" if len(l) > n else "")


def check(b):
    """None if there is no interior, otherwise {"warnings", "floors": [(y, cells)], "closed": cells, "dark": cells}."""
    from .render import light_map
    if len(b.blocks) > MAX_BLOCKS:
        return None
    w = Walk(b)
    rooms = [g for g in _groups([n for n in w.floor if w.inside(*n)]) if _room(w, g)]
    if not rooms:
        return None
    warn, seen = [], w.reach()
    home = {n for g in rooms for n in g}

    shut = [g for g in _groups(home - seen) if _room(w, g) and not _ledge(w, g, seen)]
    if shut:
        warn.append(f"{len(shut)} indoor area(s) a player cannot reach: {_list([_where(g) for g in shut])}. Add a door, stairs or a ladder, or fill the space")

    stuck, drop = [], []
    for x, y, z in sorted(w.doors):
        ceil = min((a for a in (16 * v for v in range(y + 1, y + 3)) if (e := w.cells.get((x, a // 16, z))) and _extent(e)), default=FAR)
        for d in w.axis((x, y, z)):
            q = (x + DIRS[d][0], z + DIRS[d][2])
            n = w.nodes.get(q, w.open)
            if not n and b.terrain:
                continue
            if any(-DROP <= f - 16 * y <= JUMP and min(c, ceil) - max(f, 16 * y) >= TALL for f, c in n.items()):
                continue
            free = all(not ((e := w.cells.get((q[0], y + k, q[1]))) and _extent(e)) for k in (0, 1))
            (drop if free else stuck).append(f"{(x, y, z)} on its {d} side")
    if stuck:
        warn.append(f"door blocked: {_list(stuck)}")
    if drop:
        warn.append(f"door opening onto a drop: {_list(drop)}")

    lv = light_map(b, limit=FAR)
    dark = []
    for x, z, f in home & seen:
        y = f // 16
        if f % 16 == 0 and w.cells.get((x, y - 1, z), AIR).opaque and (x, y, z) not in w.cells and not lv.get((x, y, z)):
            dark.append((x, z, f))
    if len(dark) >= 3:
        warn.append(f"{len(dark)} indoor cells without any light, where mobs appear: {_list([_where(g) for g in _groups(dark)], 3)}")

    # open sky above a floor enclosed on all sides, and mostly surrounded by roofed floor
    sky = [n for n in w.floor if w.sky[n[:2]] <= (n[2] + 23) // 16 and w.walls(*n) == 4]
    holes = []
    for g in _groups(sky):
        s = set(g)
        edge = [(x + i, z + j, f) for x, z, f in g for i, j in SIDES if not any((x + i, z + j, h) in s for h in w.nodes.get((x + i, z + j), ()))]
        if len(g) <= 25 and 2 * sum(any((x, z, h) in home and abs(h - f) <= JUMP for h in w.nodes.get((x, z), ())) for x, z, f in edge) >= len(edge):
            holes.append(_where(g))
    if holes:
        warn.append(f"open sky above an indoor floor, hole in the roof? {_list(holes)}")

    count = Counter(_feet(f) for _, _, f in home)
    floors = []
    for y, n in count.most_common():                    # tables and steps belong to the floor next to them
        if n >= 6 and all(abs(y - v) > 2 for v, _ in floors):
            floors.append((int(y), n))
    cell = lambda l: {(x, int(_feet(f)), z) for x, z, f in l}
    return {"warnings": warn, "floors": sorted(floors), "closed": cell(n for g in shut for n in g), "dark": cell(dark)}
