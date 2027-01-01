# Menus

How the game builds its menu screens and moves their highlight, and what the randomizer changes in them.

Tools: research/layouts.py, live/game_ram.py (`menus`), live/watch.py (`--until menu`), randomizer/testing.py (`--menu-test`), randomizer/menu_option.py, randomizer/tracker.py, randomizer/label_picture.py, randomizer/skip_boot.py, randomizer/randomizer_text.py | See also: [game-code.md](game-code.md), [formats.md](formats.md)

Addresses: `sr.py game_code find SelectList`, `PauseMenu`, `LayoutCtl`, `SaveSelect`, `TitleScreen`.

## Summary
- **Screens come from one factory.** `LayoutCtl_CreateScreen(out, id)` (`0x800FD960`,
  `LayoutUserController.cpp`) builds every menu and HUD screen by number (a switch of about 105
  cases). Known numbers: `0x42` pause menu, `0xA` save-file list, `1` title screen.
- **Every highlight is a "selection list"** (vtable `0x8063FF10`, 0x74 bytes, one shared class used
  by ~95 screens): **+0x20 option count, +0x28 selected option** (0 = first). A screen keeps one
  list per thing that can be highlighted.
- **Screens are heap objects**, so there's no fixed RAM address: `python tools/live/game_ram.py menus`
  finds them by vtable and prints the open menu and its highlighted option. It also lists every
  live selection list, which is how to find an unknown menu's list (move the highlight, see which
  list changes).
- **What's on screen comes from the disc's `LAYOUT/` folder** (U8 `.arc` archives of Nintendo
  `.brlyt` layouts and `.brlan` animations, one copy per language). `sr.py layouts FILE --panes`
  shows a screen's panes. The pause menu's option labels are pictures in the layout; the help line
  under it is text from `MessageTable`.
- The circled-arrow **B** icon at the bottom right of menus is this game's **Back** button (it is a
  pointer target too).

## Selection list
The class at `0x8019C2DC` (constructor) .. `0x8019D0B4`. Fields (offsets in the list):

| Offset | What |
|---|---|
| +0x18 | which controller it reads (guess) |
| +0x1C | options shown at once (scrolling lists) |
| +0x20 | option count (`SelectList_SetCount`) |
| +0x24 | first option shown (scroll position) |
| +0x28 | **selected option** (`SelectList_Selected` returns it; `SelectList_Select` sets it) |
| +0x2C | direction setting (bits 1 and 2; the pause menu uses 3); exact meaning not checked |
| +0x44 | 0 = wrap round at the ends, 1 = stop at the ends (the pause menu uses 0) |
| +0x48 | input kind: 0 or 1 pick different button checks (D-pad vs stick is a guess) |
| +0x4C | last move: +1 / -1 |

`SelectList_Update(list, how, hitboxes, held)` (`0x8019C504`) runs each frame: `how` bit 1 = keys
(`SelectList_MoveByKeys`), bit 2 = the Wii Remote pointer over the list's hit boxes
(`SelectList_MoveByPointer`; hit boxes are bound by name with `SelectList_SetHitBoxes`, e.g.
`hit_menu00`-`05`). A screen confirms with its own button check (A = mask 0x80, B = 0x100 in the
pause menu).

**Keys and pointer both move the highlight.** The pause menu has two lists: +0x898 moved by keys
and +0x90C moved by the pointer. When the pointer list reports a hit (byte at screen +0x974), its
option (+0x964) is copied into the key list. So the pointer resting on an option wins over key
presses.

## Pause menu (Cosmo Menu)
Factory screen `0x42`, built by the Cosmo scene (`LayoutSceneCosmo.cpp`, `CosmoScene_OpenTopMenu`
`0x8012A304`) and kept at scene +0x34. Object 0x128C bytes, vtable `0x8063E8A4`, constructor
`0x80175644`. Layout `LAYOUT/cosmo_menu/top_menu/<lang>.arc` (`top_menu.brlyt`).

