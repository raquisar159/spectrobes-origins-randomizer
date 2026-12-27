# Search team slots

How items can give the player more search team slots. The search team is the group of child Spectrobes you can call while walking.

Tools: randomizer/team_slots.py, randomizer/team_bar.py, randomizer/slot_picture.py | See also: [team-slots-longer-bar.md](team-slots-longer-bar.md), [team-slots-lock.md](team-slots-lock.md), [key-items.md](../game/key-items.md), [menus.md](../game/menus.md), [evolution.md](evolution.md)

## In short
- The game has 3 slots for the whole game; nothing in it changes that number.
- **Fewer slots at first, opened up to 3 by items:** the game has this built in, switched off (*The switched-off lock*).
- **More than 3** (option `search_slots`, on by default): the save has room for 2 more, so 5 at most. The item **Search Team Slot** (row 58) comes twice; each copy
  opens one. They are frames 4 and 5 of the search bar, in the Lab and in the pause menu (*Six frames in the search bar*).
- That needs a fix for a bug that freezes the game with a child in the last place (*Why place 5 freezes the game*).

Locking the battle team slots behind items is on [team-slots-lock.md](team-slots-lock.md). This page has the shared facts and the extra search slots.

## Places in the save
Every Spectrobe sits in a numbered place: `SLOTS` (save `+0x8354`), one u32 per place = its record index + 1, 0 = empty.

| Place | What | In the unmodified game |
|---|---|---|
| 0-2 | the three search team slots | used |
| 3 | Pegatinum, the riding Spectrobe | always Pegatinum |
| 4, 5 | belong to the child group; the game shows them nowhere, `search_slots` makes them the extra slots | always empty |
| 6-11 | battle team | used |
| 12-131 | Incubator, 20 boxes of 6 | used |

Right after place 131 come the Spectrobe count and the number of boxes, so the group can't grow past 5 without moving things.
Each record also keeps its own place at `+0xC8`. A swap (`0x801325C4`) writes both.

## The switched-off lock
- `0x8029AA94` and `0x8029AA9C` answer "is this open?" and are both only "yes" (`li r3,1; blr`). A "no" from the first closes
  search slot 2 and battle slots 3-4; a "no" from the second closes search slot 3 and battle slots 5-6.
- Only two functions ask: `0x802A2048` (the Lab's team screen) and `0x803AB000` (the pause menu's). Both then draw another
  picture on the closed places and mark them. In the Lab a marked place can't be chosen (`0x802A1E44`, `0x802A0370`).
- Search and battle slots hang on the same answer. The King Gate wants 5 grown Spectrobes in the team at once (7.1.0), so the battle half
  has to be handled in both functions.
- **The Search Team lesson (1.4.7) needs two search slots:** it ends only when exactly two of places 0-2 are filled (`0x8020B7E8`, the
  compare at `0x8020BA64`). With one slot open the player would be stuck there, unless the lesson is skipped or the compare changed.

## What handles the slots
| What | Function | Places 4 and 5? |
|---|---|---|
| Save, group, "first free place" | `0x801366E0`, `0x801368C8` | yes, all 6 |
| Quick menu in the field (hold Z) | `0x80386704`, `0x8038684C`, list `0x8038605C` | yes, a list of at most 6 |
| Loading the fighters' models | `0x8013600C`, asked by `0x8009C104` | **no: a child in place 5 is taken for a fighter**; fixed below |
| Calling a child, HUD | `0x8029B24C`, `0x801798B0` | yes, they use the active place |
| Lab team screen | place table `0x805EAD78`, `0x802A1680`, `0x802A2048` | not in the game (9 places: 6 battle, 3 search); yes with `team_bar.py` |
| Lab, "at least one child" | `0x802061E8`, `0x80205F44` | no: looks at 0-2 |
| Pause menu's Spectrobe screen | place table `0x805FC330`, panes `0x805FCD50` | not in the game (4 frames, the fourth is Pegatinum's); yes with `team_bar.py` |
| Pause menu, may it be opened | `0x803A88A8` | no: looks at 0-2 |
| "Is there room in the team?" | `0x801B3D00` | no: counts to 3 |
| Search Team lesson | `0x8020B7E8` | no: looks at 0-2 |
| Waking a fossil | `0x80271510`, first free place `0x80132978` | not affected: always the Incubator |

