"""Runs a build script written by Claude, within limits.

Usage: python -I -B runner.py SCRIPT OUTPUT.litematic LITEMATICS_FOLDER IMAGES_FOLDER CAPTURES_FOLDER

The script only gets the litebuild engine and a few computing modules. Two barriers:
1. the syntax tree is checked before running (no internal attribute, no class, no outside import);
2. an audit hook refuses processes, network and files outside the intended folders.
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
from litebuild import audit, blocks, canvas, geometry, kit, rates, render, textures, voxel  # noqa: E402

MAX_BLOCKS = 3_000_000
BUILTINS = ("abs all any bool callable chr dict divmod enumerate filter float frozenset hash int isinstance iter len list map max min next "
            "ord pow print range repr reversed round set slice sorted str sum tuple zip True False None "
            "Exception ValueError KeyError IndexError TypeError ZeroDivisionError StopIteration").split()
FRAMES = ("gi_", "cr_", "ag_", "tb_", "f_", "co_", "func_")


class Refused(Exception):
    pass


# --- 1. code check -----------------------------------------------------------
def verify(tree):
    def bad(node, why):
        raise Refused(f"line {getattr(node, 'lineno', '?')}: {why}")

    for n in ast.walk(tree):
        if isinstance(n, (ast.ClassDef, ast.AsyncFunctionDef, ast.Await, ast.AsyncFor, ast.AsyncWith, ast.Global)):
            bad(n, "classes, async and global are not available here")
        if type(n).__name__ == "MatchClass":
            bad(n, "class patterns are not available in match")
        if isinstance(n, ast.Attribute) and (n.attr.startswith("_") or n.attr.startswith(FRAMES)):
            bad(n, f'internal attribute "{n.attr}" is forbidden')
        if isinstance(n, ast.Name) and n.id.startswith("__"):
            bad(n, f'internal name "{n.id}" is forbidden')
        if isinstance(n, ast.ImportFrom) and n.level:
            bad(n, "relative imports are forbidden")
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in n.names]
            for m in ([n.module] if isinstance(n, ast.ImportFrom) else names):
                if m not in MODULES:
                    bad(n, f'module "{m}" is not available. Allowed modules: {", ".join(sorted(MODULES))}')
            if any(a.startswith("_") for a in names):
                bad(n, "internal names are forbidden")
            if isinstance(n, ast.ImportFrom):
                for a in names:
                    if a != "*" and not hasattr(MODULES[n.module], a):
                        bad(n, f'"{a}" does not exist in {n.module}')


def facade(name, source, names):
    m = types.ModuleType("workshop:" + name)       # no namesake in sys.modules: "from x import y" never falls back on it
    for k in names:
        setattr(m, k, getattr(source, k))
    m.__all__ = list(names)
    return m


def public(mod):
    """Functions and classes written in this module, without the modules it imports."""
    return [k for k, v in vars(mod).items() if not k.startswith("_") and callable(v) and getattr(v, "__module__", "") == mod.__name__]


def inside(name, folder, what):
    root = Path(folder).resolve()
    p = (root / str(name)).resolve()
    if root != p and root not in p.parents:
        raise ValueError(f'{what}: "{name}" is outside the allowed folder.')
    if not p.is_file():
        raise ValueError(f'{what} not found: "{name}". The files tool lists them.')
    return p


# --- 2. barrier at run time ---------------------------------------------------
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
                raise PermissionError("Starting a program is forbidden.")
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
                raise PermissionError(f"Access to this file is forbidden: {path}")
        elif event in moving:
            if not all(norm(os.fsdecode(a)).startswith(wr) for a in args if isinstance(a, (str, bytes, os.PathLike))):
                raise PermissionError("Changing this file is forbidden.")
        elif event.startswith(blocked):
            raise PermissionError(f"Forbidden operation: {event}")
    sys.addaudithook(hook)


state = {"off": False, "convert": False}
MODULES = {}


def version(folder, n):
    """Record of a delivered version, written by the mod."""
    try:
        l = json.loads((folder / "versions" / "index.json").read_text("utf-8"))["versions"]
    except (OSError, ValueError, KeyError):
        l = []
    for v in l:
        if v["n"] == n:
            return v
    raise ValueError(f"Version {n} not found. Existing: {[v['n'] for v in l]}")


def main(script, out, litematics, images, captures):
    out = Path(out).resolve()
    source = Path(script).read_text("utf-8")
    Build = canvas.Build
    saved, builds = [], weakref.WeakSet()
    real_init, real_save, real_load, real_site = Build.__init__, Build.save, Build.load, Build.site

    def init(self, *a, **k):
        if len(a) > 1:
            a = (a[0], blocks.DEFAULT_MC, *a[2:])
        else:
            k["mc"] = blocks.DEFAULT_MC                 # the version being played, whatever the script says
        real_init(self, *a, **k)
        builds.add(self)

    def save(self, path=None, preview=True, materials=True, strict=True):
        """The path is ignored: the mod decides where the file goes."""
        rep = real_save(self, out)
        lo, _ = self.bounds()
        saved.append(self)
        out.with_name("report.json").write_text(json.dumps({
            "name": self.name, "errors": rep["errors"], "warnings": rep["warnings"], "size": list(self.size()),
            "blocks": rep["stats"]["blocks"], "min": list(lo), "mc": self.mc, "dimension": self.dimension, "sheet": self.sheet, "to_prepare": {k: v for k, v in (
                ("contents", sorted({i["id"].split(":")[-1] for t in self.tiles.values() for i in t.get("Items", ())})),
                ("entities", sorted({str(e.get("id")).split(":")[-1] for e in self.entities}))) if v},
            "mechanism": self.checks.get("kind") in ("redstone", "farm", "duplication")}, ensure_ascii=False, default=str), "utf-8")
        return rep

    Build.__init__, Build.save = init, save
    # save() reads its own file back: the only path allowed outside the litematics folder
    def load(name):
        '''"version-3": version 3 of this construction, in its original coordinates.'''
        if isinstance(name, str) and name.startswith("version-") and name[8:].isdigit():
            v = version(out.parent, int(name[8:]))
            b = real_load(out.parent / "versions" / f"v{v['n']}.litematic").move(*v["min"])
            b.name, b.dimension = v["name"], v.get("dimension")
            return b
        return real_load(out if name == out else inside(name, litematics, "Litematic"))

    Build.load = staticmethod(load)
    Build.site = lambda self, name: real_site(self, inside(f"{name}.json", captures, "Capture"))

    def with_file(fn):
        @functools.wraps(fn)
        def run(src, *a, **k):
            src = inside(src, images, "File")
            state["convert"] = fn is voxel.pixel_art        # a JPEG goes through the Windows converter
            try:
                return fn(src, *a, **k)
            finally:
                state["convert"] = False
        return run

    api = {k: getattr(litebuild, k) for k in ("AIR BlockError nearest ramp state suggest variant Build Sdf box capsule ellipsoid gradient layers "
                                              "mix noise rand sphere spline torus union").split()}
    api["kit"] = facade("litebuild.kit", kit, public(kit))
    api["pixel_art"], api["voxelize"] = with_file(voxel.pixel_art), with_file(voxel.voxelize)
    api["rates"] = facade("litebuild.rates", rates, public(rates))
    lb = types.ModuleType("workshop:litebuild")
    vars(lb).update(api)
    lb.__all__ = list(api)
    MODULES.update({
        "litebuild": lb, "litebuild.kit": api["kit"], "litebuild.rates": api["rates"],
        "math": facade("math", math, [k for k in dir(math) if not k.startswith("_")]),
        "random": facade("random", random, "Random choice choices gauss randint random sample seed shuffle triangular uniform".split()),
        "itertools": facade("itertools", itertools, [k for k in dir(itertools) if not k.startswith("_")]),
        "collections": facade("collections", collections, ["Counter", "defaultdict", "deque"]),
        "functools": facade("functools", functools, ["lru_cache", "partial", "reduce"]),
    })

    def importer(name, globals=None, locals=None, fromlist=(), level=0):
        if name not in MODULES or level:
            raise ImportError(f'module "{name}" is not available')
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
                sys.stdout.write(f"\nSTOPPED: more than {MAX_BLOCKS} blocks in memory. Hollow out the interiors or reduce the size.\n")
                sys.stdout.flush()
                os._exit(3)
    threading.Thread(target=watch, daemon=True).start()
    textures.pack(blocks.DEFAULT_MC)                    # opened now: the hook then refuses the files of the game
    install_hook([HERE, litematics, images, captures, sys.prefix, sys.base_prefix], [out.parent, tempfile.gettempdir()])
    try:
        exec(code, env)
        if not saved:
            mine = [v for k, v in env.items() if isinstance(v, Build) and v.blocks]
            if not mine:
                raise ValueError("The script built nothing: create b = Build(\"Name\") and end with b.save().")
            max(mine, key=lambda b: len(b.blocks)).save()
    finally:
        state["off"] = True
    return 0


if __name__ == "__main__":
    canvas._utf8()
    try:
        sys.exit(main(*sys.argv[1:6]))
    except Refused as e:
        print("REFUSED:", e)
        sys.exit(2)
    except SyntaxError as e:
        print(f"SYNTAX ERROR line {e.lineno}: {e.msg}")
        sys.exit(2)
    except Exception as e:
        rows = [f"  line {f.lineno} ({f.name})" for f in traceback.extract_tb(e.__traceback__) if f.filename == "build.py"]
        print(f"ERROR {type(e).__name__}: {e}")
        print("\n".join(rows[-6:]))
        sys.exit(2)