| Option | Label | Help text (message id) |
|---|---|---|
| 0 | Line Up | 0x1E "Set which Spectrobe is summoned first." |
| 1 | Equipment | 0x1F "Change your equipment." |
| 2 | Mission | 0x20 "Check mission objectives and your location." |
| 3 | Excavated Items | 0x21 "Check the blocks and fossils you own." |
| 4 | Cosmolink Data | 0x22 "Check the data in your Cosmolink." |
| 5 | System Settings | 0x23 "Change various game settings." |
| (Back button) | | 0x4B "Go back to the previous screen." |

- `PauseMenu_Setup` (`0x80175A4C`): loads the layout, binds the panes `menu00`-`05` (each holds a
  `menu_curNN` highlight window and its label picture) and hit boxes `hit_menu00`-`05`, and sets both
  lists to 6 options. The pane names are string tables at `0x8063E7E4` / `0x8063E844` /
  `0x8063E85C`.
- `PauseMenu_Update` (`0x801760BC`): moves the lists, lights the selected option, and shows its help
  text from the id table at `0x8077CF28` (r13-0x70D8) through `Message_Get` (`0x8012F38C`). A sets
  screen +0x40 = option + 1; B sets 7 (close).
- `CosmoScene_TopMenuResult` (`0x8012A4A8`): reads the result (+0x3C): 1-6 open option 0-5's screen
  (each a scene state of its own, table at `0x8063BF58`), 7 closes the menu. It remembers the
  option in scene +0x58, and `PauseMenu_Open(menu, option)` (`0x801764B4`) reopens it there.
- Message text: `Message_Get(&id)` reads `MessageTable` row `id`, whose value is a StringTable id
  (string id N = line N-1 of `decoded/DB/strings/StringEngTable.txt`). So row 0x1E -> 4458 -> line 4457.

## Start screens
Before the title the game goes through numbered scenes, each naming the
next one (`SceneServer_Create`). Times are game time from the first picture, in Dolphin:

| Scene | Shows | Normal start | In a build |
|---|---|---|---|
| 1 | Wii Remote strap warning | about 21 s | one frame, not visible |
| 4 | "Connect the Nunchuk" | about 4 s | skipped |
| 7, 8 | Genki, then Bink Video logo | about 6 s | skipped |
| 2 | Disney logo (a film) | about 6 s | skipped |
| 12 | "Checking Wii system memory..." | about 1.5 s | the same: it looks for the saves |
| 14 | title, "Press A" | after about 41 s | after about 5 s |

Every build (`skip_boot.py`; there is no option for it) changes two instructions of `SceneStrap_Update` (and one for the HOME menu, below):
it doesn't wait for its picture (`0x803C9B78`), and asks for scene 12 instead of 4 (`0x803C9BA4`). The strap scene can't be
left out itself: the server makes it when the game starts. (Not verified on a real Wii; its builds also offer the normal start screens, [real-wii.md](../randomizer/real-wii.md).)

The strap warning also switches the HOME button on. As it is skipped, `skip_boot.py` allows HOME itself: see the next section.

## HOME menu
**HOME works in every build, as in the original game, but Reset does nothing.** Tried in Dolphin, with HOME pressed through the game's memory, not with a real button:

| Where HOME is pressed | Original game | In a build |
|---|---|---|
| Strap warning | opens, closes | no such screen |
| Start-up | not allowed before the strap warning | opens, closes; the title comes |
| Title screen, walking, pause menu, a talk | opens, closes, the game goes on | the same |
| Area load | opens, closes, the load ends | the same |
| Reset, Yes | starts again, to the title | back to the HOME menu; the game goes on |
| Wii Menu, Yes | black, stands still (this Dolphin has no Wii system menu to go back to) | the same |

- **What allows it:** the menu's object (`0x80782DA8` points to it) has a byte "allowed" at +0x3F1, 0 at first. Each HOME press checks it (`0x802BEA74`). The only
  code found that sets it is in the strap warning (`0x803C9B48`), a moment after its picture shows; `skip_boot.py` leaves that scene before.
