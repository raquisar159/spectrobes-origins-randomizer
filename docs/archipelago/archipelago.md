# Archipelago logic and save flags

How Archipelago's logic works, how the randomizer follows its model, and which save flags tell that a check is done.

Tools: live/game_ram.py (flag addresses) | See also: [exits.md](../game/exits.md), [items.md](../game/items.md), [story-progress.md](../game/story-progress.md), [fossils.md](../randomizer/fossils.md)

Archipelago (AP) is a multi-game randomizer: each player's game is a *world*, and items from every
world are shuffled across all of them. This page's AP facts are from AP's `main` branch, commit `9694ed3`
(2026-12-20): its docs *world api*, *adding games*, *apworld dev FAQ* and *rule builder*, the code files
`BaseClasses.py` and `Fill.py`, and the worlds `apquest` (AP's teaching example) and `tww` (The Wind Waker,
a GameCube game played in Dolphin).

## The logic model
Five pieces describe a game. None of them is about map coordinates; they only say *what needs what*.

| AP piece | What it is | Spectrobes example |
|---|---|---|
| **Region** | A group of places that share the same requirements. Doesn't have to be a real map area. | "Wii Sougen", "Haven Village" |
| **Entrance** | A one-way link from one region to another, with a rule. Regions have no rules; their entrances do. | Ship menu → a planet; a door that opens on a story step |
| **Location** | A place that gives one item (a "check"), inside a region, with its own rule if it needs more than reaching the region. | A dig spot, a script gift, a card-code reward |
| **Item** | What a location gives. Every item has a classification (below). | A fossil, a key item, a mineral |
| **Rule** | A yes/no test on the current *state* (the items collected so far). | `has("Torgapod")`, `has_all(...)`, `count("X") >= 3` |

- **Origin region** ("Menu" by default): where logic starts. AP assumes the player can always get
  back to it (save and quit), so it's always reachable.
- **Events**: a location and item with no ID that exist only during generation, e.g. "Beat boss
  X" giving "Boss X Defeated". They mark story steps that open many things at once, and the goal.
  The story steps of [story-progress.md](../game/story-progress.md) are natural events.
- **Goal**: `completion_condition`, usually "has the Victory event".
- **State** (`CollectionState`): a count of every progression item collected, plus a cache of
  reachable regions. Reachability is a breadth-first search from the origin through every entrance
  whose rule passes; a location is reachable if its region is and its own rule passes.
- **Item rules** (separate from access rules): "this item may not be placed here", e.g. no
  progression in a shop slot. **Excluded** locations get only filler; **priority** locations are
  made to hold progression.

### Item classifications
- `progression`: may be needed to progress. **Anything a rule mentions must be progression.**
- `useful`: good to have, never required. `filler`: everything else. `trap`: bad for the player.
- `progression_skip_balancing` / `deprioritized`: progression that comes in many copies
  (currency, tokens), kept out of early-sphere balancing and priority spots.

### Rules AP's logic depends on
- **Nothing can ever go out of logic.** Once a region or location is reachable it stays reachable;
  getting an item can only open things. Missable or one-time checks must be made repeatable,
  dropped, or written only for the repeatable route.
- **Items equal locations** in number; extra locations get filler.
- **Any item can arrive any number of times, at any moment**, and the game must cope.
- **Soft logic is fine**: logic should say what's *fun*, not just what's possible, e.g. "needs
  level 30 creatures for this boss" even if a good player could do it sooner.
- A rule on an entrance that asks "can reach region X" must be registered as an *indirect
  condition*, or the search can miss it. Prefer item and event checks.

## How items get placed (the fill)
AP uses **assumed fill** (`fill_restrictive` in `Fill.py`), not "walk forward and place":
1. Shuffle all empty locations and the item pool; split items into progression, useful, filler.
2. Pre-placed items go first (locked items, "early items" that must be in sphere 1, plando).
3. Take one progression item. **Assume the player already has every other progression item not yet
   placed**, sweep to find everything reachable with that, and put the item in one of those
   reachable empty locations. Repeat. This guarantees no item ends up locked behind itself.
4. On a dead end, swap with an item placed earlier and retry; if that fails, the seed fails
   (`FillError`) and the generator tries again with another seed.
