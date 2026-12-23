"""Static checks of redstone and farms: connections, signal, supports, scenarios.

This module computes STABLE states. It simulates neither ticks, nor short pulses, nor moving pistons, nor entities.
"No error" means "no known error", never "it works in game"."""
from . import nbt
from .blocks import AIR, CCW, CW, DIRS, OPP, state

H = ("north", "east", "south", "west")
_NOT = ("observer", "piston", "sticky_piston", "redstone_block", "tnt", "glowstone", "sea_lantern", "beacon")   # full but not conductive
_CONT = ("hopper", "chest", "trapped_chest", "barrel", "dropper", "dispenser", "crafter", "furnace", "blast_furnace", "smoker", "composter",
         "brewing_stand", "chiseled_bookshelf", "decorated_pot", "jukebox")
_BY16 = ("ender_pearl", "snowball", "egg", "blue_egg", "brown_egg", "honey_bottle", "bucket", "armor_stand", "written_book")
_BY1 = ("_sword", "_pickaxe", "_axe", "_shovel", "_hoe", "_helmet", "_chestplate", "_leggings", "_boots", "_bed", "_boat", "_raft", "minecart", "potion", "shulker_box", "_bucket", "bow",
        "shears", "shield", "trident", "elytra", "mace", "totem_of_undying", "enchanted_book", "flint_and_steel", "fishing_rod", "saddle", "_horse_armor", "bundle", "cake", "_stew", "_soup", "brush", "spyglass", "goat_horn")
SLOTS = {"hopper": 5, "chest": 27, "trapped_chest": 27, "barrel": 27, "dropper": 9, "dispenser": 9, "furnace": 3, "blast_furnace": 3, "smoker": 3, "brewing_stand": 5, "decorated_pot": 1}
_POWER = ("lever", "detector_rail", "tripwire_hook", "target", "daylight_detector", "sculk_sensor", "calibrated_sculk_sensor", "lightning_rod", "lectern", "trapped_chest", "jukebox")
_TORCH = ("redstone_torch", "redstone_wall_torch")
_PISTON = ("piston", "sticky_piston")
_CROP = ("wheat", "carrots", "potatoes", "beetroots", "melon_stem", "pumpkin_stem", "torchflower_crop", "pitcher_crop")
_CANE = ("grass_block", "dirt", "podzol", "coarse_dirt", "rooted_dirt", "moss_block", "pale_moss_block", "mud", "mycelium", "muddy_mangrove_roots", "sand", "red_sand", "suspicious_sand")
_SOFT = ("sugar_cane", "redstone_wire", "nether_wart", "vine", "short_grass", "grass", "fern", "dead_bush", "tripwire", "cactus_flower", "bamboo_sapling", "nether_portal")
TECH = ("redstone", "farm", "duplication")
_MARK = ("redstone_wire", "repeater", "comparator", "hopper", "observer", "dropper", "dispenser", "crafter", "redstone_lamp", "powered_rail",
         "activator_rail", "sugar_cane", "cactus", "nether_wart") + _TORCH + _PISTON + _CROP

# full for redstone despite their shape; measured block by block on a 1.21.11 server
_ALSO = ("soul_sand", "mud", "slime_block", "barrier", "brown_mushroom_block", "red_mushroom_block", "mushroom_stem", "chiseled_bookshelf", "mangrove_roots", "spawner", "trial_spawner", "vault")
_WEAK = ("glow_lichen", "honey_block", "powder_snow", "resin_clump", "sculk_vein", "spore_blossom")

off = lambda p, d: (p[0] + DIRS[d][0], p[1] + DIRS[d][1], p[2] + DIRS[d][2])


def conductor(st):
    return (st.opaque and st.name not in _NOT and not st.name.endswith(("copper_bulb", "copper_grate"))) or st.name in _ALSO


def holds(st, rim=False):
    """Can dust sit on it? rim: a repeater, a comparator or a rail, for which the rim is enough."""
    return st.full("up") and "leaves" not in st.type and st.name not in _WEAK or st.name in ("hopper", "barrier") or st.name in _PISTON and st.props["facing"] == "down" or rim and (st.name == "composter" or st.name.endswith("cauldron"))


def stack(item):
    """Stack size of an item."""
    n = item.split(":")[-1]
    return 16 if n in _BY16 or n.endswith(("_sign", "_banner")) else 1 if n.endswith(_BY1) or n.startswith("music_disc") else 64


