"""Access to the open Minecraft world, through the local bridge of the Litematica AI Builder mod.

The mod listens on 127.0.0.1 and writes its port and a token to config/claudecraft/bridge.json. Only the chunks
loaded by the game are visible. A capture is a JSON file, read later without the game, in absolute coordinates."""
import base64
import gzip
import json
import math
import socket
import sys
from array import array
from collections import Counter
from pathlib import Path

from . import blocks as B
from .blocks import AIR, BlockError, state
from .canvas import Build

MAX_VOLUME = 1_200_000
ABSENT = 0xFFFF
_COMPASS = ("east", "south-east", "south", "south-west", "west", "north-west", "north", "north-east")


class WorldError(ValueError):
    pass


def ask(bridge, op, **args):
    """Sends a question to the game. bridge = path of bridge.json. A deletion waits for the player's answer to the popup."""
    try:
        info = json.loads(Path(bridge).read_text("utf-8"))
        with socket.create_connection(("127.0.0.1", int(info["port"])), timeout=140 if op == "delete" else 30) as s:
            s.sendall(json.dumps({"token": info["token"], "op": op, **args}).encode() + b"\n")
            with s.makefile("rb") as f:
                line = f.readline()
        r = json.loads(line)
    except (OSError, ValueError, KeyError):
        raise WorldError("World unreachable: Minecraft must be open, with an up-to-date Litematica AI Builder mod.") from None
    if "error" in r:
        raise WorldError(r["error"])
    return r


def _where(player, q):
    dx, dz = q[0] - player[0], q[2] - player[2]
    d = math.hypot(dx, dz)
    return f"{d:.0f} blocks away" + (f" to the {_COMPASS[round(math.degrees(math.atan2(dz, dx)) / 45) % 8]}" if d >= 3 else " (right here)")


def groups(points, gap=8):
    """Groups nearby positions: [[index, ...], ...], largest first."""
    cells = {}
    for i, p in enumerate(points):
        cells.setdefault(tuple(v // gap for v in p), []).append(i)
    out = []
    while cells:
        k, l = cells.popitem()
        todo = [k]
        while todo:
            a, b, c = todo.pop()
            for q in [(a + i, b + j, c + m) for i in (-1, 0, 1) for j in (-1, 0, 1) for m in (-1, 0, 1)]:
                if q in cells:
                    l += cells.pop(q)
                    todo.append(q)
        out.append(l)
    return sorted(out, key=len, reverse=True)


def search(bridge, patterns, radius=256, limit=12):
    """Text: groups of blocks found around the player, with their absolute coordinates."""
    r = ask(bridge, "search", blocks=[p.replace("minecraft:", "") for p in patterns], radius=radius)
    v, names, me = r["positions"], r["names"], r["player"]
    pts = [tuple(v[i:i + 3]) for i in range(0, len(v), 4)]
    ids = v[3::4]
    o = [f"Player at {me}, {r['dimension']}. {r['chunks']} loaded chunks examined."]
    if r.get("excluded"):
        o.append("Ores excluded from the search: on a server, that would be cheating.")
    if not pts:
        return "\n".join(o + ["No block found. The place may be beyond the render distance: the player must get closer."])
    gs = groups(pts)
    o.append(f"{len(pts)} blocks{' (search cut short, name the blocks more precisely)' if r['truncated'] else ''}, {len(gs)} group(s):")
    for g in gs[:limit]:
        lo, hi = ([f(pts[i][a] for i in g) for a in range(3)] for f in (min, max))
        c = Counter(names[ids[i]] for i in g)
        mid = [(a + b) // 2 for a, b in zip(lo, hi)]
        o.append(f"- {lo} -> {hi}, {_where(me, mid)}: " + ", ".join(f"{n} {k}" for k, n in c.most_common(6)))
    if len(gs) > limit:
        o.append(f"... and {len(gs) - limit} smaller groups")
    return "\n".join(o)


def capture(bridge, zone, path):
    """Copies a loaded area of the world to a file. zone = x0, y0, z0, x1, y1, z1, absolute."""
    lo = [min(zone[i], zone[i + 3]) for i in range(3)]
    hi = [max(zone[i], zone[i + 3]) for i in range(3)]
    vol = math.prod(b - a + 1 for a, b in zip(lo, hi))
    if vol > MAX_VOLUME:
        raise WorldError(f"Zone of {vol} blocks, maximum {MAX_VOLUME}. Reduce mostly the height below the ground.")
    r = ask(bridge, "capture", zone=lo + hi)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(r), "utf-8")
    return load(path)


def header(path):
    r = json.loads(Path(path).read_text("utf-8"))
    return r["zone"], r["dimension"]


def load(path):
    """Capture -> Build in absolute coordinates (.zone, .dimension, .absent: columns that were not loaded)."""
    r = json.loads(Path(path).read_text("utf-8"))
    x0, y0, z0, x1, y1, z1 = r["zone"]
    a = array("H")
    a.frombytes(gzip.decompress(base64.b64decode(r["data"] if "data" in r else r["donnees"])))
    if sys.byteorder == "little":
        a.byteswap()
    b = Build(Path(path).stem, r.get("version", B.DEFAULT_MC) if r.get("version") in dict(B.VERSIONS) else B.DEFAULT_MC)
    b.zone, b.dimension, b.absent, b.unknown = tuple(r["zone"]), r["dimension"], set(), Counter()
    pal = []
    for s in r["palette"]:
        try:
            pal.append(state(s.replace("minecraft:", "")))
        except BlockError:
            b.unknown[s] += 1
            pal.append(state("stone"))
    i, put = 0, b.blocks
    for y in range(y0, y1 + 1):
        for z in range(z0, z1 + 1):
            for x in range(x0, x1 + 1):
                k = a[i]
                i += 1
                if k == ABSENT:
                    b.absent.add((x, z))
                elif pal[k].type != "air":
                    put[(x, y, z)] = pal[k]
    b.rev += 1
    return b


def describe(b):
    """Summary of a capture: content, ground height, missing columns."""
    x0, y0, z0, x1, y1, z1 = b.zone
    o = [f"== capture {b.name} | {[x0, y0, z0]} -> {[x1, y1, z1]} | {b.dimension}"]
    n = (x1 - x0 + 1) * (z1 - z0 + 1)
    if b.absent:
        o.append(f" WARNING: {100 * len(b.absent) // n} % of the zone is not loaded. The player must get closer, then the capture must be made again.")
    c = Counter(s.name for s in b.blocks.values())
    o.append(" blocks: " + (", ".join(f"{k} {m}" for k, m in c.most_common(24)) or "none"))
    ground = Counter(y for (x, z), y in b.tops().items())
    if ground:
        ys = sorted(ground.elements())
        o.append(f" highest full block per column: y = {ys[0]} to {ys[-1]}, median {ys[len(ys) // 2]}, most common {ground.most_common(1)[0][0]}")
    if b.unknown:
        o.append(" blocks unknown to the engine, shown as stone: " + ", ".join(b.unknown))
    return "\n".join(o)
