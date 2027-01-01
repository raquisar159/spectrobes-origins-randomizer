# The Archipelago world and client

How Spectrobes: Origins takes part in an Archipelago multiworld: making a seed, building the game from it, and the client.

Tools: randomizer/apworld.py, randomizer/ap_check.py, randomizer/ap_seed.py, randomizer/owner_boxes.py, randomizer/built_checks.py, randomizer/seed_mark.py, randomizer/check_flags.py, randomizer/ap_client_check.py, live/ap_game.py, live/ap_boxes.py, randomizer/logic_table.py, randomizer/seed_plan.py | See also: [archipelago.md](archipelago.md), [logic.md](../randomizer/logic.md), [settings-window.md](../randomizer/settings-window.md)

The world (`apworld/spectrobes_origins/`) lets Archipelago (AP) put Spectrobes: Origins in a
multiworld. It needs no game files: it holds only names, rules and list lengths.

## How to run
- `python tools/randomizer/apworld.py` packs `output/spectrobes_origins.apworld`; `--facts` first
  reads the game again and rewrites `data/facts.json`.
- `python tools/randomizer/ap_check.py` generates 80 seeds (one per set of options) in a test copy of AP and replays each in
  the randomizer's own logic. The first time: `--copy-from INSTALL_FOLDER`. Your own AP is only read. `--build` also builds every
  Spectrobes player's patch and reads each check and door back from it.
- `python tools/randomizer/randomize.py --ap-seed FILE` builds the game of one player. FILE is that player's
  `.apspectrobes` file, or AP's output zip if only one Spectrobes player is in it. `ap_seed.py FILE` only shows what is in it.
- The client: *Spectrobes: Origins Client* in AP's Launcher (Windows only). `python tools/randomizer/ap_client_check.py`
  runs it against a local server with made-up game memory (about a minute, no Dolphin).

## Nothing is copied by hand
| Part of the world | Comes from |
|---|---|
| Regions, checks, item pool, rules | `logic_table.py`, the same file `logic.py` uses, put in when packing |
| A seed's fossil and evolution shuffle | `seed_plan.py`, the same file the build uses, put in when packing |
| Doors that need a Shard or a pass, and which options go together | `item_doors.py`, the same file the build uses, put in when packing |
| Shuffled doors ([archipelago-warp-shuffle.md](archipelago-warp-shuffle.md)) | `warp_layout.py`, the same file the build uses, put in when packing |
| What the unchanged game holds | `data/facts.json`, written by `apworld.py --facts` |
| Options | `options.py`, through `facts.json` |
| Which flag says a check is done | `check_flags.py`, through `facts.json` |
| Marks, reading the game | `live/ap_game.py`, `game_ram.py`, `dolphin_mem.py`, put in when packing |
| Item and location numbers | `ids.json`, put in when packing |

So `logic_table.py`, `seed_plan.py`, `warp_layout.py` and `item_doors.py` may use only Python's standard library and must not read the
game.

## How a seed works
1. AP picks a number: the randomizer's seed. The rules depend on it, since some gifts want a
   Spectrobe of some property, and fossils and evolutions decide when you can have one.
2. `seed_plan.seed_facts` repeats the build's shuffles in the same order with the same random
   numbers, and gets the same fossils and evolution lines. Enemies come first in
   the build, so their list lengths are in `facts.json`: only their random draws matter. The draws of
   `seed_plan.OLD_SPAWN_DRAWS` are made and thrown away; removing them would change a seed's fossils and
   evolutions. With `fossil_shuffle` or `evolution_shuffle` off, the same numbers are drawn and the game's own are kept.
3. `logic_table.build_table` makes that seed's table, and `world.py` turns it into AP's regions,
   locations, items and rules.
4. The slot data (what AP gives the client) holds the seed, the options and the shuffled doors.
5. AP writes one **build file** per Spectrobes player into its output zip (`AP_..._P1_Name.apspectrobes`): the slot data, the
   item AP placed at each check with its owner, the starting items and a fingerprint of the logic table.
6. `randomize.py --ap-seed` builds the game from it: same seed and options, so the same shuffles; AP's placement instead of
   `fill.py`; the file's doors instead of a new draw. Cheats and other options that change no check can be added.

