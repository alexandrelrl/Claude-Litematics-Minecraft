"""Textures of the game installed on this PC, for the images. Nothing of Minecraft is copied into the plugin: without the game,
or for a block without a texture of its own (chest, bed, sign, water...), render.py keeps the plain color of blocks.json.

A tile is what a block looks like from one side: 16 x 16 texels of its model, seen straight on. Texels are None where the model has
nothing, otherwise (red, green, blue, alpha)."""
import json
import os
import re
import struct
import zipfile
import zlib
from pathlib import Path

from . import blocks as B
from .voxel import _png

AXIS = {"north": (0, 0, -1), "south": (0, 0, 1), "west": (-1, 0, 0), "east": (1, 0, 0), "up": (0, 1, 0), "down": (0, -1, 0)}
NAME = {v: k for k, v in AXIS.items()}
# position in the block (0 to 16) <-> position in the texture, for each side
TO_UV = {"up": lambda x, y, z: (x, z), "down": lambda x, y, z: (x, 16 - z), "south": lambda x, y, z: (x, 16 - y), "north": lambda x, y, z: (16 - x, 16 - y),
         "west": lambda x, y, z: (z, 16 - y), "east": lambda x, y, z: (16 - z, 16 - y)}
FROM_UV = {"up": lambda u, v: (u, 16, v), "down": lambda u, v: (u, 0, 16 - v), "south": lambda u, v: (u, 16 - v, 16), "north": lambda u, v: (16 - u, 16 - v, 0),
           "west": lambda u, v: (0, 16 - v, u), "east": lambda u, v: (16, 16 - v, 16 - u)}


def _number(v):
    return tuple(map(int, re.findall(r"\d+", v)[:3]))


def find(mc):
    """Client of this Minecraft version, otherwise of the closest one, or None. The mod gives the one being played."""
    given = os.environ.get("LITEMATICA_CLIENT")
    if given is not None:
        return Path(given) if given and Path(given).is_file() else None
    home, data = Path.home(), Path(os.environ.get("APPDATA") or Path.home() / "Library/Application Support")
    found = {}
    for root, pattern in ((data / ".minecraft/versions", "*/*.jar"), (data / "minecraft/versions", "*/*.jar"), (home / ".minecraft/versions", "*/*.jar"),
                          (data / "ModrinthApp/meta/versions", "*/*.jar"), (home / "curseforge/minecraft/Install/versions", "*/*.jar"),
                          (data / "PrismLauncher/libraries/com/mojang/minecraft", "*/*client.jar")):
        try:
            for p in root.glob(pattern):
                m = re.match(r"(1\.(?:2\d)(?:\.\d+)?|2\d\.\d+(?:\.\d+)?)(?![\d.])", p.parent.name)
                if m and p.stat().st_size > 5_000_000:
                    found.setdefault(m[1], p)
        except OSError:
            continue
    if not found:
        return None
    order = sorted(found, key=_number)
    return found[mc] if mc in found else found[next((v for v in order if _number(v) >= _number(mc)), order[-1])]


