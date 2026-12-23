# Redstone, farms and duplications

Java 1.21.11. What `save()` checks is **static**: connections, range, filters, supports, states at rest, scenarios. It sees neither ticks, nor short pulses, nor the order of updates, nor moving pistons, nor entities. "No known flaw" does not mean "it works".

This guide holds the facts: orientations, rules, rates, statuses. How to design a machine, find why it fails and optimize it is in the `method` guide: read it first.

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
| Monsters | cap of 70 in single player; spawn between 24 and 128 blocks from the player; caves to light up; see `mob_farm.py` | position of the player |
| Iron | 3 villagers who have slept and see a zombie, one golem per 30 s at best; ceiling about 480/h per cell; see `iron_farm.py` | villagers, named adult zombie |
| Gold (piglins) | Nether portals; less experience since 1.21.5; 0.05 piglin/h per portal block in normal; farther than 32 blocks from the player they stand still, then despawn; see `gold_farm.py` | portals to light, position of the player |
| Raids | Raid Omen and bottles since 1.21: discard the old farms | village, bottles |
| Guardians, wither skeletons | only in their structure | monument, fortress |
| Slimes | slime chunk below Y 40, or swamp | seed of the world |
| Endermen | End island, remote platform | endermite or another bait |
| Villagers | workstations, restock twice a day | villagers |
| Lava | source, dripstone, cauldron | nothing |
| Chicken | under lava, a chick burns at birth; use a block above a slab, the adults suffocate; see `chicken_farm.py` | hens |
| Honey | bees leave through any opening, even above a comparator; see `honey_farm.py` | bees |
| Farmer villager | he throws his surplus to a villager he sees; see `crop_farm.py` | two villagers |
| Everything else | the `catalog` guide lists about 110 farms, their needs and their wiki page | |
| Wither rose, skeleton horse | no working Java design in the latest versions, according to the wiki: say so instead of designing one | |

The mod reads neither the biome, nor the structures, nor the seed: ask for the biome, the coordinates of the structure or the seed before designing a farm that depends on them (slimes, witches, guardians, wither skeletons, raids), or write the condition in the data sheet.

## Duplications
`b.spec(kind="duplication")` and `b.farm(source=..., status=...)` are required.
Most servers forbid them. Status in 1.21.11, from a search made in December 2026: to be checked again.
| Item | Status |
|---|---|
| TNT | works, measured: `tnt_duper.py` |
| Carpets, rails of all four kinds | work, measured: `item_duper.py` |
| Sand and gravity blocks (End portal) | the mechanism works (seen in game), no complete machine yet |
| String | fixed in 24w33a, so since 1.21.2 (MC-59471) |
| Tridents | no source found |

These machines depend on the order of updates: the static check proves nothing for them. Understand the mechanism, build from it, then compare with the shapes below, which ran in game.

**Pushed blocks (TNT, carpets, rails).** The piston first lists the blocks to move, then moves them one by one. A block of the list that breaks or lights in between still arrives: it is duplicated. The trigger is a coral fan (dead, so without water): the slime that holds it moves first, the fan breaks and updates its neighbors.
- Piston in (0, 1, 0) facing east. Positions of the slime / the fan / the duplicated block, at rest:
  - TNT: slime (1, 1, 0) (1, 0, 0) / wall fan (1, 1, 1) / TNT (1, 0, 1), powered from (0, 0, 1).
  - Carpet: slime (1, 1, 0) (1, 2, 0) / wall fan (1, 1, 1) / carpet (1, 2, 1). Taller: one more slime and one more carpet; the other side works too, up to 12 blocks moved.
  - Rail: slime (1, 1, 0) (2, 1, 0) (1, 1, 1) (2, 1, 1) / fan standing on (2, 2, 0) / rail (2, 2, 1).
- The TNT must be powered without having been updated, and no longer be powered when it arrives, forward and back. Dust that merely changes direction does not update what it points at: divert it with a target block moved by a second piston.
- No floor below the TNT, not even the block that holds the dust: it lands there and destroys the machine.
- Slime tears off glass and stone that touch it: glazed terracotta or obsidian around it.
- Of 2,800 small shapes tried with TNT, one in five works: if a variant fails, change the position of the fan before giving up.

