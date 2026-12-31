# Check tracker (the Tracker tab)

The second tab of `Randomizer.pyw`: a map and list of the checks, and which of them are done or reachable. It needs no Archipelago server.

Tools: randomizer/tracker_tab.py, randomizer/check_tracker.py, randomizer/area_maps.py, randomizer/story_areas.py | See also: [settings-window.md](settings-window.md), [logic.md](logic.md), [archipelago-world.md](../archipelago/archipelago-world.md)

Not to be confused with the key-item tracker inside the game (`tracker.py`, [menus.md](../game/menus.md)).

## What it shows
- **Left:** planets and areas in the game's own names ([names.md](names.md)), with checks done and checks reachable now.
- **Map:** the chosen area with one mark per check. Checks closer than 15 pixels share a mark with a
  number (a ring of ten deposits, for example). The mark has the colour of its best check, and the number counts only
  the checks of that colour: a green 5 becomes 4 when one is done. Clicking a mark selects its checks in the list.
  A small yellow "!" on a mark: at least one of its checks can be reached but needs a child Spectrobe the search team doesn't have; the list says which.
  Paler floor is walkable ground the game leaves off its own map: side rooms and hidden corners, often a Stone Marker's.
- **List:** each check by its readable name ([names.md](names.md)), in the colour of its state: *Reachable now*, *After more story* (it says so), *Not yet* (with what it
  needs, e.g. "first get a child: Water") or *Done* (with the item it held). The key above explains the colours. An item is never shown before its check is done (except after a hint, below), and nothing says where to find one.
- **Hints** (Archipelago games): once somebody in the multiworld has used a hint that names one of your checks, its mark gets a small purple "?" and the
  list says "hinted: Hookshot for Jeena". The search finds these words too. "(wanted soon)" or "(not wanted now)" is the priority the receiver gave
  it. The Tracker can't ask for hints itself. Done checks lose the sign.
- *Show the area I'm in* follows the player from area to area; *Hide done checks* and *Only what I can reach now* shorten list and map.
- **You:** a pink arrow, pointing the way the player faces, updated five times a second. The same arrow stands before your own area in the
  list, also while you look at another one, with "You are in ..." above it. An area without checks (the ship), or in a planet that is folded
  up, gives it to the planet. During a story scene it stays where you were.
- **Where the story goes next:** *Show where the story goes next*, off until ticked and remembered, puts a purple flag before the area that
  moves the story on, and a line such as "Story: next in Thunder Crag (Doldogo)." above the list. It names the area only, never a door that leads there.
- **Two levels:** Desert Ruins 5 is drawn as *Upper level* and *Lower level* side by side, each with its own marks (*Maps*, below).
- **Doors:** a brown doorway per way out, with the area behind it. A shuffled door shows "?" until the player has been through it, from
  either side. Clicking a door with a name shows that area. *Show where used doors lead* turns the names of
  shuffled doors off, for players who map them on their own; used doors are still remembered, so turning it on again shows them all.
- **Search all areas:** every word must be in the check's name, area, state or (once done) item; the first 100 are listed. Picking one shows its map.

## How it knows
- **The seed:** `output/randomizer/fill.json` of the last build. It holds the build's logic table (`table`), the item at
  every check, and for an Archipelago seed the build's mark (`ap_build`). A new build is picked up by itself.
  If a `fill.json` has no table, build the seed again (same seed and options, same game).
- **Where the save is:** the tab follows the game's own pointer (`game_ram.read_save`), since the save block can move.
- **Done checks:** the done flags the Archipelago client uses too (`facts.json`, `live/ap_game.py`), read about once a
  second. Nothing is ever written to the game.
