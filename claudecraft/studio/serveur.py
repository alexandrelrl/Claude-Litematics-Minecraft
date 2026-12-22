"""Serveur MCP (stdio, sans dependance) : donne a Claude les outils de Litematica Studio depuis Minecraft.

Usage : python -I -B serveur.py DOSSIER_ATELIER DOSSIER_SCHEMATICS DOSSIER_IMAGES
Le mod lit ATELIER/livraison.json une fois la reponse de Claude terminee.
"""
import base64
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "scripts"))
from litebuild import Build, audit, blocks, render, world  # noqa: E402

ATELIER, SCHEMATICS, IMAGES = (Path(p).resolve() for p in sys.argv[1:4])
CAPTURES, PONT = ATELIER / "monde", ATELIER.parent / "pont.json"
TIMEOUT = 180
GUIDES = {"api": "references/api.md", "composition": "references/composition.md", "styles": "references/styles.md",
          "organique": "references/organique.md", "pixelart-3d": "references/pixelart-3d.md",
          "exemple-maison": "examples/maison_medievale.py", "exemple-tour": "examples/tour_cyberpunk.py", "exemple-dragon": "examples/dragon_ile.py"}
VIEWS = "iso-SE iso-SW iso-NW iso-NE night-SE night-SW night-NW night-NE south north east west top, ou y=12 pour un plan de coupe"


class Problem(Exception):
    pass


# --- atelier -------------------------------------------------------------------
def slug(name):
    s = unicodedata.normalize("NFD", str(name)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")[:40] or "construction"


def folder(name):
    d = ATELIER / slug(name)
    if not (d / "build.py").is_file():
        known = [p.parent.name for p in ATELIER.glob("*/build.py")]
        raise Problem(f"Aucune construction « {name} ». Existantes : {', '.join(known) or 'aucune'}.")
    return d


def index(d):
    """Historique des versions livrees. Seul le mod l'ecrit."""
    try:
        return json.loads((d / "versions" / "index.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {"courante": 0, "versions": []}


def fiche(d, n=None):
    i = index(d)
    n = n or i["courante"]
    for v in i["versions"]:
        if v["n"] == n:
            return v
    raise Problem(f"Version {n} introuvable. Existantes : {[v['n'] for v in i['versions']] or 'aucune'}.")


def repere(b, corner):
    """Remet un fichier relu (ramene a 0,0,0) dans les coordonnees de son script."""
    return b.move(*corner) if any(corner) else b


def actuel(d):
    p = d / "rapport.json"
    if not p.exists() or not (d / "plan.litematic").exists():
        raise Problem("Le dernier essai de cette construction a echoue : la corriger d'abord.")
    return repere(Build.load(d / "plan.litematic"), json.loads(p.read_text("utf-8"))["min"])


def picture(path):
    return {"type": "image", "mimeType": "image/png", "data": base64.b64encode(Path(path).read_bytes()).decode()}


def run(d):
    out = d / "plan.litematic"
    site = d / "plan_site.png"
    for f in ("rapport.json", "plan.litematic", site.name):
        if (d / f).exists():
            (d / f).unlink()
    try:
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "executer.py"), str(d / "build.py"), str(out), str(SCHEMATICS), str(IMAGES), str(CAPTURES)],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=TIMEOUT, cwd=str(d))
    except subprocess.TimeoutExpired:
        raise Problem(f"Script arrete apres {TIMEOUT} s : boucle infinie, ou construction trop grosse.")
    text = r.stdout.decode("utf-8", "replace")
    text = "\n".join(l for l in text.splitlines() if not l.startswith("Fichiers :"))[-9000:]
    if r.returncode or not (d / "rapport.json").exists():
        raise Problem(text or f"Le script s'est arrete (code {r.returncode}).")
    return [{"type": "text", "text": text}, picture(render.preview_path(out))] + ([picture(site)] if site.exists() else [])


