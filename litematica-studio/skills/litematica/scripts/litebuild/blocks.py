"""Block registry: validation, complete states, shapes, colors, rotation and mirror.

The data comes from the official Minecraft reports (1.20.1 to 26.4.1).
A block that is unknown or missing from the target version raises an error with suggestions:
otherwise Litematica would silently replace it with air.
"""
import difflib
import fnmatch
import json
import os
import re
from pathlib import Path

_D = json.loads((Path(__file__).parent / "data" / "blocks.json").read_text("utf-8"))
BLOCKS = _D["blocks"]
SHAPES = _D["shapes"]
PATTERNS = _D["patterns"]
VERSIONS = _D["versions"]  # [[name, data_version], ...]

# Other releases: known data version, and the registry with the same blocks. Without the latter, the closest earlier registry.
_OTHER = {"1.18.2": 2975, "1.19.4": 3337, "1.20": 3463, "1.20.3": 3698, "1.20.5": 3837, "1.21": 3953, "1.21.2": 4080, "1.21.6": 4435, "1.21.7": 4438,
          "1.21.9": 4554, "26.1": 4786, "26.1.1": 4788, "26.4": 5136}
_SAME = {"1.20": "1.20.1", "1.20.3": "1.20.4", "1.20.5": "1.20.6", "1.21": "1.21.1", "1.21.2": "1.21.3", "1.21.6": "1.21.8", "1.21.7": "1.21.8",
         "1.21.9": "1.21.10", "26.1": "26.1.2", "26.1.1": "26.1.2", "26.4": "26.4.1"}
RENAMED = {"grass": "short_grass", "chain": "iron_chain", "iron_chain": "chain", "sign": "oak_sign", "wood": "oak_wood", "planks": "oak_planks",
           "stone_brick": "stone_bricks", "brick": "bricks", "wooden_door": "oak_door", "snow_layer": "snow", "red_nether_brick": "red_nether_bricks"}

# The same block under the name of another version
TWINS = {"grass": "short_grass", "short_grass": "grass", "chain": "iron_chain", "iron_chain": "chain"}
# In the files of 1.20.3 to 1.20.6 already, but only behind the experimental switch of 1.21
_NEW_1_21 = re.compile(r"tuff_|polished_tuff|chiseled_tuff|chiseled_copper|copper_(bulb|grate|door|trapdoor)|heavy_core|vault|trial_spawner|crafter")

DIRS = {"north": (0, 0, -1), "south": (0, 0, 1), "west": (-1, 0, 0), "east": (1, 0, 0), "up": (0, 1, 0), "down": (0, -1, 0)}
CW = {"north": "east", "east": "south", "south": "west", "west": "north", "up": "up", "down": "down"}
CCW = {v: k for k, v in CW.items()}
OPP = {"north": "south", "south": "north", "east": "west", "west": "east", "up": "down", "down": "up"}


class BlockError(ValueError):
    pass


def data_version(mc):
    for n, d in VERSIONS:
        if n == mc:
            return d
    if mc in _OTHER:
        return _OTHER[mc]
    raise BlockError(f"Unknown Minecraft version: {mc}. Known: {', '.join([n for n, _ in VERSIONS] + list(_OTHER))}")


def _default():
    """1.21.11, or the version being played when the mod gives it; the closest earlier one if it came out after this file."""
    mc = os.environ.get("LITEMATICA_MC", "1.21.11")
    number = lambda v: tuple(map(int, re.findall(r"\d+", v)[:3]))
    known = sorted([n for n, _ in VERSIONS] + list(_OTHER), key=number)
    return mc if mc in known else next((n for n in reversed(known) if number(n) <= number(mc)), known[0])


DEFAULT_MC = _default()


def _vindex(mc):
    dv = data_version(_SAME.get(mc, mc))
    return max([i for i, (_, d) in enumerate(VERSIONS) if d <= dv] or [0])


def available(name, mc=DEFAULT_MC):
    e = BLOCKS.get(name)
    if not e:
        return False
    i = _vindex(mc)
    if data_version(mc) < 3953 and _NEW_1_21.search(name):
        return False
    return e.get("s", 0) <= i <= e.get("u", 99)


def suggest(name, mc=DEFAULT_MC, n=5):
    pool = [b for b in BLOCKS if available(b, mc)]
    out = []
    if name in RENAMED and available(RENAMED[name], mc):
        out.append(RENAMED[name])
    words = set(name.split("_"))
    out += difflib.get_close_matches(name, pool, n=n, cutoff=0.72)
    out += sorted((b for b in pool if len(words & set(b.split("_"))) >= max(1, len(words) - 1)), key=lambda b: abs(len(b) - len(name)))[:n]
    return list(dict.fromkeys(out))[:n]


