"""Trials in game: places a construction in a real vanilla server, on this PC only, lets time run and measures what happens.

The server belongs to the trial: empty world, thrown away at the next trial, reachable from this PC only. It has nothing to do with the player's world.
FOLDER/settings.json is written by the mod when the player accepts (/claude trials accept): {"java": path, "eula": true}.
"""
import collections
import hashlib
import json
import queue
import re
import shutil
import socket
import struct
import subprocess
import threading
import time
import urllib.request
import uuid
import zlib
from pathlib import Path

VERSION, PROTOCOL = "1.21.11", 774
MANIFEST = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
BUDGET = 200                    # real seconds for one trial, below the timeout of the tool
COMMANDS = {"attribute", "clone", "damage", "data", "difficulty", "effect", "enchant", "execute", "fill", "gamerule", "give", "item", "kill", "loot", "particle", "place", "raid",
            "random", "ride", "rotate", "scoreboard", "setblock", "spreadplayers", "summon", "tag", "team", "time", "tp", "use", "weather", "xp"}
STORES = {"chest", "barrel", "trapped_chest"}
FLUIDS = {"water", "lava"}
SEED = 19835                    # chunks x 4-5, z 4-5 are slime chunks: the first 32 x 32 blocks of the script
STARTING = threading.Lock()


class TrialError(Exception):
    pass


def settings(folder):
    try:
        s = json.loads((folder / "settings.json").read_text("utf-8"))
        if s.get("eula") is True and Path(s["java"]).is_file():
            return s
    except (OSError, ValueError, KeyError):
        pass
    raise TrialError("Trials in game are not enabled. Do not insist: deliver the machine as designed and not tried, and tell the player that "
                     "/claude trials lets you try machines in a private test server before delivering them.")


def fetch(folder):
    """The official server, checked with the hash given by Mojang."""
    jar = folder / f"server-{VERSION}.jar"
    if jar.is_file():
        return jar
    get = lambda u: urllib.request.urlopen(u, timeout=60).read()
    try:
        v = next(v for v in json.loads(get(MANIFEST))["versions"] if v["id"] == VERSION)
        s = json.loads(get(v["url"]))["downloads"]["server"]
        data = get(s["url"])
    except OSError as e:
        raise TrialError(f"The Minecraft server could not be downloaded from Mojang: {e}")
    if hashlib.sha1(data).hexdigest() != s["sha1"]:
        raise TrialError("The downloaded Minecraft server is damaged: try again.")
    tmp = jar.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(jar)
    return jar


def fingerprint(b):
    """Identifies what stands in the world: the same after a change of the sheet or of the name only."""
    text = repr((sorted((p, st.key) for p, st in b.solid()), sorted((p, nbt(t)) for p, t in b.tiles.items()), [nbt(e) for e in b.entities]))
    return hashlib.sha1(text.encode()).hexdigest()


def nbt(v):
    if isinstance(v, dict):
        return "{" + ",".join(f"{k if re.fullmatch('[A-Za-z0-9_]+', k) else json.dumps(k)}:{nbt(w)}" for k, w in v.items()) + "}"
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(map(nbt, v)) + "]"
    if isinstance(v, bool):
        return "1b" if v else "0b"
    if isinstance(v, str):
        return json.dumps(v)
    return str(v) + {"Byte": "b", "Short": "s", "Long": "L", "Float": "f", "Double": "d"}.get(type(v).__name__, "")


def varint(n):
    n, o = n & 0xFFFFFFFF, b""
    while True:
        b, n = n & 127, n >> 7
        o += bytes([b | (128 if n else 0)])
        if not n:
            return o


def unvarint(d, i=0):
    n = s = 0
    while True:
        b, i = d[i], i + 1
        n |= (b & 127) << s
        s += 7
        if not b & 128:
            return n, i