## The build file
**Why a file of its own:** AP's data file (`.archipelago`) holds the whole multiworld with every player's items, and
normally only the host has it. AP makes such a file per player for many games, and its website hands it to that player.

**The build stops with a message** if something doesn't fit: another world version or file format, options or values the
randomizer doesn't have, item or location numbers that aren't those of `ids.json`, doors that `problems()` refuses, other checks
than the logic table has, or a table whose fingerprint differs (then a shuffle or a rule is not what AP assumed). A
single-player seed is also played through in the randomizer's own logic. `world_version` in `archipelago.json` goes up whenever the
table, IDs or options change; `BUILD_FORMAT` in `world.py` when the file's shape does.

**Options that can't be given with it:** the seed and everything that decides checks, shuffles or placement: they come
from the file.

## Choices
- **Names:** areas and checks have readable names; IDs and the build file keep the codes ([names.md](../randomizer/names.md)).
- **Your own items are in the game itself** (*local* items). A check that holds your own item gives
  it at once, with its own model and box, as in a normal build. For the client this means:
  - it must never give an own item that the game already gave (it gets them from the server, `items_handling` `0b111`,
    but uses only the traps among them);
  - checks with own items are still sent, so the server and trackers know them;
  - two people can't share one slot, and a lost save doesn't get its own items back by itself.
- **Starting items** (`start_inventory`) are not in the patch: the client gives them.
- **Other players' items** are the Archipelago Item with the owner's name in the box ([fossils.md](../randomizer/fossils.md), *Archipelago Item*). Item-link
  group items count as another player's. Traps and what Archipelago calls filler have a box only at gifts and Stone Markers ([logic.md](../randomizer/logic.md), *Items without a box*): the build
  file's `tier` says which (`needed`, `useful`, `lowest`, `trap`; a file without it still builds). The option
  `sparkle_hint` uses the tier too ([fossils.md](../randomizer/fossils.md), *Sparkle hint*).
- **Item kinds:** an item some rule names is *progression* ([logic.md](../randomizer/logic.md), *Rules*; of the Expansion Cubes only
  the first copy, of the Battle Team Slots the first three). *Filler* is only the seven plain minerals, Lost Memos and Kyptos; weapons,
  gear, fossils, Rice Balls and the Evolve, Life, Attack and Guard Minerals are *useful* where no rule needs them.
- **Kinds of checks that are off** keep their own item: AP gets them as locked events, not checks.
- **"2 x Progressive ..."** counts as two copies (`collect` and `remove` in `world.py`).
- **`key_items_anywhere` off** holds the randomizer's key items at gifts and Stone Markers in your own game. In
  a multiworld they may still be anywhere in someone else's.
- **`key_items_important`** (on by default; if a file has this and `key_items_anywhere` both on, this one wins; which items
  and places: [logic.md](../randomizer/logic.md), *Key items in important places*). It turns `key_items_anywhere` off, and is
  itself off without gifts as checks. It uses AP's own tiers:
  - The important places are **priority** locations. The other Spectrobes checks take no item of another game that AP calls progression.
  - These key items go only to your important places, those of any other Spectrobes player, or a **priority location** of any
    other game. A game's priority locations are what its player set (`priority_locations`) or its world marks; with none, the key items stay
    out of that game. AP doesn't tell which places of another game normally hold a key item.
  - `stage_pre_fill` in `world.py` places them before AP's own fill (up to 20 tries, then an error that says what to change), so nothing
    else takes the places first. The Bridge Pass stays in the player's own game.
  - Needed fossils are `progression_deprioritized`: they may be at any check, yours or not. Another game's items of that
    kind may also be at your small checks.
  - `stage_fill_hook` in `world.py` fills the priority locations in AP's place, with AP's own steps. AP's last step would stop the
    whole generation ("No more spots to place 1 items") when the last fossil opens the way to every important place still free;
    here such a fossil goes to any check. `stage_post_fill` then locks the places, as AP does.
  - AP fills priority locations with progression first, so what the key items leave free goes to the other players' needed items.
- **Starting pair:** AP reads the word `random` as "any value", so the value is named `random_adults`
  there. `random` in a file still means random adults, and the slot data has the randomizer's name.
  The randomizer's own files take both names, weights and AP's `random` words too ([settings-window.md](../randomizer/settings-window.md), *Weights*), so one file
  works in both; AP rolls them its own way, so the same file gives other values there.
