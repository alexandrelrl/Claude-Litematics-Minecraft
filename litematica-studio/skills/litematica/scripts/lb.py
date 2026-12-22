#!/usr/bin/env python3
"""Outils en ligne de commande de litebuild. `python lb.py -h` pour la liste."""
import argparse
import os
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from litebuild import Build, audit, blocks, pixel_art, render, voxelize, world  # noqa: E402
from litebuild.canvas import _utf8  # noqa: E402


def schematic_dirs():
    """Dossiers « schematics » des lanceurs courants (Windows, macOS, Linux)."""
    home, app = Path.home(), Path(os.environ.get("APPDATA", Path.home() / ".local/share"))
    mac = home / "Library/Application Support"
    roots = [app / ".minecraft", home / ".minecraft", mac / "minecraft"]
    for d, sub in ((app / "ModrinthApp/profiles", ""), (mac / "ModrinthApp/profiles", ""), (app / "PrismLauncher/instances", "minecraft"), (app / "PrismLauncher/instances", ".minecraft"),
                   (app / "MultiMC/instances", ".minecraft"), (home / "curseforge/minecraft/Instances", "")):
        if d.is_dir():
            roots += [p / sub if sub else p for p in d.iterdir() if p.is_dir()]
    out = []
    for r in dict.fromkeys(roots):
        mod = any((r / "mods").glob("*itematica*.jar")) if (r / "mods").is_dir() else False
        if (r / "schematics").is_dir() or mod:
            out.append((r / "schematics", mod))
    return sorted(out, key=lambda t: not t[1])


def target_dir(to=None):
    """Dossier schematics choisi, ou None apres avoir liste les candidats."""
    ds = schematic_dirs()
    if to:
        return Path(to).resolve()
    if len([d for d in ds if d[1]]) == 1 or len(ds) == 1:
        return ds[0][0]
    print("Plusieurs dossiers possibles, preciser --to :" if ds else "Aucun dossier schematics trouve. Preciser --to CHEMIN.")
    for d, m in ds:
        print("  ", d, "(Litematica installe)" if m else "")
    return None


# L'historique est a cote du dossier schematics, pas dedans : la liste de Litematica reste propre.
def history(dest, stem):
    d = dest.parent / "litematica-studio-versions" / stem
    return d, sorted((int(p.stem[1:]) for p in d.glob("v*.litematic") if p.stem[1:].isdigit()))


def archive(dest, f):
    """Garde une copie de f dans l'historique ; renvoie son numero. Un contenu deja connu n'est pas duplique."""
    d, ns = history(dest, f.stem)
    data = f.read_bytes()
    for n in ns:
        if (d / f"v{n}.litematic").read_bytes() == data:
            return n
    n = ns[-1] + 1 if ns else 1
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy2(f, d / f"v{n}.litematic")
    return n


def install(files, to=None):
    dest = target_dir(to)
    if not dest:
        return 1
    dest.mkdir(parents=True, exist_ok=True)
    for f in map(Path, files):
        if f.suffix != ".litematic":
            raise ValueError(f"{f.name} n'est pas un .litematic")
        t = dest / f.name
        if t.exists() and t.resolve() != f.resolve():
            print(f"Ancien fichier garde en version {archive(dest, t)}")
        if t.resolve() != f.resolve():
            shutil.copy2(f, t)
        print(f"Installe : {t} (version {archive(dest, t)})")
        refresh(dest, t.name)
    return 0