# --- outils ----------------------------------------------------------------------
def consulter(guide):
    if guide not in GUIDES:
        raise Problem("Guides : " + ", ".join(GUIDES))
    text = (HERE / GUIDES[guide]).read_text("utf-8")
    if guide.startswith("exemple"):
        keep = [l for l in text.splitlines() if not re.match(r"import sys|from pathlib|sys\.path|OUT = ", l)]
        text = "\n".join(keep).replace("b.save(OUT)", "b.save()")
    else:
        text = ("(Ici, les commandes lb.py sont remplacees par les outils construire, voir, comparer, chercher_blocs, couleurs et fichiers. "
                "b.save() s'ecrit sans chemin.)\n\n") + text
    return text


def construire(nom, script, remplace=False):
    d = ATELIER / slug(nom)
    if index(d)["versions"] and not remplace:
        raise Problem(f"« {nom} » existe deja et a ete livree. Pour une construction differente, choisir un autre nom. "
                      "Si le joueur veut vraiment refaire celle-ci, relancer avec remplace=true : l'ancienne restera dans l'historique.")
    d.mkdir(parents=True, exist_ok=True)
    (d / "build.py").write_text(script, "utf-8")
    return run(d)


def modifier(nom, remplacements):
    d = folder(nom)
    code = (d / "build.py").read_text("utf-8")
    for i, r in enumerate(remplacements, 1):
        n = code.count(r["ancien"]) if r["ancien"] else 0
        if n != 1:
            raise Problem(f"Remplacement {i} : texte trouve {n} fois, il doit l'etre exactement une fois. Rien n'a ete modifie. "
                          "Le script a pu changer (retour a une version, retouche a la main) : lire_script le montre.")
        code = code.replace(r["ancien"], r["nouveau"])
    (d / "build.py").write_text(code, "utf-8")
    return run(d)


def lire_script(nom):
    return (folder(nom) / "build.py").read_text("utf-8")


def capture(nom):
    p = CAPTURES / f"{slug(nom)}.json"
    if not p.is_file():
        raise Problem(f"Capture introuvable : {nom}. Existantes : {', '.join(q.stem for q in CAPTURES.glob('*.json')) or 'aucune'}.")
    return p


def source(nom=None, fichier=None, terrain=None):
    if terrain:
        return world.load(capture(terrain)), "Coordonnees du monde."
    if fichier:
        p = (SCHEMATICS / fichier).resolve()
        if SCHEMATICS not in p.parents or not p.is_file():
            raise Problem(f"Schematic introuvable : {fichier}. L'outil fichiers donne la liste.")
        return Build.load(p), "Coordonnees ramenees a 0,0,0 au coin minimal."
    if not nom:
        raise Problem("Donner nom, fichier ou terrain.")
    return actuel(folder(nom)), "Coordonnees du script."


def crop(b, zone):
    c = Build(b.name, b.mc)
    c.blocks = {p: s for p, s in b.blocks.items() if all(zone[i] <= p[i] <= zone[i + 3] for i in range(3))}
    if not any(True for _ in c.solid()):
        raise Problem(f"Aucun bloc dans cette zone. Limites du fichier : {b.bounds()}.")
    return c


def voir(nom=None, fichier=None, terrain=None, vues=None, zone=None):
    b, axes = source(nom, fichier, terrain)
    if not b.blocks:
        raise Problem("Rien a montrer : zone vide.")
    info = world.describe(b) if terrain else audit.text(audit.audit(b), b)
    if b.unknown and not terrain:
        info += "\n Blocs non reconnus : " + ", ".join(b.unknown)
    if zone:
        b = crop(b, zone)
    for v in vues or ():
        if not re.fullmatch(r"(iso|night)-(SE|SW|NW|NE)|south|north|east|west|top|y=-?\d+", v):
            raise Problem(f"Vue inconnue : {v}. Vues : {VIEWS}.")
    ATELIER.mkdir(parents=True, exist_ok=True)
    png = ATELIER / "vue.png"
    render.sheet(b, png, vues or None)
    return [{"type": "text", "text": f"{info}\n({axes})"}, picture(png)]


