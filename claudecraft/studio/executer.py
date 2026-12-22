"""Execute un script de construction ecrit par Claude, dans un cadre limite.

Usage : python -I -B executer.py SCRIPT SORTIE.litematic DOSSIER_SCHEMATICS DOSSIER_IMAGES DOSSIER_CAPTURES

Le script ne dispose que du moteur litebuild et de quelques modules de calcul. Deux barrieres :
1. l'arbre syntaxique est verifie avant execution (ni attribut interne, ni classe, ni import exterieur) ;
2. un audit hook refuse les processus, le reseau et les fichiers hors des dossiers prevus.
"""
import ast
import builtins
import collections
import functools
import itertools
import json
import math
import os
import random
import sys
import tempfile
import threading
import time
import traceback
import types
import weakref
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "scripts"))
import difflib  # noqa: E402,F401
import fnmatch  # noqa: E402,F401
import litebuild  # noqa: E402
from litebuild import audit, blocks, canvas, geometry, kit, render, voxel  # noqa: E402

MAX_BLOCKS = 3_000_000
BUILTINS = ("abs all any bool callable chr dict divmod enumerate filter float frozenset hash int isinstance iter len list map max min next "
            "ord pow print range repr reversed round set slice sorted str sum tuple zip True False None "
            "Exception ValueError KeyError IndexError TypeError ZeroDivisionError StopIteration").split()
FRAMES = ("gi_", "cr_", "ag_", "tb_", "f_", "co_", "func_")


class Refuse(Exception):
    pass


# --- 1. verification du code -------------------------------------------------
def verify(tree):
    def bad(node, why):
        raise Refuse(f"ligne {getattr(node, 'lineno', '?')} : {why}")

    for n in ast.walk(tree):
        if isinstance(n, (ast.ClassDef, ast.AsyncFunctionDef, ast.Await, ast.AsyncFor, ast.AsyncWith, ast.Global)):
            bad(n, "classes, async et global ne sont pas disponibles ici")
        if type(n).__name__ == "MatchClass":
            bad(n, "motif de classe non disponible dans match")
        if isinstance(n, ast.Attribute) and (n.attr.startswith("_") or n.attr.startswith(FRAMES)):
            bad(n, f"attribut interne « {n.attr} » interdit")
        if isinstance(n, ast.Name) and n.id.startswith("__"):
            bad(n, f"nom interne « {n.id} » interdit")
        if isinstance(n, ast.ImportFrom) and n.level:
            bad(n, "import relatif interdit")
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in n.names]
            for m in ([n.module] if isinstance(n, ast.ImportFrom) else names):
                if m not in MODULES:
                    bad(n, f"module « {m} » indisponible. Modules permis : {', '.join(sorted(MODULES))}")
            if any(a.startswith("_") for a in names):
                bad(n, "nom interne interdit")


def facade(name, source, names):
    m = types.ModuleType(name)
    for k in names:
        setattr(m, k, getattr(source, k))
    m.__all__ = list(names)
    return m


def public(mod):
    """Fonctions et classes ecrites dans ce module, sans les modules qu'il importe."""
    return [k for k, v in vars(mod).items() if not k.startswith("_") and callable(v) and getattr(v, "__module__", "") == mod.__name__]


def inside(name, folder, what):
    root = Path(folder).resolve()
    p = (root / str(name)).resolve()
    if root != p and root not in p.parents:
        raise ValueError(f"{what} : « {name} » est hors du dossier autorise.")
    if not p.is_file():
        raise ValueError(f"{what} introuvable : « {name} ». L'outil fichiers donne la liste.")
    return p