- **Hints:** the Archipelago client writes them to `output/hints/<the build's mark>.json` beside the build's folder at each change (`save_hints` in
  `client.py`), and the tab looks at that file about once a second. The client must know where the randomizer is (`/randomizer`, or a double-click on the
  seed's file).
- **Items held:** what the done checks gave, every item the save ever had (inventory "count ever got"), and the
  species in the log book, the team or the Lab as their fossils. So items from other players and starting items count without a server.
- **Reachable now** is `logic_table.sweep` without any story step the save hasn't passed; **After more story** is
  the same sweep with them. *Needs* is a smallest set of missing things, found by leaving out one at a time.
- **A story gift counts before its talk.** Its rule is the step its own talk sets, so by the rule alone it would turn green only
  while it is being given. So the gifts of the next story step the table has are *Reachable now*, with the note "next in the story", if that
  step's area can be reached and nothing it needs is missing (`Seed._story_gifts`). It can still be several talks or a dungeon away: the table skips
  steps. Only gifts whose done flag is a story step up to that one count, so dig spots and other talks that open after it stay *After more story*.
  Two steps in a row in one area count as one talk (Kotetsu's Expansion Cube and Blue Mineral, 1.6.6 and 1.6.7).
  Lost Memos 11 and 12 are green from 2.2.0, and their talk comes after it.
- **Talks on offer from a step the table doesn't have** count from that step (`Seed._offered`, `logic_table.GIFT_STEPS`): Kotetsu's Cosmo Glove from
  1.11.0, though its rule says 1.11.5. The logic that places items keeps the stricter steps.
- **A child Spectrobe** (also an evolved one, or a species for a log book check) counts for *Reachable now* only once the player has its
  fossil, the child itself or its log book entry; fossils that could be dug don't count. Such a check is *Not yet*, in the counts and marks too.
  Every species counts, also Komainu (Fire; every new game has him) and Tekka, whom the logic table doesn't name (`name_every_child`).
- **A child not on the team:** the check stays *Reachable now*, in the counts too, with a note (`Seed.todo`):
  "needs a Sky child: awaken your fossil first", "... put one in your search team" (he is in the Lab) or "... you have none right now" (he
  evolved, for example). At Icicle Cavern's ten deposits it says "a flying Water child". The team, the Lab slots, the bag and the Lab's fossils are read each second (`children`); the fossils may also hold a block with
  only minerals (number 35, skipped). Any child of the team counts, not only the one that is out: the player can call another one while walking.
  Kotetsu's shield gift names the species he still wants to see (story line 13). Log book checks get no note: they are the awakening itself.
- **The next story area:** `story_areas.py`, a table read from the game's scripts: the area whose event moves each step on. Four kinds of step
  are set by hand (`BY_HAND`): after the talk that sends you to another planet it names that planet's landing area; 3.2.0 names Frozen Cave,
  whose far side has the event; 3.5.0 is "open any Stone Marker"; at 7.4.1 walking into the ship is enough.
- **The player:** `game_ram.find_position` and `facing`; story versions of an area count as that area.
- **A used door:** the area before, the area now and the entrance the game put the player at (stage manager) must all fit one shuffled
  door, so the ship, story moves, warps and loading a save don't count. The entrances come from `warp_shuffle.exit_changes`, as in the
  build. Used doors are kept per seed in `output/tracker_doors.json` (`DoorNotes`). The game is also followed while another tab is shown.
- **Outside an area** (e.g. saved and quit to the title), the counts stay, with "Showing what was seen last, until you are back in an area."; only the arrow goes.

## Limits
- A normal build has no mark in memory, so the tab takes any save in the game for one of the last build. Building
  another seed without playing it shows the wrong items. An Archipelago build and its saves are recognised.
- 42 of the 69 gifts have no one place (story scenes, people who move): they are in the list only. Expansion Cubes 3 and 4 are gifts in the logic table
  but dig spots in the game, so their marks stand at `VR_CUBE_01` of the area's collision file (`check_tracker.places`).
- A door used while the randomizer's window is closed isn't noticed: go through it once more.
- The story flag stops at the last boss: what comes after it isn't followed. The Krawlosphere has no checks and so no row: only the line names it.
- Two saves of the same seed share their used doors.
- Items and weapons given by cheats look like found ones, so more checks can show as reachable.
- It is as strict as the logic table: at the very start it calls the rice balls in The Stuffed Belly reachable, though the
  story opens the village a little later.

## Maps
`area_maps.py` reads the game's own minimap models ([formats.md](../game/formats.md), *Minimap models*) each time from the unpacked
game. They are game data: never committed, packed or saved elsewhere. First-time setup unpacks them (`setup.MAPS`, 2 MB);
if maps are missing, press *Setup...* and *Set up* once more. All 107 areas' maps can be read.
The paler ground is the area's collision floor (`area_maps.ground`). It stands in for a map that isn't unpacked, with a line saying so.

The maps of Slayso and Desert Ruins 4 to 6 (22 areas) have files ending in `_mmap` or `_map`, not `minimap`. Each piece of a map has its own
place, turn and size, which must be applied.

**Floors on top of each other:** `area_maps.LEVELS` names the heights at which such an area is cut. Its levels are drawn side by side at one
scale, and each check, door and the player goes to the level of its own height. Where the stairs join the levels isn't shown.
- Only Desert Ruins 5 (`MEN_ISEKI_E`) needs it: no other area has checks where two floors lie more than 60 apart, except three spots in Glacier
  Valley at a cliff's edge above the valley floor, where the map is clear as it is.
- Desert Ruins 4 also has two heights (0 and -78), but no room of its map lies on another. The six Ancient Devices cross over themselves and hold no checks.

**Not verified in the game:** the arrow and the flag in the list, and the two levels.