def comparer(nom, zone=None):
    d = folder(nom)
    if not index(d)["versions"]:
        raise Problem("Cette construction n'a pas encore ete livree : rien a comparer.")
    f = fiche(d)
    u, v = repere(Build.load(d / "versions" / f"v{f['n']}.litematic"), f["min"]), actuel(d)
    ch, bad = audit.diff(u, v, zone)
    count = {k: sum(1 for x in ch.values() if x == k) for k in ("ajoute", "retire", "change")}
    o = [", ".join(f"{n} {k}(s)" for k, n in count.items())]
    if ch:
        o.append(f"zone touchee : {[min(p[i] for p in ch) for i in range(3)]} -> {[max(p[i] for p in ch) for i in range(3)]}")
    if u.size() != v.size():
        o.append(f"taille {u.size()} -> {v.size()}")
    if zone:
        o.append(f"HORS ZONE : {len(bad)} blocs, ex. {bad[:5]}" if bad else "Rien n'a change hors de la zone demandee.")
    return "\n".join(o)


def chercher_blocs(mots, version=blocks.DEFAULT_MC):
    words = str(mots).lower().split()
    l = [n for n in blocks.BLOCKS if blocks.available(n, version) and all(w in n for w in words)]
    if not l:
        return "Aucun. Proches : " + ", ".join(blocks.suggest("_".join(words), version))
    rows = []
    for n in l[:60]:
        props = " ".join(f"{k}={'|'.join(v) if len(v) < 7 else v[0] + '..' + v[-1]}" for k, v in blocks.BLOCKS[n].get("p", {}).items() if k != "waterlogged")
        rows.append(f"{n}  {props}".rstrip())
    return "\n".join(rows + [f"{len(l)} blocs en {version}"])


def couleurs(couleurs, nombre=6, familles=None):
    if len(couleurs) == 2:
        return " -> ".join(blocks.ramp(couleurs[0], couleurs[1], nombre, familles))
    return "\n".join(f"{c} : " + ", ".join(blocks.nearest(blocks.color_of(c), nombre, familles)) for c in couleurs)


def hologrammes():
    r = world.ask(PONT, "hologrammes")
    o = ["Charges dans Litematica :"]
    for l in r["charges"]:
        spots = ", ".join(f"en {h['position']}" + (f" tourne de {h['rotation']}" if h["rotation"] else "") + ("" if h["visible"] else " (masque)") for h in l["hologrammes"])
        o.append(f"  {l['fichier'] or l['nom'] + ' (sans fichier)'} : {spots or 'aucun hologramme'}")
    if not r["charges"]:
        o.append("  aucun")
    o.append("Corbeille :")
    o += [f"  {c['numero']} : {', '.join(c['fichiers'])}" for c in r["corbeille"]] or ["  vide"]
    return "\n".join(o)


def action(op, **args):
    r = world.ask(PONT, op, **{k: v for k, v in args.items() if v is not None})
    o = f"{r['resultat']} {', '.join(r['fichiers'])}"
    if "hologramme" in r:
        o += f" ; position {r['hologramme']['position']}, rotation {r['hologramme']['rotation']}"
    return o + (f" ; numero {r['numero']} dans la corbeille" if "numero" in r else "")


def charger(fichier, position=None, rotation=None):
    return action("charger", fichier=fichier, position=position, rotation=rotation)


def decharger(fichiers=None, tout=None):
    return action("decharger", fichiers=fichiers, tout=tout)


def supprimer(fichiers):
    return action("supprimer", fichiers=fichiers)


def recuperer(numero=None):
    return action("recuperer", numero=numero)


