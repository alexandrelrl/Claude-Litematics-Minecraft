"""Acces au monde Minecraft ouvert, par le pont local du mod ClaudeCraft (1.2 ou plus recent).

Le mod ecoute sur 127.0.0.1 et ecrit son port et un jeton dans config/claudecraft/pont.json. On ne voit que
les chunks charges par le jeu. Une capture est un fichier JSON relu ensuite sans le jeu, en coordonnees absolues."""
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
_COMPASS = ("est", "sud-est", "sud", "sud-ouest", "ouest", "nord-ouest", "nord", "nord-est")


class WorldError(ValueError):
    pass


def ask(bridge, op, **args):
    """Envoie une question au jeu. bridge = chemin de pont.json. Une suppression attend la reponse du joueur au popup."""
    try:
        info = json.loads(Path(bridge).read_text("utf-8"))
        with socket.create_connection(("127.0.0.1", int(info["port"])), timeout=140 if op == "supprimer" else 30) as s:
            s.sendall(json.dumps({"jeton": info["jeton"], "op": op, **args}).encode() + b"\n")
            with s.makefile("rb") as f:
                line = f.readline()
        r = json.loads(line)
    except (OSError, ValueError, KeyError):
        raise WorldError("Monde inaccessible : Minecraft doit etre ouvert, avec le mod ClaudeCraft 1.2 ou plus recent.") from None
    if "erreur" in r:
        raise WorldError(r["erreur"])
    return r


def _where(player, q):
    dx, dz = q[0] - player[0], q[2] - player[2]
    d = math.hypot(dx, dz)
    return f"a {d:.0f} blocs" + (f" au {_COMPASS[round(math.degrees(math.atan2(dz, dx)) / 45) % 8]}" if d >= 3 else " (sur place)")


def groups(points, gap=8):
    """Regroupe des positions proches : [[index, ...], ...], du plus gros au plus petit."""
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
    """Texte : groupes de blocs trouves autour du joueur, avec leurs coordonnees absolues."""
    r = ask(bridge, "chercher", blocs=[p.replace("minecraft:", "") for p in patterns], rayon=radius)
    v, names, me = r["positions"], r["noms"], r["joueur"]
    pts = [tuple(v[i:i + 3]) for i in range(0, len(v), 4)]
    ids = v[3::4]
    o = [f"Joueur en {me}, {r['dimension']}. {r['chunks']} chunks charges examines."]
    if r.get("exclus"):
        o.append("Minerais exclus de la recherche : sur un serveur, ce serait de la triche.")
    if not pts:
        return "\n".join(o + ["Aucun bloc trouve. Le lieu est peut-etre hors de la distance de rendu : le joueur doit s'en approcher."])
    gs = groups(pts)
    o.append(f"{len(pts)} blocs{' (recherche coupee, preciser les blocs)' if r['tronque'] else ''}, {len(gs)} groupe(s) :")
    for g in gs[:limit]:
        lo, hi = ([f(pts[i][a] for i in g) for a in range(3)] for f in (min, max))
        c = Counter(names[ids[i]] for i in g)
        mid = [(a + b) // 2 for a, b in zip(lo, hi)]
        o.append(f"- {lo} -> {hi}, {_where(me, mid)} : " + ", ".join(f"{n} {k}" for k, n in c.most_common(6)))
    if len(gs) > limit:
        o.append(f"... et {len(gs) - limit} groupes plus petits")
    return "\n".join(o)


def capture(bridge, zone, path):
    """Copie une zone chargee du monde dans un fichier. zone = x0, y0, z0, x1, y1, z1 absolus."""
    lo = [min(zone[i], zone[i + 3]) for i in range(3)]
    hi = [max(zone[i], zone[i + 3]) for i in range(3)]
    vol = math.prod(b - a + 1 for a, b in zip(lo, hi))
    if vol > MAX_VOLUME:
        raise WorldError(f"Zone de {vol} blocs, maximum {MAX_VOLUME}. Reduire surtout la hauteur sous le sol.")
    r = ask(bridge, "capturer", zone=lo + hi)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(r), "utf-8")
    return load(path)


def header(path):
    r = json.loads(Path(path).read_text("utf-8"))
    return r["zone"], r["dimension"]


def load(path):
    """Capture -> Build en coordonnees absolues (.zone, .dimension, .absent : colonnes non chargees)."""
    r = json.loads(Path(path).read_text("utf-8"))
    x0, y0, z0, x1, y1, z1 = r["zone"]
    a = array("H")
    a.frombytes(gzip.decompress(base64.b64decode(r["donnees"])))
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
    """Resume d'une capture : contenu, hauteur du sol, colonnes manquantes."""
    x0, y0, z0, x1, y1, z1 = b.zone
    o = [f"== capture « {b.name} » | {[x0, y0, z0]} -> {[x1, y1, z1]} | {b.dimension}"]
    n = (x1 - x0 + 1) * (z1 - z0 + 1)
    if b.absent:
        o.append(f" ATTENTION : {100 * len(b.absent) // n} % de la zone n'est pas chargee. Le joueur doit s'en approcher, puis refaire la capture.")
    c = Counter(s.name for s in b.blocks.values())
    o.append(" blocs : " + (", ".join(f"{k} {m}" for k, m in c.most_common(24)) or "aucun"))
    ground = Counter(y for (x, z), y in b.tops().items())
    if ground:
        ys = sorted(ground.elements())
        o.append(f" bloc plein le plus haut par colonne : y = {ys[0]} a {ys[-1]}, mediane {ys[len(ys) // 2]}, le plus frequent {ground.most_common(1)[0][0]}")
    if b.unknown:
        o.append(" blocs inconnus du moteur, montres en pierre : " + ", ".join(b.unknown))
    return "\n".join(o)