- **Doors that need an item** (`story_exit_items`, `zone_blockers`, `area_locks`; all off by default): Shards or passes
  become items AP places, and the gates and doors need them ([archipelago-locked-doors.md](archipelago-locked-doors.md)). Options that can't work together
  are switched off by AP with a warning that says why (`item_doors.settle`, also used by the build): all three with shuffled doors,
  the Shards without gifts, the side-door passes without deposits, `area_locks` without gifts or without room for its passes (deposits or
  random dig spots). The Bridge Pass always lands in one of the player's own first checks (`local_early_items`). The build refuses a file that has such a mix anyway.
- **Battle team slots** (`battle_slots`, off by default): four Battle Team Slots join the pool ([team-slots-lock.md](../randomizer/team-slots-lock.md)). They and the
  card-code items are switched off with a warning when there is no room for them ([logic.md](../randomizer/logic.md), *Item pool*).
- **Extra search team slots** (`search_slots`, on by default): two Search Team Slots, *useful*, join the pool the same way ([team-slots.md](../randomizer/team-slots.md)).
- **Log book checks** (`logbook_checks`; 0 = off; default 27, every kind): their flags are `["dig", 2432 + species number]` ([logbook.md](../game/logbook.md)).
- **Start screens skipped** (always): only how the game starts, no effect on checks ([menus.md](../game/menus.md)).
- **Empty checks** hold a mix of minerals, Rice Balls and Kyptos ([logic.md](../randomizer/logic.md), *Empty slots*).
- **Keyboard keys instead of swings** (`keyboard_moves`, on by default): only how the game is played, no effect on checks ([button-controls.md](../randomizer/button-controls.md)).
- **Skip tutorials** (`skip_tutorials`, on by default): no help pages or lessons; every check stays ([skip-tutorials.md](../randomizer/skip-tutorials.md)).

## The client
`apworld/spectrobes_origins/client.py`: AP's own `CommonClient` does the connection and the window; `ap_game.py` looks at the
game once a second by reading Dolphin's memory (`dolphin_mem.py`, Windows only, nothing to install).
- **What counts as done** (`check_flags.py`): a key, a talk bit, a story step that is over, or a dig-spot flag. Every check has
  one; the four IDs without are retired names that no seed uses.
- **Right game, right save.** A build from an AP seed carries a mark at `AP_BUILD` (multiworld, player, seed), and starting
  a new game in it writes the seed's mark into the save (`AP_SAVE`; `seed_mark.py`). Without both the client sends nothing and
  says why: another build, another multiworld, another player, a save from elsewhere. A save without a mark is **always
  refused**, so every seed starts with a new game in its own build.
- **When it reads**: an area is loaded, the player is in it, and two looks in a row found the right save. So nothing is
  sent from the title screen or a save half loaded.
- **Retry**: a check seen once stays seen, even if Retry takes its flag back before the server got it.
- **The win** is sent when story line 0 passes 7.9.1 (the last boss is beaten), again at each new connection. It is not sent
  during the ending, because the client reports only while the player is in control: it goes out about 2.5 minutes later,
  in the village at 7.10.2.
