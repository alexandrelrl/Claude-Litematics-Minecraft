# Designing a machine you do not know yet

Goal: any farm, circuit or duplication, including those nobody described to you. The examples are worked cases that show how far to go, not a catalog: when the request is not one of them, follow this method instead of bending an example.

A machine is right when it **ran** and you know **what limits it**. It is rarely right the first time. The machines of the examples were wrong once or more, and each time watching the game, not thinking harder, showed why.

**Time counts.** The player waits in front of the screen. In ClaudeCraft you have 10 minutes in all: a machine that works and is delivered at minute 5, then improved, beats a perfect one that never arrives. The steps below are an order, not a checklist to fill: when a step is obvious, take one line for it and go on. Think with trials, not on paper.

## 1. Understand: from the product back to the event
Write this chain before any block, one line each:
1. **Product**: which item, from which event (a mob dies and how, a block grows, an animal does something, a villager acts, a block breaks).
2. **Trigger of the event**: random tick, timer of an entity, spawn cycle, redstone, player.
3. **Conditions**: everything that must be true at that moment. Light, space, support, distance to the player, biome, dimension, time of day, difficulty, food, bed, line of sight, item held, age.
4. **Frequency** with its numbers: chance per tick, delay, cap. This gives the ceiling: number of sources x events per hour x items per event.
5. **What stops it**: cap reached, chest full, animal asleep, mob that stands still, despawning, tool worn out.

One line you cannot fill is the thing to search for. Do not design around it.

## 2. Search: mechanics first, tutorials second
- Ask the web for the missing line, not for "best X farm": "zombified piglin nether portal spawn chance", "villager share food conditions", "chicken baby hitbox height".
- Best source: the raw text of the wiki, `https://minecraft.wiki/w/PAGE?action=raw`. Two kinds of pages: the **mechanics** (the mob, the block, the item: sections Spawning, Behavior, Drops, History) and the **tutorials** (`Tutorial:...`). A summary drops the numbers: ask WebFetch for the exact figures, conditions and layers (`layered blueprint`, `Schematic`), not for a summary.
- Then the bug tracker (mojira) for what a version broke, and forums or technical creators for ideas and announced rates.
- Sort what you find: Java or Bedrock, which version, stated number or opinion. Pages that repeat "best farm 2025" without a number are worth nothing. Two sources that disagree: a trial decides.
- Read the History section: a design older than the last change of its mechanic is suspect.
- No plan written down is the normal case. Never ask the player to find one.

## 3. Choose the principle
List two or three ways to obtain the event, and for each: ceiling per hour, size, cost, what the player must bring or do. Keep the one with the best ceiling for what the player asked (rate, small, cheap, early in the game). Rate alone if they said nothing, within a size one person can build.

Then draw the machine as five functions, and give each one an answer: **source** (what makes the event), **conditions** (what keeps them true), **harvest** (what ends the event and frees the place), **transport** (to the chest without loss), **control** (clock, detection, on and off).

## 4. Test the doubt alone, first
Find the assumption on which everything rests and that you are least sure of. Build it alone, with a few blocks, and run `trial` on it: does the chick survive in this space, does the golem appear on this floor, does the dust power this block. Two minutes here save the whole machine. `minutes=0` with `steps` is enough for a yes or no.
When the doubt is a position or a size, put several copies side by side in one construction, one value each: one trial answers for all of them.

## 5. Build one module, then run it
- One module, the smallest that produces. Empty chests or barrels at the exit: `trial` counts only those.
- Give the time it needs: at least ten expected events. A mob farm shows its rate in 10 game minutes, an animal that grows takes 20 before the first item, villagers need days.
- `player`: natural spawning needs one, 24 to 128 blocks away; many mobs stand still when he is farther than 32 blocks, and despawn. Without a player, only what a loaded chunk does alone.
- Bring what the player will bring: `b.entity(...)` for animals and villagers, `b.container(...)` for tools and seeds.
- Use `steps` for the levers (`use ~x ~y ~z`), and `times` to follow a fast machine tick by tick.

## 6. When it fails: watch, do not guess
Follow the product along the chain of step 1 and find the **first** link that is missing. Ask the game, one question per link:

| Question | How |
|---|---|
| Does the event happen at all? | `execute as @e[type=...] run data get entity @s Pos`, several times |
| Where do they go, are they stuck, do they disappear? | the same every 100 ticks: always the same place, then nothing = despawned; outside = escaped |
| Is an animal or villager able to act? | `data get entity @s` with Age, Health, Inventory, Brain, HurtTime |
| Does the item exist but not arrive? | "items on the ground" at the end of the trial, and their position |
| Did the machine break itself? | "blocks different from the plan": a moving part may just be moving, a static one is destroyed |
| Is it the machine or my trial? | wrong time of day, no player, trial too short, control never switched on, entity created without something it needs |

Change **one** thing, the one the observation points at, and run again. If two corrections in a row change nothing, the explanation is wrong: go back to step 1 and question the line you took for granted. If the principle itself fails, take the second one from step 3.

## 7. Optimize: one bottleneck at a time
1. Compare measured and ceiling. Far below: something is lost, find it with step 6 before enlarging anything.
2. Name the bottleneck: source, conditions, harvest, transport or control. Proof: doubling it changes the rate, doubling the others does not.
3. Build two or three variants that differ by one value (size, delay, number, distance) and run them **together** in one `trial`.
4. Keep the best, name the next bottleneck, start again. Stop when a round gains less than about 10 %, when the ceiling of the mechanic is reached, or when the size stops being reasonable. Say which. A round that still gained 30 % is not the last one, unless the time is over: then say that more is possible, and how.
   A limit of **your circuit** is not the ceiling: a signal that dies after 15 blocks, a clock too slow or a hopper line that is full has a known answer (repeater, second line, second module). Search for it before giving up a dimension that pays.
5. Last run on the final version, longer, in 4 samples. A rate that falls from one sample to the next is a machine that clogs: it is not finished.

Compare with the rate announced by known designs. If yours is far below, look for what they do and you do not: that is a question for step 2.

## 8. Deliver what you know
Measured rate and conditions of the trial, bottleneck, what the player must bring and where they must stand, what was not tried. The trial world is empty: in a real world, caves and dark ground around take part of the mob cap, and other villages or beds disturb villagers. If trials are not enabled or were too long, say "designed, not tried".

## Two cases, as they happened
**Gold.** Chain: nuggets <- dead zombified piglin <- appears in a Nether portal <- random tick on a portal block, chance 1 in 1,000 in normal. Ceiling: about 0.05 per portal block per hour, so only the number of blocks counts: largest portals, side by side. First run: 10 nuggets/h, ten times too low. Watching positions every 100 ticks: the piglins appeared, never moved, then vanished. So the source was right and the harvest wrong. Mechanic searched: a mob farther than 32 blocks from a player stops walking and may despawn. Player moved closer, nothing else: 100/h. The bottleneck became the source again.

**Chicken.** Chain: meat <- adult dies <- chick grows 20 minutes <- egg thrown, 1 chance in 8. Known principle: lava above a half slab. Run: nothing, for hours. Watching: a chick existed for a few ticks, then no more. Its head was already in the lava at birth. One correction (hens moved away) changed nothing, so the principle was wrong, not the detail. Second principle: same height difference between chick and adult, but a solid block instead of lava; the adult suffocates. It worked at the first run.
