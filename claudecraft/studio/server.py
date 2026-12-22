"""MCP server (stdio, no dependency): gives Claude the Litematica Studio tools from inside Minecraft.

Usage: python -I -B server.py WORKSHOP_FOLDER LITEMATICS_FOLDER IMAGES_FOLDER
The mod reads WORKSHOP/delivery.json once Claude's answer is complete.
"""
import base64
import json
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "scripts")]
import trial as trials  # noqa: E402
from litebuild import Build, audit, blocks, redstone, render, world  # noqa: E402

WORKSHOP, LITEMATICS, IMAGES = (Path(p).resolve() for p in sys.argv[1:4])
CAPTURES, BRIDGE = WORKSHOP / "_captures", WORKSHOP.parent / "bridge.json"
TIMEOUT = 180
START, LIMIT = time.monotonic(), 600      # a request about a machine is cut at LIMIT seconds by the mod
machine = False                         # whether this request is about a machine
GUIDES = {"api": "references/api.md", "method": "references/method.md", "redstone": "references/redstone.md", "composition": "references/composition.md", "styles": "references/styles.md",
          "organic": "references/organic.md", "pixelart-3d": "references/pixelart-3d.md",
          "example-house": "examples/medieval_house.py", "example-tower": "examples/cyberpunk_tower.py", "example-dragon": "examples/dragon_island.py",
          "example-mob-farm": "examples/mob_farm.py", "example-iron-farm": "examples/iron_farm.py", "example-plant-farm": "examples/plant_farm.py",
          "example-wool-farm": "examples/wool_farm.py", "example-chicken-farm": "examples/chicken_farm.py", "example-honey-farm": "examples/honey_farm.py",
          "example-gold-farm": "examples/gold_farm.py", "example-crop-farm": "examples/crop_farm.py",
          "example-tnt-duper": "examples/tnt_duper.py", "example-item-duper": "examples/item_duper.py"}
VIEWS = "iso-SE iso-SW iso-NW iso-NE night-SE night-SW night-NW night-NE south north east west top, or y=12 for a section plan"


class Problem(Exception):
    pass


# --- progress popup of the mod ---------------------------------------------------
progress = {}


def tell(**values):
    """What the popup of the mod shows about the machine in progress."""
    progress.update(values)
    tmp = WORKSHOP / "progress.tmp"
    try:
        tmp.write_text(json.dumps(progress, ensure_ascii=False), "utf-8")
        tmp.replace(WORKSHOP / "progress.json")
    except OSError:
        pass                                                          # being read by the game: the next one will pass


def built(d):
    rep = json.loads((d / "report.json").read_text("utf-8"))
    copy = WORKSHOP / "progress.copy"                                 # the mod draws it while Claude goes on
    try:
        shutil.copyfile(d / "plan.litematic", copy)
        copy.replace(WORKSHOP / "progress.litematic")
    except OSError:
        pass                                                          # being read by the game: the next one will pass
    tell(name=rep.get("name") or d.name, size=rep["size"], blocks=rep["blocks"], version=progress.get("version", 0) + 1)


def measured(text, steps):
    """Best rate among the trials. A trial with summoned mobs says nothing about the rate."""
    if any("summon" in c for s in steps for c in s.get("do", ())):
        return
    for part in text.split("\n\n==="):
        rates = [(int(n), item) for item, n in re.findall(r"^  (\w+): .*-> mean (\d+)/h", part, re.M)]
        if rates and max(rates)[0] > progress.get("rate", 0):
            n, item = max(rates)
            tell(rate=n, item=item.replace("_", " "), first=progress.get("first", n))


