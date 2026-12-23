"""Adds Minecraft versions to litebuild/data/blocks.json, from the official files of Mojang.

    python update_blocks.py WORK_FOLDER 26.5 [more versions] [--java JAVA_EXE] [--like new_block=known_block ...]

For each version: downloads the server and the client in WORK_FOLDER, asks the server for its list of blocks, then
- records in which versions each block exists (fields "s" and "u" of blocks.json: first and last version, as positions in "versions");
- adds the new blocks: shape of the block they resemble, colors averaged from their textures.
A new block whose shape cannot be guessed stops the script: say what it resembles with --like. Two shapes only differ in the images and the checks
of the engine, the game always uses its own. Needs the Java that the version asks for. Read the printed list before committing.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import urllib.request
import zipfile
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/litematica/scripts"))
from litebuild.voxel import load_image  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "skills/litematica/scripts/litebuild/data/blocks.json"
MANIFEST = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
SUFFIXES = {"slab": "stone_brick_slab", "stairs": "stone_brick_stairs", "wall": "stone_brick_wall", "pillar": "quartz_pillar", "fence": "oak_fence",
            "fence_gate": "oak_fence_gate", "door": "oak_door", "trapdoor": "oak_trapdoor", "button": "oak_button", "pressure_plate": "oak_pressure_plate",
            "leaves": "oak_leaves", "log": "oak_log", "wood": "oak_wood", "sign": "oak_sign", "wall_sign": "oak_wall_sign", "carpet": "white_carpet"}


def get(url):
    return urllib.request.urlopen(url, timeout=120).read()


def download(info, kind, to):
    if not to.is_file():
        data = get(info[kind]["url"])
        if hashlib.sha1(data).hexdigest() != info[kind]["sha1"]:
            raise SystemExit(f"{kind} damaged, try again")
        to.write_bytes(data)
    return to


def registry(mc, work, java, manifest):
    """Blocks of a version with their properties, its data version, and its client."""
    folder = work / mc
    folder.mkdir(parents=True, exist_ok=True)
    info = json.loads(get(next(v["url"] for v in manifest if v["id"] == mc)))["downloads"]
    server, report = download(info, "server", folder / "server.jar"), folder / "generated/reports/blocks.json"
    if not report.is_file():
        subprocess.run([java, "-DbundlerMainClass=net.minecraft.data.Main", "-jar", server.name, "--reports"], cwd=folder, check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
    number = json.loads(zipfile.ZipFile(server).read("version.json"))["world_version"]
    return {k.removeprefix("minecraft:"): v for k, v in json.loads(report.read_text("utf-8")).items()}, number, lambda: download(info, "client", folder / "client.jar")


def textures(client, name):
    """Average colors [top, side] of a block and how much its side varies, through its first model."""
    z = zipfile.ZipFile(client)
    read = lambda kind, n: json.loads(z.read(f"assets/minecraft/{kind}/{n.removeprefix('minecraft:')}.json"))
    found = []

    def models(o):
        if isinstance(o, dict):
            if isinstance(o.get("model"), str):
                found.append(o["model"])
            for v in o.values():
                models(v)
        elif isinstance(o, list):
            for v in o:
                models(v)
    models(read("blockstates", name))
    used = {}
    model = found[0]
    while model:
        m = read("models", model)
        used = {**m.get("textures", {}), **used}
        model = m.get("parent") if not str(m.get("parent")).startswith("builtin") else None

    def pick(*keys):
        for k in keys:
            t = used.get(k)
            while isinstance(t, (str, dict)):
                t = t if isinstance(t, str) else t["sprite"]
                if not t.startswith("#"):
                    return t
                t = used.get(t[1:])
        raise SystemExit(f"{name}: no texture among {used}")

    def average(t):
        im = load_image(z.read(f"assets/minecraft/textures/{t.removeprefix('minecraft:')}.png"))
        px = [p for p in im.px[:im.w * im.w] if p[3] > 20]          # first frame of an animation, without the holes
        mean = [sum(p[i] for p in px) / len(px) for i in range(3)]
        noise = (sum(sum((p[i] - mean[i]) ** 2 for i in range(3)) for p in px) / len(px)) ** .5
        return [round(c) for c in mean], round(noise)
    side = average(pick("side", "all", "wall", "cross", "texture", "bottom", "particle"))
    return [average(pick("top", "end", "all", "side", "wall", "cross", "texture", "particle"))[0], side[0]], side[1]


def pattern(like, properties, patterns):
    """Shapes of the known block, for each state of the new one. A property only the new one has does not change the shape."""
    old, known = patterns[like["g"]], like.get("p", {})
    if len(old) == 1:
        return old
    if any(k not in properties or set(properties[k]) - set(v) for k, v in known.items()):
        return None
    out = []
    for values in product(*properties.values()):
        state, i = dict(zip(properties, values)), 0
        for k, v in known.items():
            i = i * len(v) + v.index(state[k])
        out.append(old[i])
    return out


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("work", type=Path)
    a.add_argument("versions", nargs="+")
    a.add_argument("--java", default="java")
    a.add_argument("--like", nargs="*", default=[])
    a = a.parse_args()
    likes = dict(x.split("=") for x in a.like)
    d = json.loads(DATA.read_text("utf-8"))
    blocks = d["blocks"]
    exists = {n: {k for k, e in blocks.items() if e.get("s", 0) <= i <= e.get("u", 999)} for i, (n, _) in enumerate(d["versions"])}
    numbers = dict(map(tuple, d["versions"]))
    manifest = json.loads(get(MANIFEST))["versions"]
    problems = []
    for mc in a.versions:
        reg, numbers[mc], client = registry(mc, a.work.resolve(), a.java, manifest)
        exists[mc] = set(reg)
        for name in sorted(reg.keys() - blocks.keys()):
            properties = {k: list(v) for k, v in reg[name].get("properties", {}).items()}
            like = likes.get(name) or next((v for k, v in sorted(SUFFIXES.items(), key=lambda t: -len(t[0])) if name.endswith("_" + k)), None)
            like = like or (None if properties else "stone_bricks")
            shapes = like and pattern(blocks[like], properties, d["patterns"])
            if not shapes:
                problems.append(f"{name}: {properties}")
                continue
            if shapes not in d["patterns"]:
                d["patterns"].append(shapes)
            e = {"t": blocks[like]["t"], "g": d["patterns"].index(shapes)}
            if properties:
                first = next(s for s in reg[name]["states"] if s.get("default"))["properties"]
                e["p"], e["d"] = properties, [v.index(first[k]) for k, v in properties.items()]
            e["c"], e["n"] = textures(client(), name)
            if blocks[like].get("a"):
                e["a"] = blocks[like]["a"]
            blocks[name] = e
            print(f"{mc}: {name}, shaped like {like}, colors {e['c']}")
        for name in reg.keys() & blocks.keys():
            for k, v in reg[name].get("properties", {}).items():
                if k not in blocks[name].get("p", {}) or set(v) - set(blocks[name]["p"][k]):
                    print(f"{mc}: {name} has other values of {k}, not taken into account: {', '.join(v)}")
    if problems:
        raise SystemExit("Nothing written. Say with --like what these look like:\n" + "\n".join(problems))
    order = sorted(numbers, key=numbers.get)
    for name, e in blocks.items():
        there = [i for i, v in enumerate(order) if name in exists[v]]
        e.pop("s", None), e.pop("u", None)
        if there != list(range(there[0], there[-1] + 1)):
            raise SystemExit(f"{name} comes and goes: {[order[i] for i in there]}")
        if there[0]:
            e["s"] = there[0]
        if there[-1] < len(order) - 1:
            e["u"] = there[-1]
    d["versions"], d["blocks"] = [[v, numbers[v]] for v in order], dict(sorted(blocks.items()))
    DATA.write_text(json.dumps(d, separators=(",", ":")), "utf-8", newline="\n")
    print("Versions with an exact registry:", ", ".join(order))


if __name__ == "__main__":
    main()