def signal(items, slots=5, stacks=()):
    """Signal read by a comparator. items: number of items per slot; stacks: stack sizes (64 otherwise)."""
    full = [n / (stacks[i] if i < len(stacks) else 64) for i, n in enumerate(items)]
    return int(sum(full) / slots * 14 + 1e-9) + 1 if any(full) else 0


def _slots(name):
    return SLOTS.get(name) or (27 if name.endswith(("shulker_box", "copper_chest")) else None)


def _items(b, p):
    l = b.tiles.get(p, {}).get("Items", [])
    return [int(i.get("count", i.get("Count", 1))) for i in l], [stack(i["id"]) for i in l]


def _source(st):
    n = st.name
    return n in _POWER or n in _TORCH or n in ("comparator", "redstone_block") or n.endswith(("_button", "_pressure_plate", "lightning_rod"))


def _links(st, d):
    if st.name == "redstone_wire":
        return True
    if st.name == "repeater":
        return st.props["facing"] in (d, OPP[d])
    if st.name == "observer":
        return st.props["facing"] == d
    return _source(st)


def connect(get, p):
    """Connections of a dust: {direction: none|side|up}. get(position) -> state."""
    o, open_ = {}, not conductor(get(off(p, "up")))
    for d in H:
        q = off(p, d)
        st = get(q)
        if open_ and (holds(st) or st.type == "trapdoor") and get(off(q, "up")).name == "redstone_wire":
            o[d] = "up" if st.full(OPP[d]) else "side"
        elif _links(st, d) or (not conductor(st) and get(off(q, "down")).name == "redstone_wire"):
            o[d] = "side"
        else:
            o[d] = "none"
    k = [d for d in H if o[d] != "none"]
    if not k:
        return dict.fromkeys(H, "side")                # cross: the state placed by the player; a dot only comes from a click
    if len(k) == 1:
        o[OPP[k[0]]] = "side"
    return o


def rail_shape(get, p):
    """Shape of a rail from its neighbors: straight, slope, curve (plain rail only)."""
    st = get(p)
    is_rail = lambda q: get(q).name.endswith("rail")
    up = {d: is_rail(off(off(p, d), "up")) for d in H}
    near = {d: is_rail(off(p, d)) or up[d] or is_rail(off(off(p, d), "down")) for d in H}
    ns, ew = near["north"] or near["south"], near["east"] or near["west"]
    if st.name == "rail" and ns and ew and not (near["north"] and near["south"]) and not (near["east"] and near["west"]):
        return ("north" if near["north"] else "south") + "_" + ("east" if near["east"] else "west")
    if not ns and not ew:
        return st.props["shape"]
    line = ("east", "west") if ew and (not ns or near["east"] and near["west"]) else ("north", "south")
    for d in line:
        if up[d]:
            return "ascending_" + d
    return "east_west" if line[0] == "east" else "north_south"