def fichiers():
    def names(root, exts):
        if not root.is_dir():
            return []
        l = [p for p in root.rglob("*") if p.suffix.lower() in exts and p.is_file()]
        return [p.relative_to(root).as_posix() for p in sorted(l, key=lambda p: -p.stat().st_mtime)[:60]]
    show = lambda l: "\n".join("  " + x for x in l) or "  aucun"
    return ("Constructions de l'atelier (nom) :\n" + show([p.parent.name for p in ATELIER.glob("*/build.py")])
            + "\nSchematics du joueur (Build.load, voir) :\n" + show(names(SCHEMATICS, {".litematic"}))
            + "\nImages et modeles 3D du joueur (pixel_art, voxelize) :\n" + show(names(IMAGES, {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".obj", ".stl", ".glb"})))


def chercher_monde(blocs, rayon=256):
    return world.search(PONT, blocs, rayon)


def capturer_monde(nom, zone):
    p = CAPTURES / f"{slug(nom)}.json"
    if p.exists():
        z, dim = world.header(p)
        here = world.ask(PONT, "situer")["dimension"]
        if dim != here or any(max(zone[i], zone[i + 3]) < z[i] or min(zone[i], zone[i + 3]) > z[i + 3] for i in range(3)):
            raise Problem(f"« {slug(nom)} » designe deja un autre lieu ({z}, {dim}), utilise par d'anciennes constructions : choisir un autre nom.")
    b = world.capture(PONT, zone, p)
    text = world.describe(b) + f'\nDans le script : t = b.site("{slug(nom)}")'
    if not b.blocks:
        return text
    png = ATELIER / "vue.png"
    render.sheet(b, png, ["iso-SE", "iso-NW", "top"])
    return [{"type": "text", "text": text}, picture(png)]


def versions(nom):
    i = index(folder(nom))
    return "\n".join(f"{'*' if v['n'] == i['courante'] else ' '} {v['n']} : {v['demande'] or v['origine']}"
                     + (f" ({'x'.join(map(str, v['taille']))}, {v['blocs']} blocs)" if v.get("taille") else "") for v in i["versions"]) or "Jamais livree."


def restaurer(nom, version=None):
    d = folder(nom)
    i = index(d)
    if version is None:
        version = max((v["n"] for v in i["versions"] if v["n"] < i["courante"]), default=None)
        if version is None:
            raise Problem("Pas de version plus ancienne.")
    f = fiche(d, version)
    v = d / "versions"
    script = v / f"v{version}.py"
    if script.exists():
        shutil.copy2(script, d / "build.py")
    else:
        (d / "build.py").write_text(f'b = Build.load("version-{version}")\n\nb.save()\n', "utf-8")
    shutil.copy2(v / f"v{version}.litematic", d / "plan.litematic")
    b = Build.load(d / "plan.litematic")
    (d / "rapport.json").write_text(json.dumps({"nom": f["nom"], "erreurs": [], "alertes": [], "taille": list(b.size()), "blocs": sum(1 for _ in b.solid()),
                                                "min": f["min"], "mc": b.mc, "dimension": f.get("dimension")}, ensure_ascii=False), "utf-8")
    deposer({"construction": d.name, "version": version})
    return f"Version {version} remise en place, script compris. Rien d'autre a faire, sauf si le joueur veut aussi une modification : modifier, puis livrer."


def deposer(o):
    tmp = ATELIER / "livraison.tmp"
    tmp.write_text(json.dumps(o, ensure_ascii=False), "utf-8")
    tmp.replace(ATELIER / "livraison.json")


def livrer(nom):
    d = folder(nom)
    actuel(d)
    rep = json.loads((d / "rapport.json").read_text("utf-8"))
    if rep["erreurs"]:
        raise Problem("Livraison refusee, il reste des erreurs :\n" + "\n".join(rep["erreurs"]))
    shutil.copy2(d / "plan.litematic", d / "livraison.litematic")       # fige : un essai suivant ne change pas ce qui est livre
    shutil.copy2(d / "build.py", d / "livraison.py")
    deposer({"construction": d.name, "nom": rep["nom"], "taille": rep["taille"], "blocs": rep["blocs"], "min": rep["min"], "dimension": rep.get("dimension")})
    return "Livre. Des que ta reponse sera terminee, le mod affichera l'hologramme" + (" a la place de l'ancien, garde dans l'historique." if index(d)["versions"] else ".")