- **How a build allows it** (`skip_boot.py`): the menu's constructor stores r0 (3) instead of r4 (0) as the start value (`0x802BE6F8`), so HOME is allowed from the start.
- **Why Reset is off** (`home_menu.py`): a restart reads the game's program from the disc again and Dolphin doesn't put the `<memory>` changes back: 457 of 472
  were gone, while the changed files stayed (the title still said RANDOMIZER). So "Yes" does what "No" does (`0x8048A83C`). To start again, close
  the game and open it. Its question still says "Reset the software?": the text is in the disc's `HBM` folder, which players don't unpack.
- **Stopping the restart in the game's own code doesn't work** (`0x802BF428`): the menu library has faded out by then, so the game runs on behind a black picture.
- **Dolphin's own Reset** (its Emulation menu) is a different thing and wasn't looked at.
- **The hand reaches less far here** than in the game's own screens: about 0.8 (sideways) and 0.57 (up and down) of the way from the middle.
- **Not tried:** a real button or keyboard key, sound, films, fights, the Lab, Archipelago games, HD textures, cheats.

## Title screen and save-file list
- **Title screen** ("Press A"): factory screen 1, constructor `0x801C0A1C`, vtable `0x80641CD4`,
  layout `LAYOUT/common/title/<lang>/title.arc`. It has a list at +0x59C (3 options) and the layout
  has an unused-looking 5-option menu (`Null_E3menu`, `menu00`-`04`, likely from a trade-show demo).
  Pressing A goes straight to the save-file list; it keeps that screen at +0x664.
- **Save-file list**: factory screen `0xA`, constructor `0x802AA3B8`, 0x10DC bytes, vtable
  `0x80651BE0`, layout `LAYOUT/save/<lang>.arc` (`save_menu00.brlyt`). Two lists:
  - +0xE90 the files: 0-2 the three saves, 3 "Start the game without a save file" (4 options; the
    Back button is a separate pointer target).
  - +0xF04 the popup after picking a file: 0 Start, 1 Edit Profile Name, 2 Nintendo Wi-Fi
    Connection, 3 Delete Data. Its labels are text panes (`com4_text00`-`03`) the code fills in.

## Planet menu (the ship's "Planetary Navigation")
It is a mode of its own (26,
`Mode_PlanetSelector.cpp`; the menu is `MovePlanetServer.cpp`, layout `LAYOUT/move_planet/`) and has **no selection list**, so
`game_ram.planet_menu` reads it from a fixed pointer instead of searching for it.
- **Object:** `[0x807830BC]`, vtable `0x8065769C`: +8 (byte) open, +0xC the result (-1 = none), +0x10 the running menu, 0 when closed.
- **The menu comes about a second after its mode:** `screen` already says "planets" while there is no running menu yet, so
  +0x10 = 0 then doesn't mean it was closed.