5. Fill excluded locations with filler, then everything else with useful and filler items.
6. **Accessibility** option: `full` (every location reachable), `items` (every item, not every
   location) or `minimal` (just beatable).
7. **Spheres**: the playthrough in rounds. Sphere 0 is what you can reach with nothing; each next
   sphere is what the previous one's items open. The spoiler log and *progression balancing* (moving
   progression earlier so no player is stuck waiting) are built on spheres.

## How an AP world is built
A world is a Python package (`worlds/<game>/`, shipped as a `.apworld` zip) with a `World` class:
- `item_name_to_id`, `location_name_to_id`: fixed names and numeric IDs (1 to 2^31-1 suggested).
  The server and client only ever speak in these IDs.
- Steps AP calls in order: `generate_early` (read options) → `create_regions` (regions + locations)
  → `create_items` (item pool) → `set_rules` → `connect_entrances` (entrance shuffle goes here) →
  fill (by AP) → `generate_output` (the patch file) → `fill_slot_data` (settings the client needs).
- `options.py`: the player's YAML settings (Toggle, Choice, Range...).
- Rules: the newer **rule builder** (`Has("Sword") | HasAll("Key 1", "Key 2")`, with option filters)
  is preferred over plain lambdas; it can explain rules to players and cache results.
- Tests: each world ships unit tests of its logic (`assertAccessDependency`).
- Docs: a game-info page and a setup guide.

## The client
A separate program connects the running game to the AP server by websocket. It must:
- Notice when a location is checked (read flags in RAM or the save) and send it, including checks
  made while it was offline.
- Give received items to the player at any time, keep an index of received items, and resend
  after reconnecting.
- Tell the server when the goal is done.

The Wind Waker shows how a Dolphin game does this: `TWWClient.py` uses the
`dolphin-memory-engine` package to read flag bitfields per stage (chests, switches, pickups) to
detect checks, and writes item IDs into a small "give item" slot that a game patch then hands
out. Its world writes a `.aptww` patch file that the player applies to the ISO.
This project's `tools/live/dolphin_mem.py` reads and writes memory with the standard library.

AP has two styles: **remote items** (every check goes through the server, even your own items; allows
two people on one slot) and **local items** (your own items are in the patch, so solo play works
offline). This game uses local items ([archipelago-world.md](archipelago-world.md), *Choices*).