_cache = {}


class State:
    """Complete, unique block state (compare with `is`)."""
    __slots__ = ("name", "props", "key", "type", "boxes", "_full", "e", "is_air", "cube", "opaque", "lum")

    def __init__(s, name, props):
        s.name, s.props, e = name, props, BLOCKS[name]
        s.e, s.type = e, e["t"]
        s.key = name + ("[" + ",".join(f"{k}={v}" for k, v in props.items()) + "]" if props else "")
        pat = PATTERNS[e["g"]]
        i = 0
        if len(pat) > 1:
            for k, vals in e["p"].items():
                i = i * len(vals) + vals.index(props[k])
        s.boxes = SHAPES[pat[i]]
        s._full = {}
        s.is_air = s.type == "air"
        s.cube = s.boxes == [[0, 0, 0, 16, 16, 16]]  # fills exactly the cube
        s.opaque = s.cube and not e.get("a") and s.type not in ("transparent", "waterlogged_transparent", "liquid") and "leaves" not in s.type
        s.lum = _light(name, props)

    def __repr__(s):
        return s.key

    def with_(s, **props):
        return state(s, **props)

    def full(s, face):
        """Fully covered face (same as isFaceSturdy)."""
        r = s._full.get(face)
        if r is None:
            ax = {"x": 0, "y": 1, "z": 2}["y" if face in ("up", "down") else "x" if face in ("east", "west") else "z"]
            hi = face in ("up", "south", "east")
            a, b = [i for i in range(3) if i != ax]
            cells = set()
            for q in s.boxes:
                if len(q) == 6 and (q[ax + 3] == 16 if hi else q[ax] == 0):
                    cells.update((i, j) for i in range(int(q[a]), int(q[a + 3])) for j in range(int(q[b]), int(q[b + 3])))
            r = s._full[face] = len(cells) == 256
        return r

    def color(s, face="side"):
        c = s.e.get("c") or [[128, 128, 128]] * 2
        if s.name == "redstone_wire":
            return [90 + 11 * int(s.props["power"]), 0, 0]
        f = _FRONT.get(s.name)
        if f:                                  # distinct front and back: the orientation can be read on the image
            to = s.props.get("facing") or s.props["orientation"].split("_")[0]
            return list(f[0]) if face == to else list(f[1]) if face == OPP[to] else c[1]
        return c[0] if face == "up" else c[2] if face == "down" and len(c) > 2 else c[1]


_FRONT = {"observer": ((60, 60, 70), (215, 40, 40)), "piston": ((190, 150, 95), (70, 70, 70)), "sticky_piston": ((110, 190, 90), (70, 70, 70)),
          "dropper": ((25, 25, 25), (165, 165, 165)), "dispenser": ((25, 25, 60), (165, 165, 165)), "crafter": ((150, 90, 50), (165, 165, 165))}


def state(spec, **props):
    """state("oak_stairs[facing=east]"), state("oak_stairs", facing="east") or state(State, half="top")."""
    if isinstance(spec, State):
        if not props:
            return spec
        base, name = dict(spec.props), spec.name
    else:
        k = (spec, tuple(sorted(props.items()))) if props else spec
        hit = _cache.get(k)
        if hit is not None:
            return hit
        name, base = spec, {}
        if "[" in name:
            name, rest = name.rstrip("]").split("[", 1)
            base = dict(p.split("=", 1) for p in rest.split(",") if p)
        name = name.strip().split(":", 1)[-1]
    e = BLOCKS.get(name)
    if e is None:
        raise BlockError(f'Unknown block: "{name}". Close: {", ".join(suggest(name)) or "none"}')
    given = {**base, **{a: str(b).lower() for a, b in props.items() if b is not None}}
    P = e.get("p", {})
    for a, b in given.items():
        if a not in P:
            raise BlockError(f'"{name}" has no property "{a}". Available: {", ".join(P) or "none"}')
        if b not in P[a]:
            raise BlockError(f'"{name}": {a}={b} is invalid. Values: {", ".join(P[a])}')
    full = {a: given.get(a, P[a][e["d"][i]]) for i, a in enumerate(P)}
    if "leaves" in e["t"] and "persistent" not in given and "persistent" in P:
        full["persistent"] = "true"  # otherwise the leaves decay
    ck = name + "|" + ",".join(full.values())
    st = _cache.get(ck)
    if st is None:
        st = _cache[ck] = State(name, full)
    if not isinstance(spec, State):
        _cache[k] = st
    return st