def versions(name, to=None, restore=False, n=None):
    dest = target_dir(to)
    if not dest:
        return 1
    stem = Path(name).stem if name.endswith(".litematic") else name
    cur = dest / f"{stem}.litematic"
    if not history(dest, stem)[1]:
        raise ValueError(f"Aucun historique pour « {stem} »")
    now = archive(dest, cur) if cur.exists() else None
    d, ns = history(dest, stem)
    if restore:
        n = n or max((k for k in ns if now is None or k < now), default=None)
        if n not in ns:
            raise ValueError(f"Version introuvable. Existantes : {ns}")
        shutil.copy2(d / f"v{n}.litematic", cur)
        print(f"Version {n} remise en place : {cur}")
        refresh(dest, cur.name)
        return 0
    for k in ns:
        p = d / f"v{k}.litematic"
        print(f"v{k}  {time.strftime('%d/%m/%Y %H:%M', time.localtime(p.stat().st_mtime))}  {p.stat().st_size // 1024 + 1} Ko" + ("  <- installee" if k == now else ""))
    return 0


def refresh(dest, name):
    """Si le jeu est ouvert et montre ce fichier, son hologramme prend le nouveau contenu."""
    p = dest.parent / "config" / "claudecraft" / "pont.json"
    if p.is_file():
        try:
            print("En jeu :", world.ask(p, "recharger", fichier=name)["resultat"])
        except world.WorldError as e:
            print("Hologramme non rafraichi :", e)


def bridge(path=None):
    """pont.json du jeu ouvert : le plus recent parmi les profils connus."""
    l = [Path(path)] if path else [d.parent / "config" / "claudecraft" / "pont.json" for d, _ in schematic_dirs()]
    l = [p for p in l if p.is_file()]
    if not l:
        raise ValueError("Aucun jeu ouvert trouve : lancer Minecraft avec le mod ClaudeCraft 1.2 ou plus recent (ou preciser --bridge).")
    return max(l, key=lambda p: p.stat().st_mtime)


