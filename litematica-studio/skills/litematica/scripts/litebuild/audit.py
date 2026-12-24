"""Checks a build: requirements (errors) and common visual flaws (warnings).

Errors block the delivery. Warnings point at a place to look at in the render:
they do not replace the eye, and a deliberate one (a wall left bare on purpose) may stay."""
import fnmatch
import re
from collections import Counter, deque

from . import blocks as B
from . import indoor, redstone
from .blocks import AIR, DIRS, OPP, light

_FALL = ("sand", "red_sand", "gravel", "anvil", "chipped_anvil", "damaged_anvil", "suspicious_sand", "suspicious_gravel", "dragon_egg")
_SOIL = ("grass_block", "dirt", "podzol", "coarse_dirt", "rooted_dirt", "moss_block", "pale_moss_block", "mud", "farmland", "mycelium", "muddy_mangrove_roots", "clay")
_PLANT = ("flower", "tall_flower", "double_plant", "tall_grass", "sapling", "bush", "flower_bed", "eyeblossom", "azalea")
_SOFT = ("water", "snow", "vine", "short_grass", "grass", "fern", "large_fern", "tall_grass", "dead_bush", "leaf_litter", "seagrass", "tall_seagrass", "kelp", "kelp_plant", "glow_lichen", "fire")

# data sheet required for a farm: b.farm(...)
SHEET = {"rate": "computed theoretical rate, with its assumptions", "criterion": "what is optimized: per hour, area, hopper or cost", "bottleneck": "step that limits the rate",
         "source": 'address of the design, or "theory"', "compared": "at least two designs compared, each with its rate in numbers",
         "conditions": "where to put it: biome, height, position of the player, areas to light up", "status": 'what is confirmed in game for this version, and by whom; otherwise "not confirmed"'}
_NUM = re.compile(r"\d")


def _match(name, pats):
    return any(fnmatch.fnmatch(name, p) for p in ([pats] if isinstance(pats, str) else pats))


def _support(b, p, st, floor):
    """Name of the missing support, or None."""
    x, y, z = p
    near = lambda d: b.around(x + DIRS[d][0], y + DIRS[d][1], z + DIRS[d][2])
    t, pr, n = st.type, st.props, st.name
    below = near("down")
    if n in _FALL or n.endswith("_concrete_powder"):
        if below.is_air and y > floor and b.terrain is None and not any((x, k, z) in b.blocks and not b.blocks[(x, k, z)].is_air for k in range(floor, y)):
            return None              # nothing lower in the column: the player's ground, absent from the file
        return "falling block, nothing below" if below.is_air and y > floor else None
    if t in ("wall_torch", "ladder", "wall_sign", "wall_banner", "redstone_wall_torch"):
        return None if near(OPP[pr["facing"]]).full(pr["facing"]) or (t in ("wall_sign", "wall_banner") and not near(OPP[pr["facing"]]).is_air) else "supporting wall missing"
    if t in ("torch", "redstone_torch"):
        return "ground missing" if below.is_air else None
    if t in ("door", "weathering_copper_door") and pr["half"] == "lower":
        return None if below.full("up") else "ground missing under the door"
    if t in ("wool_carpet", "carpet", "mossy_carpet", "pressure_plate", "weighted_pressure_plate", "flower_pot", "candle"):
        return "ground missing" if below.is_air else None
    if t in ("button", "lever"):
        d = {"floor": "down", "ceiling": "up"}.get(pr["face"]) or OPP[pr["facing"]]
        return "support missing" if near(d).is_air else None
    if "lantern" in t and "hanging" in pr:
        return "hanging in mid-air" if near("up" if pr["hanging"] == "true" else "down").is_air else None
    if t in _PLANT and pr.get("half") != "upper" and n not in ("dead_bush", "red_shrub"):
        return None if below.name in _SOIL else f"plant placed on {below.name}"
    return None