# --- workshop ------------------------------------------------------------------
def slug(name):
    s = unicodedata.normalize("NFD", str(name)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")[:40] or "construction"


def folder(name):
    d = WORKSHOP / slug(name)
    if not (d / "build.py").is_file():
        known = [p.parent.name for p in WORKSHOP.glob("*/build.py")]
        raise Problem(f'No construction "{name}". Existing: {", ".join(known) or "none"}.')
    return d


def index(d):
    """History of the delivered versions. Only the mod writes it."""
    try:
        return json.loads((d / "versions" / "index.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {"current": 0, "versions": []}


def record(d, n=None):
    i = index(d)
    n = n or i["current"]
    for v in i["versions"]:
        if v["n"] == n:
            return v
    raise Problem(f"Version {n} not found. Existing: {[v['n'] for v in i['versions']] or 'none'}.")


def place(b, corner):
    """Puts a file that was read back (brought to 0,0,0) into the coordinates of its script."""
    return b.move(*corner) if any(corner) else b


def latest(d):
    p = d / "report.json"
    if not p.exists() or not (d / "plan.litematic").exists():
        raise Problem("The last attempt at this construction failed: fix it first.")
    return place(Build.load(d / "plan.litematic"), json.loads(p.read_text("utf-8"))["min"])


def picture(path):
    return {"type": "image", "mimeType": "image/png", "data": base64.b64encode(Path(path).read_bytes()).decode()}


def run(d):
    out = d / "plan.litematic"
    site = d / "plan_site.png"
    for f in ("report.json", "plan.litematic", site.name):
        if (d / f).exists():
            (d / f).unlink()
    try:
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "runner.py"), str(d / "build.py"), str(out), str(LITEMATICS), str(IMAGES), str(CAPTURES)],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=TIMEOUT, cwd=str(d))
    except subprocess.TimeoutExpired:
        raise Problem(f"Script stopped after {TIMEOUT} s: endless loop, or construction too big.")
    text = r.stdout.decode("utf-8", "replace")
    text = "\n".join(l for l in text.splitlines() if not l.startswith("Files:"))[-9000:]
    if r.returncode or not (d / "report.json").exists():
        raise Problem(text or f"The script stopped (code {r.returncode}).")
    built(d)
    return [{"type": "text", "text": text}, picture(render.preview_path(out))] + ([picture(site)] if site.exists() else [])


# --- tools -----------------------------------------------------------------------
def guide(guide):
    if guide not in GUIDES:
        raise Problem("Guides: " + ", ".join(GUIDES))
    text = (HERE / GUIDES[guide]).read_text("utf-8")
    if guide.startswith("example"):
        keep = [l for l in text.splitlines() if not re.match(r"import sys|from pathlib|sys\.path|OUT = ", l)]
        text = "\n".join(keep).replace("b.save(OUT)", "b.save()")
    else:
        text = ("(Here, the lb.py commands are replaced by the tools build, view, compare, search_blocks, colors and files. "
                "b.save() is written without a path.)\n\n") + text
    return text


def build(name, script, replace=False):
    d = WORKSHOP / slug(name)
    if index(d)["versions"] and not replace:
        raise Problem(f'"{name}" already exists and has been delivered. For a different construction, choose another name. '
                      "If the player really wants this one redone, call again with replace=true: the old one will stay in the history.")
    d.mkdir(parents=True, exist_ok=True)
    (d / "build.py").write_text(script, "utf-8")
    return run(d)


def edit(name, edits):
    d = folder(name)
    code = (d / "build.py").read_text("utf-8")
    for i, r in enumerate(edits, 1):
        n = code.count(r["old"]) if r["old"] else 0
        if n != 1:
            raise Problem(f"Edit {i}: text found {n} times, it must be there exactly once. Nothing was changed. "
                          "The script may have changed (return to a version, edit by hand): read_script shows it.")
        code = code.replace(r["old"], r["new"])
    (d / "build.py").write_text(code, "utf-8")
    return run(d)


def read_script(name):
    return (folder(name) / "build.py").read_text("utf-8")


