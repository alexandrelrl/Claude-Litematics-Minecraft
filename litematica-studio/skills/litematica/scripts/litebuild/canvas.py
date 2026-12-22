"""Build : la construction en cours. x = est, y = haut, z = sud. Une facade regarde le sud par defaut."""
import contextlib
import json
import math
import random
import sys
import time
from array import array
from collections import Counter
from pathlib import Path

from . import blocks as B
from . import nbt
from .blocks import AIR, BlockError, State, state
from .connect import finalize
from .geometry import noise, seed_of, spline

_TURN = {"south": 0, "west": 1, "north": 2, "east": 3}
LITEMATIC_VERSION = 7


class Build:
    def __init__(s, name="Construction", mc=B.DEFAULT_MC, author="Claude", description="", seed=0):
        s.name, s.mc, s.author, s.description, s.seed = name, mc, author, description, seed
        B.data_version(mc)
        s.blocks = {}        # (x, y, z) -> State ; l'air explicite est garde (il creuse lors d'un stamp)
        s.parts = {}         # (x, y, z) -> nom de partie
        s.tiles = {}         # (x, y, z) -> NBT de tile entity
        s.entities = []
        s.dirty = set()
        s.explicit = set()
        s.checks = {}
        s.rev = 0            # change a chaque modification : invalide les caches
        s._shell = None
        s._part = None
        s._ok = set()
        s.terrain = None     # capture du monde (Build en coordonnees absolues), voir site()
        s.dimension = None   # renseignee = les coordonnees de la construction sont celles du monde
        s.guarded = []
        s.rng = random.Random(seed)

    # --- parties ---------------------------------------------------------
    @contextlib.contextmanager
    def part(s, name):
        """Regroupe des blocs sous un nom. Chaque partie a son propre aleatoire :
        retoucher le toit ne change donc pas la texture des murs."""
        old, rng = s._part, s.rng
        s._part, s.rng = name, random.Random(seed_of(name) + s.seed)
        try:
            yield s
        finally:
            s._part, s.rng = old, rng

    # --- monde -----------------------------------------------------------
    def site(s, capture):
        """Ancre la construction dans le monde : a partir de la, ses coordonnees sont celles du jeu (F3).
        capture : fichier ecrit par world.capture. Renvoie le terrain, un Build en lecture (get, tops, bounds)."""
        from . import world
        s.terrain = world.load(capture)
        s.dimension = s.terrain.dimension
        return s.terrain

    def protect(s, x0, y0, z0, x1, y1, z1):
        """Zone existante a ne pas toucher : y poser un bloc devient une erreur."""
        s.guarded.append((min(x0, x1), min(y0, y1), min(z0, z1), max(x0, x1), max(y0, y1), max(z0, z1)))
        return s

    def around(s, x, y, z):
        """Bloc de la construction, sinon celui du terrain capture."""
        st = s.blocks.get((x, y, z), AIR)
        return st if s.terrain is None or not st.is_air else s.terrain.blocks.get((x, y, z), AIR)

    def move(s, dx, dy, dz):
        """Decale toute la construction."""
        sh = lambda p: (p[0] + dx, p[1] + dy, p[2] + dz)
        s.blocks = {sh(p): v for p, v in s.blocks.items()}
        s.parts = {sh(p): v for p, v in s.parts.items()}
        s.tiles = {sh(p): v for p, v in s.tiles.items()}
        s.dirty = {sh(p) for p in s.dirty}
        s.explicit = {sh(p) for p in s.explicit}
        for e in s.entities:
            e["Pos"] = list(sh(e["Pos"]))
        s.rev += 1
        return s

    # --- blocs -----------------------------------------------------------
    def set(s, x, y, z, block, keep=False, **props):
        """Pose un bloc. block : nom, "nom[prop=val]", State ou matiere (x,y,z)->bloc. keep=True n'ecrase rien."""
        x, y, z = math.floor(x + .5), math.floor(y + .5), math.floor(z + .5)
        p = (x, y, z)
        if keep and not s.blocks.get(p, AIR).is_air:
            return s
        while callable(block):
            block = block(x, y, z)
        if block is None:
            return s
        st = state(block, **props)
        if st.name not in s._ok:
            if not B.available(st.name, s.mc):
                raise BlockError(f"« {st.name} » n'existe pas en {s.mc}. Proches : {', '.join(B.suggest(st.name, s.mc))}")
            s._ok.add(st.name)
        s.blocks[p] = st
        s.rev += 1
        s.dirty.add(p)
        s.tiles.pop(p, None)
        if "hanging" in props or (isinstance(block, str) and "hanging=" in block):
            s.explicit.add(p)
        if s._part:
            s.parts[p] = s._part
        else:
            s.parts.pop(p, None)
        return s

    def get(s, x, y, z):
        return s.blocks.get((x, y, z), AIR)

    def solid(s):
        """Itere (position, etat) sur les blocs qui ne sont pas de l'air."""
        return ((p, b) for p, b in s.blocks.items() if b.type != "air")

    def fill(s, x0, y0, z0, x1, y1, z1, block, keep=False, **props):
        """Pave plein, bornes incluses."""
        for y in range(min(y0, y1), max(y0, y1) + 1):
            for z in range(min(z0, z1), max(z0, z1) + 1):
                for x in range(min(x0, x1), max(x0, x1) + 1):
                    s.set(x, y, z, block, keep, **props)
        return s

    def walls(s, x0, y0, z0, x1, y1, z1, block, keep=False, **props):
        """Quatre murs, sans sol ni plafond."""
        s.fill(x0, y0, z0, x1, y1, z0, block, keep, **props)
        s.fill(x0, y0, z1, x1, y1, z1, block, keep, **props)
        s.fill(x0, y0, z0, x0, y1, z1, block, keep, **props)
        return s.fill(x1, y0, z0, x1, y1, z1, block, keep, **props)

    def clear(s, x0, y0, z0, x1, y1, z1):
        return s.fill(x0, y0, z0, x1, y1, z1, AIR)

    def cylinder(s, cx, y0, cz, r, y1, block, hollow=False, keep=False, **props):
        """Cylindre vertical de rayon r (0.5 accepte) ; hollow = paroi de 1 bloc."""
        R = math.ceil(r) + 1
        inside = lambda i, j: (i - cx) ** 2 + (j - cz) ** 2 <= (r + .2) ** 2
        for i in range(math.floor(cx - R), math.ceil(cx + R) + 1):
            for j in range(math.floor(cz - R), math.ceil(cz + R) + 1):
                if inside(i, j) and not (hollow and all(inside(i + a, j + b) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))):
                    s.fill(i, y0, j, i, y1, j, block, keep, **props)
        return s

    def line(s, p, q, block, keep=False, **props):
        n = max(1, math.ceil(max(abs(a - b) for a, b in zip(p, q))))
        for i in range(n + 1):
            s.set(*(a + (b - a) * i / n for a, b in zip(p, q)), block, keep, **props)
        return s

    def sdf(s, shape, block, keep=False, hollow=0):
        """Remplit une forme SDF. hollow=2 ne garde qu'une coque de 2 blocs."""
        r = [range(math.floor(a - 1), math.ceil(b + 1) + 1) for a, b in zip(shape.lo, shape.hi)]
        f = shape.f
        for y in r[1]:
            for z in r[2]:
                for x in r[0]:
                    d = f(x, y, z)
                    if d <= 0 and not (hollow and d < -hollow):
                        s.set(x, y, z, block, keep)
        return s

    def tube(s, points, radius, block, smooth=True, keep=False):
        """Tube le long d'une courbe. radius : nombre, (debut, fin) ou fonction t(0..1) -> rayon."""
        pts = spline(points) if smooth and len(points) > 2 else [tuple(a + (b - a) * i / 40 for a, b in zip(p, q)) for p, q in zip(points, points[1:]) for i in range(41)]
        fn = radius if callable(radius) else (lambda t: radius[0] + (radius[1] - radius[0]) * t) if isinstance(radius, (tuple, list)) else (lambda t: radius)
        done = set()
        for i, (px, py, pz) in enumerate(pts):
            r = max(.45, fn(i / max(1, len(pts) - 1)))
            R = math.ceil(r)
            for x in range(math.floor(px - R), math.ceil(px + R) + 1):
                for y in range(math.floor(py - R), math.ceil(py + R) + 1):
                    for z in range(math.floor(pz - R), math.ceil(pz + R) + 1):
                        if (x, y, z) not in done and (x - px) ** 2 + (y - py) ** 2 + (z - pz) ** 2 <= r * r + .3:
                            done.add((x, y, z))
                            s.set(x, y, z, block, keep)
        return s

    # --- retouches ---------------------------------------------------------
    def replace(s, old, new, box=None, part=None, chance=1.0):
        """Remplace un bloc (nom, liste ou motif "*_planks") en gardant son orientation si possible."""
        import fnmatch
        pats = [old] if isinstance(old, str) else list(old)
        n = 0
        for p, st in list(s.solid()):
            if (part and s.parts.get(p) != part) or (box and not all(box[i] <= p[i] <= box[i + 3] for i in range(3))):
                continue
            if any(fnmatch.fnmatch(st.name, q) for q in pats) and (chance >= 1 or s.rng.random() < chance):
                t = new
                while callable(t):
                    t = t(*p)
                t = state(t)
                own = s.parts.get(p)
                s.set(*p, state(t, **{k: v for k, v in st.props.items() if k in t.props and v in B.BLOCKS[t.name]["p"][k]}))
                if own:
                    s.parts[p] = own
                n += 1
        return n

    def cover(s, top, on=None, below=None, depth=3, part=None):
        """Recouvre les blocs a ciel ouvert (herbe, neige). below : matiere des `depth` blocs dessous."""
        tops = [p for p, st in list(s.solid()) if st.opaque and (not on or st.name in on) and (not part or s.parts.get(p) == part)
                and not s.get(p[0], p[1] + 1, p[2]).opaque]
        for x, y, z in tops:
            own = s.parts.get((x, y, z))
            s.set(x, y, z, top)
            for d in range(1, depth + 1) if below else ():
                if s.get(x, y - d, z).opaque and (x, y - d, z) not in tops:
                    s.set(x, y - d, z, below)
            if own:
                s.parts[(x, y, z)] = own
        return tops

    # --- modules, symetrie -----------------------------------------------------
    def module(s, name="module"):
        """Toile vide de meme version pour dessiner une piece reutilisable (facade tournee vers le sud, +z = dehors)."""
        m = Build(name, s.mc, seed=s.seed)
        return m

    def stamp(s, other, x, y, z, facing="south", flip=False, keep=False):
        """Pose un module : son origine (0,0,0) arrive en x,y,z, sa face sud regarde `facing`.
        L'air explicite du module creuse. flip inverse gauche et droite."""
        k = _TURN[facing]
        for (a, b, c), st in other.blocks.items():
            if flip:
                a, st = -a, B.mirror(st, "x")
            for _ in range(k):
                a, c = -c, a
            q = (x + a, y + b, z + c)
            part = s._part or other.parts.get((a, b, c))
            old, s._part = s._part, part
            s.set(*q, B.rotate(st, k), keep=keep)
            s._part = old
        for (a, b, c), t in other.tiles.items():
            if flip:
                a = -a
            for _ in range(k):
                a, c = -c, a
            s.tiles[(x + a, y + b, z + c)] = t
        return s

    def mirror(s, axis="x", at=0.0, part=None):
        """Copie en miroir : tout bloc du cote < at est duplique de l'autre cote. at peut etre a .5 (largeur paire)."""
        i = "xyz".index(axis)
        for p, st in list(s.blocks.items()):
            if p[i] < at and (not part or s.parts.get(p) == part):
                q = list(p)
                q[i] = int(2 * at - p[i])
                old, s._part = s._part, s.parts.get(p)
                s.set(*q, B.mirror(st, axis))
                s._part = old
        return s

    def sign(s, x, y, z, block, lines, color="black", glowing=False, **props):
        """Panneau avec texte (4 lignes max)."""
        s.set(x, y, z, block, **props)
        txt = (list(lines) + [""] * 4)[:4]
        new = B.data_version(s.mc) >= 4325
        face = lambda t: {"messages": nbt.List([v if new else json.dumps(v, ensure_ascii=False) for v in t], 8), "color": color, "has_glowing_text": nbt.Byte(glowing)}
        s.tiles[(x, y, z)] = {"id": "minecraft:hanging_sign" if "hanging" in block else "minecraft:sign", "is_waxed": nbt.Byte(1), "front_text": face(txt), "back_text": face([""] * 4)}
        return s

    # --- mesures ---------------------------------------------------------------
    def bounds(s):
        ps = [p for p, st in s.blocks.items() if st.type != "air"]
        if not ps:
            raise ValueError("La construction est vide.")
        ax = tuple(zip(*ps))
        return tuple(map(min, ax)), tuple(map(max, ax))

    def shell(s):
        """Blocs dont une face au moins est a l'air libre ou derriere un bloc non plein (mis en cache)."""
        k = (s.rev, len(s.blocks), id(s.blocks))
        if s._shell is None or s._shell[0] != k:
            full = {p for p, st in s.blocks.items() if st.opaque}
            s._shell = (k, {p: st for p, st in s.blocks.items() if st.type != "air" and not (
                (p[0] + 1, p[1], p[2]) in full and (p[0] - 1, p[1], p[2]) in full and (p[0], p[1] + 1, p[2]) in full
                and (p[0], p[1] - 1, p[2]) in full and (p[0], p[1], p[2] + 1) in full and (p[0], p[1], p[2] - 1) in full)})
        return s._shell[1]

    def tops(s):
        """{(x, z): y} du bloc plein le plus haut de chaque colonne (pour poser au sol)."""
        out = {}
        for (x, y, z), st in s.solid():
            if st.opaque and y > out.get((x, z), -9999):
                out[(x, z)] = y
        return out

    def size(s):
        a, b = s.bounds()
        return tuple(q - p + 1 for p, q in zip(a, b))

    def materials(s):
        """Objets a rassembler : une porte ou un lit compte 1, une dalle double 2."""
        c = Counter()
        for _, st in s.solid():
            p = st.props
            if p.get("half") == "upper" or p.get("part") == "head":
                continue
            n = {"wall_torch": "torch", "soul_wall_torch": "soul_torch", "water": "water_bucket", "lava": "lava_bucket"}.get(st.name, st.name)
            n = n.replace("_wall_sign", "_sign").replace("_wall_hanging_sign", "_hanging_sign").replace("_wall_banner", "_banner")
            c[n] += 2 if p.get("type") == "double" else int(p.get("candles", p.get("layers", 1)))
        return c

    def finalize(s):
        """Connecte clotures, vitres, murets, escaliers d'angle, portes. Appele tout seul par save()."""
        finalize(s.blocks, s.dirty, s.explicit)
        s.dirty = set()
        s.rev += 1
        return s

    # --- cahier des charges ------------------------------------------------------
    def spec(s, **checks):
        """Exigences verifiables tirees de la demande ; voir audit.py. Exemple :
        b.spec(kind="building", part_size={"murs": (21, None, 15)}, max_size=(30, 40, 30), must_have={"*_door": 1}, forbid=["glass"], parts=["toit"], symmetric="x")"""
        s.checks = checks
        return s

    # --- fichiers ----------------------------------------------------------------
    def save(s, path, preview=True, materials=True, strict=True):
        """Finalise, controle, ecrit le .litematic, le relit pour verification, puis rend les apercus."""
        from . import audit, render
        path = Path(path)
        if path.suffix != ".litematic":
            path = path.with_suffix(".litematic")
        path.parent.mkdir(parents=True, exist_ok=True)
        s.finalize()
        rep = audit.audit(s)
        thumb = render.thumbnail(s, 140)
        path.write_bytes(s.to_bytes(thumb))
        back = Build.load(path)
        lo = s.bounds()[0]
        want = {tuple(a - b for a, b in zip(p, lo)): st for p, st in s.solid()}
        got = dict(back.solid())
        if want != got:
            raise RuntimeError("La relecture du fichier ne correspond pas a la construction : fichier a ne pas utiliser.")
        out = [path]
        if preview:
            png = render.preview_path(path)
            render.sheet(s, png)
            out.append(png)
            if s.terrain:
                out.append(render.site_sheet(s, png.with_name(path.stem + "_site.png")))
        if materials:
            txt = path.with_name(path.stem + "_materiaux.txt")
            m = s.materials()
            txt.write_text(f"{s.name} : {sum(m.values())} blocs\n\n" + "\n".join(f"{n:>7}  ({n // 64:>3} x 64 + {n % 64:>2})  {b}" for b, n in m.most_common()) + "\n", "utf-8")
            out.append(txt)
        _utf8()
        print(audit.text(rep, s))
        print("Fichiers :", ", ".join(str(p) for p in out))
        if strict and rep["errors"]:
            print("ECHEC : corriger les erreurs ci-dessus avant de livrer.")
        return rep

    def to_bytes(s, thumb=None):
        lo, hi = s.bounds()
        sx, sy, sz = (b - a + 1 for a, b in zip(lo, hi))
        pal, idx = {AIR: 0}, array("H", bytes(2 * sx * sy * sz))
        n = 0
        for (x, y, z), st in s.solid():
            i = pal.setdefault(st, len(pal))
            idx[((y - lo[1]) * sz + (z - lo[2])) * sx + x - lo[0]] = i
            n += 1
        bits = max(2, (len(pal) - 1).bit_length())
        longs, acc, nb, M = array("Q"), 0, 0, (1 << 64) - 1
        for v in idx:
            acc |= v << nb
            nb += bits
            if nb >= 64:
                longs.append(acc & M)
                acc >>= 64
                nb -= 64
        if nb:
            longs.append(acc & M)
        if sys.byteorder == "little":
            longs.byteswap()
        states = _Raw(longs)
        xyz = lambda a, b, c: {"x": nbt.Int(a), "y": nbt.Int(b), "z": nbt.Int(c)}
        palette = nbt.List([{"Name": "minecraft:" + st.name, **({"Properties": dict(st.props)} if st.props else {})} for st in pal], 10)
        tiles = nbt.List([{**t, **xyz(*(a - b for a, b in zip(p, lo)))} for p, t in s.tiles.items() if not s.get(*p).is_air], 10)
        ents = []
        for e in s.entities:
            e = dict(e)
            e["Pos"] = nbt.List([nbt.Double(a - b) for a, b in zip(e["Pos"], lo)], 6)
            ents.append(e)
        now = nbt.Long(int(time.time() * 1000))
        meta = {"Name": s.name, "Author": s.author, "Description": s.description, "RegionCount": nbt.Int(1), "TotalBlocks": nbt.Int(n),
                "TotalVolume": nbt.Int(sx * sy * sz), "TimeCreated": now, "TimeModified": now, "EnclosingSize": xyz(sx, sy, sz)}
        if thumb:
            meta["PreviewImageData"] = nbt.IntArray(thumb)
        dv = B.data_version(s.mc)
        region = {"Position": xyz(0, 0, 0), "Size": xyz(sx, sy, sz), "BlockStatePalette": palette, "BlockStates": states, "TileEntities": tiles,
                  "Entities": nbt.List(ents, 10), "PendingBlockTicks": nbt.List([], 10), "PendingFluidTicks": nbt.List([], 10)}
        return nbt.dumps({"MinecraftDataVersion": nbt.Int(dv), "Version": nbt.Int(6 if dv <= 3700 else LITEMATIC_VERSION), "SubVersion": nbt.Int(1),
                          "Metadata": meta, "Regions": {s.name: region}})

    @classmethod
    def load(cls, path):
        """Ouvre un .litematic existant (plusieurs regions, tailles negatives). Le coin minimal devient (0,0,0)."""
        root = nbt.loads(Path(path).read_bytes())
        if "Regions" not in root:
            raise ValueError(f"{path} n'est pas un fichier Litematica.")
        md, dv = root["Metadata"], root.get("MinecraftDataVersion", 0)
        names = {d: n for n, d in list(B._OTHER.items()) + [tuple(v) for v in B.VERSIONS]}
        mc = names.get(dv) or next((n for n, d in reversed(B.VERSIONS) if d <= dv), B.VERSIONS[0][0])
        b = cls(md.get("Name", Path(path).stem), mc, md.get("Author", ""), md.get("Description", ""))
        b.unknown = Counter()
        multi = len(root["Regions"]) > 1
        for rn, r in root["Regions"].items():
            size = [r["Size"][a] for a in "xyz"]
            org = [r["Position"][a] + (n + 1 if n < 0 else 0) for a, n in zip("xyz", size)]
            sx, sy, sz = map(abs, size)
            pal = []
            for e in r["BlockStatePalette"]:
                try:
                    pal.append(state(e["Name"], **e.get("Properties", {})))
                except BlockError:
                    b.unknown[e["Name"]] += 1
                    pal.append(AIR)
            bits = max(2, (len(pal) - 1).bit_length())
            mask, acc, nb, k = (1 << bits) - 1, 0, 0, 0
            L = r["BlockStates"]
            for y in range(org[1], org[1] + sy):
                for z in range(org[2], org[2] + sz):
                    for x in range(org[0], org[0] + sx):
                        if nb < bits:
                            acc |= (L[k] & 0xFFFFFFFFFFFFFFFF) << nb
                            nb += 64
                            k += 1
                        st = pal[acc & mask]
                        acc >>= bits
                        nb -= bits
                        if st.type != "air":
                            b.blocks[(x, y, z)] = st
                            if multi:
                                b.parts[(x, y, z)] = rn
            for t in r.get("TileEntities", []):
                p = tuple(t[a] + o for a, o in zip("xyz", org))
                b.tiles[p] = {k_: v for k_, v in t.items() if k_ not in "xyz"}
            for e in r.get("Entities", []):
                b.entities.append({**e, "Pos": [a + o for a, o in zip(e["Pos"], org)]})
        lo = b.bounds()[0]
        if any(lo):
            sh = lambda p: tuple(a - o for a, o in zip(p, lo))
            b.blocks = {sh(p): v for p, v in b.blocks.items()}
            b.parts = {sh(p): v for p, v in b.parts.items()}
            b.tiles = {sh(p): v for p, v in b.tiles.items()}
            for e in b.entities:
                e["Pos"] = list(sh(e["Pos"]))
        return b


class _Raw(nbt.LongArray):
    """Tableau de longs deja encode en gros-boutiste."""

    def __init__(s, arr):
        super().__init__()
        s.raw, s.n = arr.tobytes(), len(arr)

    def __len__(s):
        return s.n


nbt._IDS[_Raw] = 12


def _utf8():
    for f in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            f.reconfigure(encoding="utf-8")