- **Running menu** (0x4F60 bytes, made on opening): +0x30 the state, +0x38 the open planets (bit = the menu's number), +0x3C the planet you are at, +0x40 the highlighted one, -1 while it opens.
  Both use the menu's own numbers: 0 Bahmud, 1 Menahat, 2 Slayso, 3 Doldogo, 4 Wyterra, 5 Krawlosphere, 6 Kogoeria. Doldogo and
  Wyterra match pictures; the rest come from the game's table at `0x80657528`.
- **The area is unloaded while it is open** (stage state not 4), so it looks like a load that never ends.
  `game_ram.screen` says "planets".
- **States:** 7 shows a newly opened planet (+0x44), 8 pick a planet, 9 "Go to this planet?" (+0x4E9C: 0 Yes, 1 No), 10 to 16 leaving,
  12 leaving without a flight. Left and right step over the open planets only; a pointer on a planet moves the highlight too. A on the
  planet you are at, or B, leaves. `game_ram.planet_choice` reads all this.
- **Open planets in the save:** `game_ram.PLANET_FLAGS` (+0xA5C), a byte per planet: open = bit 0 set and bit 1 clear.
- **What a watch prints:** opening (nothing highlighted yet), Wyterra, then Doldogo about 5 s later with no press. A press
  often gives two moves. B first puts the highlight back on the planet you are at, then closes: with `--until menu`, start a second watch
  for the close if the highlight was elsewhere.

## Changing an existing option
`randomize.py --menu-test` (`tools/randomizer/testing.py make_menu_test`) shows how: Cosmolink Data (option
4) gets Mission's label and the help line "Randomizer test: opens Mission.", and A opens the
Mission screen; B from there comes back to the pause menu on Mission (option 2). No archive rebuild
or code cave is needed for any of the three:

| What | Where | How |
|---|---|---|
| Help text | message id `PauseMenu_HelpIds[option]` -> `MessageTable` row -> StringEngTable id | rewrite that string in `DB/StringEngTable.bin` + `Index` (loose files; [formats.md](formats.md)), or point the help id at another message (RAM patch at `0x8077CF28 + 4·option`) |
| Action | `CosmoScene_TopMenuJumps` `0x8063BFAC`: one code address per result 0-7 | RAM patch one word: `0x8063BFAC + 4·(option+1)` = another case's address. Cases: 1 `0x8012A570`, 2 `0x8012A5B4`, 3 `0x8012A5F8` (Mission), 4 `0x8012A640`, 5 `0x8012A688`, 6 `0x8012A6D0`, 7 `0x8012A718` (close) |
| Label picture | `top_menu.brlyt` material `menu_fntNN`, its first texture number (u16 at material +0x40) | change it to another texture of the layout's list (`txl1`) in `us.arc`: same size, so no U8 writer |

- Each case stores its own option number in scene +0x58 (the option the menu reopens on), so a
  redirected option reopens the menu on the option it now copies.
- A brand-new action (not an existing screen or close) would need its own code: point the jump
  entry at a code cave that does it, then branches to the close case `0x8012A718`.
- A label with new words needs a new picture: `randomizer/label_picture.py` builds one from the
  existing labels' letters (see "Key Items label").
- The US game reads `us.arc`; the randomizer doesn't change the other languages' (`de`, `es`, `fr`, `it`, `jp`, `ne`).
- `sr.py watch --until menu` stops when a known menu opens, closes or its highlight moves (not when the pause menu
  closes: its object stays in RAM, see *Key-item tracker*).

## Adding a menu option
Every build has a 7th row under System Settings (`tools/randomizer/menu_option.py`); it opens the
key-item tracker (next section). The D-pad wraps through all 7 (0 -> 6, 6 -> 0) and the pointer picks it.
How the pause menu keeps its options:
- **Layout:** each option is a `menuNN` pane (`btnNN` button, `menu_fntNN` label picture,
  `menu_curNN` highlight window) plus a `hit_menuNN` hit box. The highlight animations
  (`menu_cur_brink.brlan`, `menu_sel.brlan`) animate only option 0's panes; their `pah1` section
  ("animation share") passes that animation on to every pane in a layout group: `AS_menu_cur`,
  `AS_btn`, `AS_menu`, `AS_menu_hit`. **A new option's panes must be added to those groups**: without
  that the game crashed opening the menu (invalid write in `PaneAnim_Rewind`, `0x800664A0`: the animation found no
  pane to bind). `top_menu_IN`/`_OUT.brlan` slide each
  `menuNN` in and out (X position and alpha only, so rows can move up or down freely).
  `tools/randomizer/layout_edit.py` copies panes and animation entries and rebuilds the `.arc`.
- **Object:** 24 pane animations (0x38 bytes each) at +0x2F8 (6 `menu_cur`, then 6 each of `btn`,
  `menu`, `hit_menu`; names from the table at `0x8063E7E4`), then pointer arrays of 6 at +0x838 /
  +0x850 / +0x868 / +0x880 and the `menu_cur` panes at +0x9CC, packed back to back: a 7th entry has no
  room. The object's size (0x128C) is set once, in `LayoutCtl_CreateScreen` case 0x42. The hit boxes
  are allocated by `SelectList_SetHitBoxes`, so they take any count.
- **Help line:** `PauseMenu_Update` builds a 7-entry list of messages (6 options, then "Go back") and
  shows entry 6 when the pointer is on the Back button (help bar +0x698 = 1). A on options 0-5 sets
  the result to option + 1; any other option does nothing on A (only Back closes).
- **Result 7 is "close"**, so a 7th option can't simply return option + 1. `CosmoScene_TopMenuResult`
  has no case for 8, so the 7th row acts inside the menu instead.

What the patch does: makes the object 0x1940 bytes, moves the animations (28) and arrays (7 each) to
the new end, patches every count and offset in the constructor, `PauseMenu_Dtor`, `_Setup` and
`_Update`, turns the name table into a 28-name one, and adds two hooks for the 7th option's help
line and its A press. Details: `menu_option.py` (its Details section). Run alone, `menu_option.py`'s row
reads "Spectrobes: Origins" on the help line, and A sets a marker (+0x193C = `PIKD`) and shows
"Access code accepted.".

**With `--menu-test` too:** both change `us.arc`. The 7-row archive is built on top of the menu test's
(`menu_option.build_arc(OUT_FILES.get(ARC))`), so it holds both changes. Their memory patches don't touch
the same words: the menu test changes one jump table word (`0x8063BFAC + 4·5`); the HELP hook still runs
the original help-id load, so option 4's rewritten help line shows; option 4's A still goes through the
jump table (results 1-6 are unchanged).

The row's label: "Key Items label"; where the rows sit and the panel behind them: "Key Items button: rows
and backing".

## Key-item tracker
A panel of key-item icons in the pause menu (`tools/randomizer/tracker.py`), in every build.
- **What you see:** the 7th row's help line is message 0xC "View data on your items."; A opens a
  panel in the style of the game's other menus (*Look*) with 16 key-item pictures (and the passes, see *Passes*) in three rows (5 Coordinates, 5 Shards, then
  Blueprints, Cosmokey, Geo, Pedestal Data, Rock Block, Expansion Cube 1). Owned ones are drawn at
  full alpha, missing ones at alpha 56. A blinking gold edge highlights one slot (the first on
  opening): the D-pad or stick moves it, wrapping round (up/down keep the column number, the last
  one in a shorter row), and the Wii Remote pointer picks the icon under it. The help line names
  the highlighted item and what it does ("Cosmokey: opens every Stone Marker"; wording as in
  [key-items.md](key-items.md)), or "Cosmokey - not found yet". B closes it. The
  list is `tracker.ITEMS` (names there too: ItemTable calls all five Shards just "Shard", and its
  description strings for key items are empty).