class Pack:
    def __init__(s, path):
        s.zip = zipfile.ZipFile(path)            # stays open: the scripts of the mod may not open files afterwards
        s.json, s.images, s.models, s.tiles, s.means = {}, {}, {}, {}, {}

    def _json(s, kind, name):
        k = f"assets/minecraft/{kind}/{name.split(':')[-1]}.json"
        if k not in s.json:
            try:
                s.json[k] = json.loads(s.zip.read(k))
            except (KeyError, ValueError):
                s.json[k] = {}
        return s.json[k]

    def _image(s, name):
        name = name.split(":")[-1]
        if name not in s.images:
            try:
                s.images[name] = _png(s.zip.read(f"assets/minecraft/textures/{name}.png"))
            except (KeyError, ValueError, IndexError, struct.error, zlib.error):
                s.images[name] = None
        return s.images[name]

    def _model(s, name):
        """(elements, textures) with the parents applied."""
        if name not in s.models:
            elements, used, m, n = None, {}, name, 0
            while m and n < 20:
                j = s._json("models", m)
                used = {**j.get("textures", {}), **used}
                elements = elements if elements is not None else j.get("elements")
                m, n = j.get("parent"), n + 1
            s.models[name] = (elements or [], used)
        return s.models[name]

    def _texture(s, used, key):
        t = "#" + key.lstrip("#")
        for _ in range(12):
            if isinstance(t, dict):
                t = t.get("sprite")
            if not isinstance(t, str):
                return None
            if not t.startswith("#"):
                return s._image(t)
            t = used.get(t[1:])
        return None

    def _parts(s, st):
        """Models of a state: [(name, x, y, uvlock)]."""
        j, out = s._json("blockstates", st.name), []
        ok = lambda c: all(st.props.get(k) in str(v).lower().split("|") for k, v in c.items())

        def when(c):
            if "OR" in c:
                return any(map(when, c["OR"]))
            return all(map(when, c["AND"])) if "AND" in c else ok(c)
        for k, v in j.get("variants", {}).items():
            if ok(dict(p.split("=") for p in k.split(",") if "=" in p)):
                out.append(v)
                break
        out += [p["apply"] for p in j.get("multipart", ()) if when(p.get("when", {}))]
        out = [v[0] if isinstance(v, list) else v for v in out]
        return [(v["model"], v.get("x", 0) // 90 % 4, v.get("y", 0) // 90 % 4, v.get("uvlock", False)) for v in out if "model" in v]

    def _tint(s, st, im):
        """Grass and leaves are gray in the game files: brings them to the color of blocks.json."""
        k = (st.name, id(im))
        if k not in s.means:
            px = [p for p in im.px[:im.w * im.w] if p[3] > 20] or [(1, 1, 1, 1)]
            s.means[k] = [B_ / max(1, sum(p[i] for p in px) / len(px)) for i, B_ in enumerate(st.color("up"))]
        return s.means[k]

    def tile(s, st, side):
        """256 texels, row by row from the top left corner as seen from outside; None if the game has no texture for this side."""
        k = (st, side)
        if k not in s.tiles:
            s.tiles[k] = None if st.name in B._FRONT or st.name == "redstone_wire" else s._bake(st, side)
        return s.tiles[k]

    def _bake(s, st, side):
        layers = []
        for name, rx, ry, lock in s._parts(st):
            elements, used = s._model(name)

            def back(p):                          # from the world to the model, around the center
                x, y, z = p
                for _ in range(ry):               # undoes a quarter turn north -> east
                    x, z = z, -x
                for _ in range(rx):               # undoes a quarter turn north -> down
                    y, z = -z, y
                return x, y, z
            face = NAME[back(AXIS[side])]
            points = None
            for e in elements:
                f = e.get("faces", {}).get(face)
                if not f or e.get("rotation", {}).get("angle"):
                    continue
                im = s._texture(used, f.get("texture", ""))
                if im is None:
                    continue
                if points is None:
                    points = []
                    for q in range(256):
                        p = FROM_UV[side](q % 16 + .5, q // 16 + .5)
                        points.append(tuple(c + 8 for c in back(tuple(c - 8 for c in p))))
                lo, hi = e["from"], e["to"]
                a, b = TO_UV[face](*lo), TO_UV[face](*hi)
                u0, u1, v0, v1 = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
                if u1 <= u0 or v1 <= v0:
                    continue
                t0, w0, t1, w1 = f.get("uv", (u0, v0, u1, v1))
                turn, tint = f.get("rotation", 0) // 90 % 4, s._tint(st, im) if "tintindex" in f else None
                n = next(i for i in range(3) if AXIS[face][i])
                layers.append(((hi if AXIS[face][n] > 0 else [-c for c in lo])[n], len(layers), points, face, u0, v0, u1, v1, t0, w0, t1, w1, turn, tint, im, lock))
        if not layers:
            return None
        out = [None] * 256
        for _, _, points, face, u0, v0, u1, v1, t0, w0, t1, w1, turn, tint, im, lock in sorted(layers, key=lambda l: l[:2]):
            m = im.w / 16
            for q, p in enumerate(points):
                u, v = TO_UV[face](*p)
                if not (u0 <= u <= u1 and v0 <= v <= v1):
                    continue
                if lock:
                    u, v = q % 16 + .5, q // 16 + .5
                else:
                    a, b = (u - u0) / (u1 - u0), (v - v0) / (v1 - v0)
                    for _ in range(turn):
                        a, b = b, 1 - a
                    u, v = t0 + a * (t1 - t0), w0 + b * (w1 - w0)
                c = im.px[min(im.h - 1, max(0, int(v * m))) * im.w + min(im.w - 1, max(0, int(u * m)))]
                if tint:
                    c = tuple(min(255, int(c[i] * tint[i])) for i in range(3)) + (c[3],)
                if c[3] > 250 or out[q] is None:
                    out[q] = c
                elif c[3] > 8:
                    o, k = out[q], c[3] / 255
                    out[q] = tuple(int(o[i] * (1 - k) + c[i] * k) for i in range(3)) + (max(o[3], c[3]),)
        return out

    def cross(s, st):
        """Picture of a plant made of two crossed planes, or None."""
        k = (st, "cross")
        if k not in s.tiles:
            s.tiles[k] = None
            for name, _, _, _ in s._parts(st):
                used = s._model(name)[1]
                im = s._texture(used, "cross") if "cross" in used else None
                if im:
                    f = im.w / 16
                    tint = s._tint(st, im) if any("tintindex" in g for e in s._model(name)[0] for g in e.get("faces", {}).values()) else (1, 1, 1)
                    px = [im.px[int((j + .5) * f) * im.w + int((i + .5) * f)] for j in range(16) for i in range(16)]
                    s.tiles[k] = [tuple(min(255, int(p[i] * tint[i])) for i in range(3)) + (p[3],) for p in px]
                    break
        return s.tiles[k]


_packs = {}


def pack(mc):
    """Textures for this version, or None. Called once before the scripts of the mod lose access to the files."""
    if mc not in _packs:
        try:
            p = find(mc)
            _packs[mc] = Pack(p) if p else None
        except (OSError, zipfile.BadZipFile):
            _packs[mc] = None
    return _packs[mc]
