"""THEORETICAL farm rates, in items per hour. Every function assumes loaded chunks and no loss.

They are ceilings or model averages, not measurements. Always give the assumptions with the number."""
import random

TICKS = 72000                       # game ticks per hour, at 20 TPS


def random_ticks(speed=3):
    """Random ticks received by a block in one hour (randomTickSpeed = 3 by default)."""
    return TICKS * speed / 4096


def growth(plants, tries=16, chance=1.0, speed=3):
    """Growths per hour. Sugar cane and cactus: tries=16. Bamboo: tries=1, chance=1/3. Dripstone over a cauldron (lava): tries=1, chance=15/256."""
    return plants * random_ticks(speed) * chance / tries


def cane(plants, shared=False, speed=3, hours=None, seed=1):
    """Sugar cane harvested at 3 blocks. shared=True: a single observer triggers every piston; random simulation."""
    if not shared or plants < 2:
        return growth(plants, speed=speed)
    hours = hours or max(80, min(3000, 24000 // plants))
    r = random.Random(seed)
    h, a, out = [1] * plants, [0] * plants, 0
    for _ in range(int(hours * random_ticks(speed) * plants)):
        i = r.randrange(plants)
        if h[i] < 3:
            a[i] += 1
            if a[i] == 16:
                a[i], h[i] = 0, h[i] + 1
                if h[i] == 3:
                    out += sum(h) - plants
                    a = [0 if k > 1 else v for k, v in zip(h, a)]
                    h = [1] * plants
    return out / hours


def hoppers(n=1):
    """Maximum transport of n independent hopper lines: one item every 8 ticks."""
    return n * TICKS / 8


def mobs(stay, cap=70, loot=1.0):
    """CEILING of a mob farm: at most `cap` mobs alive, each staying `stay` seconds between spawn and death.
    The real rate is lower: failed spawn attempts, other loaded mobs that fill the cap."""
    return cap * 3600 / stay * loot


def cycle(items, ticks):
    """Periodic machine: `items` every `ticks` game ticks."""
    return items * TICKS / ticks


def bottleneck(**steps):
    """bottleneck(growth=420, transport=9000) -> (rate, name of the limiting step)."""
    k = min(steps, key=steps.get)
    return steps[k], k
