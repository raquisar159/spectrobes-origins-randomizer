# Locking team slots

How the randomizer locks battle team slots until items open them (option `battle_slots`, off by default).

Tools: randomizer/team_slots.py | See also: [team-slots.md](team-slots.md), [key-items.md](../game/key-items.md), [skip-tutorials.md](skip-tutorials.md), [code-patches.md](../game/code-patches.md)

The extra search slots (option `search_slots`), and where all slots are in the save: [team-slots.md](team-slots.md). Search slots 1-3 are always open.

## In short
- The game has a lock for battle slots 3-6, switched off. Using it needs no new code space.
- **Start:** battle slots 1 and 2 are open, which is exactly what a new game fills. Slots 1 and 2 can't be shut by this lock.
- **One item, four copies, one slot each:** the 1st opens slot 3, the 4th slot 6. It needs one item row.
- **The first three copies are *progression*:** the King Gate (7.1.0) wants an evolved Spectrobe of all five properties in the team at once, so slots 1-5.

## How the lock works
`0x8029AA94` (battle slots 3-4 and search slot 2) and `0x8029AA9C` (battle slots 5-6 and search slot 3) answer "is it open?"; both always say yes.

**One slot per copy** (`team_slots.py`): the two functions that ask are rewritten and don't use those answers. Each asks the game for the item's count once (`0x801C4698`), then goes
through battle slots 3-6: slot n is shut when the count is below n - 2 and no Spectrobe is in it. Search slots are only looked at with `search_slots` on.

| Function | Screen | Room |
|---|---|---|
| `0x802A2048`-`0x802A2218` | the Lab's team screen | 48 of 116 instructions, a few more with `search_slots` |
| `0x803AB000`-`0x803AB200` | the pause menu's | 51 of 128, likewise |

**In pairs:** the two answers become `li r3,ITEM ROW; b Item_Have` (`0x801C47B8`), and the "shut" halves of the same two functions leave the search slot out
(39 of 46 and 45 of 52 instructions each).

- **What the player sees:** another picture on the slot, no name or property icons. A on it does nothing. No message says why: the refusal
  in `0x802A0370` just skips the press. The reason has to come from the item's own text.
- **The picture:** `block_cover.tpl`, the cover the riding Spectrobe's slot has before you get one. The game's own choice
  for this lock is a dark cross, `block_close.tpl`; other screens still use that file, so only the name each window loads is changed: at `0x80265C4C` (the Lab, from
  `LAYOUT/labo/pic2.arc`) and `0x803A94DC` (the pause menu, from `LAYOUT/cosmo_menu/pic2/`).
- **The picture's number:** each screen's window keeps it elsewhere: the Lab's at +0x5358, the pause menu's at +0x5378. The game's own unused code in
  `0x803AB000` reads +0x5358 there too, which gives a wrong portrait. In the pause menu the game numbers the cover -1, like an empty slot, and
  the lookup (`0x803A9644`) goes through the slots first: it finds no picture, and the layout's own dark cross stays. So `0x803A91B8` numbers it -2.
- **When it opens:** both screens ask again at each redraw. An item that arrives, also from another Archipelago player, counts at
  the next redraw, without a load.
- **Item:** one inventory row with a count of 0-4. The item is row 54 (58 is the Search Team Slot, 59 and 60 are free), and `item_counts.py` counts it under its own number, as it does 55-58.
- **Item box:** "Obtained: Battle Team Slot" with a violet crystal with metal caps, a metal band in the narrow cut round its middle and a metal-ringed slot with three claw marks on it, drawn by `slot_picture.py`.
  It is in Lost Memo picture `MEMO_023`; the Key Items panel shows the same ([menus.md](../game/menus.md)), as "Battle Team Slot: opens one more team slot" with the count out of 4.
  The box's picture has 256x256 pixels, the panel's 128x128 like the game's own.
- **At a Stone Marker or dig spot:** the same crystal as a 3D model, slightly see-through (`slot_models.py`, [marker-scenes.md](marker-scenes.md), [fossils.md](fossils.md)).

## Where the four copies go in the pool
The copies are single slots and may take empty places when there is room. `item_pool` (`logic_table.py`) does that as for card-code items:
an empty place (`None`: random dig spots and log book checks) first, a common mineral only when none is left.
The first three copies are progression, so with no room for all of them the option is switched off; it can't leave one out.
**Tiers:** the first three are needed items, the fourth is useful; items for more search slots are useful.

**Which kinds of checks leave room.** Free places (empty ones plus Orange and
Pink Minerals), with card-code items off:

| Kind of check, alone | Checks | Free places |
|---|---|---|
| random mineral spots | 1,701 | 1,701 |
| random fossil spots | 128 (46 at 1 per area) | 128 (46) |
| mineral deposits | 100 | 90 |
| log book checks | N | N |
| story gifts | 69 | 2 |
| Stone Markers, Lost Memo spots | 33, 20 | 0 |

- So with deposits and both kinds of dig spots off, four log book checks are needed (two with gifts on). Locked doors change nothing here.
- **The slot items go in before the 14 card-code items:** those take the same places first and would need 18 log book checks.
- **Lost Memos make room last:** when no empty place or Orange or Pink Mineral is left, a slot item replaces a Lost Memo
  (31 among the gifts), and so may a card-code item, after the slot items. Then every combination with gifts has room for all 18
  (with only gifts on, 15 of 31 memos are left). Code: `logic_table.room`.
- **No room left** (no gifts, deposits or dig spots, and fewer than 4 log book checks; 14 for the cards, 18 for both): the option is off, and the window, the
  build and Archipelago say why (`item_doors.settle`).

## Every way into the battle team
| Way | Goes to | Asks the lock? |
|---|---|---|
| Lab team screen (`0x802A0370`, `0x802A1F0C`) | the slot chosen | **yes** |
| Awakening (`0x80271510`), card codes | the first free Incubator place | not needed |
| Evolving (`0x8013301C`) | stays in its place (done in the Incubator) | not needed |
| New game (`0x80309468`) | battle slots 1 and 2 | not needed |
| Gifts, story scenes | no script command that adds to the team was found | not needed |
| Pause menu (`0x803AA390`) | moves nobody, only picks who goes first | not needed |

## Never stuck
- **The King Gate** is the only place found that needs more than two at once (of all `hasSpectrobe` conditions, the others are one of any, or only
  choose the enemies of an extra fight). The logic asks for three copies at `Story 7.2.0`, beside the five `Evolved:` rules.
  Everything behind the gate then waits for them, the goal too.
- **Lessons:** the Search Team lesson only counts search slots, which stay open. The feeding and evolving lessons happen in the Incubator.
- **Room:** up to four more grown ones lie in the Incubator. A full one stops awakening until something is released or a Cube is found.
- **Harder fights:** with two fighters there is nobody to switch in. Not a dead end, but bosses up to chapter 7 can come with two slots,
  because the logic doesn't look at strength.

## Saves and older seeds
- An older seed keeps its own build, so nothing changes there.
- An older save in a new build: full slots stay open until they are emptied, then they shut.

A copy that comes from another Archipelago player, and a whole game with the option on, are not verified in the game.