- **Pictures:** the "Obtained" popup's own pictures, `LAYOUT/common/info_win/item_pic/TOOL_*.tpl`
  (128x128, C8 palette), copied into the pause menu's `us.arc` (`US/timg/`) and its `txl1` list:
  the game finds a layout's textures by name in its own archive. `layout_edit.u8_build` adds the
  files and rebuilds the game's archives byte-identical when nothing changes.
- **Look:** the window, slots,
  gold edge and count plates are the Excavated Items screen's own pictures (`LAYOUT/excavate/us/excavateSel.arc`), stretched
  without their corners (`tracker.parts`, `resize`). The menu's blue background and header stay; its own rows and the two people
  (pane `Null_all`) are hidden while the panel is up, and the title beside "Cosmo Menu" reads "Key Items"
  (`HelpBar_SetTitle`; `MenuTitle_Get` puts the old one back).
- **Layout:** a hidden `trk_root` pane as the root pane's last child, holding the window, the slots `trk_sNN`, the icons
  `trk_NN`, the gold edges and the counts: copies of the Cosmokey icon pane `master_licence` and its
  material, each on its own texture.
- **Code** (heap block `0x81760500`): row 7's A (menu_option's PICK hook) calls SHOW, which finds the
  panes by name (root pane `menu +0x13C`, vtable `+0x3C`), shows `trk_root` (`Pane_SetVisible`, flag
  byte `+0xBB` bit 0) and sets each icon's alpha (`+0xB8`) from `Item_Have(row)` or, for the
  Coordinates, `ScriptCond_planetOpen` too (so it works with and without `coordinate_items`).
  `PauseMenu_Update`'s first instruction jumps to ENTRY: while the panel is up (menu `+0x193C` =
  `TRCK`) the update is skipped and only B is read (`Input_Get` `0x8000E920`).
