# Archipelago: warp shuffle

How `warp_shuffle` (load zones lead to other areas) works in the Archipelago (AP) world, which generates a seed **without the game files**.

Tools: randomizer/warp_layout.py, randomizer/warp_shuffle.py, randomizer/ap_check.py | See also: [archipelago-world.md](archipelago-world.md), [warp-shuffle.md](../randomizer/warp-shuffle.md), [archipelago.md](archipelago.md), [logic.md](../randomizer/logic.md)

AP facts are from its `main` branch, commit `9694ed3` (2026-12-20).

## How it works
| File | What it holds | Game files? |
|---|---|---|
| `warp_layout.py` | the 36 doors, a seed's layout (`layout`), its check (`problems`), its logic (`scene_events`, `apply_logic`) | no; packed into the world too |
| `warp_shuffle.py` | the build: stage lists, door scripts, messages | yes; only the randomizer has it |

1. The world picks the seed, and `logic_table.build_table` draws the doors with `layout` and puts them in the table.
   `world.py` turns that table into AP's areas and rules, so it needs no door step of its own.
2. The logic goes by area names: a door leads to its new area, and that area's way back to the area the door is in. Which
   entrance inside an area matters only to the build.
3. The slot data (what AP gives the client) gets `doors`: `[area, exit number, area behind it]` for all 36 doors. Only
   there when the option is on.
4. AP's spoiler log lists the changed doors under *Entrances*.
5. The build from an AP seed takes that list (`warp_shuffle(..., doors=...)`) instead of drawing again, after `problems()` has
   checked it ([archipelago-world.md](archipelago-world.md), *The build file*).

**Why the door list and not only the seed:** the game must match the logic that AP used. With a seed alone,
a change to `layout`, or another Python version, could give other doors, and the player could be stuck.

## Why not AP's own entrance randomizer
AP has a general one, `randomize_entrances` (`entrance_rando.py`). It connects doors one by one and checks that
new places stay reachable with the items collected so far. The hard part here is **time**: each story scene's area must be
reachable *when the story gets there*. `problems()` checks that over a whole layout and can't judge a half-finished one.
So AP's "plando" (a player choosing certain doors by hand) doesn't apply to these doors.

## AP's fill
The shuffle doesn't clash with it:
- **More items never close a way.** The shuffled doors ask only for story events and "Riding Spectrobe", and the story
  chain for `Visit <step>` events. All of them only ever add up.
- **No hidden "can you reach X" inside a door's rule**, which AP would have to be told about
  (`register_indirect_condition`). A visit is an event placed in its area, so AP follows it by itself.

Two things in the game do close again. Neither is in the rules:
- A desert ruin's door is shut during its own puzzle. `problems()` refuses layouts where that would matter.
- Kamtoga's Camp exit 1, which the game shuts again in sections 3.4 and 3.5, is kept open by the build ([warp-shuffle.md](../randomizer/warp-shuffle.md)).

The shuffle makes seeds neither longer nor harder to fill, because each area keeps its story step
([warp-shuffle.md](../randomizer/warp-shuffle.md)). With the randomizer's own fill, 100 seeds per row, 222 checks:

| Mode | Failed | Needed a retry | Rounds to the goal (average) | Checks open at the start | Doors changed (average) | To another planet |
|---|---|---|---|---|---|---|
| `off` | 0 | 0 | 4-8 (5.3) | 20-41 | 0 | 0 |
| `within_planet` | 0 | 0 | 4-8 (5.3) | 20-41 | 9-18 (14) | 0 |
| `across_planets` | 0 | 0 | 3-8 (5.2) | 20-41 | 10-21 (16) | 0-4 (3) |

A "round" is AP's *sphere*: collect all you can reach, then look again.

## Other options
- **Early entry** (`early_entry_one_chapter`, `early_entry_no_limit`; [warp-shuffle.md](../randomizer/warp-shuffle.md)):
  the slot data's doors work the same; `ap_seed.py` checks them with the rules of the option that is on. With both on, the
  world keeps one chapter and warns.
- **Not with locked doors:** the locks sit on fixed doors, so `build_table` refuses the mix. Both AP and the build switch
  the locked doors off with a message (`item_doors.settle`).

A whole AP seed with shuffled doors is not verified in the game, nor is a seed with doors shuffled within planets.
