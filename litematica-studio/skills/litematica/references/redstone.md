# Redstone, farms and duplications

Java 1.21.11. What `save()` checks is **static**: connections, range, filters, supports, states at rest, scenarios. It sees neither ticks, nor short pulses, nor the order of updates, nor moving pistons, nor entities. "No known flaw" does not mean "it works".

## Method
1. Search for at least two Java designs dated for the version. Note the announced rate, the source, the size.
2. Exact plan not found as text (frequent: videos, pictures): ask the player for the author's `.litematic` and start from `Build.load`. Otherwise, announce it as a theory.
3. Compute the rate with `rates`, find the bottleneck, widen it, start again.
4. Declare the reactions with `b.expect`, read the orientations again with the `states` tool.
5. Deliver with the data sheet and a procedure to try it in creative.

## Meaning of `facing`
| Block | `facing` is |
|---|---|
| observer | the face that **watches**; the output is opposite |
| repeater, comparator | the **input** side; the output is opposite |
| piston, sticky_piston, dropper, dispenser | the front face |
| hopper | the side it **pushes** to (never `up`) |
| redstone_wall_torch, lever or button on a wall | opposite to the supporting block |

Dust and rails: do not give the connections nor `shape`, `save()` computes them. Giving them by hand freezes them.
Two neighboring chests stay single, unless `type="left"` and `type="right"`.

## Useful rules
- Dust loses 1 per block: 15 blocks at most, then a repeater.
- Dust powers a full block **weakly**: that activates a piston or a repeater, but not another dust. A repeater, a comparator, an observer and a torch (upwards) power it **strongly**.
- Glass, hoppers, pistons, observers, redstone blocks, glowstone and copper grates do not conduct. Slime blocks do.
- Quasi-connectivity: a piston, a dispenser or a dropper also activates when the space **above** it would be powered, but only if an update reaches it.
- Hopper: one item every 8 ticks, i.e. 9,000 per hour. Powered, it locks.
- A repeater powered from the side by another repeater locks.
- Staying within a single chunk, or keeping the neighbors loaded, avoids machines cut in half.

## Checks specific to redstone
```python
b.spec(kind="redstone")          # or "farm": circuit flaws block the delivery
b.expect("lever down", {(0, 1, 0): {"powered": True}}, on=[(5, 1, 0)], off=[(7, 1, 0)])
b.expect("an item arrives", {(0, 2, 0): {"items": [42, 1, 1, 1, 1]}}, off=[(0, 1, 0)])
```
`on` = powered or active. For a hopper, `on` therefore means **locked**. For a block whose content is unknown: `{pos: {"signal": 7}}`. For a toggle, give a list of steps: `[{button: {"powered": True}}, {button: {"powered": False}}]`. The model ignores delays: a clock has no stable state, so no scenario.

## Rates: `rates` module (items per hour, theoretical)
| Call | Use |
|---|---|
| `rates.growth(n)` | sugar cane or cactus, 16 random ticks per growth: 3.3 per plant |
| `rates.growth(n, tries=1, chance=1/3)` | bamboo |
| `rates.growth(n, tries=1, chance=15/256)` | lava from dripstone: 3.1 per cauldron |
| `rates.cane(n, shared=True)` | one observer for all the pistons: about 25 % less than one harvest per plant with 8 plants |
| `rates.hoppers(n)` | transport of n lines |
| `rates.mobs(stay, cap=70, loot=1)` | **ceiling**: `stay` = seconds between spawn and death |
| `rates.cycle(items, ticks)` | periodic machine |
| `rates.bottleneck(growth=..., transport=...)` | limiting step |

For a mob farm, the main lever is `stay`: killing or moving mobs away fast frees the cap.

## Data sheet of a farm
```python
b.farm(rate="210/h computed, 64 plants, loaded chunks", criterion="rate per block of area", bottleneck="growth", source="https://... or theory",
       compared=["shared observer: 160/h", "one observer per plant: 210/h"],
       conditions="player within 128 blocks, simulation distance 8", status="not confirmed in 1.21.11")
```

## Families: what to know before designing
| Family | Decisive points | Outside the litematic |
|---|---|---|
| Sugar cane, bamboo, cactus, crops | random ticks in any fully loaded chunk since 1.21.5 (a chunk loader is enough); zero-tick removed in 1.16; on a cactus in the open, a flower took the place of the first growth on about 8 % of the plants, a share that may rise over time; a block next to the growth space prevents it | nothing |
| Monsters | cap of 70 in single player; spawn between 24 and 128 blocks from the player; caves to light up | position of the player |
| Iron | villagers, beds, fear of a zombie | villagers, named zombie |
| Gold (piglins) | Nether portals; less experience since 1.21.5 | portals to light |
| Raids | Raid Omen and bottles since 1.21: discard the old farms | village, bottles |
| Guardians, wither skeletons | only in their structure | monument, fortress |
| Slimes | slime chunk below Y 40, or swamp | seed of the world |
| Endermen | End island, remote platform | endermite or another bait |
| Villagers | workstations, restock twice a day | villagers |
| Lava | source, dripstone, cauldron | nothing |

The mod reads neither the biome, nor the structures, nor the seed: ask, or write the condition in the data sheet.