def main(argv=None):
    _utf8()
    ap = argparse.ArgumentParser(description="Outils Litematica")
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("info", help="taille, palette, alertes d'un .litematic")
    p.add_argument("file")
    p = sp.add_parser("render", help="planche PNG d'un .litematic")
    p.add_argument("file")
    p.add_argument("-o", "--out")
    p.add_argument("-v", "--views", nargs="+", help="iso-SE iso-SW iso-NW iso-NE night-SE south north east west top y=12")
    p.add_argument("--box", nargs=6, type=int, metavar=("X0", "Y0", "Z0", "X1", "Y1", "Z1"), help="zoom sur une zone")
    p = sp.add_parser("diff", help="compare deux versions ; --allowed = zone ou les changements etaient demandes")
    p.add_argument("before")
    p.add_argument("after")
    p.add_argument("--allowed", nargs=6, type=int, metavar=("X0", "Y0", "Z0", "X1", "Y1", "Z1"))
    p.add_argument("-o", "--out", help="PNG : vert ajoute, rouge retire, jaune change")
    p = sp.add_parser("blocks", help="cherche des blocs valides : lb.py blocks copper stairs")
    p.add_argument("words", nargs="+")
    p.add_argument("--mc", default=blocks.DEFAULT_MC)
    p = sp.add_parser("color", help="blocs les plus proches d'une couleur, ou degrade entre deux")
    p.add_argument("colors", nargs="+", help="#hex ou nom de bloc")
    p.add_argument("-n", type=int, default=6)
    p.add_argument("--families", nargs="+", help=" ".join(blocks.FAMILIES))
    p.add_argument("--mc", default=blocks.DEFAULT_MC)
    p = sp.add_parser("image", help="image -> pixel art")
    p.add_argument("file")
    p.add_argument("out")
    p.add_argument("--width", type=int)
    p.add_argument("--height", type=int)
    p.add_argument("--orient", choices=["wall", "floor"], default="wall")
    p.add_argument("--dither", type=float, default=0)
    p.add_argument("--colors", type=int)
    p.add_argument("--families", nargs="+", default=["concrete", "terracotta", "wool"])
    p.add_argument("--background")
    p.add_argument("--mc", default=blocks.DEFAULT_MC)
    p = sp.add_parser("model", help="OBJ, STL, GLB -> blocs")
    p.add_argument("file")
    p.add_argument("out")
    p.add_argument("--height", type=int, default=48)
    p.add_argument("--up", choices=["y", "z"])
    p.add_argument("--turn", type=int, default=0)
    p.add_argument("--solid", action="store_true")
    p.add_argument("--block")
    p.add_argument("--families", nargs="+", default=["concrete", "terracotta", "wool"])
    p.add_argument("--mc", default=blocks.DEFAULT_MC)
    p = sp.add_parser("dirs", help="dossiers schematics trouves sur ce PC")
    p = sp.add_parser("install", help="installe dans le dossier schematics ; l'ancien fichier du meme nom passe dans l'historique")
    p.add_argument("files", nargs="+")
    p.add_argument("--to")
    p = sp.add_parser("versions", help="historique d'un schematic installe")
    p.add_argument("name")
    p.add_argument("--to")
    p = sp.add_parser("restore", help="remet une ancienne version ; sans numero, la precedente")
    p.add_argument("name")
    p.add_argument("n", nargs="?", type=int)
    p.add_argument("--to")
    p = sp.add_parser("world", help="monde Minecraft ouvert (mod ClaudeCraft)")
    p.add_argument("--bridge", help="chemin de pont.json, trouve tout seul d'habitude")
    ws = p.add_subparsers(dest="what", required=True)
    ws.add_parser("where", help="position du joueur, direction et bloc vise")
    q = ws.add_parser("find", help="groupes de blocs autour du joueur : world find cactus hopper")
    q.add_argument("blocks", nargs="+")
    q.add_argument("--radius", type=int, default=256)
    q = ws.add_parser("capture", help="copie une zone du monde : world capture ferme.json X0 Y0 Z0 X1 Y1 Z1")
    q.add_argument("out")
    q.add_argument("zone", nargs=6, type=int)
    p = sp.add_parser("holo", help="schematics charges dans le jeu ouvert (mod ClaudeCraft 1.5)")
    p.add_argument("--bridge", help="chemin de pont.json, trouve tout seul d'habitude")
    hs = p.add_subparsers(dest="what", required=True)
    hs.add_parser("list", help="schematics charges, position des hologrammes, corbeille")
    q = hs.add_parser("load", help="affiche un schematic, ou deplace son hologramme")
    q.add_argument("file")
    q.add_argument("--at", nargs=3, type=int, metavar=("X", "Y", "Z"))
    q.add_argument("--rotate", type=int, choices=[0, 90, 180, 270])
    q = hs.add_parser("unload", help="retire de Litematica, garde le fichier")
    q.add_argument("files", nargs="*")
    q.add_argument("--all", action="store_true")
    q = hs.add_parser("delete", help="met des fichiers a la corbeille du mod")
    q.add_argument("files", nargs="+")
    q = hs.add_parser("recover", help="annule une suppression (la derniere sans numero)")
    q.add_argument("n", nargs="?", type=int)
    a = ap.parse_args(argv)

    if a.cmd == "info":
        b = Build.load(a.file)
        print(audit.text(audit.audit(b), b))
        if b.unknown:
            print(" Blocs non reconnus (hors registre) :", dict(b.unknown))
    elif a.cmd == "render":
        b = Build.load(a.file)
        if a.box:
            c = Build(b.name, b.mc)
            c.blocks = {p: s for p, s in b.blocks.items() if all(a.box[i] <= p[i] <= a.box[i + 3] for i in range(3))}
            b = c
        print(render.sheet(b, a.out or render.preview_path(a.file), a.views))
    elif a.cmd == "diff":
        u, v = Build.load(a.before), Build.load(a.after)
        ch, bad = audit.diff(u, v, a.allowed)
        n = lambda k: sum(1 for x in ch.values() if x == k)
        print(f"{n('ajoute')} ajoutes, {n('retire')} retires, {n('change')} changes")
        if ch:
            print("zone touchee :", [min(p[i] for p in ch) for i in range(3)], "->", [max(p[i] for p in ch) for i in range(3)])
        if u.size() != v.size():
            print(f"ATTENTION : taille {u.size()} -> {v.size()} ; si l'origine a bouge, comparer dans le script avec audit.diff(avant, apres).")
        if a.allowed:
            print(f"HORS ZONE : {len(bad)} blocs, ex. {bad[:5]}" if bad else "Rien n'a change hors de la zone demandee.")
        if a.out and ch:
            m = Build("diff", v.mc)
            m.blocks = {**{p: u.get(*p) for p, k in ch.items() if k == "retire"}, **{p: s for p, s in v.solid()}}
            hl = {p: {"ajoute": (30, 190, 70), "retire": (225, 40, 40), "change": (240, 190, 20)}[k] for p, k in ch.items()}
            render.compose([(f"DIFF {w}", render.iso(m, w, highlight=hl)) for w in ("SE", "NW")]).png(a.out)
            print(a.out)
        return 1 if a.allowed and bad else 0
    elif a.cmd == "blocks":
        l = [n for n in blocks.BLOCKS if blocks.available(n, a.mc) and all(w in n for w in a.words)]
        for n in l[:60]:
            e = blocks.BLOCKS[n]
            c = e.get("c", [[0, 0, 0]] * 2)[1]
            print(f"{n:38} #{c[0]:02x}{c[1]:02x}{c[2]:02x}  " + " ".join(f"{k}={'|'.join(v) if len(v) < 7 else v[0] + '..' + v[-1]}" for k, v in e.get("p", {}).items() if k != "waterlogged"))
        print(f"{len(l)} blocs en {a.mc}" if l else f"Aucun. Proches : {', '.join(blocks.suggest('_'.join(a.words), a.mc))}")
    elif a.cmd == "color":
        if len(a.colors) == 2:
            print(" -> ".join(blocks.ramp(*a.colors, a.n, a.families, a.mc)))
        else:
            for c in a.colors:
                print(c, ":", ", ".join(blocks.nearest(blocks.color_of(c), a.n, a.families, a.mc)))
    elif a.cmd == "image":
        r = pixel_art(a.file, a.width, a.height, Path(a.out).stem, a.orient, a.families, a.dither, a.colors, a.background, a.mc).save(a.out)
        return 1 if r["errors"] else 0
    elif a.cmd == "model":
        r = voxelize(a.file, a.height, Path(a.out).stem, a.families, a.up, a.turn, a.solid, a.block, a.mc).save(a.out)
        return 1 if r["errors"] else 0
    elif a.cmd == "dirs":
        for d, m in schematic_dirs():
            print(d, "(Litematica installe)" if m else "")
    elif a.cmd == "install":
        return install(a.files, a.to)
    elif a.cmd in ("versions", "restore"):
        return versions(a.name, a.to, a.cmd == "restore", getattr(a, "n", None))
    elif a.cmd == "holo":
        op, args = {"list": ("hologrammes", {}), "load": ("charger", {"fichier": getattr(a, "file", None), "position": getattr(a, "at", None), "rotation": getattr(a, "rotate", None)}),
                    "unload": ("decharger", {"fichiers": getattr(a, "files", None), "tout": getattr(a, "all", None)}),
                    "delete": ("supprimer", {"fichiers": getattr(a, "files", None)}), "recover": ("recuperer", {"numero": getattr(a, "n", None)})}[a.what]
        for k, v in world.ask(bridge(a.bridge), op, **{k: v for k, v in args.items() if v is not None}).items():
            print(f"{k} : {v}")
    elif a.cmd == "world":
        br = bridge(a.bridge)
        if a.what == "where":
            for k, v in world.ask(br, "situer").items():
                print(f"{k} : {v}")
        elif a.what == "find":
            print(world.search(br, a.blocks, a.radius))
        else:
            c = world.capture(br, a.zone, a.out)
            print(world.describe(c))
            if c.blocks:
                print(render.sheet(c, render.preview_path(a.out), ["iso-SE", "iso-NW", "top"]))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (blocks.BlockError, ValueError, FileNotFoundError) as e:
        sys.exit(f"Erreur : {e}")