def _pieces(pos, terrain=None):
    """Connected pieces (diagonals included): [(size, lowest point, rests on the terrain)], largest first.
    Works with vertical runs, so it is fast even on a million blocks."""
    cols = {}
    for x, y, z in pos:
        cols.setdefault((x, z), []).append(y)
    runs, at = [], {}
    for (x, z), ys in cols.items():
        ys.sort()
        a = p = ys[0]
        for y in ys[1:] + [None]:
            if y is None or y != p + 1:
                at.setdefault((x, z), []).append(len(runs))
                runs.append((a, p, x, z))
                a = y
            p = y
    up = list(range(len(runs)))

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for (x, z), l in at.items():
        for q in ((x + 1, z), (x, z + 1), (x + 1, z + 1), (x + 1, z - 1)):
            m = at.get(q)
            i = j = 0
            while m and i < len(l) and j < len(m):
                u, v = runs[l[i]], runs[m[j]]
                if u[0] <= v[1] + 1 and v[0] <= u[1] + 1:
                    up[root(l[i])] = root(m[j])
                if u[1] < v[1]:
                    i += 1
                else:
                    j += 1
    out = {}
    for i, (a, e, x, z) in enumerate(runs):
        r = root(i)
        n, low, held = out.get(r, (0, (x, a, z), False))
        held = held or bool(terrain) and any((x + i, y + j, z + k) in terrain for y in range(a, e + 1) for i, j, k in DIRS.values())
        out[r] = (n + e - a + 1, min(low, (x, a, z), key=lambda t: (t[1], t[0], t[2])), held)
    return sorted(out.values(), reverse=True)


def _flat_walls(b, pos):
    """Largest perfectly flat vertical surfaces, by direction."""
    out = []
    for d in ("south", "north", "east", "west"):
        v = DIRS[d]
        ax, u = (2, 0) if v[2] else (0, 2)
        planes = {}
        for p in pos:
            q = (p[0] + v[0], p[1], p[2] + v[2])
            if b.blocks.get(q, AIR).is_air and pos[p].opaque:
                planes.setdefault(p[ax], set()).add((p[u], p[1]))
        for c, cells in planes.items():
            while cells:
                s0 = cells.pop()
                comp, q = [s0], deque([s0])
                while q:
                    i, j = q.popleft()
                    for n in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                        if n in cells:
                            cells.remove(n)
                            comp.append(n)
                            q.append(n)
                if len(comp) >= 40:
                    xs, ys = [i for i, _ in comp], [j for _, j in comp]
                    w, h = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
                    names = Counter(b.get(*((i, j, c) if ax == 2 else (c, j, i))).name for i, j in comp)
                    big = _rect(set(comp), min(xs), max(xs), min(ys), max(ys))
                    out.append(dict(dir=d, at=c, n=len(comp), w=w, h=h, u=min(xs), y=min(ys), rect=big, top=names.most_common(1)[0], axis="z" if ax == 2 else "x"))
    return sorted(out, key=lambda e: -e["rect"][0])


def _rect(cells, x0, x1, y0, y1):
    """Largest full rectangle (area, x, y, w, h) in a set of cells."""
    H, best = [0] * (x1 - x0 + 2), (0, 0, 0, 0, 0)
    for y in range(y0, y1 + 1):
        st = []
        for i in range(x1 - x0 + 2):
            H[i] = H[i] + 1 if i <= x1 - x0 and (x0 + i, y) in cells else 0
            s = i
            while st and st[-1][1] >= H[i]:
                s, h = st.pop()
                if h * (i - s) > best[0]:
                    best = (h * (i - s), x0 + s, y - h + 1, i - s, h)
            st.append((s, H[i]))
    return best


def _world(b, pos, err, warn):
    """Meeting with the captured terrain: protected areas, covered existing blocks, overflow."""
    for g in b.guarded:
        bad = [p for p in pos if g[0] <= p[0] <= g[3] and g[1] <= p[1] <= g[4] and g[2] <= p[2] <= g[5]]
        if bad:
            err.append(f"{len(bad)} blocks in the protected area {list(g)}, e.g. {bad[:3]}")
    if not b.terrain:
        return
    old, z, out = Counter(), b.terrain.zone, 0
    first = {}
    for p, st in pos.items():
        t = b.terrain.blocks.get(p)
        if t is not None and t.name != st.name and t.type not in _PLANT and t.name not in _SOFT:
            old[t.name] += 1
            first.setdefault(t.name, p)
        out += not (z[0] <= p[0] <= z[3] and z[1] <= p[1] <= z[4] and z[2] <= p[2] <= z[5]) or (p[0], p[2]) in b.terrain.absent
    if old:
        warn.append(f"{sum(old.values())} blocks take the place of existing blocks, which the player will have to break: "
                    + ", ".join(f"{n} {k} (e.g. {first[k]})" for k, n in old.most_common(8)))
    if out:
        warn.append(f"{out} blocks outside the captured area: what lies below is unknown, capture a wider one")