class Circuit:
    """Redstone network of a Build. `st`: states replaced during a scenario; `fill`: contents replaced."""

    def __init__(s, b):
        s.b, s.st, s.fill, s.force = b, {}, {}, {}
        s.wire = {p: 0 for p, st in b.solid() if st.name == "redstone_wire"}
        s.con = {p: {d: b.blocks[p].props[d] for d in H} for p in s.wire}
        s.parts = [p for p, st in b.solid() if st.name in _TORCH + _PISTON + ("repeater", "comparator", "hopper", "redstone_lamp")]
        s.out = {}
        for p in s.parts:
            if b.blocks[p].name == "comparator":
                r, n = b.blocks[p].props, s.level(off(p, b.blocks[p].props["facing"]))
                s.out[p] = int(b.tiles.get(p, {}).get("OutputSignal", (15 if n is None else n) if r["powered"] == "true" else 0))
        s.pot = False

    def get(s, p):
        return s.st.get(p) or s.b.around(*p)

    def emit(s, p, d, strong=False):
        """Signal emitted by p towards its face d, dust excluded. strong: only what powers a full block."""
        st = s.get(p)
        n, r = st.name, st.props
        if n == "redstone_block":
            return 0 if strong else 15
        if n in _TORCH:
            back = OPP[r["facing"]] if "facing" in r else "down"
            return 15 if (s.pot or r["lit"] == "true") and d != back and (not strong or d == "up") else 0
        if n in ("repeater", "observer"):
            return 15 if (s.pot or r["powered"] == "true") and d == OPP[r["facing"]] else 0
        if n == "comparator":
            return (15 if s.pot else s.out.get(p, 0)) if d == OPP[r["facing"]] else 0
        if n in _POWER or n.endswith(("_button", "_pressure_plate", "lightning_rod")):
            if n in ("trapped_chest", "jukebox"):
                v = 15 if s.pot else 0
            elif "power" in r:
                v = 15 if s.pot else int(r["power"])
            else:
                v = 15 if s.pot or r.get("powered") == "true" else 0
            if not strong:
                return v
            if n in ("target", "daylight_detector", "jukebox"):
                return 0
            to = "down" if "face" not in r and "facing" not in r or n in ("trapped_chest", "lectern") else {"floor": "down", "ceiling": "up"}.get(r.get("face")) or OPP[r["facing"]]
            return v if d == to else 0
        return 0

    def dust(s, p, d):
        return s.wire[p] if p in s.wire and (d == "down" or d in H and s.con[p][d] != "none") else 0

    def block(s, p, wires=True):
        """Power received by a conductive block."""
        return max(max(s.emit(off(p, d), OPP[d], True), s.dust(off(p, d), OPP[d]) if wires else 0) for d in DIRS)

    def at(s, p, d, wires=True):
        """Signal p receives from its neighbor d."""
        q = off(p, d)
        v = max(s.emit(q, OPP[d]), s.dust(q, OPP[d]) if wires else 0)
        return max(v, s.block(q, wires)) if conductor(s.get(q)) else v

    def steps(s, p):
        """Neighboring dusts that receive the signal of p, minus 1."""
        up, down = not conductor(s.get(off(p, "up"))), conductor(s.get(off(p, "down")))
        for d in H:
            q = off(p, d)
            if q in s.wire:
                yield q
            if up and off(q, "up") in s.wire:
                yield off(q, "up")
            if down and not conductor(s.get(q)) and off(q, "down") in s.wire:
                yield off(q, "down")

    def solve(s):
        s.wire = {p: max(s.at(p, d, False) for d in DIRS) for p in s.wire}
        todo = sorted(s.wire, key=s.wire.get)
        while todo:
            p = todo.pop()
            for q in s.steps(p):
                if s.wire[q] < s.wire[p] - 1:
                    s.wire[q] = s.wire[p] - 1
                    todo.append(q)
        return s.wire

    def reach(s):
        """Best possible signal per dust if every source were active."""
        keep = s.wire
        s.pot = True
        out = dict(s.solve())
        s.pot, s.wire = False, keep
        return out

    def level(s, p):
        """Signal of block p for a comparator, or None if it cannot be measured (or if its content is unknown: see "signal" in settle)."""
        if p in s.force:
            return s.force[p]
        st = s.get(p)
        n, r = st.name, st.props
        if n.endswith("cauldron"):
            return 3 if n == "lava_cauldron" else int(r.get("level", 0))
        if n in ("beehive", "bee_nest"):
            return int(r["honey_level"])
        if n == "composter":
            return int(r["level"])
        if n.endswith("copper_bulb"):
            return 15 * (r["lit"] == "true")
        if n == "cake" or n.endswith("candle_cake"):
            return 14 - 2 * int(r.get("bites", 0))
        if n == "respawn_anchor":
            return int(r["charges"]) * 15 // 4
        if n == "end_portal_frame":
            return 15 * (r["eye"] == "true")
        if n == "crafter":
            return sum(1 for v in (s.fill.get(p) or _items(s.b, p)[0]) if v)
        k = _slots(n)
        if not k:
            return None
        def load(q):
            v, size = _items(s.b, q)
            return (s.fill.get(q, v), size)
        v, size = load(p)
        side = r.get("type")
        if side in ("left", "right") and "chest" in n:
            w, more = load(off(p, (CW if side == "left" else CCW)[r["facing"]]))
            v, size, k = list(v) + list(w), (size + [64] * len(v))[:len(v)] + more, 54
        return signal(v, k, size)

    def compare(s, p):
        r = s.get(p).props
        f = r["facing"]
        q = off(p, f)
        rear = s.level(q)
        if rear is None:
            rear = s.at(p, f)
            if conductor(s.get(q)) and rear < 15:
                far = s.level(off(q, f))
                rear = rear if far is None else far
        side = 0
        for d in H:
            if d not in (f, OPP[f]):
                n = s.get(off(p, d))
                if n.name in ("repeater", "comparator", "observer", "redstone_block", "redstone_wire"):
                    side = max(side, s.emit(off(p, d), OPP[d]), s.wire.get(off(p, d), 0))
        return max(0, rear - side) if r["mode"] == "subtract" else rear if rear >= side else 0

    def push(s, p):
        """(direct power, power through quasi-connectivity) of a piston."""
        f, up = s.get(p).props["facing"], off(p, "up")
        return any(s.at(p, d) for d in DIRS if d != f), any(s.at(up, d) for d in DIRS if d != "down")

    def want(s, p):
        """State the component p would take with the current signal."""
        st = s.get(p)
        n, r = st.name, st.props
        yes = lambda v: "true" if v else "false"
        if n in _TORCH:
            a = off(p, OPP[r["facing"]] if "facing" in r else "down")
            return state(st, lit=yes(not (conductor(s.get(a)) and s.block(a)) and s.get(a).name != "redstone_block"))
        if n == "repeater":
            f = r["facing"]
            lock = any(s.get(off(p, d)).name in ("repeater", "comparator") and s.emit(off(p, d), OPP[d]) for d in H if d not in (f, OPP[f]))
            return state(st, locked=yes(lock), **({} if lock else {"powered": yes(s.at(p, f))}))
        if n == "comparator":
            return state(st, powered=yes(s.out[p]))
        if n == "hopper":
            return state(st, enabled=yes(not any(s.at(p, d) for d in DIRS)))
        if n == "redstone_lamp":
            return state(st, lit=yes(any(s.at(p, d) for d in DIRS)))
        return state(st, extended=yes(any(s.push(p))))

    def settle(s, changes=None, limit=80):
        """Applies changes ({position: {property: value}}, {"items": [41, 1, 1, 1, 1]} or {"signal": 7} for what a
        comparator reads), then lets the circuit settle. Returns False if it oscillates (clock) in this model without delays."""
        for p, c in (changes or {}).items():
            c = dict(c)
            if "items" in c:
                i = c.pop("items")
                s.fill[p] = [i] if isinstance(i, int) else list(i)
            if "signal" in c:
                s.force[p] = int(c.pop("signal"))
            if c:
                s.st[p] = state(s.get(p), **c)
        forced = {p for p, c in (changes or {}).items() if set(c) - {"items", "signal"}}
        for _ in range(limit):
            s.solve()
            out = {p: s.compare(p) for p in s.out}
            moved = out != s.out
            s.out = out
            new = {p: s.want(p) for p in s.parts if p not in forced}
            for p, st in new.items():
                if st is not s.get(p):
                    s.st[p] = st
                    moved = True
            if not moved:
                return True
        return False

    def active(s, p):
        """Is this block powered (or active, for a torch, a repeater, a dust)?"""
        st = s.get(p)
        if p in s.wire:
            return s.wire[p] > 0
        for k in ("lit", "extended", "powered"):
            if k in st.props and st.name in _TORCH + _PISTON + ("repeater", "comparator", "redstone_lamp"):
                return st.props[k] == "true"
        return any(s.at(p, d) for d in DIRS) or st.name in ("dropper", "dispenser") and any(s.at(off(p, "up"), d) for d in DIRS if d != "down")