# --- 2. barriere a l'execution -----------------------------------------------
def install_hook(readable, writable):
    norm = lambda p: os.path.normcase(os.path.abspath(p))
    rd = tuple(norm(p) + os.sep for p in readable if p)
    wr = tuple(norm(p) + os.sep for p in writable if p)
    blocked = ("os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.startfile", "os.fork", "socket.", "ctypes.", "winreg.",
               "shutil.", "urllib.", "ftplib.", "http.", "smtplib.", "webbrowser.")
    moving = ("os.remove", "os.rename", "os.rmdir", "os.mkdir", "os.link", "os.symlink", "os.truncate", "os.chmod", "shutil.rmtree")

    def hook(event, args):
        if state["off"]:
            return
        if event == "subprocess.Popen" or event == "_winapi.CreateProcess":
            if not state["convert"]:
                raise PermissionError("Lancement de programme interdit.")
        elif event == "open":
            path, mode, flags = (tuple(args) + (None,) * 3)[:3]
            if isinstance(path, int) or path is None:
                return
            p = norm(os.fsdecode(path))
            if p == norm(os.devnull) or p.endswith("\\nul"):
                return
            write = (isinstance(mode, str) and any(c in mode for c in "wax+")) or \
                    (isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            if not p.startswith(wr if write else rd + wr):
                raise PermissionError(f"Acces au fichier interdit : {path}")
        elif event in moving:
            if not all(norm(os.fsdecode(a)).startswith(wr) for a in args if isinstance(a, (str, bytes, os.PathLike))):
                raise PermissionError("Modification de fichier interdite.")
        elif event.startswith(blocked):
            raise PermissionError(f"Operation interdite : {event}")
    sys.addaudithook(hook)


state = {"off": False, "convert": False}
MODULES = {}


def version(folder, n):
    """Fiche d'une version livree, ecrite par le mod."""
    try:
        l = json.loads((folder / "versions" / "index.json").read_text("utf-8"))["versions"]
    except (OSError, ValueError, KeyError):
        l = []
    for v in l:
        if v["n"] == n:
            return v
    raise ValueError(f"Version {n} introuvable. Existantes : {[v['n'] for v in l]}")


def main(script, out, schematics, images, captures):
    out = Path(out).resolve()
    source = Path(script).read_text("utf-8")
    Build = canvas.Build
    saved, builds = [], weakref.WeakSet()
    real_init, real_save, real_load, real_site = Build.__init__, Build.save, Build.load, Build.site

    def init(self, *a, **k):
        real_init(self, *a, **k)
        builds.add(self)

    def save(self, path=None, preview=True, materials=True, strict=True):
        """Le chemin est ignore : le mod choisit ou ranger le fichier."""
        rep = real_save(self, out)
        lo, _ = self.bounds()
        saved.append(self)
        out.with_name("rapport.json").write_text(json.dumps({
            "nom": self.name, "erreurs": rep["errors"], "alertes": rep["warnings"], "taille": list(self.size()),
            "blocs": rep["stats"]["blocs"], "min": list(lo), "mc": self.mc, "dimension": self.dimension}, ensure_ascii=False), "utf-8")
        return rep

    Build.__init__, Build.save = init, save
    # save() relit son propre fichier : seul chemin admis hors du dossier des schematics
    def load(name):
        """« version-3 » : version 3 de cette construction, dans son repere d'origine."""
        if isinstance(name, str) and name.startswith("version-") and name[8:].isdigit():
            v = version(out.parent, int(name[8:]))
            b = real_load(out.parent / "versions" / f"v{v['n']}.litematic").move(*v["min"])
            b.name, b.dimension = v["nom"], v.get("dimension")
            return b
        return real_load(out if name == out else inside(name, schematics, "Schematic"))

    Build.load = staticmethod(load)
    Build.site = lambda self, name: real_site(self, inside(f"{name}.json", captures, "Capture"))

    def with_file(fn):
        @functools.wraps(fn)
        def run(src, *a, **k):
            src = inside(src, images, "Fichier")
            state["convert"] = fn is voxel.pixel_art        # un JPEG passe par le convertisseur de Windows
            try:
                return fn(src, *a, **k)
            finally:
                state["convert"] = False
        return run

    api = {k: getattr(litebuild, k) for k in ("AIR BlockError nearest ramp state suggest variant Build Sdf box capsule ellipsoid gradient layers "
                                              "mix noise rand sphere spline torus union").split()}
    api["kit"] = facade("litebuild.kit", kit, public(kit))
    api["pixel_art"], api["voxelize"] = with_file(voxel.pixel_art), with_file(voxel.voxelize)
    lb = types.ModuleType("litebuild")
    vars(lb).update(api)
    lb.__all__ = list(api)
    MODULES.update({
        "litebuild": lb, "litebuild.kit": api["kit"],
        "math": facade("math", math, [k for k in dir(math) if not k.startswith("_")]),
        "random": facade("random", random, "Random choice choices gauss randint random sample seed shuffle triangular uniform".split()),
        "itertools": facade("itertools", itertools, [k for k in dir(itertools) if not k.startswith("_")]),
        "collections": facade("collections", collections, ["Counter", "defaultdict", "deque"]),
        "functools": facade("functools", functools, ["lru_cache", "partial", "reduce"]),
    })

    def importer(name, globals=None, locals=None, fromlist=(), level=0):
        if name not in MODULES or level:
            raise ImportError(f"module « {name} » indisponible")
        return MODULES[name] if fromlist or "." not in name else MODULES[name.split(".")[0]]

    tree = ast.parse(source, "build.py")
    verify(tree)
    code = compile(tree, "build.py", "exec")
    env = {"__builtins__": {**{k: getattr(builtins, k) for k in BUILTINS}, "__import__": importer}, "__name__": "build", **api,
           "math": MODULES["math"], "random": MODULES["random"]}

    def watch():
        while True:
            time.sleep(.5)
            try:
                n = sum(len(b.blocks) for b in list(builds))
            except RuntimeError:
                continue
            if n > MAX_BLOCKS:
                sys.stdout.write(f"\nARRET : plus de {MAX_BLOCKS} blocs en memoire. Creuser les interieurs ou reduire la taille.\n")
                sys.stdout.flush()
                os._exit(3)
    threading.Thread(target=watch, daemon=True).start()
    install_hook([HERE, schematics, images, captures, sys.prefix, sys.base_prefix], [out.parent, tempfile.gettempdir()])
    try:
        exec(code, env)
        if not saved:
            mine = [v for k, v in env.items() if isinstance(v, Build) and v.blocks]
            if not mine:
                raise ValueError("Le script n'a rien construit : creer b = Build(\"Nom\") et finir par b.save().")
            max(mine, key=lambda b: len(b.blocks)).save()
    finally:
        state["off"] = True
    return 0


if __name__ == "__main__":
    canvas._utf8()
    try:
        sys.exit(main(*sys.argv[1:6]))
    except Refuse as e:
        print("REFUSE :", e)
        sys.exit(2)
    except SyntaxError as e:
        print(f"ERREUR DE SYNTAXE ligne {e.lineno} : {e.msg}")
        sys.exit(2)
    except Exception as e:
        rows = [f"  ligne {f.lineno} ({f.name})" for f in traceback.extract_tb(e.__traceback__) if f.filename == "build.py"]
        print(f"ERREUR {type(e).__name__} : {e}")
        print("\n".join(rows[-6:]))
        sys.exit(2)