S = lambda d: {"type": "string", "description": d}
ZONE = {"type": "array", "items": {"type": "integer"}, "minItems": 6, "maxItems": 6, "description": "x0, y0, z0, x1, y1, z1"}
FICHIER = S("chemin donne par l'outil fichiers")
FICHIERS = {"type": "array", "items": FICHIER, "minItems": 1}
NOM = S("nom court et stable de la construction, ex. auberge")
TOOLS = [
    (consulter, "Lit un guide de Litematica Studio. A faire avant la premiere construction : api, puis composition et styles (batiment), "
                "organique (creature, arbre, terrain) ou pixelart-3d.", {"guide": {"type": "string", "enum": list(GUIDES)}}, ["guide"]),
    (construire, "Enregistre et execute un script Python litebuild complet, puis renvoie l'audit et une planche d'images a examiner. "
                 "Le script finit par b.save(), sans chemin.", {"nom": NOM, "script": S("code Python complet"),
      "remplace": {"type": "boolean", "description": "true pour reecrire entierement une construction deja livree sous ce nom, a la demande du joueur"}}, ["nom", "script"]),
    (modifier, "Remplace des passages du script d'une construction puis la relance. A preferer a construire pour une correction.",
     {"nom": NOM, "remplacements": {"type": "array", "minItems": 1, "items": {"type": "object", "required": ["ancien", "nouveau"], "properties": {
         "ancien": S("texte exact, present une seule fois"), "nouveau": S("texte de remplacement")}}}}, ["nom", "remplacements"]),
    (lire_script, "Relit le script d'une construction.", {"nom": NOM}, ["nom"]),
    (voir, "Rend des images d'une construction de l'atelier (nom), d'un schematic du joueur (fichier) ou d'une capture du monde (terrain). Vues : " + VIEWS + ".",
     {"nom": NOM, "fichier": S("chemin donne par l'outil fichiers"), "terrain": S("nom d'une capture"), "vues": {"type": "array", "items": {"type": "string"}}, "zone": ZONE}, []),
    (comparer, "Compare la version actuelle a la derniere version livree ; zone = endroit ou les changements etaient demandes.", {"nom": NOM, "zone": ZONE}, ["nom"]),
    (chercher_blocs, "Cherche les vrais identifiants de blocs, avec leurs proprietes. Ex. : copper stairs.",
     {"mots": S("mots anglais separes par des espaces"), "version": S("version de Minecraft, 1.21.11 par defaut")}, ["mots"]),
    (couleurs, "Blocs les plus proches d'une couleur (#hex ou bloc) ; avec deux couleurs, un degrade de l'une a l'autre.",
     {"couleurs": {"type": "array", "items": {"type": "string"}, "minItems": 1}, "nombre": {"type": "integer", "minimum": 1, "maximum": 20},
      "familles": {"type": "array", "items": {"type": "string", "enum": list(blocks.FAMILIES)}}}, ["couleurs"]),
    (chercher_monde, "Cherche des blocs dans le monde autour du joueur et les regroupe par lieu, avec coordonnees. Sert a trouver ce dont il parle : "
                     "[\"cactus\"] pour sa farm a cactus, [\"*_bed\", \"crafting_table\"] pour sa base. Seuls les chunks charges sont visibles.",
     {"blocs": {"type": "array", "items": {"type": "string"}, "minItems": 1, "description": "identifiants anglais, * accepte"},
      "rayon": {"type": "integer", "minimum": 8, "maximum": 512}}, ["blocs"]),
    (capturer_monde, "Copie une zone du monde (coordonnees absolues, 1,2 million de blocs au plus) et la montre en images. A faire avant de construire a un endroit "
                     "precis : prendre 15 a 25 blocs de marge autour du futur batiment et une dizaine sous le sol. Reprendre le meme nom rafraichit la capture.",
     {"nom": S("nom court du lieu, ex. ferme_cactus"), "zone": ZONE}, ["nom", "zone"]),
    (versions, "Historique des versions livrees d'une construction ; * = celle affichee.", {"nom": NOM}, ["nom"]),
    (restaurer, "Remet une ancienne version d'une construction (sans numero : la precedente). Remplace l'hologramme ; rien n'est perdu.",
     {"nom": NOM, "version": {"type": "integer", "minimum": 1}}, ["nom"]),
    (fichiers, "Liste les constructions de l'atelier, les schematics du joueur et ses images ou modeles 3D.", {}, []),
    (hologrammes, "Liste ce qui est charge dans Litematica, ou se trouve chaque hologramme, et le contenu de la corbeille.", {}, []),
    (charger, "Charge un schematic du joueur dans Litematica et affiche son hologramme. Sans position : a l'endroit prevu, sinon devant le joueur. "
              "S'il est deja affiche, position ou rotation le deplace.",
     {"fichier": FICHIER, "position": {"type": "array", "items": {"type": "integer"}, "minItems": 3, "maxItems": 3, "description": "x, y, z du monde"},
      "rotation": {"type": "integer", "enum": [0, 90, 180, 270]}}, ["fichier"]),
    (decharger, "Retire des schematics et leurs hologrammes de Litematica. Les fichiers restent dans le dossier.",
     {"fichiers": FICHIERS, "tout": {"type": "boolean", "description": "true = tout decharger"}}, []),
    (supprimer, "Supprime des fichiers du dossier schematics, avec leurs hologrammes, si le joueur repond Oui au popup que le jeu lui montre. Tous les fichiers en un seul appel. Ils vont dans une corbeille d'ou recuperer les ressort. "
                "Seulement ceux que le joueur a designes.", {"fichiers": FICHIERS}, ["fichiers"]),
    (recuperer, "Annule une suppression : remet les fichiers en place. Sans numero, la derniere.", {"numero": {"type": "integer", "minimum": 1}}, []),
    (livrer, "Remet la construction terminee au joueur : le mod l'installe dans Litematica. Refuse s'il reste des erreurs.", {"nom": NOM}, ["nom"]),
]
BY_NAME = {f.__name__: f for f, *_ in TOOLS}


