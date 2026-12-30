# Locked doors

The three options that make doors need an item, and how they work in the settings window and the Archipelago (AP) world.

Tools: randomizer/item_doors.py, randomizer/story_exits.py, randomizer/zone_blockers.py, randomizer/area_locks.py, randomizer/tracker.py, randomizer/logic.py, randomizer/fill.py, randomizer/placed_items.py | See also: [progress-blockers.md](../randomizer/progress-blockers.md), [logic.md](../randomizer/logic.md), [archipelago.md](archipelago.md), [warp-shuffle.md](../randomizer/warp-shuffle.md)

How each door works in the game: [progress-blockers.md](../randomizer/progress-blockers.md), sections 2, 3 and 4.

## What each option does
All three are off by default. "Progression" = items the logic can need.

| Option | Items | Rules | What the player notices |
|---|---|---|---|
| `story_exit_items` | none added: the 5 Shards are in the pool (progression with or without it, for the last boss) | five story exits (2 on Doldogo, 2 on Kogoeria, 1 on Bahmud) need the story step **and** a Shard; the next story step needs it too | the story waits at five gates |
| `zone_blockers` | 2 new passes replace 2 common minerals | the 24 checks behind four side doors need the Doldogo or Village Pass; no story step does | side areas shut once their planet's chapter is over; the goal never needs a pass |
| `area_locks` | 2 new passes replace 2 common minerals | Dawn Bridge and Master's Cave need a pass; the story steps after 1.5.0 and 1.8.0 too | the first hour: only a few checks can be reached before the Bridge Pass |

None adds or removes a check or an area. The zone-blocker logic is stricter than the game: it always asks for the
pass, though the door is still open during the chapter. That is safe: nothing goes out of logic.

| Item | Opens |
|---|---|
| Doldogo Pass | Glow Moss Cave, the chief's house |
| Village Pass | the tavern, Kamtoga's house |
| Bridge Pass | Dawn Bridge |
| Cave Pass | Master's Cave |
| the Shards | the five exits of `story_exit_items` |

A warp to a spot beside a door skips its line: the line plays when you walk in from outside.

## The passes in the game
- **Item box pictures.** A box shows `item_pic/<the row's name>.tpl`, and the game has no such file for the five pass rows
  (54-56 area, 153-154 zone): the key-item tracker's cards are only in its own menu file. Each pass in a build takes over one
  Lost Memo picture file (`MEMO_024`-`027`; all 30 are the same picture), and that memo's row uses `MEMO_028`. A new file isn't
  possible ([code-patches.md](../game/code-patches.md)). The boxes show Bridge Pass red B, Doldogo Pass green D, Cave Pass purple C,
  Village Pass gold V (`tracker.box_pictures`).
- **At the bridge before 1.4.13 with the Bridge Pass held** Jeena says "We can't go this way yet" (talk 1323, event `alWaitB`,
  `area_locks.add_wait`; Shard gates use the same line, `need_message.STORY_TALK`).
  Not while Jeena sleeps (1.3.6 and 1.4.0): the line would never come up and Rallen couldn't move again (`need_message.awake`).
- **Received items open their doors** at once: each lock has a live event.
- **The Excavation Pass is retired.** The Excavation Site is not locked, and row 54 is as in the game. The name keeps its ID in
  `ids.json`; if a server command sends it, it gives an Orange Mineral, because a name the client doesn't know would hold up every
  item after it.

## The bridge rule
Haven Village's `initialize` runs `closeExit(2)` during story 1.2, 1.3 and 1.4, and only the talk at 1.4.13 (108) opens
Dawn Bridge. The area lock's own live event also waits in those sections. So the Bridge Pass alone does not open it:
`logic.GATES` has `("WII_MURA", 2): ("WII_HASI", "1.4.13")`. Without `area_locks` this changes nothing, since 1.4.13 is
reached with no items. Without the rule a pass the story waits for could be placed past the bridge, and the seed couldn't be finished.

Each area's own script was read at every step where a player can wait (the passes, five Shards, the axe). Dawn Bridge is
the only one that shuts off checks. The others found are ways out of boss arenas, Siren and the shark ride, which hold no
check that could be missed. Not covered: exits shut by other scripts (talks, quests).

## A whole game with all three
With all three options on, the game can be finished from a new game to the credits (one seed, infinite health, a level 100 team). Every door was seen
shut and open.

Not verified in the game: a whole game with another seed, or with two players. Evolve Minerals, fossils and the right child for a barrier were
given by command where the story asked for them.

## What goes with what
| Option | Needs | If it doesn't fit |
|---|---|---|
| `story_exit_items` | `gifts` (off: every Shard stays at its own gift, behind its own gate) | switched off |
| `zone_blockers` | `deposits` (room for the passes) | switched off |
| `area_locks` | `gifts` (off: none to 4 checks can hold the Bridge Pass), and `deposits` or random dig spots (room for the passes) | switched off |
| all three | `warp_shuffle` off | `warp_shuffle.settle` switches the three off; `logic.build` refuses the mix |

- The passes only replace Orange or Pink Minerals. Without deposits two are left, and the card-code items use both.
  `fill_options` then switches `area_locks` off, unless random dig spots are checks: their empty slots have room.
- When an option is switched off, the build leaves its doors out and says so.
- They go together with each other, with Stone Markers, Lost Memo spots, card-code items, coordinates or progressive
  Shards on or off, with random fossil spots as checks, and with key items only at gifts and Stone Markers.
- `warp_shuffle` doesn't go with them: each lock is tied to one door, and the shuffle moves four of the five Shard
  gates, the Cave Pass door and the Glow Moss Cave door.

## In Archipelago
- **IDs:** all passes, the Shards and `Progressive Shard` are in `ids.json`; the options add no locations.
- **Classification:** passes are `progression`. Shards are `progression` too, with or without `story_exit_items`
  ([logic.md](../randomizer/logic.md), *Rules*).
- **Pool:** the passes are added and as many filler items taken out, so items still equal locations.
- **Rules:** `zone_blockers.apply_logic` works on the finished table, so the world applies it by itself. The
  other two are woven into `logic.build`, which reads the game files, so the world has their few rules as data
  (`item_doors.py`): 5 exits + 5 story steps (Shards), 2 exits + 2 story steps (area passes).
- **Reachability:** every location stays reachable, so accessibility `full` works.
- **Early items:** few checks come before the bridge, so with the Bridge Pass in someone else's game that player
  would have to wait. The world puts one Bridge Pass in `local_early_items`: it lands in the player's own first checks.
  The other two options need no early items.
- **Options that don't fit** are switched off with a warning, the same as in the build, instead of stopping the whole
  group's generation with `OptionError`.

## Effect on seeds
Randomizer's own fill, 222 checks, 120 seeds per row, each with its own fossil and evolution shuffle. No seed failed or
needed a retry. More spheres = a longer chain of "find this to open that".

| Options | Spheres (average) | Checks at the start |
|---|---|---|
| none | 4-8 (5.3) | 20-41 |
| `story_exit_items` | 4-10 (6.5) | 20-41 |
| `zone_blockers` | 4-10 (6.5) | 19-40 |
| `area_locks` | 4-9 (6.6) | 6 |
| story + zone | 4-10 (7.2) | 19-40 |
| story + area | 5-11 (7.8) | 6 |
| zone + area | 5-12 (7.7) | 5 |
| all three | 5-12 (8.5) | 5 |