class Player:
    """Minimal network client: a player who stands still and can right-click a block."""
    def __init__(s, port, name="Tester"):
        text = lambda t: varint(len(t)) + t.encode()
        s.error, s.ready, s.limit, s.phase, s.lock, s.clicks = None, threading.Event(), -1, "login", threading.Lock(), 0
        s.sock = socket.create_connection(("127.0.0.1", port), 20)
        s.sock.settimeout(None)
        s.file = s.sock.makefile("rb")
        s.send(0, varint(PROTOCOL) + text("127.0.0.1") + struct.pack(">H", port) + varint(2))
        s.send(0, text(name) + uuid.uuid3(uuid.NAMESPACE_DNS, name).bytes)
        threading.Thread(target=s.listen, daemon=True).start()
        if not s.ready.wait(40):
            raise TrialError(f"The simulated player could not join: {s.phase}, {s.error}")

    def send(s, i, data=b""):
        p = varint(i) + data
        if s.limit >= 0:
            p = varint(len(p)) + zlib.compress(p) if len(p) >= s.limit else b"\0" + p
        with s.lock:
            s.sock.sendall(varint(len(p)) + p)

    def receive(s):
        n = shift = 0
        while True:
            c = s.file.read(1)
            if not c:
                raise EOFError("connection closed")
            n |= (c[0] & 127) << shift
            shift += 7
            if not c[0] & 128:
                break
        d = s.file.read(n)
        if s.limit >= 0:
            size, i = unvarint(d)
            d = zlib.decompress(d[i:]) if size else d[i:]
        i, o = unvarint(d)
        return i, d[o:]

    def listen(s):
        try:
            while True:
                i, r = s.receive()
                if s.phase == "login":
                    if i == 0:
                        raise EOFError(f"refused {r[:200]!r}")
                    if i == 3:
                        s.limit = unvarint(r)[0]
                    if i == 2:
                        s.send(3)
                        s.phase = "configuration"
                        s.send(0, b"\x05en_us\x0a" + varint(0) + b"\1\x7f" + varint(1) + b"\0\1" + varint(0))
                elif s.phase == "configuration":
                    if i == 2:
                        raise EOFError(f"refused {r[:200]!r}")
                    if i in (4, 5, 14):                     # keep alive, ping, known packs
                        s.send({4: 4, 5: 5, 14: 7}[i], r)
                    if i == 3:
                        s.send(3)
                        s.phase = "game"
                elif i == 43:                               # keep alive
                    s.send(27, r)
                elif i == 59:                               # ping
                    s.send(44, r)
                elif i == 11:                               # chunk batch finished
                    s.send(10, struct.pack(">f", 64.0))
                elif i == 70:                               # teleported
                    s.send(0, varint(unvarint(r)[0]))
                    if not s.ready.is_set():
                        s.send(43)
                        s.ready.set()
                elif i == 102 and struct.unpack(">f", r[:4])[0] <= 0:
                    s.send(11, varint(0))                   # respawn
                elif i == 32:
                    raise EOFError(f"kicked {r[:200]!r}")
        except Exception as e:
            s.error = repr(e)

    def use(s, x, y, z):
        s.clicks += 1
        pos = (x & 0x3FFFFFF) << 38 | (z & 0x3FFFFFF) << 12 | y & 0xFFF
        s.send(63, varint(0) + struct.pack(">Q", pos) + varint(1) + struct.pack(">fff", .5, .5, .5) + b"\0\0" + varint(s.clicks))