def capture(name):
    p = CAPTURES / f"{slug(name)}.json"
    if not p.is_file():
        raise Problem(f"Capture not found: {name}. Existing: {', '.join(q.stem for q in CAPTURES.glob('*.json')) or 'none'}.")
    return p


def source(name=None, file=None, terrain=None):
    if terrain:
        return world.load(capture(terrain)), "World coordinates."
    if file:
        p = (LITEMATICS / file).resolve()
        if LITEMATICS not in p.parents or not p.is_file():
            raise Problem(f"Litematic not found: {file}. The files tool lists them.")
        return Build.load(p), "Coordinates brought to 0,0,0 at the lowest corner."
    if not name:
        raise Problem("Give name, file or terrain.")
    return latest(folder(name)), "Coordinates of the script."


def crop(b, zone):
    c = Build(b.name, b.mc)
    c.blocks = {p: s for p, s in b.blocks.items() if all(zone[i] <= p[i] <= zone[i + 3] for i in range(3))}
    if not any(True for _ in c.solid()):
        raise Problem(f"No block in this zone. Limits of the file: {b.bounds()}.")
    return c


def view(name=None, file=None, terrain=None, views=None, zone=None):
    b, axes = source(name, file, terrain)
    if not b.blocks:
        raise Problem("Nothing to show: empty zone.")
    info = world.describe(b) if terrain else audit.text(audit.audit(b), b)
    if b.unknown and not terrain:
        info += "\n Unknown blocks: " + ", ".join(b.unknown)
    if zone:
        b = crop(b, zone)
    for v in views or ():
        if not re.fullmatch(r"(iso|night)-(SE|SW|NW|NE)|south|north|east|west|top|y=-?\d+", v):
            raise Problem(f"Unknown view: {v}. Views: {VIEWS}.")
    WORKSHOP.mkdir(parents=True, exist_ok=True)
    png = WORKSHOP / "view.png"
    render.sheet(b, png, views or None)
    return [{"type": "text", "text": f"{info}\n({axes})"}, picture(png)]


def states(name=None, file=None, terrain=None, zone=None):
    b, axes = source(name, file, terrain)
    return f"({axes})\n" + redstone.listing(b, zone)


def compare(name, zone=None):
    d = folder(name)
    if not index(d)["versions"]:
        raise Problem("This construction has not been delivered yet: nothing to compare.")
    f = record(d)
    u, v = place(Build.load(d / "versions" / f"v{f['n']}.litematic"), f["min"]), latest(d)
    ch, bad = audit.diff(u, v, zone)
    o = [", ".join(f"{sum(1 for x in ch.values() if x == k)} {k}" for k in ("added", "removed", "changed"))]
    if ch:
        o.append(f"changed area: {[min(p[i] for p in ch) for i in range(3)]} -> {[max(p[i] for p in ch) for i in range(3)]}")
    if u.size() != v.size():
        o.append(f"size {u.size()} -> {v.size()}")
    if zone:
        o.append(f"OUTSIDE THE ZONE: {len(bad)} blocks, e.g. {bad[:5]}" if bad else "Nothing changed outside the requested zone.")
    return "\n".join(o)


def search_blocks(words, version=blocks.DEFAULT_MC):
    words = str(words).lower().split()
    l = [n for n in blocks.BLOCKS if blocks.available(n, version) and all(w in n for w in words)]
    if not l:
        return "None. Close: " + ", ".join(blocks.suggest("_".join(words), version))
    rows = []
    for n in l[:60]:
        props = " ".join(f"{k}={'|'.join(v) if len(v) < 7 else v[0] + '..' + v[-1]}" for k, v in blocks.BLOCKS[n].get("p", {}).items() if k != "waterlogged")
        rows.append(f"{n}  {props}".rstrip())
    return "\n".join(rows + [f"{len(l)} blocks in {version}"])


