"""Etats dependants des voisins. Litematica pose les blocs tels quels, sans mise a jour :
une cloture ou un escalier d'angle doit donc deja avoir le bon etat dans le fichier."""
from .blocks import AIR, CCW, CW, DIRS, OPP, state

_H = ("north", "east", "south", "west")
_POST = ("torch", "sign", "banner", "pressure_plate", "tripwire")


def _exception(s):
    return "leaves" in s.type or s.name in ("barrier", "carved_pumpkin", "jack_o_lantern", "melon", "pumpkin") or s.type == "shulker_box"


def _pane(s):
    return s.type in ("iron_bars", "stained_glass_pane", "weathering_copper_bar") or s.name.endswith(("glass_pane", "_bars"))


def _gate(s, d):
    return s.type == "fence_gate" and s.props["facing"] in (CW[d], CCW[d])


def _solid(s, d):
    return not _exception(s) and s.full(OPP[d])


def _covers(st, x0, z0, x1, z1):
    """La face du dessous de `st` couvre-t-elle ce rectangle ?"""
    need = {(x, z) for x in range(x0, x1) for z in range(z0, z1)}
    for q in st.boxes:
        if q[1] == 0 and len(q) == 6:
            need -= {(x, z) for x in range(int(q[0]), int(q[3])) for z in range(int(q[2]), int(q[5]))}
    return not need


_SIDE = {"north": (7, 0, 9, 9), "south": (7, 7, 9, 16), "west": (0, 7, 9, 9), "east": (7, 7, 16, 9)}


def _fence(s, near):
    wood = s.name != "nether_brick_fence"
    out = {}
    for d in _H:
        n = near(d)
        out[d] = _solid(n, d) or _gate(n, d) or (n.type == "fence" and (n.name != "nether_brick_fence") == wood)
    return state(s, **out)


def _bars(s, near):
    return state(s, **{d: (lambda n: _solid(n, d) or _pane(n) or n.type == "wall")(near(d)) for d in _H})


def _wall(s, near):
    above = near("up")
    side = {}
    for d in _H:
        n = near(d)
        on = n.type == "wall" or _solid(n, d) or _pane(n) or _gate(n, d)
        side[d] = "none" if not on else "tall" if _covers(above, *_SIDE[d]) else "low"
    n, e, so, w = (side[d] for d in _H)
    if above.type == "wall" and above.props["up"] == "true":
        up = True
    elif (n == e == so == w == "none") or (n == "none") != (so == "none") or (e == "none") != (w == "none"):
        up = True
    elif (n == so == "tall") or (e == w == "tall"):
        up = False
    else:
        up = any(k in above.name for k in _POST) or _covers(above, 7, 7, 9, 9)
    return state(s, up=up, **side)


def _stair(s, near):
    f, h = s.props["facing"], s.props["half"]

    def free(d):
        b = near(d)
        return b.type not in STAIR or b.props["facing"] != f or b.props["half"] != h

    shape = "straight"
    a = near(f)
    if a.type in STAIR and a.props["half"] == h and a.props["facing"] not in (f, OPP[f]) and free(OPP[a.props["facing"]]):
        shape = "outer_left" if a.props["facing"] == CCW[f] else "outer_right"
    else:
        b = near(OPP[f])
        if b.type in STAIR and b.props["half"] == h and b.props["facing"] not in (f, OPP[f]) and free(b.props["facing"]):
            shape = "inner_left" if b.props["facing"] == CCW[f] else "inner_right"
    return state(s, shape=shape)


STAIR = ("stair", "weathering_copper_stair")
_DYN = {}


def _dynamic(s):
    """Ce bloc depend-il de ses voisins ?"""
    r = _DYN.get(s.name)
    if r is None:
        r = _DYN[s.name] = (s.type in STAIR or s.type in ("fence", "wall", "fence_gate") or _pane(s) or "snowy" in s.props or "hanging" in s.props
                            or s.props.get("half") in ("lower", "upper"))
    return r


def finalize(blocks, dirty, explicit=frozenset()):
    """Recalcule les blocs poses (`dirty`) et leurs voisins. Le reste du fichier n'est pas touche."""
    get = blocks.get
    needs = lambda p: p in blocks and _dynamic(blocks[p])
    todo = {p for p in dirty if needs(p)}
    if len(dirty) < len(blocks):          # edition : les voisins non touches se raccordent aussi
        for x, y, z in dirty:
            todo.update(q for q in ((x + v[0], y + v[1], z + v[2]) for v in DIRS.values()) if needs(q))
    # moities manquantes : portes et grandes plantes
    for p in list(todo):
        s = blocks[p]
        if s.props.get("half") == "lower" and s.type in ("door", "weathering_copper_door", "double_plant", "tall_flower"):
            q = (p[0], p[1] + 1, p[2])
            if get(q, AIR).is_air:
                blocks[q] = state(s, half="upper")
                dirty.add(q)
    # escaliers d'abord (leur angle change la face vue par les clotures), puis de haut en bas (un muret depend de celui du dessus)
    for p in sorted(todo, key=lambda p: (blocks[p].type not in STAIR, -p[1])):
        s = blocks[p]
        x, y, z = p

        def near(d):
            v = DIRS[d]
            return get((x + v[0], y + v[1], z + v[2]), AIR)

        t = s.type
        if t in STAIR:
            n = _stair(s, near)
        elif t == "fence":
            n = _fence(s, near)
        elif t == "wall":
            n = _wall(s, near)
        elif _pane(s):
            n = _bars(s, near)
        elif t == "fence_gate":
            f = s.props["facing"]
            n = state(s, in_wall=near(CW[f]).type == "wall" or near(CCW[f]).type == "wall")
        elif "lantern" in t and "hanging" in s.props and p not in explicit:
            n = state(s, hanging=near("down").is_air and not near("up").is_air)
        elif "snowy" in s.props:
            n = state(s, snowy=near("up").name in ("snow", "snow_block", "powder_snow"))
        else:
            continue
        blocks[p] = n