def rotate(st, k):
    """k clockwise quarter turns seen from above (north -> east)."""
    k %= 4
    if not k or not st.props:
        return st
    out = {}
    for a, b in st.props.items():
        if a in ("facing", "horizontal_facing") and b in CW:
            for _ in range(k):
                b = CW[b]
        elif a in CW and a not in ("up", "down"):
            for _ in range(k):
                a = CW[a]
        elif a == "axis" and k % 2 and b in "xz":
            b = "z" if b == "x" else "x"
        elif a == "rotation":
            b = str((int(b) + 4 * k) % 16)
        elif a == "orientation" or (a == "shape" and "_" in b and "stair" not in st.type):
            for _ in range(k):
                b = "_".join(CW.get(w, w) for w in b.split("_"))
            b = {"south_north": "north_south", "west_east": "east_west", "east_south": "south_east", "west_south": "south_west",
                 "west_north": "north_west", "east_north": "north_east"}.get(b, b) if a == "shape" else b
        out[a] = b
    return state(st, **out)


def mirror(st, axis):
    """axis="x" swaps east/west, axis="z" swaps north/south."""
    if not st.props:
        return st
    m = {"east": "west", "west": "east"} if axis == "x" else {"north": "south", "south": "north"}
    lr = {"left": "right", "right": "left", "inner_left": "inner_right", "inner_right": "inner_left", "outer_left": "outer_right", "outer_right": "outer_left"}
    out = {}
    for a, b in st.props.items():
        if a == "facing":
            b = m.get(b, b)
        elif a in m:
            a = m[a]
        elif a == "rotation":
            b = str(((16 if axis == "x" else 8) - int(b)) % 16)
        elif a == "hinge" or (a == "shape" and "stair" in st.type) or (a == "type" and b in lr):
            b = lr.get(b, b)
        elif a == "orientation" or a == "shape":
            b = "_".join(m.get(w, w) for w in b.split("_"))
            b = {"south_north": "north_south", "west_east": "east_west"}.get(b, b)
        out[a] = b
    return state(st, **out)


# --- families and colors -------------------------------------------------

def variant(block, kind):
    """variant("stone_bricks", "stairs") -> "stone_brick_stairs". kind: stairs, slab, wall, fence, trapdoor, log..."""
    n = block.name if isinstance(block, State) else block.split("[")[0].split(":")[-1]
    root = re.sub(r"_(planks|block)$", "", n)
    for r in (n, root, re.sub(r"s$", "", n), re.sub(r"^(stripped_)?(.*)_(log|wood|stem|hyphae)$", r"\2", n), n.replace("_block", ""), "smooth_" + root):
        if f"{r}_{kind}" in BLOCKS:
            return f"{r}_{kind}"
    raise BlockError(f'"{n}" has no "{kind}" variant. Existing: {", ".join(b for b in BLOCKS if b.endswith("_" + kind) and b.split("_")[0] == n.split("_")[0]) or "none"}')


def oklab(rgb):
    r, g, b = ((c / 255) ** 2.2 for c in rgb)
    l = (0.4122 * r + 0.5363 * g + 0.0515 * b) ** (1 / 3)
    m = (0.2119 * r + 0.6807 * g + 0.1074 * b) ** (1 / 3)
    s = (0.0883 * r + 0.2817 * g + 0.6300 * b) ** (1 / 3)
    return (0.2105 * l + 0.7936 * m - 0.0041 * s, 1.9780 * l - 2.4286 * m + 0.4506 * s, 0.0259 * l + 0.7828 * m - 0.8087 * s)


def dist2(p, q):
    """Distance between two OKLab colors. Hue weighs more than lightness: a bright red must give dark red, not orange."""
    da, db = p[1] - q[1], p[2] - q[2]
    dc = (p[1] ** 2 + p[2] ** 2) ** .5 - (q[1] ** 2 + q[2] ** 2) ** .5
    return (p[0] - q[0]) ** 2 + 2.5 * dc * dc + 9 * max(0, da * da + db * db - dc * dc)


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


_SKIP = re.compile(r"command|structure|jigsaw|spawner|barrier|bedrock|infested|_ore$|reinforced|test_|shulker|vault|crafter|observer|piston|furnace|smoker|"
                   r"dispenser|dropper|crafting|table|loom|note_block|jukebox|tnt|sponge|ice|suspicious|frosted|budding|beehive|bee_nest|bookshelf|respawn|beacon|"
                   r"target|sculk|pumpkin|lantern|melon|froglight|glowstone|lamp|shroomlight|magma|farmland|dirt_path|dried_|command|lodestone|composter|barrel|slime|honey|"
                   r"mushroom_stem|portal|_leaves|glazed|spike|mycelium|podzol|nylium|grass_block|kelp|hay|creaking|powder|sand$|gravel|cauldron|copper_bulb|snow_block|soul")