def colors(colors, count=6, families=None):
    if len(colors) == 2:
        return " -> ".join(blocks.ramp(colors[0], colors[1], count, families))
    return "\n".join(f"{c}: " + ", ".join(blocks.nearest(blocks.color_of(c), count, families)) for c in colors)


def clock():
    """Time since the request started: this server starts with it."""
    s = int(time.monotonic() - START)
    return f"{s // 60}:{s % 60:02d}"


def left():
    return LIMIT - (time.monotonic() - START)


def timed(name, content):
    """Reminds Claude of the time in the answers of the tools, once the request is about a machine."""
    global machine
    machine = machine or name == "trial" or "Redstone, farms and duplications" in str(content[0])[:600] or "# Designing a machine" in str(content[0])[:600] or any(c.get("type") == "text" and "Redstone and farms: static check only" in c["text"] for c in content)
    if not machine or name == "deliver":
        return content
    late = (" LATE: deliver the best version you have NOW, without another change." if left() < 150
            else " Last round: deliver what works, then stop." if left() < 210
            else " Once a version that works is delivered, use the time until 7:30 to raise its rate." if left() < 420 else "")
    return content + [{"type": "text", "text": f"[Clock: {clock()} of {LIMIT // 60}:00, then the request is cut and the last version delivered, or shown with preview, is kept.{late}]"}]


def trial(names, minutes=20, samples=4, player=None, steps=(), dimension="overworld", biome="plains", y=None, mode="creative"):
    builds = {slug(n): latest(folder(n)) for n in names[:3]}
    args = dict(minutes=min(max(0, minutes), 1200), samples=min(max(1, samples), 12), player=player, steps=steps, dimension=dimension, biome=biome, y=y, mode=mode,
                budget=min(trials.BUDGET, left() - 60))
    if args["budget"] < 25:
        raise Problem("Not enough time left for a trial: deliver the best version now.")
    text = trials.together(builds, WORKSHOP.parent / "trials", **args)
    measured(text, steps)
    for n in builds:                                                  # what deliver() says about the machine depends on it
        if f"=== {n} ===\nFAILED" not in text:
            with (WORKSHOP / n / "tried.txt").open("a", encoding="utf-8") as f:
                f.write(trials.fingerprint(builds[n]) + "\n")
    return text


def tried(b):
    """Whether these exact blocks ran in a trial, under this name or another (a test copy)."""
    mark = trials.fingerprint(b)
    return any(mark in f.read_text("utf-8").split() for f in WORKSHOP.glob("*/tried.txt"))


def holograms():
    r = world.ask(BRIDGE, "holograms")
    o = ["Loaded in Litematica:"]
    for l in r["loaded"]:
        spots = ", ".join(f"at {h['position']}" + (f" rotated by {h['rotation']}" if h["rotation"] else "") + ("" if h["visible"] else " (hidden)") for h in l["holograms"])
        o.append(f"  {l['file'] or l['name'] + ' (no file)'}: {spots or 'no hologram'}")
    if not r["loaded"]:
        o.append("  none")
    o.append("Trash:")
    o += [f"  {c['number']}: {', '.join(c['files'])}" for c in r["trash"]] or ["  empty"]
    return "\n".join(o)


def action(op, **args):
    r = world.ask(BRIDGE, op, **{k: v for k, v in args.items() if v is not None})
    o = f"{r['result']} {', '.join(r['files'])}"
    if "hologram" in r:
        o += f"; position {r['hologram']['position']}, rotation {r['hologram']['rotation']}"
    return o + (f"; number {r['number']} in the trash" if "number" in r else "")


def load(file, position=None, rotation=None):
    return action("load", file=file, position=position, rotation=rotation)


def unload(files=None, all=None):
    return action("unload", files=files, all=all)


def delete(files):
    return action("delete", files=files)


def recover(number=None):
    return action("recover", number=number)