# --- protocole ---------------------------------------------------------------------
def call(params):
    fn = BY_NAME.get(params.get("name"))
    try:
        if not fn:
            raise Problem(f"Outil inconnu : {params.get('name')}")
        r = fn(**(params.get("arguments") or {}))
        return {"content": r if isinstance(r, list) else [{"type": "text", "text": r}], "isError": False}
    except (Problem, world.WorldError) as e:
        text = str(e)
    except (TypeError, ValueError, KeyError, OSError) as e:
        text = f"{type(e).__name__} : {e}"
    return {"content": [{"type": "text", "text": text}], "isError": True}


def handle(m):
    method, params = m.get("method"), m.get("params") or {}
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                "serverInfo": {"name": "litematica-studio", "version": "1.1.0"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [{"name": f.__name__, "description": d, "inputSchema": {"type": "object", "properties": p, "required": r, "additionalProperties": False}}
                          for f, d, p, r in TOOLS]}
    if method == "tools/call":
        return call(params)
    return None


def main():
    out, sys.stdout = sys.stdout.buffer, sys.stderr         # rien d'autre que le protocole sur la sortie
    for line in sys.stdin.buffer:
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if not isinstance(m, dict) or "id" not in m or "method" not in m:
            continue
        r = {"jsonrpc": "2.0", "id": m["id"]}
        try:
            v = handle(m)
            r.update({"result": v} if v is not None else {"error": {"code": -32601, "message": "Methode inconnue"}})
        except Exception as e:
            r["error"] = {"code": -32603, "message": f"{type(e).__name__} : {e}"}
        out.write(json.dumps(r).encode() + b"\n")
        out.flush()


if __name__ == "__main__":
    main()