def audit(b):
    c = b.checks
    err, warn = [], []
    pos = dict(b.solid())
    lo, hi = b.bounds()
    size = b.size()
    cnt = Counter(st.name for st in pos.values())
    kind = c.get("kind", "building")

    # --- requirements
    names = ("width (x)", "height (y)", "depth (z)")
    for i in range(3):
        w = (c.get("size") or (None,) * 3)[i]
        if w is not None and abs(size[i] - w) > c.get("tolerance", 0):
            err.append(f"{names[i]} = {size[i]}, requested {w}")
        w = (c.get("max_size") or (None,) * 3)[i]
        if w is not None and size[i] > w:
            err.append(f"{names[i]} = {size[i]}, maximum {w}")
        w = (c.get("min_size") or (None,) * 3)[i]
        if w is not None and size[i] < w:
            err.append(f"{names[i]} = {size[i]}, minimum {w}")
    for part, want in (c.get("part_size") or {}).items():
        ps = [p for p in pos if b.parts.get(p) == part]
        for i in range(3):
            if ps and want[i] is not None:
                k = max(p[i] for p in ps) - min(p[i] for p in ps) + 1
                if abs(k - want[i]) > c.get("tolerance", 0):
                    err.append(f'part "{part}": {names[i]} = {k}, requested {want[i]}')
        if not ps:
            err.append(f'requested element missing: "{part}"')
    for pat, n in (c.get("must_have") or {}).items():
        k = sum(v for m, v in cnt.items() if _match(m, pat.split("|")))
        if k < n:
            err.append(f"requested: at least {n} × {pat}, found {k}")
    for pat in c.get("forbid") or ():
        bad = [m for m in cnt if _match(m, pat)]
        if bad:
            err.append(f"forbidden block: {', '.join(bad)}")
    if c.get("only"):
        bad = [m for m in cnt if not _match(m, c["only"])]
        if bad:
            err.append(f"blocks outside the imposed palette: {', '.join(bad)}")
    if c.get("max_blocks") and len(pos) > c["max_blocks"]:
        err.append(f"{len(pos)} blocks, maximum {c['max_blocks']}")
    have = Counter(b.parts.get(p) for p in pos)
    for p in c.get("parts") or ():
        if not have.get(p):
            err.append(f'requested element missing: "{p}"')
    if c.get("symmetric"):
        i = "xyz".index(c["symmetric"])
        m = c.get("symmetric_at", (lo[i] + hi[i]) / 2)
        bad = []
        for p, st in pos.items():
            q = list(p)
            q[i] = int(2 * m - p[i])
            if b.get(*q).name != st.name:
                bad.append(p)
        if bad:
            err.append(f"{c['symmetric']} symmetry broken on {len(bad)} blocks, e.g. {bad[:3]}")

    # --- blocks that cannot hold
    miss = {}
    for p, st in pos.items():
        if st.type not in ("block", "stair", "slab"):
            m = _support(b, p, st, lo[1])
            if m:
                miss.setdefault((st.name, m), []).append(p)
        elif st.name in _FALL:
            m = _support(b, p, st, lo[1])
            if m:
                miss.setdefault((st.name, m), []).append(p)
    for (n, m), l in miss.items():
        err.append(f"{len(l)} × {n}: {m}, e.g. {l[:3]}")

    # --- redstone and farms
    red = redstone.check(b)
    if red:
        err += red["errors"]
        (err if kind in redstone.TECH else warn).extend(red["logic"])
        warn += red["warnings"]
        if red["logic"] and kind not in redstone.TECH:
            warn.append('circuit flaws above: if the redstone has to work, declare b.spec(kind="redstone")')
    if kind in ("farm", "duplication"):
        for k, what in SHEET.items():
            if kind == "duplication" and k not in ("source", "status"):
                continue
            v = b.sheet.get(k)
            if not v or k == "compared" and (isinstance(v, str) or len(v) < 2 or not all(_NUM.search(str(x)) for x in v)) or k == "rate" and not _NUM.search(str(v)) \
                    or k == "source" and not re.search(r"https?://|\.litematic|theory", str(v), re.I):
                err.append(f"sheet: {k} missing or incomplete ({what}), to be given in b.farm(...)")
            elif re.search(r"guarantee|100 ?%|perfect|unbeatable", str(v), re.I):
                err.append(f'sheet: {k} promises what nothing proves; give a sourced measurement or "not confirmed"')

    # --- detached pieces
    ground = b.terrain.blocks if b.terrain else None
    comps = _pieces(pos, ground)
    if (len(comps) > 1 or ground) and not c.get("floating_ok"):
        air = [k for k in comps if not k[2]] if ground else [k for k in comps[1:] if k[1][1] > lo[1]]
        if air:
            warn.append(f"{len(air)} detached floating piece(s): " + ", ".join(f"{n} blocks near {p}" for n, p, _ in air[:5]))
    _world(b, pos, err, warn)

    # --- life inside
    home = None
    if kind == "building" and c.get("habitable", "kind" in c or not red):
        home = indoor.check(b)
        if home:
            warn += home["warnings"]

    # --- visual flaws
    seen = b.shell()
    vis = Counter(st.name for st in seen.values())
    tot = sum(vis.values())
    stats = {"blocks": len(pos), "size": size, "different blocks": len(cnt), "light sources": sum(1 for st in pos.values() if light(st) > 6)}
    if home and home["floors"]:
        stats["floors"] = ", ".join(f"y={y}" for y, _ in home["floors"])
    if kind == "building" and tot > 150:
        area = max(1, (hi[0] - lo[0] + 1) * (hi[1] - lo[1] + 1), (hi[2] - lo[2] + 1) * (hi[1] - lo[1] + 1))
        flat = _flat_walls(b, seen)
        stats["largest flat rectangle"] = f"{flat[0]['rect'][3]}x{flat[0]['rect'][4]}" if flat else "none"
        for f in flat[:4]:
            a, u, y, w, h = f["rect"]
            if a >= 45 and min(w, h) >= 5:
                p = (u, y, f["at"]) if f["axis"] == "z" else (f["at"], y, u)
                part = b.parts.get(p)
                warn.append(f"flat wall {w}x{h} facing {f['dir']} from {p}" + (f' (part "{part}")' if part else "") + f", mostly {f['top'][0]}: add relief, openings or structure")
        top, n = vis.most_common(1)[0]
        if n / tot > .55:
            warn.append(f"{top} covers {100 * n // tot} % of the visible blocks: vary the palette (secondary, accent, wear)")
        det = sum(1 for st in seen.values() if not st.cube) / tot
        stats["detail blocks"] = f"{100 * det:.0f} %"
        if det < .10:
            warn.append(f"only {100 * det:.0f} % detail blocks (stairs, slabs, walls, trapdoors...): very cubic silhouette")
        if not stats["light sources"]:
            warn.append("no light source")
        # salt and pepper: visible cubes without any identical visible neighbor
        cub = [p for p, st in seen.items() if st.opaque]
        iso_ = sum(1 for p in cub if not any(b.get(p[0] + v[0], p[1] + v[1], p[2] + v[2]) is pos[p] for v in DIRS.values()))
        if cub and iso_ / len(cub) > .33:
            warn.append(f"{100 * iso_ // len(cub)} % of the visible cubes are isolated: texture too noisy, raise `scale` in mix() or reduce the palette")
    lv = [p for p, st in pos.items() if "leaves" in st.type and st.props.get("persistent") == "false" and p in b.parts]
    if lv:
        warn.append(f"{len(lv)} non-persistent leaves: they will decay")
    return {"errors": err, "warnings": warn, "stats": stats, "palette": vis.most_common(12), "indoor": home}