FAMILIES = {"concrete": r"_concrete$", "wool": r"_wool$", "terracotta": r"^(\w+_)?terracotta$", "planks": r"_planks$",
            "stone": r"stone|deepslate|andesite|diorite|granite|tuff|blackstone|basalt|calcite|bricks|quartz|mud|prismarine|purpur", "powder": r"_concrete_powder$"}


def solid_blocks(families=None, mc=DEFAULT_MC, max_noise=26):
    """Full, stable cubes. families: list among FAMILIES or patterns ("*_wool")."""
    out = []
    for n, e in BLOCKS.items():
        if not available(n, mc) or not state(n).opaque:
            continue
        if families:
            if not any(re.search(FAMILIES[f], n) if f in FAMILIES else fnmatch.fnmatch(n, f) for f in families) or "glazed" in n:
                continue
            if _SKIP.search(n) and "powder" not in families and n not in families:
                continue
        elif _SKIP.search(n) or e.get("n", 0) > max_noise:
            continue
        out.append(n)
    return out


def color_of(c):
    """RGB color of a hex code (with or without #) or of a block name."""
    if c.startswith("#") or re.fullmatch("[0-9a-fA-F]{6}", c):
        return hex_rgb(c)
    e = BLOCKS.get(c.split(":", 1)[-1])
    if e is None or "c" not in e:
        raise BlockError(f'Unknown color or block: "{c}". Close: {", ".join(suggest(c)) or "none"}')
    return e["c"][1]


def nearest(rgb, n=5, families=None, mc=DEFAULT_MC, max_noise=26):
    """Full blocks closest to a color (hex or rgb), OKLab perception."""
    t = oklab(hex_rgb(rgb) if isinstance(rgb, str) else rgb)
    d = [(dist2(t, oklab(BLOCKS[b_]["c"][1])), b_) for b_ in solid_blocks(families, mc, max_noise)]
    return [b for _, b in sorted(d)[:n]]


def ramp(a, b, n=5, families=None, mc=DEFAULT_MC):
    """Gradient of n blocks between two blocks or colors, without duplicates."""
    A, B = oklab(color_of(a)), oklab(color_of(b))
    a, b = (c.split(":", 1)[-1] for c in (a, b))
    pool = {x: oklab(BLOCKS[x]["c"][1]) for x in solid_blocks(families, mc)}
    out = []
    for i in range(n):
        t = i / max(1, n - 1)
        if i in (0, n - 1) and (a if i == 0 else b) in BLOCKS:
            out.append(a if i == 0 else b)
            continue
        q = [u + (v - u) * t for u, v in zip(A, B)]
        out.append(min((x for x in pool if x not in out), key=lambda x: dist2(q, pool[x])))
    return out


LIGHT = {"sea_lantern": 15, "glowstone": 15, "shroomlight": 15, "lantern": 15, "jack_o_lantern": 15, "beacon": 15, "end_rod": 14, "torch": 14, "wall_torch": 14, "lava": 15,
         "ochre_froglight": 15, "verdant_froglight": 15, "pearlescent_froglight": 15, "soul_lantern": 10, "soul_torch": 10, "soul_wall_torch": 10, "crying_obsidian": 10,
         "magma_block": 3, "amethyst_cluster": 5, "glow_lichen": 7, "enchanting_table": 7, "fire": 15, "soul_fire": 10, "conduit": 15, "nether_portal": 11, "firefly_bush": 2}


def _light(n, p):
    if n in LIGHT:
        return LIGHT[n]
    if "campfire" in n:
        return (10 if "soul" in n else 15) if p.get("lit") == "true" else 0
    if n.endswith("copper_lantern"):
        return 15
    if n.endswith(("copper_torch", "copper_wall_torch")):
        return 14
    if p.get("lit") == "true":
        if "candle" in n:
            return 3 * int(p.get("candles", 1))
        if "bulb" in n:
            return 15 if not re.search("exposed|weathered|oxidized", n) else 12 if "exposed" in n else 8 if "weathered" in n else 4
        if "lamp" in n:
            return 15
        return 13 if "furnace" in n or n == "smoker" else 7
    if n == "respawn_anchor":
        return [0, 3, 7, 11, 15][int(p["charges"])]
    if n in ("cave_vines", "cave_vines_plant") and p.get("berries") == "true":
        return 14
    if n == "sea_pickle" and p.get("waterlogged") == "true":
        return 3 + 3 * int(p["pickles"])
    return 0


def light(st):
    """Emitted light level (0 to 15)."""
    return st.lum


AIR = state("air")