- **Highlight and help line.** Each frame while the panel is up:
  - *Keys:* `Pad_DirRepeat(obj, 2, dir)` (`0x80128080`), the check `SelectList_MoveByKeys` uses:
    `obj +4` = controller (the key list's `+0x18`), how 0 D-pad / 1 stick / 2 either, dir 0 up,
    1 down, 2 right, 3 left (Wii Remote bits 8, 4, 2, 1), pressed with key repeat (controller
    vtable `+0x18`). A press moves to `tracker.neighbours()[icon][dir]`.
  - *Pointer:* read as `SelectList_MoveByPointer` reads it (`Pointer_Get` `0x8019D1BC`,
    `Pointer_On`, byte `+0x85` clear, `+0x89` and `Pointer_Flag44` or `Pointer_Shown`, then
    `Pointer_Pos` `0x803C0C80`), into `SelectList_HitTest(hitboxes, &pos)`. A hit-box list is
    0x28 bytes: `+4..+0x10` a screen rect (copied from the menu's own list at `+0x9A0`, set up by
    `0x80599348`), `+0x14` count, `+0x18` array of panes; any pane works, so the icon panes
    are the hit boxes. In 16:9 (`IsWidescreen`) the picture shows 388 units to each side, and the hit test narrows only panes with
    flag 4 (the game's `hit_menuNN`) by 0.825. The icons can't have it (it shrinks their picture), so the panel's rect is 388
    wide there. The pointer cursor draws over the panel.
  - *Frame:* hidden `trk_cNN` panes (one per icon, drawn after the icons; the short name lets all entries fit the block); the selected one
    is shown and its alpha runs 96..251..96 every 64 frames.
  - *Help line:* `HelpBar_SetText(bar, text)` (`0x80213C54`; the pause menu's bar is menu
    `+0xA2C`; it sets the text pane at bar `+0x6B4`) takes any UTF-8 string, so the lines are
    our own, in the heap block.
- **Counts** (for progressive items, [logic.md](../randomizer/logic.md) *Progressive items*): "owned/total" for the Coordinates (x/5),
  Shards (x/5) and Expansion Cubes (x/4). Owned = the icons' test (`Item_Have`, or the route
  open); the Cube count covers all four rows 155-158 though only Cube 1 has an icon.
  - *Layout:* every row is on one 6-column grid (`tracker.COLUMNS`), so rows 1-2 are
    left-aligned and their 6th cell holds the count; the Cube count is a plate on the lower edge of its slot
    (`COUNTS`). The screen shows about 390 units each side of the centre (Dolphin's
    widescreen), not only the layout's 320.
  - *Digits:* the HP number's own pictures `status_num_00`-`09` and `status_num_slash` (16x16,
    already in `us.arc`; `txl1` names only 00, 01 and the slash, so the rest are added), drawn at
    20x20 on a blue plate, on copies of the `hp_num00` pane and material. Per group: digit panes
    `tkn<g>0`..`<total>` stacked at one spot, hidden; `trk_sl<g>` the slash and `trk_t<g>` the
    total, always shown.
  - *Code:* SHOW (opening) calls COUNT at `tracker.COUNT_AT`:
    a rows table (u16 row, u8 planet, u8 group) counts each group, then a digits table (pane
    name, group, value) shows the one pane equal to the count and hides the rest (find by name,
    `Pane_SetVisible`), so a count that changed since the last opening is redrawn.
  - Not used: the game's own number displays (`NumberDisplay_Init` `0x800FCBE8`,
    `NumberDisplay_Set` `0x800FCCB8`, set up for the menu's HP/level numbers by
    `PauseMenu_SetupNumbers` `0x80176810`) swap one pane's texture per digit; one picture pane per
    possible value needed no new game call.