def _track(get, p):
    """Rails linked to p, along its shape."""
    a = get(p).props["shape"]
    ends = {"north_south": ("north", "south"), "east_west": ("east", "west")}.get(a) or ((a[10:], OPP[a[10:]]) if a.startswith("ascending") else a.split("_"))
    for d in ends:
        q = off(p, d)
        for r in (q, off(q, "up"), off(q, "down")):
            if get(r).name.endswith("rail"):
                yield r


def rails(b):
    """{position: powered} of the powered and activator rails: 8 rails at most after the one that receives the signal."""
    get, c = lambda p: b.around(*p), Circuit(b)
    c.solve()
    all_ = [p for p, st in b.solid() if st.name in ("powered_rail", "activator_rail")]
    on = {p: 0 for p in all_ if any(c.at(p, d) for d in DIRS)}
    todo = list(on)
    for p in todo:
        if on[p] < 8:
            for q in _track(get, p):
                if get(q).name == get(p).name and q not in on:
                    on[q] = on[p] + 1
                    todo.append(q)
    return {p: p in on for p in all_}


def wires(b):
    """Writes the connections and power of dust and the shape of the rails placed, except states given by hand."""
    get = lambda p: b.around(*p)
    near = set()
    for p in b.dirty:
        for dy in (-1, 0, 1):
            near.update(((p[0], p[1] + dy, p[2]), *((p[0] + DIRS[d][0], p[1] + dy, p[2] + DIRS[d][2]) for d in H)))
    dust = False
    for p in near:
        st = b.blocks.get(p, AIR)
        if st.name == "redstone_wire":
            dust = True
            if p not in b.explicit:
                b.blocks[p] = state(st, **connect(get, p))
        elif st.name.endswith("rail") and p not in b.explicit:
            b.blocks[p] = state(st, shape=rail_shape(get, p))
    if dust:
        c = Circuit(b)
        for p, n in c.out.items():
            if p in b.dirty and p not in b.tiles:
                b.tiles[p] = {"id": "minecraft:comparator", "OutputSignal": nbt.Int(n)}
        for p, n in c.solve().items():
            if p in near:
                b.blocks[p] = state(b.blocks[p], power=n)
    if any(b.blocks[p].name in ("powered_rail", "activator_rail") for p in b.dirty if p in b.blocks):
        for p, on in rails(b).items():
            if p in b.dirty:
                b.blocks[p] = state(b.blocks[p], powered="true" if on else "false")