Only one child is out at a time, so model memory should not be a limit.

## Why place 5 freezes the game
- The party loader (`0x8009C104`) loads three creatures: the active fighter, a second active fighter and the child (model kinds 3, 4, 5).
- "No second fighter" is number -1. The battle group adds 6 to such a number to get the place: -1 becomes place 5. The normal game never
  fills that place, so it finds nobody there.
- **First freeze:** `0x8013600C` (the same code again at `0x80136094`) only checks that the number is below 6. A child in place 5 is then loaded as
  the second fighter; kind 4 has no memory in the model loader (`0x80285EBC`): `Invalid write to 0x0000002c, PC = 0x802861b8`.
- **Second freeze:** `0x80136234` gives the record number of the second fighter and checks nothing. The loader sees "the second fighter changed" and
  loads the new child before the old one has left the same memory: `Invalid read from 0x00000024, PC = 0x8056c27c`.
- `0x8013640C` (the swap) adds 6 as well, but only ever gets real numbers.

**The fix** needs no extra code space. All three changes are needed:

| Where | Change |
|---|---|
| `0x8013601C`, `0x801360A4` | `2C030006` -> `28030006` (compare unsigned, so -1 counts as too big) |
| `0x80136234`, 23 instructions | rewritten in place: -1 for any number outside 0-5, else as before |

The new `0x80136234`: `9421FFE0 7C0802A6 90010024 80A40000 38050006 90010008 28050006 3860FFFF 4080002C 806DE5B8 81830000 818C005C 7D8903A6
4E800421 38810008 81830000 818C0028 7D8903A6 4E800421 80010024 7C0803A6 38210020 4E800020`

It has to be in the patch before the game starts: Dolphin keeps using the old code when it is changed in a running game.

## Six frames in the search bar
With `search_slots` on, both team screens show the search team as 1 2 3 4 5 and the riding Spectrobe (places 0, 1, 2, 4, 5, 3): `team_bar.py`,
[team-slots-longer-bar.md](team-slots-longer-bar.md). Frame 4 opens with the first copy, frame 5 with the second. A slot that holds a child is never shut.
A slot that opens takes a child at once, without a load. The covers are drawn by
the battle lock's two rewritten functions ([team-slots-lock.md](team-slots-lock.md)); each option works alone.
- **Limits:** five slots at most, and only the English (US) screens.
- **Known limit:** the Lab's "at least one child" rule looks only at places 0-2, so with children only in slots 4 and 5 you can't leave the Lab.
- Not verified in the game: two own fighters out at once (the fix leaves that case as it was, by reading the code), releasing a child from an
  extra slot, a copy sent by another Archipelago player, and the whole story with five children.

## The item
- **Search Team Slot**, ItemTable row 58, two copies, both *useful*: nothing in the logic needs one. `item_counts.py` counts it under its own row, and place 9
  of the healing-item list, which was row 58's, is filled (left empty it crashes the game).
- Its own tick box, "Extra search team slots are items". The two copies find room in the pool like the battle slots' ([logic.md](logic.md), *Item pool*).
- Archipelago: [archipelago-world.md](../archipelago/archipelago-world.md).

## The item's picture and card
- **Picture** (`slot_picture.py`, look `GUNMETAL`): the battle slot's crystal in green, with darker metal for the caps, band and ring. The symbol in the slot
  is an ochre yellow paw print.
  At a Stone Marker or dig spot it is a 3D model, as the battle slot's is ([marker-scenes.md](marker-scenes.md)).
- **Tracker card** (`tracker.PASSES`, option name `search_slots`): last place of row 4, "Search Team Slot: adds a search slot". It shows
  with the option on; to look at it: `python tools/randomizer/tracker.py --png F --search-slots`.
- **Item box:** all 30 Lost Memo pictures are used, so it takes over `TOOL_ROUTE_BAH`; the five planet Coordinates share one picture, and Bahmud's
  shows Slayso's file instead.