- **Passes:** with `zone_blockers` on, the Doldogo and Village Pass (rows 153-154),
  with `area_locks` on, the Bridge and Cave Pass (rows 55-56) join as a 4th row
  (`tracker.PASSES`; randomize.py passes the door features in the build to `tracker.patches` and
  `build_arc`). Off, the panel is exactly the 16-icon one. Help lines: "Doldogo Pass: Glow Moss
  Cave, chief's house" (43 letters, as long as Mission's), "Village Pass: the tavern, Kamtoga's
  house", "Bridge Pass: opens the Dawn Bridge gate",
  "Cave Pass: opens Master's Cave". With `battle_slots` on, the Battle Team Slot (row 54, "opens one more team slot") joins
  that row too, bright from the first copy on; it doesn't count the copies. With `search_slots` on, the Search Team Slot (row 58, "adds a search slot")
  is the last one of the row ([team-slots.md](../randomizer/team-slots.md)); below it the Cube's count plate moves up, off the card.
  - *Pictures:* the game has none for a pass (`item_pic/` has no `TOOL_COSMOBILE_EXTEND` or
    condiment picture), so the tool draws them (`pass_rows`): a card in the pass's colour (green D,
    gold V, red B, purple C) with a punched hole and a big letter, on a blue glow like the
    game's item pictures; 128x128 C8 with an RGB5A3 palette (`label_picture.tpl_c8`).
    The Battle Team Slot is no card but a violet crystal with metal caps (`slot_picture.py`, [team-slots-lock.md](../randomizer/team-slots-lock.md)).
    The "Obtained" boxes show the same pictures (`box_pictures`).
  - *Layout:* 4 rows need lower slots and smaller icons (`tracker.GRID`).
    `tracker.py --png F [--zone-blockers] [--area-locks]` draws a preview from `tracker.layout()`.
  - *Block:* the tables after the code are packed (`tracker.offsets(count)`): their places depend
    on the icon count; with all 22 icons the help lines end at +0xE43, COUNT starts at +0xE48, and the block is full (0x1000): a longer
    help line or another icon needs room elsewhere.
- The tracker's panes live in MEM2 (`0x91...`); `live/dolphin_mem.py` reads only MEM1 and returns
  `0xCC` bytes there, so check them by screenshot.
- The top row's icons sit about 3 px under the Cosmo Menu header when the panel has a 4th row.
- A dim icon's help line reads, for example, "Kogoeria Shard - not found yet". (Not verified on a real Wii set to 4:3.)
- The pause menu object stays in RAM after the menu closes (the Cosmo scene keeps it to reopen),
  so `game_ram.menus` still lists it: wait on `sr.py watch --until menu`, not on it vanishing.

Not used by the tracker: **Cosmolink Data** (factory screen `0x47`,
`CosmoData_Ctor` `0x802A8C68`) is a controller holding the category page (screen `0x46`, picked
category at its `+0x690`, 1-5, 6 = back) and the list window (screen `0x45`). The category goes in
with `CosmoDataList_SetCategory(list, n)`: 0 equipment, 1 Spectrobes, 2 items, 3 minerals, 4 gear.
"Items" lists only the 4 Rice Balls (ids 1-4, hard-wired in about five places), so key items appear
in no in-game list. Its 9-slot grid already shows things you haven't got as "???" with no picture.