def files():
    def names(root, exts):
        if not root.is_dir():
            return []
        l = [p for p in root.rglob("*") if p.suffix.lower() in exts and p.is_file()]
        return [p.relative_to(root).as_posix() for p in sorted(l, key=lambda p: -p.stat().st_mtime)[:60]]
    show = lambda l: "\n".join("  " + x for x in l) or "  none"
    return ("Constructions of the workshop (name):\n" + show([p.parent.name for p in WORKSHOP.glob("*/build.py")])
            + "\nLitematics of the player (Build.load, view):\n" + show(names(LITEMATICS, {".litematic"}))
            + "\nPictures and 3D models of the player (pixel_art, voxelize):\n" + show(names(IMAGES, {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".obj", ".stl", ".glb"})))


def search_world(blocks, radius=256):
    return world.search(BRIDGE, blocks, radius)


def capture_world(name, zone):
    p = CAPTURES / f"{slug(name)}.json"
    if p.exists():
        z, dim = world.header(p)
        here = world.ask(BRIDGE, "locate")["dimension"]
        if dim != here or any(max(zone[i], zone[i + 3]) < z[i] or min(zone[i], zone[i + 3]) > z[i + 3] for i in range(3)):
            raise Problem(f'"{slug(name)}" already refers to another place ({z}, {dim}), used by earlier constructions: choose another name.')
    b = world.capture(BRIDGE, zone, p)
    text = world.describe(b) + f'\nIn the script: t = b.site("{slug(name)}")'
    if not b.blocks:
        return text
    png = WORKSHOP / "view.png"
    render.sheet(b, png, ["iso-SE", "iso-NW", "top"])
    return [{"type": "text", "text": text}, picture(png)]


def versions(name):
    i = index(folder(name))
    return "\n".join(f"{'*' if v['n'] == i['current'] else ' '} {v['n']}: {v['request'] or v['origin']}"
                     + (f" ({'x'.join(map(str, v['size']))}, {v['blocks']} blocks)" if v.get("size") else "") for v in i["versions"]) or "Never delivered."


def restore(name, version=None):
    d = folder(name)
    i = index(d)
    if version is None:
        version = max((v["n"] for v in i["versions"] if v["n"] < i["current"]), default=None)
        if version is None:
            raise Problem("There is no older version.")
    f = record(d, version)
    v = d / "versions"
    script = v / f"v{version}.py"
    if script.exists():
        shutil.copy2(script, d / "build.py")
    else:
        (d / "build.py").write_text(f'b = Build.load("version-{version}")\n\nb.save()\n', "utf-8")
    shutil.copy2(v / f"v{version}.litematic", d / "plan.litematic")
    b = Build.load(d / "plan.litematic")
    (d / "report.json").write_text(json.dumps({"name": f["name"], "errors": [], "warnings": [], "size": list(b.size()), "blocks": sum(1 for _ in b.solid()),
                                               "min": f["min"], "mc": b.mc, "dimension": f.get("dimension")}, ensure_ascii=False), "utf-8")
    hand_over({"construction": d.name, "version": version})
    return f"Version {version} is back, script included. Nothing else to do, unless the player also wants a change: edit, then deliver."


def hand_over(o):
    tmp = WORKSHOP / "delivery.tmp"
    tmp.write_text(json.dumps(o, ensure_ascii=False), "utf-8")
    tmp.replace(WORKSHOP / "delivery.json")


def deliver(name):
    d = folder(name)
    b = latest(d)
    rep = json.loads((d / "report.json").read_text("utf-8"))
    if rep["errors"]:
        raise Problem("Delivery refused, errors remain:\n" + "\n".join(rep["errors"]))
    shutil.copy2(d / "plan.litematic", d / "delivery.litematic")       # frozen: a later attempt does not change what is delivered
    shutil.copy2(d / "build.py", d / "delivery.py")
    hand_over({"construction": d.name, "name": rep["name"], "size": rep["size"], "blocks": rep["blocks"], "min": rep["min"], "dimension": rep.get("dimension")})
    return ("Delivered. As soon as your answer is complete, the mod will show the hologram"
            + (" in place of the old one, kept in the history." if index(d)["versions"] else ".") + facts(b, rep))