- **Received items** (`received_items.py`, `ap_game.Giver`): the game gives them itself. The client leaves a *letter* in RAM
  (`0x81759840`); code in the build gives what it says with the game's own functions and raises the counter in `AP_SAVE`,
  both in the same frame. The client always hands over the item after the counter, so Retry, an older save or a crash
  can neither lose nor double one. A letter for another counter or save is refused.
  - Items wait during a talk and while the pause menu is open. Starting items come when you first control Rallen.
  - The client's window names each item once ("Received X from Jeena").
  - **Item box in the game** (`ap_boxes.py`): an important item also gets the game's own "Obtained: ..." box, once it is
    in the save and the player is walking about freely (not during the pause menu, a save point's menu, a talk or a fight).
    - Which items: the ones that show a box at your own dig spots (`received_items.boxes()` asks `logic.shows_box` and `placed_deposits.DigRows`):
      weapons, key items, passes, Coordinates, Shards, Expansion Cubes, cleaned fossils. Not Lost Memos, minerals, Rice Balls,
      Kyptos or uncleaned fossils, nor starting items or items given again after Retry. An item without a name in this build
      (a pass without the locked doors' option) gets none.
    - One at a time with a pause in between, at most 5 waiting; the rest are only named in the client's window.
    - The box is only for show: closing the game or loading a save drops the waiting ones, never an item.
    - The client writes into the build's own list of waiting boxes (`itemboxes.py`), so the game needs no extra code. A build
      with no other player's item in it has a narrower list and gets no box.
  - The game's own limits hold: a second copy of a Lost Memo counts as received, but you keep one.
  - A cleaned fossil waits while the storage is full, and so do the items after it; the client says so.
  - Not-progressive Expansion Cubes from others use the last cube rows, those in your own game the first.
  - The order of the items a save already has is kept on the player's computer: a server that crashed without saving can
    list them in another order. Only what the server lists is given, since a seed can be hosted twice.
- **An older save** (`ap_game.Mender`): random dig spots the player had dug but the loaded save lacks are marked as dug
  again, and their own finds given back. The letter names the spot's bit too, and the game sets it in the frame it gives the item, so
  no spot is marked without its item or paid twice; the counter stays. The client remembers what it saw dug (`...-dug.json`), and
  the server must have the check too, so a release at the end marks nothing. A new game in the same seed gets them too.
  - Limits: only random dig spots, not gifts, Stone Markers, deposits or Lost Memo spots. Spots of the area you stand in change when
    it loads again (until then one can be dug once more, for one extra piece). No more than 99 of a mineral fit. A build that lacks
    the code is left alone (build again).
  - Cost: one look a second takes the client about 0.5 ms, with or without 1,665 dug spots.
- **Death link** (`death_link` in the player's settings, off by default; `/deathlink` in the client turns it on or off):
  [archipelago-death-link.md](archipelago-death-link.md).
- **Traps** (`trap_percentage`, `trap_link`; `ap_traps.py`): [archipelago-traps.md](archipelago-traps.md).
- **Double-click to play** (`build_game.py`): opened with an `.apspectrobes` file, the client runs the randomizer with
  `--ap-seed FILE --play`, which starts Dolphin, and connects with the address and name in the file. The randomizer is
  `Spectrobes Randomizer.exe` (needs no Python; [settings-window.md](../randomizer/settings-window.md), *The .exe*) or the project folder, where the player's own
  Python runs `randomize.py`. It asks for it once (`/randomizer PATH` changes it; `/play` builds and starts again).
  - If Dolphin runs this seed's build already, nothing is built; if it is open with anything else, it must be closed first,
    since a build replaces the files a running game is played from.
  - A file made on your own computer has no server address: type it in the client.
- **Hints for the Tracker:** the client follows the server's list of hints (`_read_hints_TEAM_SLOT`) and saves those that name one of the player's own checks,
  not found yet, where the randomizer's Tracker tab reads them ([check-tracker.md](../randomizer/check-tracker.md)).
- **Tick lists of names:** `disc_colours` and `shiny_colours` are lists in a player's `.yaml`, or `all` / `none`.
- **World versions must match**: the client refuses a seed made with another version of the .apworld, and doesn't take
  or remember a randomizer of another version. The `.exe`'s version is read from the file, without running it (`EXE_MARK`).
- **The window shows little:** connecting and disconnecting (server and game), items you find, send
  or receive, deaths, chat, and what you must do something about: a wrong build or save, a failed build, full storage.
  Loading, scenes, other players' items among themselves and the randomizer's output go to the log file only.
- **Dolphin's *Emulation > Reset* takes the build out** (the memory patches and the build mark are gone afterwards).
  The client says so; closing Dolphin and `/play` helps. Likely true for every build.

### The client and Retry
Dying and choosing Retry puts the save data back as it was on entering the area ([archipelago.md](archipelago.md), *Kept after
Retry*). For the client:
- **A story scene's check goes back**: the scene plays again and the check is sent again. The server counts each check
  once, so another player never gets the item twice. The client must not take the cleared flag for "not checked".
- **Items received since entering the area** are lost with the save data. The counter lies in the save data too and goes back
  with them, so the client gives them again.
- **Your own item from a story scene**: the scene gives it itself (local items, *Choices*), so it goes back with the save
  data and the replayed scene gives it again. The client must not give it too.