## Key Items label
Row 7's label, "Key Items", is made by `tools/randomizer/label_picture.py` (used by `menu_option.build_arc`).
- **What it is:** row 7's label picture `US/timg/menu_fnt06.tpl` (256x32 C8, format in
  [formats.md](formats.md) "Textures (.tpl)"), on its own material `menu_fnt06` (a copy of `menu_fnt05`'s) and
  texture entry; the `menu_fnt06` pane points at that material.
- **How it's drawn:** letters cut out of the six game labels without their shadows and put side by side on one line; one shadow is then
  drawn for the whole word, fitted to the game's own. All labels' letters stand on the same rows; only the change from light
  to dark differs (row 13, 14 or 15), so a letter from another label is recoloured, never moved. The letters are slanted 0.2 px per row and touch
  through their outlines, so each cut runs along the slant through the thinnest join. Available
  letters: L i n e U p E q u m t M s o x c a v d I C l k D S y g. The game has no capital K: the tool
  draws it (`K_SHAPE`, `draw`) in the other letters' slant, stroke width and greys. Other words: add pieces to
  `label_picture.LETTERS` (label number, left and right cut column at row 15).
- Preview: `python tools/randomizer/label_picture.py --png FILE`.
- **HD version:** the HD pack draws the label too (`hd_pack.built_label`) and enlarges it like the other six. A changed label gets a
  new Dolphin name, so the pack must be made with the same version as the game; if they differ, the plain label shows.
- Highlighted, the row turns gold like the others (the highlight animations reach the new material through the `AS_` groups).

## Key Items button: rows and backing
`menu_option.py` (`backing_lines`, `backing`) makes room for the 7th row: 52 units under System Settings, the help bar
would cover its lower edge and it would lie on bare background, below the dark panel the other rows sit in.
- **Rows:** all seven are 50 units apart instead of 52, the first at y 141 instead of 137, so the last one (-159) and its glow (60
  high) stay above the help bar (its top is at about -195). The hit boxes move with them. The slide-in and slide-out only set x and alpha.
- **Backing:** the dark stepped panel is one picture in four strips side by side, `menu_win00`-`03.tpl` (512 lines high, C8 with
  an IA8 palette; line = 240 - layout y), with six sockets of 52 lines from line 79. The build repeats 52 of its lines where the
  curved right edge is upright (up to line 257), leaves two plain lines out of each socket, and moves it up with the rows. Whole lines
  only: colours, palette and file size stay the game's, so it needs no new game file.

## Randomizer text
Every build shows the word RANDOMIZER on the loading and start screens (`tools/randomizer/randomizer_text.py`).
Layout files only, no machine code.

| Screen | File | Where the word is |
|---|---|---|
| Loading ("NOW LOADING", bottom right; every save load, area change and warp seen) | `LAYOUT/loading/loading/us.arc` | between ORIGINS and NOW LOADING, in pane `Null_loading`; the logo (`loading00`, `loading01`) moved up 21 |
| Title | `LAYOUT/common/title/us/title.arc` | under ORIGINS, above "Press A" |
| Save-file list | `LAYOUT/save/us.arc` | bottom left, beside the copyright line, which belongs to the title screen behind it; child of pane `help`, so it fades in with the help line |

- **The picture** is drawn by the tool (strokes in the style of ORIGINS), not cut from the game: `randomizer_text.py --png FILE`.
  Size and place of each: `PLACES`.
- **Left out:** the Wii Remote and logo screens at start-up (skipped: *Start screens*), popups, the name keyboard and films (no room, or it would
  cover something), other languages (the US game reads `us`).
- `LAYOUT/loading/loading.arc` and `LAYOUT/common/loading.arc` hold the same screen, but main.dol names only `loading/loading/%s.arc`.
- **The loading logo's animation** (`loading.brlan`, 80 frames) fades the logo's two pictures and NOW LOADING; the word has none, so it stays lit.
- The save-file list is see-through: the title screen's own word shows faintly behind the third file, as the logo does.

## Other menus
The factory builds about 105 screens; only three have known numbers (the pause menu, title screen and save-file list). Layout folders hint at the
rest: `labo/` (ship's lab), `cosmo_menu/` sub-screens (`hensei` line-up, `equip`, `setting`,
`cosmo_data`), `ranking/`, `card_input/`, `excavate/`, `VR/`, `save/save_point_menu`.
To find one: open it in the game, run `game_ram.py menus`, move the highlight, and see which selection
list changes; its screen's vtable is the first pointer at the start of the object around it.