def facts(b, rep):
    """What the answer must say about a machine."""
    note = ""
    if rep.get("sheet") or rep.get("to_prepare") or rep.get("mechanism"):
        note = ("\nThis exact version ran in a trial: give the measured rate." if tried(b) else "\nThis exact version never ran in a trial: say so.")
        note += ("\nTo tell the player, in short: rate and bottleneck, place and position to stand at, items to put in the filters, "
                "entities to bring, starting state of the controls, and what has not been tried in game. Sheet: "
                + json.dumps({**rep.get("sheet", {}), **rep.get("to_prepare", {})}, ensure_ascii=False))
    return note


def preview(name=None, file=None):
    if file:
        world.ask(BRIDGE, "preview", file=file)
        return "The player sees it in 3D in the chat menu."
    if not name:
        raise Problem("Give name or file.")
    d = folder(name)
    b = latest(d)
    rep = json.loads((d / "report.json").read_text("utf-8"))
    if rep["errors"]:
        raise Problem("Preview refused, errors remain:\n" + "\n".join(rep["errors"]))
    shutil.copy2(d / "plan.litematic", d / "preview.litematic")
    shutil.copy2(d / "build.py", d / "preview.py")
    world.ask(BRIDGE, "preview", construction=d.name, name=rep["name"], size=rep["size"], blocks=rep["blocks"], min=rep["min"],
              **({"dimension": rep["dimension"]} if rep.get("dimension") else {}))
    return ("The player sees it in 3D in the chat menu, with a button that creates the hologram. If they must approve it first, do not call deliver." + facts(b, rep))