## Duplications
`b.spec(kind="duplication")` and `b.farm(source=..., status=...)` are required.
Most servers forbid them. Status in 1.21.11, from a search made in December 2026: to be checked again.
| Item | Status |
|---|---|
| TNT, carpets, rails | not confirmed; a 2025 ticket reported them broken on a snapshot. A TNT duplicator rebuilt from a text produced nothing when tried |
| Sand and gravity blocks (End portal) | likely, not confirmed |
| String | probably fixed since 1.21.2 |
| Tridents | no source found |

These machines depend on the order of updates: the static check proves nothing for them. Always start from an author's file, never from a description.

## Measured on a 1.21.11 server
Trials of December 2026, official server, no player, growth sometimes accelerated.
| Machine | Result |
|---|---|
| Circuit model | 500 random circuits at rest, then 250 where a lever is flipped (dust, repeaters, comparators, torches, levers, lamps): no difference with the game. They contain no pistons, hoppers, observers or rails |
| Sorter below | 2 × 64 of each item: everything sorted, except one item that stays in the output hopper; dirt goes to the chest |
| Cactus growth | matches `rates.growth` |
| Sugar cane, 8 plants, shared observer | 18.6/h measured, 19.9 computed |
| Cactus checkerboard | 0.8/h per plant, 0.4 per hopper: three quarters of the growth are lost, probably destroyed by falling back on the cacti |
| Cactus rows: plants at x = 0, 2, 5, 7, fences at 1 and 6, five rows of hoppers | 2.3/h per plant, but 0.15 per hopper |
| Same rows, full block instead of the fence | 1.8/h per plant |
| Lava from dripstone, 576 cauldrons | filling matches 3.1/h per cauldron |
| Clock with two hoppers, 64 items | period of about 960 ticks |

Lesson: a computed rate does not count the losses at collection. For these two layouts, multiply `rates.growth` by 0.25 (checkerboard) or 0.7 (rows). "Optimal" depends on the criterion: the rows win per plant and lose per hopper.

## Module: cactus checkerboard
Tried in game: 35/h for 41 plants and 81 hoppers, i.e. 0.43/h per hopper. It is the best per hopper of the five layouts tried, not necessarily the best possible. One fence is enough for four plants. A margin of one block of hoppers around it gives 49/h, for 121 hoppers.
```python
b = Build("Cactus checkerboard", mc="1.21.11")
b.spec(kind="farm")
N = 9
PLANTS = [(x, z) for x in range(N) for z in range(N) if (x + z) % 2 == 0]
beside = lambda x, z: [(x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)]
FENCES = {(x, z) for x in range(-1, N + 1) for z in range(-1, N + 1) if z % 2 == 0 and (x - 1 - z) % 4 == 0}
for p in PLANTS:                                       # edges: every plant touches at least one fence
    if not any(q in FENCES for q in beside(*p)):
        FENCES.add(next(q for q in beside(*p) if 0 <= q[0] < N and 0 <= q[1] < N))
for x, z in PLANTS:
    b.set(x, 1, z, "sand")
    b.set(x, 2, z, "cactus")
for x, z in FENCES:
    b.set(x, 3, z, "oak_fence")
for x in range(N):
    for z in range(N):
        b.set(x, 0, z, "hopper", facing="west" if x or z == N - 1 else "south")
b.set(-1, 0, N - 1, "chest", facing="west")
b.farm(rate="35/h for 41 plants", criterion="rate per hopper", bottleneck="items lost before the hoppers", source="theory, measured on a 1.21.11 server",
       compared=["checkerboard: 0.43/h per hopper", "rows: 0.15/h per hopper, but 2.3/h per plant"], conditions="loaded chunk", status="tried on a 1.21.11 server")
b.save()
```

## Module: item sorter, by slice
Tried in game: locked at 41 items, open at 42. The items must arrive from upstream, through one more hopper to the east: items dropped in a pile right above a filter only half get through. Repeats every block along x. In survival, the player puts 41 items to sort and 4 renamed items in the middle hopper. For an item that stacks to 16 (pearl, egg, snowball), put 10 of them and not 41.
```python
b = Build("Sorter", mc="1.21.11")
b.spec(kind="redstone")
ITEMS = ["cactus", "sugar_cane", "iron_ingot"]
W = len(ITEMS)
b.fill(0, -1, 0, W - 1, -1, 4, "smooth_stone")
for x, item in enumerate(ITEMS):
    b.set(x, 3, 0, "hopper", facing="west")                                   # arrival line
    b.container(x, 2, 0, "hopper", [(item, 41)] + [("stick", 1)] * 4, facing="north")   # filter
    b.set(x, 2, -1, "smooth_stone")
    b.set(x, 1, 0, "hopper", facing="down", enabled=False)                    # output, locked at rest
    b.set(x, 0, 0, "barrel", facing="up")
    b.set(x, 2, 1, "comparator", facing="north", powered=True)
    for y, z in ((1, 1), (1, 2), (1, 3), (0, 4), (0, 2)):
        b.set(x, y, z, "smooth_stone")
    for y, z in ((2, 2), (2, 3), (1, 4)):
        b.set(x, y, z, "redstone_wire")
    b.set(x, 0, 3, "repeater", facing="south")
    b.set(x, 0, 1, "redstone_wall_torch", facing="north")
    b.expect(f"{item} arrives", {(x, 2, 0): {"items": [42, 1, 1, 1, 1]}}, off=[(x, 1, 0)])
b.set(-1, 3, 0, "chest", facing="west")
b.save()
```