## How the randomizer maps to AP
| AP needs | Here |
|---|---|
| Regions and entrances | `exits.py`: every load zone, from the game files |
| Locations | `items.py`: every dig spot, 64 script gifts, 33 Stone Markers, 35 card codes |
| Events and gates | [story-progress.md](../game/story-progress.md) (`track.py`): what each story step gives and sets; [key-items.md](../game/key-items.md) (the game's own gates), [progress-blockers.md](../randomizer/progress-blockers.md) (the added ones) |
| Logic data | [logic.md](../randomizer/logic.md) (`tools/randomizer/logic.py`): regions, entrances, locations and rules as plain Python data |
| Stable names and IDs | `ids.json` ([logic.md](../randomizer/logic.md), *Stable IDs*); game item rows can't tell cleaned fossils or amounts apart |
| Fill | `fill.py` ([logic.md](../randomizer/logic.md), *Item fill*); `placed_items.py` makes the game give the placed items |
| Spotting checks | save flags, see *Spotting checks* below |
| Giving items | write the inventory record in RAM (`game_ram.INVENTORY`, via `dolphin_mem.py`) or call the game's `CardCode_GiveItem` (`0x80392170`). Handovers that are only an event bit (the Expansion Cube) need that bit set instead |
| Other players' items | "Archipelago Item", with its own model and picture (`ap_item.py`, [fossils.md](../randomizer/fossils.md)) |
| Output patch | Riivolution patch from `randomize.py` |
| World, options and client | [archipelago-world.md](archipelago-world.md) |

## Spotting checks: which save flags mark a location done
The game keeps its done-flags as **bit sets** inside the save. Bit *n* of a set is byte
`start + n // 8`, bit `n % 8`, lowest bit first (like the log book). RAM is usually `0x812A153C` + save offset,
but the save block moves with the heap (0x430 higher in one Archipelago build), so tools read it
with `game_ram.read_save`, which follows the game's own pointer (`0x807825BC`).
The constructor (`0x8012F678`) gives every set its start and size; the set numbers are the ones the script
commands pass (`enableKey` uses set 3, `talkHeard` set 6, `enableMeet` set 0).

| Set | What scripts call it | Save offset (RAM) | Size | `game_ram` |
|---|---|---|---|---|
| story lines | `story(N)`, `advanceStep(N)` | `+0x174 + 3*N` (`0x812A16B0`) | 19 lines x 3 bytes | `STORY_LINES` |
| 2 | item card code used | `+0x1AD` (`0x812A16E9`) | 8 bytes | `CODE_BITS` |
| 3 | `enableKey` / `keyEnabled` n | `+0x1B5` (`0x812A16F1`) | 36 bytes (288 keys) | `KEY_BITS` |
| 6 | `talkHeard` n | `+0x1D9` (`0x812A1715`) | 168 bytes | `TALK_BITS` |
| 7 | tutorials shown (no script) | `+0x281` (`0x812A17BD`) | 20 bytes | `TUTORIAL_BITS` |
| 8 | none found (no script, no code) | `+0x295` (`0x812A17D1`) | 12 bytes | |
| 0 | `enableMeet` / `meetEnabled` = log book | `+0xA66` | 40 bytes | `LOGBOOK` |
| 1 | the Database at save points (no script) | `+0xA8E` (`0x812A1FCA`) | 40 bytes | |
| 4 | the game: none, never given storage; randomizer: `enableKey` / `keyEnabled` n from 288 up (*Storage for dig-spot flags*) | not in the save block (`0x806B63F0`) | 320 bytes | `DIG_FLAGS` |
| 5 | none: never given storage | | 0 | |

A story line is (chapter, section, step), one byte each. The 19 lines are exactly the ones scripts
use (0 to 18). Line 0 is the main story (its chapter is the planet). Line 15 records the Stone Markers
(monuments). The "event bits `+0x1D0`-`+0x290`" of [story-progress.md](../game/story-progress.md) are the key and
talk sets.

- **Keys:** mineral deposit *d* is `enableKey(158 + d)`, which is bit *d* + 6 of `+0x1C8`.
- **Card codes:** the bit number is the card number of the item code (`CardCodeRewards`, first `u32`):
  1-10 and 32-35 for the 14 item codes.
- **Sets 1, 4, 5, 7, 8** (from the code and save files, not verified in the game): the constructor makes all
  9 set objects but points only 0-3 and 6-8 at the save; 4 and 5 keep a null pointer and size 0, and no code
  reaches them through `Game_Get`. Readers ask the save side for a set by number (`SaveSide_FlagSet`) or
  through its getters (`SaveSide_Set0`-`Set8`).
  - **Set 7, tutorials** (likely): about 25 places read bit *n*, and if it is off show tutorial
    page *n* (`HelpWindow_SetPage(window, n)`) and set the bit; e.g. the Lab database shows 39-43
    (`LabDatabase_Tutorials`), the evolution pedestal checks 31-32. No location: a client can ignore it.
    Pre-setting it hides the menus' pages only, not those scripts show:
    [skip-tutorials.md](../randomizer/skip-tutorials.md).
  - **Set 1, the Database at save points** (likely the pages already opened, so no more "NEW"): one bit per `ActorTable` row like the log
    book, used only for Spectrobe rows 186-236; `LabInfo_MarkForm` sets the row from
    `LabFormActorRows` when a form is picked on `labo/info/labo_select00`, and that screen also
    reads set 0. Not a location.
  - **Set 8** (likely unused): its getter has no caller and no `SaveSide_FlagSet` call passes 8.

### Done flag per kind of location
| Kind (`items.py`) | Done when | Persistent? |
|---|---|---|
| Property mineral deposit (100) | key 158 + *d* (= `+0x1C8` bit *d* + 6) | yes |
| Memo fossil spot (`KASEKI_M`, 20) | game: nothing, spots refill on every area load ([fossils.md](../randomizer/fossils.md)); randomizer: **key 1-20** (below) | yes, with the randomizer |
| Random fossil / mineral spot | game: nothing (refills from a weighted pool); randomizer with `fossil_spots` / `mineral_spots`: **key 288 + *n***, set by the first dig (*Keys 288 and up*) | yes, with the randomizer |
| Monument weapon (33) | game: you own its weapon (`initialize`: `itemCount>(weapon, 0)` sets the monument to "used"; weapon rows 1-49 of the inventory); randomizer: **key 56-88** (below) | yes, with the randomizer |
| Story gift (36) | its story line is past the gift's step (`story(0) == 1.6.7` → done once line 0 > 1.6.7) | yes |
| Talk gift, Lost Memos (most) | `talkHeard(t)`, *t* = the talk whose end gives the memo (e.g. 317 for Memos 8 and 29) | yes |
| Blacksmith Cosmo Glove / Shield | story line 13 past 0.1.2 / 1.3.2 | yes |
| Item card code (14) | code bit = the reward's card# (1-10, 32-35) | yes |
| Spectrobe card code (21) | no bit: "already have" = a Spectrobe of that kind with that skin in storage | no: release it and the code works again |
| Fixed dig of Expansion Cube 3 / 4 | hidden once you own the cube; installed = key 144 / 145 then cleared ([key-items.md](../game/key-items.md)) | via item count |

Weapons are ItemTable rows 1-49 in the same inventory block as other items: "owns weapon" is its
count (save `+0xAB8 + 12 x row + 4`) != 0, and `+8` is how many were ever obtained ([formats.md](../game/formats.md),
*Save inventory and weapons*).

### Flags of our own
`tools/randomizer/doneflags.py` adds these in every build.

**Free keys.** No script uses keys 0-23, 56-89, 92-93, 141 or 260-287 (all decoded scripts). Game
code outside scripts doesn't either: only the four script commands call `GameData_SetFlag`, and
the only code that asks the save for set 3 besides `keyEnabled` is `Debug_KeyTableLoop`, which
throws the answer away.

**The game's own key names.** `DB/KeyTable` has 260 rows, each a string id: key *k* = row *k*-1
(key 55 = row 54 "Volcano D fire door", key 158 = row 157 "grassland memo mineral 1"; read with
`decoded/DB/KeyTable.tsv` and `StringEngTable`). The free ones are leftovers of an older design:
keys 1-23 "feature" keys (battle Spectrobe, weapons, VR, excavation, planet travel, card input),
**56-89 "super-form stone monument (for S000-S033)"**, 92-93 gold/silver Komainu, 141 "property
door opened", 260 a stray row. Keys 261-287 have no row, and set 3 might hold only 260 bits
(36 bytes = 9 words), so the randomizer doesn't use them.
Taken: 1-20 (memo spots), 56-88 (monuments), 21 (the tavern Rice Ball, *Rice Ball checks*).

**What the randomizer patches.** The keys are fixed (not per seed), so a client can rely on them.
- Memo fossil spot: a new event in the area's script, `doneFlagMemoDug: when treasureDug(n)
  enableKey(k)`, *n* = the spot's `.STG` section 2 index. This is how the game records mineral
  deposits (`get_mm01..10`). `treasureDug` is true once per dig, and every dig sets the key again
  (no harm). None of the 20 area scripts exits, so the event is always live. With `memo_spots` on, the
  key also decides what the spot gives next time ([fossils.md](../randomizer/fossils.md), *Lost Memo spots as checks*), and where the script
  gives the item, that event (`placedMemoItem`) sets the key instead.
- Monument: `enableKey(k)` added at the end of its `GetItemInfo` event (the one with `addItem`).
- `script_ops.Script.to_bytes()` writes a script back (all 622 loadable scripts come back
  byte-for-byte); the patched files are larger than the originals, which Riivolution's folder
  replacement allows.

| Key | Memo fossil spot (area script, `treasureDug(n)`) | Key | Monument (`SCRIPT/<area>_monument`, weapon) |
|---|---|---|---|
| 1 | `wii_tyakuriku` (5) | 56 | `wii_tyakuriku` Yagi Sword |
| 2 | `wii_hakkutu` (5) | 57 | `wii_hakkutu` Buto Sword |
| 3 | `wii_hasi` (5) | 58 | `wii_hasi` Zaza Sword |
| 4 | `wii_tihoumura` (4) | 59 | `wii_sougen` Spika Axe |
| 5 | `dol_taizyu` (2) | 60 | `wii_huzityaku` Zeni Lance |
| 6 | `dol_megumi` (2) | 61 | `wii_tihoumura` Gorb Zapper |
| 7 | `dol_taki` (2) | 62 | `wii_sando` Goka Cannon |
| 8 | `dol_numa` (4) | 63 | `dol_kairou` Dongu Cannon |
| 9 | `dol_doukutu` (3) | 64 | `dol_taizyu` Torga Lance |
| 10 | `kog_setugen` (4) | 65 | `dol_numa` Flora Blaster |
| 11 | `kog_doukutu` (2) | 66 | `dol_doukutu` Zapp Lance |
| 12 | `kog_isekimae` (2) | 67 | `dol_takadai` Totsu Glove |
| 13 | `men_iseki_b` (21) | 68 | `dol_iseki` Sabo Shield |
| 14 | `men_iseki_c` (9) | 69 | `kog_setugen` Paga Blaster |
| 15 | `men_iseki_d` (5) | 70 | `kog_kurebasu` Shaka Axe |
| 16 | `sla_tyakuriku` (1) | 71 | `kog_siren_a` Uka Glove |
| 17 | `sla_f001` (0, `SLA_TOWER_001`) | 72 | `kog_iseki_a` Ryga Sword |
| 18 | `bah_kazan_a` (2) | 73 | `men_tyakuriku` Shima Glove |
| 19 | `bah_kazan_c` (0) | 74 | `men_sabaku` Dongiga Axe |
| 20 | `bah_kazan_d` (4) | 75 | `men_iseki_b` Koma Axe |
| | | 76 | `men_iseki_c` Zuwa Glove |
| | | 77 | `men_iseki_d` Pepe Sword |
| | | 78 | `men_iseki_e` Maya Lance |
| | | 79 | `men_iseki_f` Opto Blaster |
| | | 80 | `sla_tyakuriku` Aoba Blaser |
| | | 81 | `sla_f002` Tote Glove |
| | | 82 | `sla_f102` Flame Blaster |
| | | 83 | `sla_f203` Mizu Zapper |
| | | 84 | `sla_f503` Bombza Axe |
| | | 85 | `sla_f802` Scara Cannon |
| | | 86 | `bah_tyakuriku` Hiko Cannon |
| | | 87 | `bah_kazan_b` Leo Zapper |
| | | 88 | `bah_kazan_d` Tekka Shield |

`python tools/randomizer/doneflags.py` prints the same table from the code.

- The monument reads the Cosmokey once, when the area loads (`changedMonument`). In the unmodified game one
  given in RAM after the load only gives the "no Cosmokey" talk until the area is reloaded; every build adds
  a live event for this ([live-key-checks.md](../game/live-key-checks.md)).
- In the unmodified game `initialize`'s "used" state (`itemCount>(weapon, 0)` → state 181) never sticks: a
  marker opens again on every area load and gives its weapon again (harmless, a weapon can't be owned twice).
  The randomizer's `changedMonument` asks `keyEnabled(k)` first
  ([logic.md](../randomizer/logic.md), *Checks give their placed items*).
- A save made without the randomizer lacks these keys.

### Storage for dig-spot flags
The random dig spots as "first dig" checks ([logic.md](../randomizer/logic.md), *Kinds of checks*) need one flag per spot:
129 fossil + 1,703 mineral spots = 1,832 bits = **229 bytes**. The free keys hold about 90 and set 8
holds 96, so neither is enough. The flags are in the **Wi-Fi ranking block**, which is saved with the game.

**What the save file holds** (`gmdt00.bin`, 0xAF40 bytes, built by `Save_BuildFile`, read back by
`Save_LoadFile`):

| File offset | Size | From RAM | What |
|---|---|---|---|
| +0x0000 | 4 | | header (not looked at) |
| +0x0004 | 0x87F8 | save block (`Save_WriteBlock` copies it) | the game data: everything `game_ram.SAVE` covers (its second copy at +0x8820 is in RAM only) |
| +0x87FC | 0x48 | `0x806B3DF8` | Wi-Fi state (`FUN_803711f0` returns it) |
| +0x8844 | 4 | | never written (cleared) |
| +0x8848 | 0x26F8 | `0x806B3E50` (`SakeRankings`) | Wi-Fi rankings: 29 records of 0x158 bytes |

The 0x26F8-byte block is not story flags. Its code uses the debug name `[SakeStorage]`
(Nintendo's Wi-Fi leaderboard service, shut down in 2014). Record *r* = `0x806B3E50 + 0x158 r`
(`SakeRank_Record`): 8 rank entries of 0x28 bytes (+0x000-+0x13F), a timestamp (+0x140), the
entry count (+0x148), the player's own rank (+0x14C), +0x150 a u32, two "valid" bytes (+0x154, +0x155).

**Who touches it** (every lis/addi of `0x806B3E50` in main.dol):
- Written: `SakeRank_Download` (fills one record's 8 entries from a Wi-Fi download, reached only
  through a callback table at `0x803BE2CC`), `SakeRank_Event` case 4 (+0x148 / +0x14C, also Wi-Fi),
  `FUN_80371090` (+0x140-+0x155 after an upload).
- Read: the ranking screen (`RankingScreen_Fill`, shows `count` entries, so a record with count 0
  shows none) and the ranking menu (`FUN_80380884`, +0x150).
- Cleared (`SakeRank_ClearAll`): only by the two new-game paths of the save-file list
  (`FUN_802AC698`, `FUN_802ACA38`), and the file copy on new game (`SakeRank_Clear`).
- Saved: `Save_BuildFile` copies all 0x26F8 bytes into the file on every save; `Save_LoadFile`
  copies them back on every load.

**Unused in practice:** the block is zero in the game. Nothing outside the Wi-Fi code writes it, and with
no Wi-Fi server nothing does.

**The flags: record 28's entry area.** RAM `0x806B63F0` (= `0x806B3E50 + 28 x 0x158`), file
`gmdt00.bin` +0xADE8, 0x140 bytes = 2,560 bits; dig-spot flag *n* = byte `n // 8`, bit `n % 8`
(LSB first, like the other sets). 229 bytes fit with 91 to spare. It is fixed RAM (main.dol's data, not the
heap), so a client reads the same address every boot. Which ranking record 28 is was not looked up;
a player who uses Wi-Fi rankings through a replacement server (if one supports this game) would have that
record overwritten by a download.

`tools/randomizer/spot_checks.py` adds one event per spot in its area's script
([fossils.md](../randomizer/fossils.md), *First digs as checks*). A spot's *n* is its place among all
random dig spots in `ids.json` (`spot_checks.flag_numbers()`), which only grows at the end, so a
client can work out every flag from the committed file. The first dig gives the placed item only, not the
normal find as well.

### Keys 288 and up
`tools/randomizer/digflags.py` adds this in every build.

**Who has which:** dig spots 288-2119; log book checks 2720-2748 (2720 + species number,
[logbook.md](../game/logbook.md)); 2752-2847 hold the Archipelago item counter and seed mark: never use those.

Dig-spot flag *n* is script key **288 + *n*** (`digflags.dig_key(n)`; keys 288-2847):
`enableKey`, `disableKey` and `keyEnabled` with such a key use flag set 4, stored at `DIG_FLAGS`.
Keys 0-287 stay in set 3.
- **How a script's key gets there:** `enableKey` hands (set 3, key) to
  `GameData_SetFlag`, which queues both as plain u32; `FlagQueue_Apply` later asks
  `SaveSide_FlagSet` for the set and calls its set or clear method. `keyEnabled` asks the same set at
  once. Nothing on the way limits the key; only the bit set itself ignores a bit past its size, so in
  the unmodified game keys from 288 up do nothing and read as off.
- **Set 4 is a normal bit set:** `Profile_Create` makes all 9 with the same constructor and vtable
  (`0x8063CDF8`), it just never calls `BitSet_Init` on 4 and 5.
- **The patch:** the last `BitSet_Init` call also gives set 4 its storage, starting 36 bytes before
  `DIG_FLAGS`, so bit *n* of the set is simply key *n* and nothing subtracts 288 (those 36 bytes are
  never touched: a key below 288 always goes to set 3). The three script commands pick set 3 or 4 by
  the key. They are hooked there, not in `GameData_SetFlag` or `SaveSide_FlagSet`, because the other flag
  sets go through those two.
- The code sits in the cave `0x803DBDA0` (180 of 188 bytes, with the Retry part).
- A new game clears the area (`SakeRank_ClearAll`; read from the code, not verified in the game).

### Kept after Retry
**The flags go back with the save.** The game copies its save data to a backup on every area change
(`Profile_Backup`) and back on Retry (`Profile_Restore`). The dig flags lie outside that data, so the patch
copies them too (their backup is at `0x81759600` in the heap block). Without this, Retry takes the dug-up
items back while their spots stay "dug", and the items are lost.

**Placed items stay** (`randomizer/retry_keep.py`). Items the randomizer placed at dig spots, mineral deposits,
Lost Memo spots, the Cube spots and Stone Markers stay after dying and choosing Retry, and those places stay
used. Story steps and their gifts, talk gifts, normal finds and drops go back as in the game.
- How: the event gives the item twice, the second time between two `enableKey(4095)`. That key number is no flag:
  in `FlagQueue_Apply` the patch then exchanges the live save data and the dig flags with their backups. So the
  game's own code adds the item to the backup, with its limits, Expansion Cubes and cleaned fossils included. It is
  safe because the game works off these requests in one go; an item box would hold the queue up, so it comes after.
- All 40 places for cleaned fossils taken: the game opens its "full" screen for a dug-up one. The backup then gets
  neither the fossil nor the flag, so after Retry the place gives it again.
- A patched save is safe in an unpatched game: key 4095 is only in the scripts, never in the save.
- Progressive items: a kept later one (Shard 2) can be there while an earlier one from a story gift went back. The
  replayed scene then gives the one that is missing. Until then you own a gap, e.g. row 163 without 162.
- The "dug" counter and "ever got" counts of normal finds still go back.
- For RAM tools: the Spectrobe records (save data `+0x1A24`, 0xCC each) end before `+0x6B44`, so at most 101 fit.
  Reading 200 runs into the backup (0x8820 after the live copy) and shows Spectrobes that aren't there.
- A sparkle only shows with the child Spectrobe near.

### Turning a cleaned fossil down
`randomizer/declined_fossil.py`: the place keeps its fossil. There is no "Obtained" box, and the spot isn't marked
as done: come back into the area, with or without room, and it offers the fossil again. The Archipelago client and
the tracker read that mark, so they don't count it either. If you make room in the menu, the mark and the box come
once the fossil is stored.
- How: the game goes on with the script while its question is open. So the script gives first and marks last, and
  the added code holds the mark and the box until the question's last step (`0x803CFDAC`), where the screen's
  `+0x38` says whether the fossil was stored.
- The place's own script stops the player (`Play_Stop` `0x803D233C`) and only the closing "Obtained" box lets him go
  (`Play_Release` `0x803D2350`). So the code asks for the release itself when no box comes; without that Rallen is
  stuck until a warp. RAM (`sr.py watch`) says "free" all the while: only walking shows this.
- Not for gifts (people, story, log book): scenes wait for their box, and those come once. Turned down, they are
  lost, and the box still shows.

## Missable checks
Story gifts happen on the way through the main story, so they are one-time but never skipped.
Monuments, deposits, the blacksmith quest (from 1.11.0 on) and item card codes stay open forever.
Most Lost Memo NPCs offer their talk from some chapter on until it is heard ("chapter > 2 and not
talkHeard(478)"), so they can't be missed either. The ones with an end, in the unmodified game:

| Check | Only while | Script |
|---|---|---|
| Lost Memos 11, 12 | line 0 == 2.2.0 and you walk into zone 1 of Doldogo's landing (an automatic talk, 520); a forced story step (see below) | `dol_tyakuriku_towl` `putMasterMemo` |
| 5 x Purple Mineral (Neal, Doldogo) | chapter 5, section ≥ 5.6, and talk 859 not heard; repeatable inside that window | `dol_tyakuriku_neal` |
| 5 x Purple Mineral (Neal, Kollin ruins) | chapter 6, section > 6.1, once (talk 859) | `kog_isekimae_neal` |
| 3 x Rice Ball (tutorial) | line 0 == 1.1.13 (forced story step, so not really missable) | `wii_iseki_okami` |
| 5 x Rice Ball (tavern) | chapter 1 and you have no rice balls; repeatable | `wii_sakaba_okami` |
| Spectrobe card codes | repeatable (see above), never missed | |

### What the randomizer does with each
| Check | Rule | Done flag | How |
|---|---|---|---|
| Lost Memos 11, 12 | normal location, reachable once line 0 is at 2.2.0 | line 0 past 2.2.0 (or talk 521) | no patch: only this script's `getend` (after the memos) moves line 0 past 2.2.0, so the story can't go on without them |
| Neal's 5 Purple Minerals, Doldogo | offered from 5.6 to the end of the game; the first pickup is the check, after that as in the game (repeatable in chapter 5, then talk 621) | talk 620 heard | `tools/randomizer/missables.py`, always on; `randomize.py --neal-once` (off by default): once in chapter 5 too |
| Neal's 5 Purple Minerals, Kollin ruins | offered from 6.2 to the end of the game, once (then talk 860, as in the game) | talk 859 heard | same; "chapter == 6" becomes "chapter >= 6", in Neal's script and in the area's |
| 3 x Rice Ball (tutorial) | normal location (a forced story step); the gift can be any item | line 0 past 1.1.13 | `missables.rice_ball_checks`: the gift and the item box the story waits for change together (*Rice Ball checks*) |
| 5 x Rice Ball (tavern) | the first talk is offered in any chapter, whatever rice balls you hold, and is the check; after it as in the game | **key 21** | same; `enableKey(21)` in the first gift |

- Why it works: `section>=` / `section>` compare chapter and section together (`ScriptCond_sectionGt`
  `0x8018D28C`: same chapter, then section; else chapter), so "section >= 5.6" holds in every later
  chapter. The unmodified Doldogo script checks "not heard 859" (the Kollin talk, only heard in chapter 6), so its
  chapter 5 window is the same as "always". The patched Doldogo script has one condition more than
  the original (`Script.to_bytes` in `script_ops.py` rebuilds a script with added entries).
- The gift events give the normal minerals every time. A placed item in the Doldogo gift is given once
  (key 89, `placed_gifts.py`); later visits give the normal minerals.
- The areas start Neal's script only in his own chapter (`dol_tyakuriku`: "if chapter == 5: if
  section >= 5.6: fork"; `kog_isekimae`: "if chapter == 6: if section >= 6.1: fork"), so both area
  scripts get "chapter >=" too (same size). Without that, Neal is simply absent later.
- In chapter 8 the Kollin ruins also start the area's own post-game fight (`kog_isekimae_ex_ev_liberation`,
  25 enemies in 5 waves, on entering zone 1; it sets no flag). The patch doesn't cause this.

### Rice Ball checks
`missables.rice_ball_checks`, in every build.

- **Tutorial** (`wii_iseki_okami`): at line 0 == 1.1.13 the `getItem` event gives 3 Rice Balls
  and opens their item box (`startItemDialog(50)`); `showItemGet` waits for
  `itemDialogClosed(50)` before the story goes on. A patched item must open its own box and the
  condition must name the same item, or the story stops at 1.1.13. The patch replaces the gift's
  commands and that condition together; with the normal item it changes nothing.
- **Tavern** (`wii_sakaba_okami`): `no_Onigry` binds talk 433 in chapter 1 when all four rice
  balls are 0; `getOnigry` (talk 433 ended) gives 5 Rice Balls each time. Patched: `no_Onigry`
  also runs while key 21 is off, and then binds 433 in any chapter; `getOnigry` gives the
  check's item and sets key 21 the first time, else the 5 Rice Balls as in the game. The done flag is a key,
  not talk 433's heard bit (save `+0x20F` bit 1), because the event can't tell a first talk from a repeat by
  that bit (it may already be set when the talk ends). Key 21 is one of the free "feature" keys
  (*Flags of our own*).
- A trap in the tutorial has an item box like any gift, and the story waits for it
  ([logic.md](../randomizer/logic.md), *Script gifts*).