S = lambda d: {"type": "string", "description": d}
ZONE = {"type": "array", "items": {"type": "integer"}, "minItems": 6, "maxItems": 6, "description": "x0, y0, z0, x1, y1, z1"}
FILE = S("path given by the files tool")
FILES = {"type": "array", "items": FILE, "minItems": 1}
NAME = S("short, stable name of the construction, e.g. inn")
TOOLS = [
    (guide, "Reads a Litematica Studio guide. Do it before the first construction: api, then composition and styles (building), "
            "organic (creature, tree, terrain), pixelart-3d, or method then redstone (circuit, farm, duplication). The example-...-farm and example-...-duper are worked cases.", {"guide": {"type": "string", "enum": list(GUIDES)}}, ["guide"]),
    (build, "Saves and runs a complete litebuild Python script, then returns the audit and a sheet of images to examine. "
            "The script ends with b.save(), without a path.", {"name": NAME, "script": S("complete Python code"),
      "replace": {"type": "boolean", "description": "true to rewrite entirely a construction already delivered under this name, at the player's request"}}, ["name", "script"]),
    (edit, "Replaces passages of a construction's script, then runs it again. Prefer it to build for a correction.",
     {"name": NAME, "edits": {"type": "array", "minItems": 1, "items": {"type": "object", "required": ["old", "new"], "properties": {
         "old": S("exact text, present only once"), "new": S("replacement text")}}}}, ["name", "edits"]),
    (read_script, "Reads the script of a construction.", {"name": NAME}, ["name"]),
    (view, "Renders images of a construction of the workshop (name), of a litematic of the player (file) or of a world capture (terrain). Views: " + VIEWS + ".",
     {"name": NAME, "file": S("path given by the files tool"), "terrain": S("name of a capture"), "views": {"type": "array", "items": {"type": "string"}}, "zone": ZONE}, []),
    (states, "Lists the exact states (facing, delay, mode, contents, entities) of the orientable blocks, layer by layer. Read it for any circuit: the image does "
             "not show every orientation.", {"name": NAME, "file": S("path given by the files tool"), "terrain": S("name of a capture"), "zone": ZONE}, []),
    (trial, "Runs constructions of the workshop in a real Minecraft server (private, empty void world, thrown away) and reports what happened: items per hour in the "
            "empty chests and barrels, items on the ground, entities and where they are, blocks that broke or moved. This is how a farm or a circuit is proven, and how the "
            "cause of a failure is found. 20 game minutes take about 10 to 60 real seconds; 90 real seconds at most, start of the server included. The game is 1.21.11: game rules are in snake_case (advance_time), and selectors take no ~ (write execute positioned ~x ~y ~z if entity @e[dx=...,dy=...,dz=...]). Up to 3 variants run at the same time with the same settings, each alone in its own server: nothing is shared between them, not even the mob cap. The lowest corner of the script stands on the corner of a chunk, and its first 32 x 32 blocks are slime chunks (slimes need world Y below 40: give y).",
     {"names": {"type": "array", "items": NAME, "minItems": 1, "maxItems": 3},
      "minutes": {"type": "number", "description": "game minutes to measure after the steps (60 = one hour of play, 20 = one Minecraft day); 0 = steps only"},
      "samples": {"type": "integer", "description": "number of equal parts, to see whether the rate holds; 4 by default"},
      "player": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3, "description": "place of a simulated player who stands still, in coordinates of the "
                 "script. Without it, no player: natural spawning needs one."},
      "steps": {"type": "array", "description": "played in order before the measurement", "items": {"type": "object", "additionalProperties": False, "properties": {
          "do": {"type": "array", "items": {"type": "string"}, "description": "commands, ~x ~y ~z = coordinates of the script. E.g. \"use ~0 ~2 ~0\" (the player right-clicks: lever, "
                 "button), \"execute as @e[type=chicken] run data get entity @s Pos\", \"data get block ~1 ~0 ~0\", \"summon item ~.5 ~3 ~.5 {Item:{id:egg,count:16}}\""},
          "ticks": {"type": "integer", "minimum": 0, "description": "game ticks to wait afterwards"},
          "times": {"type": "integer", "minimum": 1, "description": "repeat the step, e.g. to follow a machine tick by tick"}}}},
      "dimension": {"type": "string", "enum": ["overworld", "the_nether", "the_end"]}, "biome": S("biome of the whole overworld, plains by default"),
      "y": {"type": "integer", "description": "world Y of the script's y=0, if the height matters"}, "mode": {"type": "string", "enum": ["creative", "survival"]}}, ["names"]),
    (preview, "Shows the player a 3D view they can turn, in the chat menu: a construction of the workshop (name), with a button to create it, "
              "or one of their litematics (file). Creates nothing. To look at a build yourself, use view.", {"name": NAME, "file": FILE}, []),
    (compare, "Compares the current version with the last delivered one; zone = where changes were requested.", {"name": NAME, "zone": ZONE}, ["name"]),
    (search_blocks, "Searches the real block identifiers, with their properties. E.g. copper stairs.",
     {"words": S("English words separated by spaces"), "version": S("Minecraft version, 1.21.11 by default")}, ["words"]),
    (colors, "Blocks closest to a color (#hex or block); with two colors, a gradient from one to the other.",
     {"colors": {"type": "array", "items": {"type": "string"}, "minItems": 1}, "count": {"type": "integer", "minimum": 1, "maximum": 20},
      "families": {"type": "array", "items": {"type": "string", "enum": list(blocks.FAMILIES)}}}, ["colors"]),
    (search_world, "Searches blocks in the world around the player and groups them by place, with coordinates. Used to find what they are talking about: "
                   "[\"cactus\"] for their cactus farm, [\"*_bed\", \"crafting_table\"] for their base. Only loaded chunks are visible.",
     {"blocks": {"type": "array", "items": {"type": "string"}, "minItems": 1, "description": "block identifiers, * accepted"},
      "radius": {"type": "integer", "minimum": 8, "maximum": 512}}, ["blocks"]),
    (capture_world, "Copies a zone of the world (absolute coordinates, 1.2 million blocks at most) and shows it in images. Do it before building at a precise "
                    "place: take a margin of 15 to 25 blocks around the future building and about ten below the ground. Using the same name again refreshes the capture.",
     {"name": S("short name of the place, e.g. cactus_farm"), "zone": ZONE}, ["name", "zone"]),
    (versions, "History of the delivered versions of a construction; * = the one shown.", {"name": NAME}, ["name"]),
    (restore, "Puts back an old version of a construction (without a number: the previous one). Replaces the hologram; nothing is lost.",
     {"name": NAME, "version": {"type": "integer", "minimum": 1}}, ["name"]),
    (files, "Lists the constructions of the workshop, the litematics of the player and their pictures or 3D models.", {}, []),
    (holograms, "Lists what is loaded in Litematica, where each hologram is, and the content of the trash.", {}, []),
    (load, "Loads a litematic of the player into Litematica and shows its hologram. Without a position: at its intended place, otherwise in front of the player. "
           "If it is already shown, position or rotation moves it.",
     {"file": FILE, "position": {"type": "array", "items": {"type": "integer"}, "minItems": 3, "maxItems": 3, "description": "x, y, z in the world"},
      "rotation": {"type": "integer", "enum": [0, 90, 180, 270]}}, ["file"]),
    (unload, "Removes litematics and their holograms from Litematica. The files stay in the folder.",
     {"files": FILES, "all": {"type": "boolean", "description": "true = unload everything"}}, []),
    (delete, "Deletes files from the litematics folder, with their holograms, if the player answers Yes to the popup the game shows them. All files in a single call. "
             "They go to a trash from which recover brings them back. Only the ones the player has pointed out.", {"files": FILES}, ["files"]),
    (recover, "Undoes a deletion: puts the files back. Without a number, the last one.", {"number": {"type": "integer", "minimum": 1}}, []),
    (deliver, "Hands the construction to the player: the mod installs it in Litematica when your answer is complete. Refused if errors remain. "
              "Can be called again with a better version: the last one counts.", {"name": NAME}, ["name"]),
]
BY_NAME = {f.__name__: f for f, *_ in TOOLS}


