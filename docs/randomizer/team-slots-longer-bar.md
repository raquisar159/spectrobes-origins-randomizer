# A longer search bar

How the two team screens get six search frames with the option `search_slots`.

Tools: randomizer/team_bar.py, randomizer/team_slots.py, randomizer/layout_edit.py | See also: [team-slots.md](team-slots.md), [team-slots-lock.md](team-slots-lock.md), [menus.md](../game/menus.md), [code-patches.md](../game/code-patches.md)

On the two team screens the game shows 6 battle slots and 3 search slots. With `search_slots` on, the search bar has six frames too, side by side, on the
pause menu's screen ("Line Up") and in the Lab.

| Frame | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| Place in the save | 0 | 1 | 2 | 4 | 5 | 3 |
| Shows | child | child | child | extra slot 1 | extra slot 2 | the riding Spectrobe (Pegatinum) |

- Frames 4 and 5 are covered until a Search Team Slot opens them ([team-slots.md](team-slots.md)).
- **The riding Spectrobe** is last. In the pause menu A on it works as in the game: Rallen gets on, and where he can't
  ride the frame has the game's cross. In the Lab, where the game doesn't show it at all, its frame can be looked at but is always marked shut, so it can't be
  picked up, swapped or set free. Until its item (row 159, Riding Spectrobe) is owned, both screens show an empty frame there.
- Other languages than English (US) keep the game's layout files, so the option is for the US screens only.
- In the Lab, button 2 sets a Spectrobe free for good.
- Not verified on a real Wii, or with a child in every place.

## The layout
Both screens use a `US/blyt/team_select.brlyt`: the Lab's in `LAYOUT/labo/hensei/us.arc`, the pause menu's in `LAYOUT/cosmo_menu/hensei/us.arc`.
Positions are x-centres; 0 is the middle of a 640 wide screen. Frames are 64 x 64.

| Screen | Battle frames | Search frames in the game | Search frames with `search_slots` |
|---|---|---|---|
| Lab (y 131) | -139, -68, 3, 75, 145, 216 | -32, 39, 110 | as the battle frames |
| Pause menu (battle y 97, search y -20) | the same | -68, 3, 74, and Pegatinum at 145 | as the battle frames |

New frames are copies of the first search frame with new pane names, rings and lines copied from the battle bar. Every new pane also joins the animation groups of
the one it was copied from; a pane without them crashes the menu while loading ([menus.md](../game/menus.md)).

## The code
Each screen is one object with its lists inside it: animations (0x38 bytes each), pane pointers, "shut" marks, and in the Lab the panes the pointer hits. They are full, with
other fields right behind them. So the **object grows and the lists move to its new end**, and every instruction that names a place in them is changed.

| | Lab | Pause menu |
|---|---|---|
| Animations | 72 -> 93 | 86 -> 104 |
| Panes | 68 -> 89 | 77 -> 93 |
| Lists start at (in the team object) | +744 -> +6700 | +456 -> +6700 |
| Places table | `0x805EAD78`, 9 long, copied elsewhere with 12 | `0x805FC330`, 10 long, likewise |

- **Frame numbers:** 0-5 battle, 6-11 search (in the game 6-8, and 9 for the pause menu's riding Spectrobe).
- **Room for the new tables:** the old tables' own space and the code that copied them to the stack, which isn't needed any more. No heap block.
- **What lights up** under the cursor comes from long tables on the stack in the game; with the longer bar both screens use one short piece of code (`0x802A0F10`, `0x803AA828`).
- **A in the pause menu:** the game takes the frame's number for the place; the patch asks the places table (`0x803AA57C`), and A on the last frame gives place 3 (`0x803AA5D4`).
- **The active child's ring:** the game takes the child's place for its frame; `ring_code` in the cave `0x804DCCEC` turns one into the other.
- **The help line** in the pause menu calls every place from 3 on a battle Spectrobe's; with the patch, from 6 on (`0x803A8DAC`).
- **His picture in the Lab:** the game loads none there. `picture_code`, behind `ring_code`, loads `S034C.tpl` into the free picture 103 (`0x80265C64`).
- **Readers of the places table:** all of them must be patched, `0x802A080C` too; with one missed the Lab crashes when the pointer reaches frame 5.
- **Every changed instruction is checked first:** the build stops if the game's code isn't what `team_bar.py` expects.