def _bulky(st):
    """Block that breaks a cactus next to it."""
    if st.is_air or st.name in _SOFT + _CROP or st.type in ("liquid", "flower", "sapling", "tall_grass", "double_plant", "ladder") or not st.boxes:
        return st.name == "lava"
    lo, hi = ([f(q[i + k] for q in st.boxes) for i in range(3)] for f, k in ((min, 0), (max, 3)))
    size = [h - l for l, h in zip(lo, hi)]
    return size[1] >= 16 or sum(size) / 48 >= .7291


def supports(b):
    """[(position, flaw)]: technical blocks that would break. Below the lowest layer the ground is unknown, so it is not judged."""
    out, floor = [], b.bounds()[0][1]
    get = lambda p: b.around(*p)
    for p, st in b.solid():
        n, r = st.name, st.props
        dn = get(off(p, "down"))
        known = not dn.is_air or p[1] > floor or b.terrain is not None
        if (n in ("redstone_wire", "repeater", "comparator") or n.endswith("rail")) and known and not holds(dn, n != "redstone_wire"):
            out.append((p, f"not supported, placed on {dn.name}"))
        elif n in _CROP and known and dn.name != "farmland":
            out.append((p, f"grows on farmland, not on {dn.name}"))
        elif n == "nether_wart" and known and dn.name != "soul_sand":
            out.append((p, f"grows on soul_sand, not on {dn.name}"))
        elif n == "cactus":
            if known and dn.name not in ("cactus", "sand", "red_sand", "suspicious_sand"):
                out.append((p, f"grows on sand, not on {dn.name}"))
            bad = [get(off(p, d)).name for d in H if _bulky(get(off(p, d)))]
            if bad:
                out.append((p, f"breaks at once: {bad[0]} next to it"))
        elif n == "sugar_cane" and known and dn.name != "sugar_cane":
            q = off(p, "down")
            if dn.name not in _CANE:
                out.append((p, f"cannot stay on {dn.name}"))
            elif not any(get(off(q, d)).name in ("water", "frosted_ice") or get(off(q, d)).props.get("waterlogged") == "true" for d in H):
                if b.terrain is not None or q[1] >= floor:
                    out.append((p, "no water next to the block that carries it"))
        elif n in _PISTON and r["extended"] == "true":
            h = get(off(p, r["facing"]))
            if h.name != "piston_head" or h.props["facing"] != r["facing"]:
                out.append((p, "extended without its head"))
        elif n == "piston_head":
            q = get(off(p, OPP[r["facing"]]))
            if q.name not in _PISTON or q.props["facing"] != r["facing"] or q.props["extended"] != "true":
                out.append((p, "head without an extended piston"))
    return out