# --- protocol ----------------------------------------------------------------------
def call(params):
    fn = BY_NAME.get(params.get("name"))
    try:
        if not fn:
            raise Problem(f"Unknown tool: {params.get('name')}")
        r = fn(**(params.get("arguments") or {}))
        return {"content": timed(params["name"], r if isinstance(r, list) else [{"type": "text", "text": r}]), "isError": False}
    except (Problem, world.WorldError, trials.TrialError) as e:
        text = str(e)
    except (TypeError, ValueError, KeyError, OSError) as e:
        text = f"{type(e).__name__}: {e}"
    return {"content": [{"type": "text", "text": text}], "isError": True}


def handle(m):
    method, params = m.get("method"), m.get("params") or {}
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                "serverInfo": {"name": "litematica-studio", "version": "1.2.0"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [{"name": f.__name__, "description": d, "inputSchema": {"type": "object", "properties": p, "required": r, "additionalProperties": False}}
                          for f, d, p, r in TOOLS]}
    if method == "tools/call":
        return call(params)
    return None


def main():
    WORKSHOP.mkdir(parents=True, exist_ok=True)
    tell()
    out, sys.stdout = sys.stdout.buffer, sys.stderr         # nothing but the protocol on the output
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
            r.update({"result": v} if v is not None else {"error": {"code": -32601, "message": "Unknown method"}})
        except Exception as e:
            r["error"] = {"code": -32603, "message": f"{type(e).__name__}: {e}"}
        out.write(json.dumps(r).encode() + b"\n")
        out.flush()


if __name__ == "__main__":
    main()