def text(r, b):
    o = [f"== {b.name} | {' x '.join(map(str, r['stats']['size']))} (x, y, z) | Minecraft {b.mc}"]
    o.append("   " + " | ".join(f"{k}: {v}" for k, v in r["stats"].items() if k != "size"))
    o.append("   visible: " + ", ".join(f"{n} {k}" for n, k in r["palette"]))
    ps = Counter(b.parts.get(p) for p, _ in b.solid())
    if any(ps):
        o.append("   parts: " + ", ".join(f"{k} {v}" for k, v in ps.most_common(14) if k))
    o += [f" ERROR  {e}" for e in r["errors"]] + [f" warning  {w}" for w in r["warnings"]]
    o += [f"   {k}: {v if isinstance(v, str) else '; '.join(map(str, v)) if isinstance(v, (list, tuple)) else v}" for k, v in b.sheet.items()]
    if not r["errors"] and not r["warnings"]:
        o.append(" No known flaw found.")
    if redstone.check(b) is not None:
        o.append(" Redstone and farms: static check only, nothing has run in game.")
    return "\n".join(o)


def diff(a, b, allowed=None):
    """Compares two builds in the same frame. allowed=(x0,y0,z0,x1,y1,z1): area where changes were requested."""
    ch = {}
    for p in set(a.blocks) | set(b.blocks):
        u, v = a.get(*p), b.get(*p)
        if u is not v and not (u.is_air and v.is_air):
            ch[p] = "added" if u.is_air else "removed" if v.is_air else "changed"
    out = [p for p in ch if allowed and not all(allowed[i] <= p[i] <= allowed[i + 3] for i in range(3))]
    return ch, out