def _filters(b, bad, warn):
    """A filter hopper must lock its output at rest and open it for the next item."""
    for p, st in b.solid():
        if st.name != "comparator":
            continue
        h = off(p, st.props["facing"])
        items = _items(b, h)[0]
        under = off(h, "down")
        if b.get(*h).name != "hopper" or b.get(*under).name != "hopper" or not items or max(items) < 2:
            continue
        if len(items) < 5:
            warn.append(f"filter hopper at {h}: free slots, other items will get in")
            continue
        k = items.index(max(items))
        open_at = []
        for n in (0, 1):
            c = Circuit(b)
            ok = c.settle({h: {"items": [v + n * (i == k) for i, v in enumerate(items)]}})
            open_at.append(ok and c.get(under).props["enabled"] == "true")
        if open_at != [False, True]:
            why = "the output is open at rest: the filter empties itself" if open_at[0] else "one more item does not open the output: nothing gets through"
            bad.append(f"filter at {h}: {why}")


def check(b):
    """{"errors", "logic", "warnings"}: certain errors, circuit inconsistencies, points to check."""
    err, bad, warn = [], [], []
    pos = {p: st for p, st in b.solid() if st.name in _MARK or st.name.endswith("rail")}
    if not pos and not getattr(b, "scenarios", None):
        return None
    group = {}
    for p, m in supports(b):
        group.setdefault((b.get(*p).name, m), []).append(p)
    err += [f"{len(l)} × {n}: {m}, e.g. {l[:3]}" for (n, m), l in group.items()]
    get = lambda p: b.around(*p)

    c = Circuit(b)
    # dust never reached
    pot = c.reach()
    seen = set()
    for p in pot:
        if p in seen:
            continue
        net, todo = [], [p]
        seen.add(p)
        while todo:
            q = todo.pop()
            net.append(q)
            for n in list(c.steps(q)) + [w for w in pot if w not in seen and abs(w[0] - q[0]) + abs(w[2] - q[2]) == 1 and abs(w[1] - q[1]) < 2 and q in c.steps(w)]:
                if n not in seen:
                    seen.add(n)
                    todo.append(n)
        dead = [q for q in net if not pot[q]]
        if len(dead) == len(net):
            warn.append(f"line of {len(net)} dusts without any source in the file, e.g. {net[0]}: normal only if the player connects a control to it")
        elif dead:
            bad.append(f"{len(dead)} dusts out of range (more than 15 blocks without a repeater), e.g. {sorted(dead)[:3]}")
    # states at rest
    stable = c.settle()
    if stable:
        diff, held = {}, []
        for p in c.parts:
            u, v = b.blocks[p], c.get(p)
            if u is not v and u.name in _PISTON and v.props["extended"] == "true":
                held.append(p)               # blocked by an immovable block, or waiting for an update
            elif u is not v:
                k = [f"{a}={v.props[a]} and not {u.props[a]}" for a in v.props if v.props[a] != u.props[a]]
                diff.setdefault((u.name, ", ".join(k)), []).append(p)
        bad += [f"{len(l)} × {n}: at rest, the computed signal gives {k}, e.g. {l[:3]}" for (n, k), l in diff.items()]
        if held:
            warn.append(f"{len(held)} pistons powered at rest but written as retracted, e.g. {held[:3]}: normal only if they are blocked or waiting for an update")
    else:
        warn.append("the circuit already oscillates at rest: normal for a clock, otherwise to be fixed")
    if stable:
        only = [p for p in c.parts if b.blocks[p].name in _PISTON and c.push(p) == (False, True)]
        if only:
            warn.append(f"{len(only)} pistons powered only through quasi-connectivity, e.g. {only[:3]}: intended?")
    c.st.clear()
    c.pot = True
    c.solve()
    quasi = [p for p in c.parts if b.blocks[p].name in _PISTON and c.push(p) == (False, True)]
    if quasi:
        warn.append(f"{len(quasi)} pistons can only receive a signal through quasi-connectivity, e.g. {quasi[:3]}: they will only react to a neighboring update")
    never = [p for p in c.parts if b.blocks[p].name in _PISTON + ("redstone_lamp",) and not (any(c.push(p)) if b.blocks[p].name in _PISTON else any(c.at(p, d) for d in DIRS))]
    if never:
        warn.append(f"{len(never)} pistons or lamps that nothing in the file can control, e.g. {never[:3]}")
    # orientations
    lost, blind = [], []
    for p, st in pos.items():
        f = st.props.get("facing")
        if st.name == "hopper":
            q = off(p, f)
            t = get(q)
            if t.name in _CONT or t.name.endswith(("copper_chest", "shulker_box", "shelf", "rail")):
                continue
            if get(off(p, "down")).name == "hopper" or get(off(p, "down")).name.endswith("rail") or any(get(off(p, d)).name == "comparator" for d in H):
                continue
            lost.append(p)
        elif st.name in ("repeater", "comparator", "observer") and get(off(p, OPP[f])).is_air:
            blind.append(p)
        elif st.name in ("repeater", "comparator") and get(off(p, f)).is_air:
            blind.append(p)
    if lost:
        bad.append(f"{len(lost)} hoppers point at no container, e.g. {[(p, b.get(*p).props['facing']) for p in lost[:3]]}")
    if blind:
        warn.append(f"{len(blind)} repeaters, comparators or observers have an input or an output in the void, e.g. {[(b.get(*p).name, p) for p in blind[:3]]}")
    _filters(b, bad, warn)
    for p, t in b.tiles.items():
        for i in t.get("Items", ()):
            k = int(i.get("count", i.get("Count", 1)))
            if k > stack(i["id"]):
                err.append(f"{k} {i['id'].split(':')[-1]} in one slot at {p}: the stack stops at {stack(i['id'])}")
    dark = [p for p, on in rails(b).items() if not on] if any(st.name in ("powered_rail", "activator_rail") for st in pos.values()) else []
    if dark:
        warn.append(f"{len(dark)} powered or activator rails without a signal at rest, e.g. {dark[:3]}: a source reaches 8 rails")
    cross = [p for p, st in pos.items() if st.name == "rail" and p not in b.explicit and sum(get(off(p, d)).name.endswith("rail") for d in H) > 2]
    if cross:
        warn.append(f"{len(cross)} rails with more than two neighbors, e.g. {cross[:3]}: give shape by hand if there is a switch")
    # declared scenarios
    for name, steps, on, off_ in getattr(b, "scenarios", ()):
        c = Circuit(b)
        gone = [p for p in [q for x in steps for q in x] + on + off_ if b.get(*p).is_air]
        if gone:
            bad.append(f'scenario "{name}": no block at {gone[:3]}')
        elif not all([c.settle(x) for x in steps]):
            bad.append(f'scenario "{name}": the circuit does not settle')
        else:
            no = [p for p in on if not c.active(p)] + [p for p in off_ if c.active(p)]
            if no:
                bad.append(f'scenario "{name}": opposite result at ' + ", ".join(f"{p} ({b.get(*p).name})" for p in no[:4]))
    return {"errors": err, "logic": bad, "warnings": warn}