**Falling blocks (sand, gravel, concrete powder).** A falling block that touches an End portal in the very tick when it lands is copied to the End and also lands. Seen in game for sand landing on a fence next to the portal, shifted by 0.1 block towards it, after a fall of 2.5, 6, 7, 10 or 12 blocks measured from the bottom of the landing space; on a full block, almost never. The machine that lifts the sand back and shifts it has not been designed yet: say so.

## Measured on a 1.21.11 server
Trials of December 2026, official server, empty world, no player unless stated, growth sometimes accelerated. The complete farms are in the examples: use one when it is what the player asks for, otherwise read the closest to see how it solves the same function.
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
| `creeper_farm.py`: gunpowder only, player 28 below | 5 floors: 650/h; 8 floors: 1,174/h (2 runs); 12 floors: 1,612/h (one run of 15 minutes) |
| `slime_farm.py`: 2 x 2 slime chunks below Y 40 | 4 floors: 2,700/h; 8 floors: 3,900 to 4,200/h (one run of 10 minutes) |
| `villager_breeder.py`: 6 farmers, 17 x 17 field | about 18 babies/h; 13 x 13 with 4 farmers: 12/h |
| `mob_farm.py`: 5 dark floors, water flush, 26-block drop, player simulated | 6,204 and 6,338 items/h; 2 floors: 1,700 to 2,100/h |
| `iron_farm.py`: 3 villagers, zombie behind a shutter | 343, 371 and 393 ingots/h, three runs of 4 days |
| `plant_farm.py`, bamboo, 8 plants | about 140/h, i.e. the computed growth |
| `plant_farm.py`, pumpkins, 8 stems | 34/h with a fruit on two sides, 15/h on one side |
| `wool_farm.py` | 40 to 47/h per sheep |
| `chicken_farm.py`, 20 hens | 6 to 15 raw chickens/h, 10 on average |
| `honey_farm.py`, one hive | 18 honeycombs/h, 8 days |
| `gold_farm.py`, 8 portals of 21 x 21, player simulated | 40 to 150 nuggets/h, 100 on average |
| `crop_farm.py`, one farmer | 350 to 430 carrots/h from day 4 |
| `tnt_duper.py` | 1 lit TNT per cycle of 36 ticks, machine intact after 55 |
| `item_duper.py` | 21,600 carpets/h, 3,000 rails/h over 20 minutes |

What made the largest differences in these trials:
- **Spawn farms: the area sets the rate** as long as the cap is not full. Add floors or modules before touching the clock. A redstone signal only climbs 15 blocks in such a tower: stack modules, each with its own clock.
- **A faster flush can give less**: while water covers a floor, nothing spawns there.
- **Keeping only creepers**: a closed trapdoor in the upper half leaves 1.81 blocks. A creeper (1.7) spawns there, not a zombie, skeleton or witch (1.95 and more), nor an enderman. Corridors 2 wide stop spiders. Only about one spawn attempt in five picks a creeper.
- **Slimes**: the farm must sit on slime chunks (ask for the seed) and below Y 40. The player waits about 30 blocks above the roof. A lit campfire kills them and leaves the items.
- **Villagers**: beds under a ceiling 2 high and raised above the floor are unreachable, so no baby at all. Sink the beds one block. Babies pass a gap 1 high, adults do not. Food can be the bottleneck: enlarge the field with the number of farmers.
- **A summoned mob proves the kill and the collection, never the rate**: only natural spawning measures a rate. In `trial`, the first 32 x 32 blocks of the script are slime chunks.

Mistakes made during these trials: an observer that watches the space where a piston head arrives loops forever; a villager does not claim a bed in a room 2 blocks high; glass blocks the view of the zombie; golems spawn on any solid roof nearby, and get caught when they spawn against a wall, but never spawn on glass; a baby zombie slips through a one-block opening.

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