class Server:
    def __init__(s, folder, java, jar, slot, deadline, biome, distance):
        s.home, s.deadline, s.n, s.queue, s.player = folder / f"world{slot}", deadline, 0, queue.Queue(), None
        s.home.mkdir(parents=True, exist_ok=True)
        shutil.rmtree(s.home / "world", ignore_errors=True)           # the world of the previous trial
        with socket.socket() as k:
            k.bind(("127.0.0.1", 0))
            s.port = k.getsockname()[1]
        flat = json.dumps({"layers": [], "biome": biome}).replace(":", "\\:")
        (s.home / "eula.txt").write_text("eula=true\n")               # accepted by the player, see settings()
        (s.home / "server.properties").write_text("\n".join(f"{k}={v}" for k, v in {
            "server-ip": "127.0.0.1", "server-port": s.port, "online-mode": "false", "level-name": "world", "level-type": "minecraft\\:flat", "generator-settings": flat,
            "generate-structures": "false", "level-seed": SEED, "max-players": 2, "pause-when-empty-seconds": -1, "max-tick-time": -1, "view-distance": distance,
            "simulation-distance": distance, "difficulty": "normal", "spawn-protection": 0, "allow-flight": "true", "enable-query": "false", "enable-rcon": "false"}.items()) + "\n")
        utf8 = [f"-D{k}=UTF-8" for k in ("file.encoding", "stdout.encoding", "stdin.encoding")]
        s.process = subprocess.Popen([java, "-Xmx1G", f"-DbundlerRepoDir={folder}", *utf8, "-jar", str(jar), "--nogui"], cwd=s.home, stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        threading.Thread(target=s.follow, daemon=True).start()

    def follow(s):
        for line in s.process.stdout:
            s.queue.put(line.rstrip())
        s.queue.put(None)

    def close(s):
        if s.player:
            s.player.sock.close()
        try:
            s.process.stdin.write("stop\n")
            s.process.stdin.flush()
            s.process.wait(8)
        except (OSError, subprocess.TimeoutExpired):
            s.process.kill()

    def wait(s, pattern):
        out = []
        while True:
            try:
                line = s.queue.get(timeout=max(.01, s.deadline - time.time()))
            except queue.Empty:
                raise TimeoutError
            if line is None:
                raise TrialError("The test server stopped:\n" + "\n".join(out[-12:]))
            out.append(re.sub(r"^\[.*?\] \[.*?\]: ", "", line))
            if re.search(pattern, line):
                return out[:-1]

    def send(s, *commands):
        """Sends commands and returns the lines written until all of them are done."""
        s.n += 1
        s.process.stdin.write("\n".join([*commands, f"say END{s.n}#"]) + "\n")
        s.process.stdin.flush()
        return s.wait(f"END{s.n}#")

    def ticks(s, n):
        """Exactly n game ticks, as fast as the PC can."""
        while n > 0:
            k = min(n, 2400)
            s.process.stdin.write(f"tick sprint {k}\n")
            s.process.stdin.flush()
            s.wait(r"Sprint completed")
            n -= k


class Trial:
    def __init__(s, build, folder, slot=0, steps=(), minutes=20, samples=4, player=None, dimension="overworld", biome="plains", y=None, mode="creative"):
        s.b, s.folder, s.slot, s.steps, s.minutes, s.samples = build, folder, slot, steps, minutes, samples
        s.spot, s.dimension, s.biome, s.y, s.mode, s.out = player, dimension, biome, y, mode, []

    def at(s, p):
        return " ".join(str(a + b) for a, b in zip(p, s.o))

    def local(s, line):
        """World coordinates of an answer -> coordinates of the script."""
        f = lambda m: "[" + ", ".join(f"{float(v) - o:.2f}" for v, o in zip(m.groups(), s.o)) + "]"
        line = re.sub(r"\[(-?[\d.E-]+)d, (-?[\d.E-]+)d, (-?[\d.E-]+)d\]", f, line)
        g = lambda m: ", ".join(str(int(v) - o) for v, o in zip(m.groups(), s.o))
        return re.sub(r"(?<![\w.\[])(-?\d+), (-?\d+), (-?\d+)(?![\w.\]])", g, line).replace(" has the following entity data", "")

    def run(s):
        conf = settings(s.folder)
        start = time.time()
        with STARTING:                                                # the first start unpacks the libraries
            jar = fetch(s.folder)
            start = time.time()
            s.srv = Server(s.folder, conf["java"], jar, s.slot, start + BUDGET, "minecraft:" + s.biome.replace("minecraft:", ""), 8)
            try:
                s.srv.wait(r"Done \(")
            except BaseException as e:
                s.srv.close()
                raise TrialError("The test server did not start in time.") if isinstance(e, TimeoutError) else e
        try:
            s.prepare()
            s.play()
            s.measure()
        except TimeoutError:
            s.out.append(f"STOPPED: {BUDGET} real seconds are over. Ask for fewer minutes, fewer steps, or a smaller machine.")
        finally:
            s.srv.close()
        return "\n".join(s.out)[:14000]

    # --- placing ---------------------------------------------------------------------
    def prepare(s):
        lo, hi = s.b.bounds()
        base = {"overworld": -60, "the_nether": 130, "the_end": 4}[s.dimension]
        top = {"overworld": 316, "the_nether": 252, "the_end": 252}[s.dimension]
        y = s.y if s.y is not None else max(base - lo[1], min(top - hi[1], {"overworld": 110, "the_nether": 190, "the_end": 128}[s.dimension] - (lo[1] + hi[1]) // 2))
        if y + lo[1] < base or y + hi[1] > top:
            raise TrialError(f"With y={y}, the machine leaves the heights {base} to {top} of the test world.")
        s.o = (64 - lo[0], y, 64 - lo[2])
        s.srv.send("tick freeze", "gamerule advance_weather false", "gamerule spawn_wandering_traders false", "gamerule spawn_phantoms false", "time set 0")
        x1, z1 = hi[0] + s.o[0], hi[2] + s.o[2]
        if (x1 // 16 - 2) * (z1 // 16 - 2) > 250:
            raise TrialError("Machine too wide for a trial: try one module of it.")
        s.srv.send(f"execute in {s.dimension} run forceload add 48 48 {x1 + 16} {z1 + 16}")
        s.pre = f"execute in {s.dimension} positioned {s.o[0]}.0 {s.o[1]}.0 {s.o[2]}.0 run "      # with ".0": the game would add half a block to a whole number
        if s.spot:
            x, y, z = (float(v) + o for v, o in zip(s.spot, s.o))
            s.srv.player = Player(s.srv.port)
            s.srv.send(f"execute in {s.dimension} run fill {int(x // 1)} {int(y // 1) - 1} {int(z // 1)} {int(x // 1)} {int(y // 1) - 1} {int(z // 1)} glass keep",
                       f"gamemode {s.mode} Tester", f"execute in {s.dimension} run tp Tester {x} {y} {z}", "effect give Tester resistance infinite 4 true",
                       "effect give Tester saturation infinite 4 true", "attribute Tester block_interaction_range base set 64")
        s.solid = sorted(s.b.solid(), key=lambda t: (t[0][1], t[0]))
        def key(st):
            k = st.key if ":" in st.key else "minecraft:" + st.key
            return re.sub(r"^minecraft:chain\b", "minecraft:iron_chain", k)   # its name before 1.21.9
        block = lambda p, st, how: (f"{s.pre}setblock ~{p[0]} ~{p[1]} ~{p[2]} {key(st)}"
                                    + (nbt({k: v for k, v in s.b.tiles[p].items() if k != "id"}) if p in s.b.tiles else "") + how)
        # like a paste from Litematica: the states of the file, without updates; then the fluids, which must flow
        r = s.srv.send(*[block(p, st, " strict") for p, st in s.solid if st.name not in FLUIDS])
        r += s.srv.send(*[block(p, st, "") for p, st in s.solid if st.name in FLUIDS])
        for e in s.b.entities:
            data = {k: v for k, v in e.items() if k not in ("id", "Pos")}
            if e["id"].endswith("villager"):
                data.setdefault("CanPickUpLoot", 1)                   # true for a real villager, false for a summoned one
            x, y, z = e["Pos"]
            r += [l for l in s.srv.send(f"{s.pre}summon {e['id']} ~{x} ~{y} ~{z} {nbt(data)}") if "Summoned" not in l]
        bad = [l for l in r if not re.search(r"Changed the block|joined the game|Can't keep up|logged in|UUID of player", l)]
        if bad:
            s.out.append("Refused while placing: " + " | ".join(s.local(l)[:200] for l in bad[:6]))
        if s.b.mc != VERSION:
            s.out.append(f"This server is {VERSION} and the player is in {s.b.mc}: rules that changed in between are not seen here.")
        s.srv.ticks(40)
        s.out.append(f"Placed in {s.dimension}, script y=0 at Y {s.o[1]}, time 0 (morning)" + (f", player at {s.spot}." if s.spot else ", no player."))
        s.changed("2 seconds after placing")

    def changed(s, when):
        """Blocks that are no longer what the plan says, by name."""
        l = s.solid[:20000]
        r = s.srv.send(*[f"{s.pre}execute unless block ~{p[0]} ~{p[1]} ~{p[2]} {'iron_chain' if st.name == 'chain' else st.name} run say NO{i}#" for i, (p, st) in enumerate(l)])
        no = [l[int(m[1])] for t in r if (m := re.search(r"NO(\d+)#", t))]
        c = collections.Counter(st.name for _, st in no)
        s.out.append(f"Blocks different from the plan {when}: " + (f"{len(no)}: " + ", ".join(f"{n} {k}" for k, n in c.most_common(8)) + "; e.g. "
                     + ", ".join(f"{st.name} {p}" for p, st in no[:6]) if no else "none") + ".")

    # --- running ---------------------------------------------------------------------
    def order(s, c):
        c = c.strip().lstrip("/")
        name = c.split(" ", 1)[0]
        if "\n" in c or "\r" in c or name not in COMMANDS:
            raise TrialError(f"Command not available in a trial: {c[:80]!r}. Available: {', '.join(sorted(COMMANDS))}.")
        if name != "use":
            return s.srv.send(s.pre + c)
        m = re.fullmatch(r"use ~?(-?\d*) ~?(-?\d*) ~?(-?\d*)", c)
        if not m:
            raise TrialError('Write "use ~x ~y ~z" with whole numbers: the player right-clicks that block.')
        if not s.srv.player:
            raise TrialError('"use" needs a player: give player=[x, y, z].')
        s.srv.player.use(*(int(v or 0) + o for v, o in zip(m.groups(), s.o)))
        time.sleep(.15)
        return []

    def play(s):
        tick = room = 0
        for n, step in enumerate(s.steps, 1):
            for _ in range(max(1, min(400, int(step.get("times", 1))))):
                lines = [l for c in step.get("do", ()) for l in s.order(c)]
                lines = [s.local(l)[:300] for l in lines if not re.search(r"Can't keep up|Changed the block|Modified block data", l)]
                if lines and room < 7000:
                    text = f"step {n}, tick {tick}: " + " | ".join(lines)
                    s.out.append(text[:1500])
                    room += len(s.out[-1])
                s.srv.ticks(int(step.get("ticks", 1)))
                tick += int(step.get("ticks", 1))

    def contents(s, places):
        c = collections.Counter()
        for i in re.findall(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", "\n".join(s.srv.send(*[f"{s.pre}data get block ~{p[0]} ~{p[1]} ~{p[2]} Items" for p in places]))):
            a, q = re.search(r'id: "minecraft:(\w+)"', i), re.search(r"count: (\d+)", i)
            if a and q:
                c[a[1]] += int(q[1])
        return c

    def measure(s):
        stores = [p for p, st in s.solid if st.name in STORES and not (s.b.tiles.get(p) or {}).get("Items")]
        if s.minutes > 0:
            part = max(1, round(s.minutes * 1200 / s.samples))
            rows, done = [], 0
            empty = [f"{s.pre}data merge block ~{p[0]} ~{p[1]} ~{p[2]} {{Items:[]}}" for p in stores]
            s.srv.send(*empty)
            try:
                for _ in range(s.samples):
                    s.srv.ticks(part)
                    rows.append(s.contents(stores))
                    s.srv.send(*empty)                                # emptied at each sample, so that they never fill up
                    done += part
            finally:
                if rows:
                    hour = 72000 / part
                    s.out.append(f"{done / 1200:g} game minutes measured, {len(stores)} chests or barrels, items per hour in each sample:")
                    total = sum(rows, collections.Counter())
                    for k, n in total.most_common(12):
                        s.out.append(f"  {k}: " + ", ".join(str(round(r[k] * hour)) for r in rows) + f"  -> mean {n * 72000 / done:.0f}/h")
                    if not total:
                        s.out.append("  NOTHING arrived in the chests." if stores else "  no empty chest or barrel in the plan: nothing to count.")
        s.census()
        s.changed("at the end")

    def census(s):
        r = [s.local(l) for l in s.srv.send("execute as @e[type=!player,limit=400] run data get entity @s Pos")]
        by = collections.defaultdict(list)
        for l in r:
            if m := re.match(r"(.+?): (\[.*\])", l):
                by[m[1]].append(m[2])
        s.out.append("Entities at the end (items on the ground are named after the item): "
                     + ("; ".join(f"{len(v)} {k} at {', '.join(v[:3])}{'...' if len(v) > 3 else ''}" for k, v in sorted(by.items(), key=lambda t: -len(t[1]))[:14]) or "none") + ".")


def together(builds, folder, **args):
    """Several variants at the same time, each in its own server."""
    out = {}

    def one(i, name, b):
        try:
            out[name] = Trial(b, folder, i, **args).run()
        except (TrialError, OSError, KeyError, ValueError, TypeError) as e:
            out[name] = f"FAILED: {e}"
    threads = [threading.Thread(target=one, args=(i, n, b)) for i, (n, b) in enumerate(builds.items())]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return "\n\n".join(f"=== {n} ===\n{out[n]}" for n in builds)