def listing(b, zone=None, limit=400):
    """Exact states of the orientable blocks, layer by layer: the image is not enough to read an orientation."""
    skip = {"waterlogged": "false", "powered": "false", "triggered": "false", "locked": "false", "extended": "false", "enabled": "true", "power": "0", "crafting": "false"}
    rows, last = [], None
    for p, st in sorted(b.solid(), key=lambda t: (t[0][1], t[0][2], t[0][0])):
        if not (st.name in _MARK or "facing" in st.props or "shape" in st.props or p in b.tiles) or zone and not all(zone[i] <= p[i] <= zone[i + 3] for i in range(3)):
            continue
        if p[1] != last:
            last = p[1]
            rows.append(f"y={last}")
        i = b.tiles.get(p, {}).get("Items")
        rows.append(f"  {p[0]},{p[1]},{p[2]} {st.name} " + " ".join(f"{k}={v}" for k, v in st.props.items() if skip.get(k) != v)
                    + (" contains " + ", ".join(f"{int(t.get('count', t.get('Count', 1)))} {t['id'].split(':')[-1]}" for t in i) if i else ""))
    for e in b.entities:
        rows.append(f"  entity {e.get('id', '?')} at {[round(float(v), 2) for v in e['Pos']]}")
    return "\n".join(rows[:limit] + ([f"... {len(rows) - limit} more lines: give a zone"] if len(rows) > limit else [])) or "No orientable block."
