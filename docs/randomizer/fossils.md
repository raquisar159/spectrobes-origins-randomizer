# Fossils and dig spots

Where fossils and minerals come from in the game, and how the randomizer changes what is dug up and how it looks.

Tools: randomizer/fossils.py, randomizer/minerals.py, randomizer/dig_models.py, randomizer/made_models.py, randomizer/kyptos_models.py, randomizer/slot_models.py, randomizer/placed_memo_spots.py, randomizer/spot_checks.py, randomizer/sparkle_hint.py, live/sparkles.py | See also: [logic.md](logic.md), [items.md](../game/items.md), [map-positions.md](../game/map-positions.md)

## The chain
1. `STAGE/List/Informations/STAGE_*.STG` section 2 names an area's objects (`KASEKI_01`,
   `KASEKI_M_01`, `MIN_01`, `DIGG_01`, `TY_01`…; 56-byte entries, `u32 id` first, name at +24).
   Section 3 has one 28-byte entry per object: `u32 id, u32 id, u32 a, u32 b, u32 c, 1, 1`.
   **`a` (= b = c for fossils) is a row in `TreasureTable`.** Points are in the area's `.HIT`
   (same named-point format as enemy spawns, see [spawn-points.md](../game/spawn-points.md)).
2. `TreasureTable` (DB.LXMF, 92 rows of 12 bytes from 0x20): `u8 flag, u8[3] (0x12), u32 start,
   u16 count, u16 total weight`. `flag` 1 is set on the fixed-content rows (7, 10–38, 85–91). It does **not** make a spot
   once-only: row 14 has it and its spot pays out again after re-entering the area.
3. `TreasureContentsTable` (336 rows of 16 bytes from 0x20): `u16 kind-specific number, u16 0,
   u32 0, u32 weight, u32 ItemTable row`. In the fixed fossil rows (10–38) the u16 is the
   species + 1 (S007 → 8); in mineral rows 39–50 it is the mineral number; random pools have 0.
   `fossil_shuffle` rewrites both the item and that u16 (whether the game reads the u16 is not
   proven). A spot picks one of rows `start … start+count-1`, weighted.
4. `ItemTable` (72-byte rows, name at +8): `STONE_S000`…`STONE_S033` = rows 109–142 are the
   fossils, `STONE_MINERAL_LOW/HIGH` (143/144) are mineral pods. The row's `u32` at +0 is a
   `StringEngTable` index **off by one**: English name = entry `id - 1` (S000 Tekkapod, S004
   Zazapod … S028 Aopod).

## What the rows are used for
| TreasureTable rows | Used by | Contents |
|---|---|---|
| 61–72 | `KASEKI_xx` spots, by stage prefix: 61/62 `WII_*`, 63/64 `DOL_*`, 65/66 `KOG_*`, 67/68 `MEN_*`, 69/70 `SLA_TOWER_*`, 71 `BAH_KAZAN_*`, 72 `WII_SANDO`/`WII_TIHOUMURA` | 4–6 fossils + mineral pods, weighted |
| 12–38 | `KASEKI_M_01` (one per area) | one fixed fossil each (row n → `STONE_S{n-10}`) |
| 7 | `KASEKI_00` in Wiitera Hakkutu (story) | `TOOL_FIRST_BLOCK` |
| 73–83 | `MIN_xx`, the desert's `MIN001`-`160` (79) | minerals, food, gear |
| 84 | `TY_xx` | `TOO_TEKIYOSERU` ("attract enemies"): the **Dark Crystals** (dark sparkles) that start a Krawl fight when picked up |
| 87–91 | seven `KASEKI_01/02/03` spots | mineral pods only |

`EXCAVATE/S0xxA_NORMAL0/1.FOS` or `_HARD0/1.FOS` (dig layouts) and `S0xxA_STONE.brres` (model)
exist for S000–S028 except **S015**. S015 and S029–S033 appear in no dig pool.

## Every kind of dig spot
Counted over all 116 stage files (the empty or unused `E3_` demo stages left out): every section 3 entry, whatever its name.

| Name | Spots | Sparkle? | What it is | In our tools |
|---|---|---|---|---|
| `KASEKI_nn` | 138 | yes | fossil spot; 8 switched off (below) | check (128): all but Hakkutu's Rock Block and the closed cave's one |
| `KASEKI_M_01` | 22 | yes | Lost Memo spot; 1 off | check (20; Inception Hill and the Excavation Site have two stage versions of one place) |
| `MIN_nn` | 1,674 | yes, if its roll isn't "nothing" | mineral spot; 5 off | check (1,541; the closed cave's two are none, the rest are the same place in two stage versions) |
| `MINnnn` | 160 | the same | the Great Desert's mineral spots (`MEN_SABAKU`), all on row 79, half empty | check (160) |
| `MIN_K_nn` | 100 | yes | property deposit | check (100) |
| `TY_nn` | 157 | dark | Dark Crystal: a fight | listed, no check |
| `DIGG_nn` | 72 | no (rows 1, 2, 3, 5) | story dig: holes, doors, buried people | listed, no check |
| `DOOR_ELEMENT_01` | 21 | no (row 8) | property barrier before a Stone Marker | left out |
| `SW_POS_nn` | 16 | no (row 0) | switch for a walking child: desert ruins, `KOG_ISEKI_B` | left out |
| `DIGW_01` | 3 | no (row 9) | story dig for a flying child: `WII_HASI`, `DOL_NUMA`, `KOG_SIREN_B` | left out |
| `KOIKOI_01`, `02` | 2 | no (row 4) | `MEN_SABAKU`: `men_sabaku` turns them on at 4.2.4 and 4.8.10 only | left out |
| `VR_CUBE_01` | 2 | - (rows 85, 86) | Expansion Cubes 3 and 4 (`WII_SANDO`, `BAH_KAZAN_B`) | check, as gifts (`logic_table.CUBES`) |
| `SOUND_01` | 1 | no (row 6) | `SLA_TOWER_203`; row 6 holds nothing and isn't a gimmick row, so no dig either, and no script asks for it | left out |

- **Two kinds are easy to miss.** The desert's 160 have no `_` in the name. Seven fossil spots hold only mineral fossil blocks, so
  their row is no fossil pool: `KASEKI_01` in `WII_TIHOUMURA`, `DOL_TAIZYU`, `MEN_TYAKURIKU`, `SLA_TYAKURIKU` and
  `BAH_TYAKURIKU`, `KASEKI_02` in `DOL_DOUKUTU`, `KASEKI_03` in `WII_TYAKURIKU`. All are first-dig checks (rule "new spots" in
  `logic_table.LATER_RULES`; an Archipelago seed made without the rule is still built without them).
- **Nothing else makes sparkles.** `TreasureMark_CreateAll` (`0x8035BB18`) makes one per section 3 entry, and scripts can only switch
  entries on and off: `TY`, `MIN_K`, `KASEKI_00`, `KOIKOI`, `DIGW_01`, `VR_CUBE_01` and `sla_f503`'s `DIGG_01`. No area file is
  missing from the stage list.
- **Section 2 or 3?** Section 3 is the list of spots (its order is the *n* of `treasureDug(n)`), section 2 holds their names.
- `sparkles.py` keeps both lists (`KINDS`, `OTHER_KINDS`).
- **The way to the desert's spots:** by the area's collision file all 160 have ground within a few steps. The heights in the `.HIT`
  file are rough, there as in other areas (up to 60 off). That every one can be dug is not verified in the game.

## Fossil shuffle
Code: `tools/randomizer/fossils.py`. One random swap of fossil species, applied to every random pool (rows 61–72) and every fixed
`KASEKI_M_xx` row (20 rows, found by scanning the `.STG` files): "every S004 entry becomes
S019" and so on. Weights and mineral pods stay, so each planet still has a few common and a few
rare fossils, but which Spectrobes they are changes.

Option `fossil_shuffle` ("Shuffle fossils", on by default): `--no-fossil-shuffle` keeps the game's own fossils
everywhere, Radese's Torgapod included. The rest of the seed stays the same.

The tutorial fossil is shuffled too (*Tutorial fossil* below). Not changed:
- Cutscene fossils (Zen Fossil in Master's Cave, Zappi Fossil in Green Ruins, Ukabi Fossil):
  separate items (ItemTable 146–151) given by scripts.
- `E3_*` stages (an old demo build's areas; not in the real game's flow).

The game keeps DB tables in RAM, so a save state keeps the old ones. `TreasureContentsTable` is at
`0x810EABE0` (DB.LXMF base `0x81088580` + 0x62660). Import the table bytes there with Dolphin's
Memory view, or load the save from the title screen instead.

**Extending the pool** (e.g. for code-only Spectrobes): append ItemTable names to
`FOSSIL_POOL` in `tools/randomizer/fossils.py`. When the pool is bigger than the 28 species that are in
the pools, a random 28 of it is used. A new species needs dig files (`EXCAVATE/S0xxA_*.FOS`,
`S0xxA_STONE.brres`); S029–S033 have none, so they would need those made or borrowed first
(not tested).

`python tools/randomizer/fossils.py` prints the unmodified pools.
`python tools/live/sparkles.py STAGE [--seed N]` lists every dig spot in an area with its position and
contents; `--near` uses Dolphin's RAM to find the spots closest to Rallen.

## Mineral shuffle
Code: `tools/randomizer/minerals.py`. Option `mineral_shuffle`, on by default (`--no-mineral-shuffle` turns it off). The `MIN_xx` spots (about 1,830
in the game) use TreasureTable rows 73–83, graded pools: row 73 has Blue 70, Green 12, Yellow 3
(plus Rice Balls and an empty result), and later rows add Orange, Pink, Red and Purple and the
Evolve, Life, Attack and Guard Minerals, Kyptos and better Rice Balls. Each of the 11 rows gets its
own random pick of the 7 colour minerals (Blue, Green, Yellow, Orange, Pink, Red, Purple): as many
different ones as it had (3 in row 73, 7 in rows 81–83), and a row's colours are all equally likely. The chance
that a spot holds a colour mineral at all stays, but it may be a strong one on the first planet. It has its own random stream
(`"<seed>-minerals"`) and runs after the other features, so turning it on changes nothing else in a
seed. The mineral rows' u16 kind number is 0, so only the item and its weight change.

**Row 73 always holds Blue Minerals** (`WII_TYAKURIKU`, `WII_HAKKUTU` and part of `WII_HASI`): Kotetsu's Cosmo
Glove, a check, costs 50.

The first digs (`mineral_spots`, below) are not affected: their items come from the fill.

Not changed:
- Evolve, Life, Attack, Guard Minerals: Evolve Minerals are needed to evolve; the other three are
  rare specials, not colour grades.
- Mineral deposits (`MIN_K_xx`, rows 42/43/45, see *Property spots*) and the one `MIN` spot on
  row 45; mineral pods in fossil spots (`STONE_MINERAL_LOW/HIGH`); Neal's Purple Mineral gifts.

`python tools/randomizer/minerals.py` prints the unmodified rows 73–83.

## First digs as checks
Code: `spot_checks.py`. With the options `fossil_spots` and `mineral_spots` (off by default), the first dig at each random `KASEKI_xx` /
`MIN_xx` spot gives the item the fill placed there. Later digs give the normal find, and a spot the fill
left empty keeps its normal find. `dig_spots_per_area` sets how many per area ([logic.md](logic.md)).

- **How the game digs:** on area load `0x801634FC` turns each `.STG` section 3 entry (28 bytes: +4
  object id, +8 / +0xC / +0x10 TreasureTable rows) into a dig-list entry and rolls its content
  (`0x80164B68`). A dig adds the item (`0x800BB148`), then marks the entry dug (`0x80165AC8`), which
  scripts see as `treasureDug(n)`; *n* is the section 3 index.
- **Held-back find:** a check's row at +8 becomes `((flag + 1) << 16) | (held row << 8) | row`. A hook
  on the roll (`0x80163630`) reads the flag: set, it rolls the spot's own row (low byte) as usual;
  not set, the held row, which always holds one item.
- **Item box only for important items:** a placed mineral,
  fossil, Rice Ball or Kyptos is the held row's item, so it digs up as usual. Anything else (weapon,
  key item, Shard, Lost Memo, cleaned fossil) has a Rock Block (row 7) as held row, and the script gives the
  item with its box (Lost Memos, traps and others' lowest tier: without, [logic.md](logic.md), *Items without a box*). A hook on the add (`0x800BB19C`) doesn't add that Rock Block. Rock Blocks get no
  pickup notice (`0x801E8264` skips them), and the game's one real Rock Block spot has no mark, so
  it still works.
- So an undug check always shows a sparkle, where a normal mineral spot is empty half the time.
- **The item:** one event per spot in the area's script, `firstDig<n>: when treasureDug(n) and
  not keyEnabled(288 + flag)`: turn the key on and give an item that isn't buried, with its box. An empty spot's event
  only sets the key. Checks of one area that give the same progressive item, deposits too, wait for each
  other (`placed_deposits.take_turns`; why: [logic.md](logic.md), *Two progressive items dug at the same moment*).
  Flags and items arrive a few seconds after the dig, one spot at a time, since the script waits for an open box to close.
- **The flag is read when the area loads**, so the normal find returns on the next visit.
- **Which spots:** `python tools/randomizer/spot_checks.py AREA` lists flag, key, dig index and row.
- **`KOG_SIREN_B` names:** a section 3 entry names its object at +4; +0 is the same
  id everywhere except there, where it is one behind. The area also has a `KASEKI_02` (in `ids.json`),
  and its three story-3.7 Dark Crystal spots are `TY_01`-`03`, never checks.
- Dark Crystal (`TY`) and `DIGG` spots are never checks. The other names: *Every kind of dig spot*.
- **Switched-off spots:** 13 random-spot records (and one Lost Memo spot) have
  active (+0x14) = 0. `logic.py` makes a spot a check only if some version of its area has it on
  (`sparkles.py`), so none of these is a check through its switched-off record:

  | Stage version | Off | On in another version? | A check? |
  |---|---|---|---|
  | `MEN_MURA` (the only one) | `MIN_01`-`05` | no, and no script enables them: **never diggable** | no |
  | `WII_HAKKUTU2` | `KASEKI_00` | yes, `WII_HAKKUTU`: the one real Rock Block (row 7) | no |
  | `WII_HAKKUTU` | `KASEKI_01`-`03` | yes, `WII_HAKKUTU2`: from story 1.4.13 on, for good | yes |
  | `WII_TYAKURIKU2` | `KASEKI_01`-`04` | yes, `WII_TYAKURIKU`: from story 1.4.9 on, for good | yes; `03` (row 87, only mineral fossil blocks) |

  The scripts that call `enableTreasure` (`men_sabaku*`, `sla_f503`, `wii_sougen`) only turn on spots
  that are on in the file too; `disableTreasure` never hits a random `KASEKI`/`MIN` check.
- **Spots that open later wait for their story step:** Inception Hill's `KASEKI_01`, `02`,
  `04` and its Lost Memo spot (off in `WII_TYAKURIKU2` too) need story 1.4.9, the
  Excavation Site's `KASEKI_01`-`03` 1.4.13 (`logic.LATE_VERSIONS`), for the normal fossils too.

## Fixed spots (`KASEKI_M_xx`) = Lost Memo spots
- Every fixed spot counts as a **key item check** in the randomizer's
  logic (`placed_memo_spots.py`). Its requirements are the spot's property (below) and the story
  progress needed to reach it (and to load the area's normal stage). Owning its memo is not one.
- These are the spots the **Lost Memos** describe (2 button in-game; the texts are `StringEngTable`
  2691–2720). Memo 1 = Inception Hill (a Fire fossil near the Sanctum Ruins = Zazapod), Memo 2 =
  Excavation Site pond (needs Water), Memo 3 = the twins on the hill by Dawn Bridge (Tobapod).
  Memos 1–4 come with Lost Disk #1 (Master's Cave).
- **Not once-only:** dig `KASEKI_M_01`, leave the area and come back, and the sparkle is back and gives
  another fossil. Neither the save area (RAM `0x812A153C` = `gmdt00.bin` +0, see *Dig records in the save*)
  nor the Wi-Fi ranking block (`0x806B3E50`) records it: digs aren't remembered, and spots reset whenever the area
  loads. Mineral spots also come back after an area reload. Spots that need a Child of a given property:
  see *Property spots* below. The randomizer gives each memo spot a done key of its own (keys 1-20;
  [archipelago.md](../archipelago/archipelago.md), *Flags of our own*).
- **Owning the memo is not needed:** the Inception Hill spot shows its sparkle and gives its fossil
  with all 30 memo records 0 in RAM. What hides a spot is the story: during the tutorial the game loads
  `STAGE_WII_TYAKURIKU2` (spots switched off), even if Memo 1 is owned. Once Radese sends you to Master's Cave,
  `STAGE_WII_TYAKURIKU` loads and the spot is live.
- **Lost Memos in RAM:** the inventory is one 12-byte record per ItemTable row from row 2 at
  `0x812A2010` (row r's count at `0x812A2010 + (r-2)*12`; full entry format in [formats.md](../game/formats.md),
  *Save inventory and weapons*). Memos are rows 67–96, so Memo n's count is at
  `0x812A231C + (n-1)*12` (save file `gmdt00.bin` `0xDE0` for Memo 1; the record at RAM
  `0x812A2250` sits at file `0xD14`).
- **Who may go to a spot:** the words at +0x10 and +0x14 of its STG section 2 entry are "walkers may" and "flyers
  may" (read by 0x800BAC78 and 0x800BAC6C). `DIGW_nn` = 0, 1; `DIGG_nn` and `SW_POS_nn` = 1, 0; minerals, fossils and doors = 1, 1.
  The other kind of child only takes a few steps towards it.
- **Spots out of reach** (13 spots; the words above don't tell, as all 13 say 1, 1):
  - *Icicle Cavern* (`KOG_SIREN_A`) `MIN_K_01`-`10`, across a gap: a walking child finds the items but can't fetch them; a flying Water
    child (Ukabi) fetches all ten in one go. So these ten need a **flying** Water child: Ukabi, Shakin or Tamazoa.
    The logic and the Tracker tab ask for one; the three cave spots below are no checks ([logic.md](logic.md), *Spots out of reach for a walking child*).
  - *Fire Ruins B3* (`BAH_KAZAN_D`) `KASEKI_02`, `MIN_17`, `MIN_18`, in a closed side cave (floor from about x 1262): the wall across its
    mouth is part of the fixed `WALL` mesh, no gimmick or script opens it, and there is no Light Bridge. From outside, "Go!" with Hiko (flies)
    gets nothing, at the mouth and at the nearest walkable point (136 away). The three can be dug from inside, but as far as tried there is no
    way in during a normal game. The disc has a bridge and a broken bridge (`STG6_05_BRIDGE`, `STG6_05_BBRIDGE`), named only in
    the older layout `STG6_05_ISEKI_C.txt`: maybe the way in once (a guess).
- **STG section 2, 4th number = property needed** to dig (or to open a `DOOR_ELEMENT_01` barrier):
  0 any, 1 Fire, 2 Water, 3 Plant, 4 Sky, 5 Earth (the `ElementTable` order). Every `KASEKI_M_01` is 0
  except the Excavation Site's (2, Water).
- `STAGE_WII_TYAKURIKU2` (the first, story-only visit to Inception Hill) has the last two section-3
  numbers 0 for all its fossil spots: switched off (*Switched-off spots* above).
- Wiitera spots (stage, `.HIT` point, TreasureTable row → normal fossil): Inception Hill
  `WII_TYAKURIKU` (-716, 72, 275) row 14 Zazapod, on a ledge past the Sanctum Ruins steps at the end
  of a row of mineral sparkles (`MIN_05`–`08`); Excavation Site `WII_HAKKUTU` (-222, -34, 135)
  row 17 Zenipod; Dawn Bridge `WII_HASI` (520, 42, 175) row 33 Tobapod; Ancient Village
  `WII_TIHOUMURA` row 37 Zorapod.
- Player position in RAM: x, y, z big-endian floats, read through the character's object
  ([map-positions.md](../game/map-positions.md), *Rallen's position*). Facing +z, the player's right is −x.

## Lost Memo spots as checks
Code: `tools/randomizer/placed_memo_spots.py`, option `memo_spots` (on by default). Each of the 20 spots gives
the item the fill placed there on its first dig, once.

- **First dig:** as at the mineral deposits (`placed_deposits.dig_or_box`).
  A mineral, fossil or food item is buried in the spot itself (its three TreasureTable rows become the
  row that always holds that item) and digs up as usual, no item box. For anything else they become
  row 7, which holds only the Rock Block (item 172, no pick-up box of its own); a new script event,
  `placedMemoItem: when treasureDug(n)`, takes the block away (`removeItem(172)`) and gives the
  placed item with its box, if it has one ([logic.md](logic.md), *Items without a box*). This is safe because the game puts a dug item in the bag before it marks
  the spot dug (`0x800BB688`).
- **Look of an important item:** a dug-up Rock Block shows the game's rainbow key-item cube instead of a
  fossil's rock (`dig_models.py`, two instructions). The Excavation Site's story block shows it too.
- **Later digs** (option `memo_spots_after`): `fossil` (default) or `nothing`. The spot's done key
  (1-20) is asked in the area script's `initialize`. With `fossil`, a second copy of the spot with its
  usual fossil (after the seed's fossil shuffle) is added at the end of the `.STG` lists, so no other
  spot's number moves; the script switches one of the two off at each area load. The copy shows
  from the next visit on, not right after the first dig. With `nothing` the spot stays off.
- **Sparkle of a spot still to do:** its STG section 2 word +0x10 holds `effect << 8 | 1` (the game has 1
  there and tests only bits 0 and 1 of the flags made from it). `Stage_GetTreasure` doesn't drop the
  upper bits (`0x801659C8` is patched), and the sparkle code (`0x8035B83C`, 18 rewritten words) uses that effect when there is one. Only
  the spot of the first dig is marked, not its copy, no mineral deposit and no story block. It replaces the
  property's colour until the first dig; the property is still needed.
- **It sparkles red in deep magenta:** a new effect, number 5, made by `memo_sparkle.py` (*A new sparkle colour* below).
  `--sparkle-test` puts the randomizer's sparkles beside the game's seven at plain dig spots in Sunny Grassland
  (`WII_SOUGEN`, around `MIN_10`) and lists them in the spoiler log. Of the game's other effects, 10-12, 14, 15 and 21
  loop, 9 and 13 show but looping isn't confirmed, 1 and 3 show nothing.
- **Lost Memo texts** name the area, the place and the placed item (English only).
- `STAGE_WII_TYAKURIKU2`'s spot is switched off in the game; its copy is too.
- **Test aid:** `--place "WII_HASI memo spot=Progressive Shard"` forces an item at a check (the seed may
  then not be beatable).
- **Two progressive items dug at the same moment:** a memo spot can share its area with random dig spots that are
  checks, so it waits for them and they for it (`placed_deposits.take_turns`; why: [logic.md](logic.md), *Two progressive
  items dug at the same moment*). For this `placedMemoItem` sets the done key itself, after the item;
  `doneflags.py` adds its own event only where the item is buried (not verified in the game).

## Tutorial fossil
- The sparkle at the Excavation Site (`KASEKI_00`, TreasureTable row 7) gives a quest item,
  `TOOL_FIRST_BLOCK` (item 172), not a fossil. When Radese takes it, her script
  `SCRIPT/wii_sontyou_group_talk` runs `removeItem(172)` then `addItem(112)`: item 112 is
  `STONE_S003`, so the block is always Torgapod. In the script's code words that is
  `0x38, 172, 0x37, 112` (big-endian u32s; command 0x38 = removeItem, 0x37 = addItem; all
  opcodes in [scripts.md](../game/scripts.md)). It's the only script that gives a fossil item (STONE_*, items
  109-145).
- `fossil_shuffle` rewrites that 112 to whatever Torgapod's spots give.
- To trace another script give: set breakpoints in Dolphin's debugger on
  the script built-ins `addItem` (0x801c40d8), `removeItem` (0x801c4140) and `addCleanStone`
  (0x801c41b8). Each gets a command block in r3 with its arguments at +4 (and +8). Their names
  come from debug strings such as `addItem( %d )` in `main.dol`.
- The fossil does not come from the treasure tables, the item row of `TOOL_FIRST_BLOCK`, or the
  tutorial-only branch in the dig code at 0x80249ce0 that hard-codes `S003A` (the tutorial dig doesn't use it).

## Dig records in the save
The story save `gmdt00.bin` is a straight copy of the RAM block at `0x812A153C` (it's heap, so check the
base again if addresses look wrong). A second copy of the block sits in RAM at
+0x8820 and is refreshed on area changes (the file holds it once, then Wi-Fi data: [archipelago.md](../archipelago/archipelago.md),
*Storage for dig-spot flags*). What a dig changes there:
- `+0x12B` (u32 at +0x128): **count of things dug**, not per spot.
- Inventory record of the fossil's ItemTable row (`+0xAD4 + (row-2)*12`): count +1.
- A new fossil-block record (from `+0x13DC`, 0x10 bytes each): `u32 species+1`
  (7 = Leo, S006), then `u32 1`, a u32 that looks like a timestamp, `u32 0x28`.

Nothing records which fossil spot was dug. Property mineral deposits are different (*Property spots*).

## What a dug-up item looks like
**No table names the model.** Code picks it from the item's kind and number (`TreasureSpot_GetRecord`):
`Treasure_PickupModelId` (`0x801E8774`) gives a pickup-model id, `PickupModel_ToItemModel` (`0x802D5E74`)
turns it into a row of the name table at `0x8063AEE0`, and the game shows `DATA/ITEM/<name>.brres`.

The unmodified game's models:

| Item | Model shown | Scale |
|---|---|---|
| Mineral | its own `MINERAL_*` | 1.5 |
| Food | `ONIGIRI_1`-`4` (Rice Ball) | 3.0 |
| **Any fossil, and the Rock Block** | `TANSA_CUBE` (plain cube, rock texture) | none (rises out of the ground) |
| Gear (Kyptos), every other key item, Shard, cleaned fossil | `CUBE` (rainbow texture, green edges) | 1.5 |
| Dark Crystal | `MINERAL_BLACK` | 1.5 |
| Weapon, Lost Memo | none: these have no kind, so they can't be buried | - |

In a randomizer build:

| Item | Model shown |
|---|---|
| Weapon | its own weapon model |
| Lost Memo | a floppy disk |
| Archipelago Item | a ring of balls (*Archipelago Item* below) |
| Kyptos, the two team slot items | a model of the item itself |
| Cleaned fossil | the rock cube of a buried fossil |
| Everything else that can't be buried (key items, Shards, progressive items, passes) | the rainbow cube |

- **The rainbow cube** (`dig_models.show_cube`): two instructions changed in place.
  `0x801E88AC` `38600010` -> `3860001C` (Rock Block gets pickup model 0x1C) and `0x80275434` `4082004C` ->
  `4800004C` (Rock Block is created like other key items, at scale 1.5). With only the first, the cube would
  be about a third of the rock cube's size. It works for every Rock Block stand-in.
- **Loaded in every area:** the dig-spot code asks for all 19 of the game's pickup models at each area load, with no
  check of what is buried there (`TreasurePoint_RequestModels`, `0x80275B48`). A model that isn't loaded shows nothing.
- **Other models on the disc:** weapons have 3D models (`WEAPON/WEP_*_R.brres` and `_J`), outside this
  system. For key items, Shards and Lost Memos only flat pictures were found. Fossils also have
  `EXCAVATE/S0xxA_STONE.brres` (cleaning game and lab, 130-315 KB, not every species).
- A dug-up item isn't carried: the Child picks it up where it lies and it goes into the inventory.
- Several digs can happen at once, so the dug counter can rise by more than 1 and another find's box can come up.

### Many spots dug at once
**Nothing is lost, but ten spots at once often give nine finds.** Two reasons, both the original game's:
- **At most ten spots come up per dig,** as at most ten sparkles show. When one more spot is near, it can take the place of
  a deposit, which then stays in the ground undug.
- **The child gives up on a find it can't get to.** Minerals are collected within a second. A fossil or a Rock Block (so most
  placed items) rises slowly and lies there; Rallen takes those near him, the child fetches the others one by one. Likely
  (code at `0x801A4DF8`): a target it fails to reach goes off its list.

- **Getting it:** walk to it, or dig again: a find left lying goes back into the ground by itself after about 25 seconds, and the
  spot can be dug again without a reload. After leaving the area and coming back the spot is there too.
- **It can't be lost for good:** the done flag is set only by the event that gives the item, so the spot comes back at every
  load until then. For saving and for Retry this follows from the code; it wasn't played.

### Weapon models
`dig_models.install` shows all 49 weapons at all three kinds of dig spot, with the fossils' rising object.

- The ArmTable text at `+12` gives the file name; all 49 weapons have their own
  `_R` file, 23-118 KB (average 49 KB). Same `.brres` version as the item models; the first model inside
  (`BUKI_00`) is the weapon's main part.
- Sizes differ a lot: axes and lances are about 15-22 units long,
  gloves and blasters about 4-8, the key-item `CUBE` 2.6 (before scaling), the fossil's cube 7.5 wide. So scale and
  turn go by weapon kind (`KINDS`); axes are turned head up.
- An area loads only the models of the items it holds.
- With the models loaded, the lowest free memory per heap seen over the Tree of Life and the Great Desert was
  962, 1432, 19, 53 and 2479 KB, plus one 5419 KB heap that is full everywhere, on the ship too.
- **Shields** have two models in their file: the centre and the see-through disc around it. The disc goes in a place for a
  second model that the game's own object has and never uses (`dig_models.SHIELD`), and the fade-out handles both
  (`dig_models.FADE`). The Cosmo Shield's disc is hidden in its file, so the mod puts a copy of the file with that one
  bit changed (`made_models.cosmo_shield`). From behind, the Tekka's and Sabo's centre is a plain dark oval: the
  game's own back side of that part.

### The floppy disk (Lost Memos)
Code: `made_models.py`. A disk 8 x 8 x 0.5 units, with a real hole in the white middle and slightly rounded corners,
made at build time from the player's own copy of the memo picture, so no game data is committed.
It takes the place of a disc file the game never loads (`WEAPON/WEP_LN_C000`), as a new file would move the disc's
file table. For another model of this kind, its file goes in `made_models.FILES` and its item rows in `dig_models.MADE`.
The code for these has 1,536 bytes of room.

### Kyptos
Code: `kyptos_models.py`. The game has a full model of each:
`CHARA/MDL/G001A` to `G001F` = Fire, Water, Plant, Sky, Earth, Clear, a winged drum on a stand (194-242 KB). `G000A`-`F` (a plain
drum) and `G002A`-`F` (an orb) are the other two kinds of gear. They match the box pictures `item_pic/GEAR_006`-`011`.

- The build makes a lighter copy of each (91-108 KB): smaller pictures, no animation, no stand, the drum's middle on the item's own
  place. The copies take the place of six old character files the game never names (`kyptos_models.FILES`).
- It shows for a placed Kyptos and for an ordinary find of a random spot. For those, the code reads what the game rolled for each spot
  (entry `+8` of the stage's list, a TreasureContentsTable row) and loads the models of the Kyptos in the area.
- In a seed where no deposit, dig spot, Lost Memo or gift is shuffled, a Kyptos still shows the game's cube (`dig_models` isn't built in).
- Sky's drum is gold, as in the game.

### Team slot items
Code: `slot_models.dug_up`. The same crystals as at a Stone Marker ([marker-scenes.md](marker-scenes.md)), upright, 11 units high.

- Made at build time from the player's own `WEAPON/WEP_BG_S002_R.brres`, whose material is already see-through by its picture, hides
  what is behind it and fades with the item. Only its shape and picture are changed. 116 KB each.
- They take the place of `CHARA/MDL/E001B_1/E001B_1old.brres` and `E001C_1/E001C_1old.brres`, old enemy files that nothing names.
  Listed in `dig_models.SLOTS`; with their two lines in `MADE`, 1,160 of the 1,536 bytes are used.

### Item box picture
- The box shows `item_pic/<the ItemTable row's internal name>.tpl` (loader `0x802D4370`). Only S001, S008, S012, S017, S021
  and S025 have that file; for the others and both mineral pods the game keeps the picture of the box before it.
- Every build draws one for the 22 other fossils that have a model, from that model in the style of the six (`fossil_pictures.py`),
  into `MEMO_000`-`021`; those memos' rows use `MEMO_028`. S015, S029-S033 (no model, never placed) and the pods are named `STONE_UNKNOWN`:
  the plain rock. It adds about 5 seconds to a build. Nothing but the
  loader reads the name (all 21 callers of the row lookup `0x8012ECD4` checked).
- **Riding Spectrobe (row 159):** the game gives it without a box, so it has no name and no picture. Every build names it and draws
  Pegatinum's model (`CHARA/MDL/S034C/S034C.brres`; `riding_item.py`) into `MEMO_022`. The game also has a flat portrait, but only
  64x64 (`LAYOUT/cosmo_menu/pic2/S034C.tpl`). It is the only item a seed can place that lacks a name or a picture in the game.
- **Lost Memo picture:** all 30 `item_pic/MEMO_0xx.tpl` files are identical: a blue floppy disk, 128x128.
  So some lend their place to other pictures: `MEMO_029` the Archipelago Item, `MEMO_024`-`027` the passes and `MEMO_023` the Battle Team Slot; the Search Team Slot takes `TOOL_ROUTE_BAH` instead (`tracker.box_pictures`),
  `MEMO_022` the Riding Spectrobe, `MEMO_000`-`021` the fossils. None is free: `MEMO_028` is what the memos show.

### The dig spot's record in the stage file
STG section 3, 28 bytes: id, object id, three TreasureTable rows, two flags.

- The loader (`Stage` code around `0x801635B8`) only compares the first flag (`+0x14`, "active") with 0, and
  nothing else found reads it. So any other value still means active: `dig_models.py` keeps a model number there.
- **The file is freed once the area has loaded** (its memory is all `0xCC`), so nothing may read it later. The stage's own list
  (stage `+0x5C`, 24 bytes per spot, the game uses `+0` to `+0x15`) stays; `dig_models.py` copies the mark into its bytes
  `+0x16` (random spot) and `+0x17` (model number) during the load.
- Some spots are switched off in the game's own files ("active" is 0: 13 random dig spots and one version of a Lost
  Memo spot), so the build leaves that word alone there.

### How a fossil rises
`TreasurePoint_CubeCtor` `0x802749E4`, its update `0x80274AF8`: dust, then the model
appears 5 units under the spot, rises at speed 20 to 15 above it, and floats there turning about the vertical
axis until taken. Its size is three floats at `+0x780`, its angle is at `+0x6C0` (radians; x is applied before y,
so a tilted model still turns upright). Fossils keep size 1 and angle 0.

## Archipelago Item
Code: `tools/randomizer/ap_item.py`. One item stands for everything that belongs to another player's game in an Archipelago multiworld:
**ItemTable row 57**, a cut condiment made a key item (as the area-lock passes are, [key-items.md](../game/key-items.md)).

- **Look:** a ring of six coloured balls, Archipelago's logo made 3D,
  8.1 units high. Nothing in the game looks like it. Logo credit and licence: `CREDITS.md`, `LICENSE`.
- **Model:** built from the player's own `ITEM/MINERAL_BLUE.brres` ([formats.md](../game/formats.md), *Models*). It takes the place of
  `CHARA/MDL/C000/C000_old.brres`, a developer's backup: no table, script or code names it.
  From `DATA/ITEM/` its name is `../CHARA/MDL/C000/C000_old`.
- **Item box** (at dig spots not for traps and the lowest tier, [logic.md](logic.md), *Items without a box*): "Obtained: Archipelago Item" with a picture of the ring. The picture is `item_pic/MEMO_029.tpl`, free
  because all 30 Lost Memo pictures are the same file: the last memo's row uses `MEMO_028`.
- **Why it replaces files:** a new file would make the disc's file list longer, into the heap block the randomizer uses ([code-patches.md](../game/code-patches.md)).
- **Try it without a multiworld:** `--place "LOCATION=Archipelago Item"`. A seed without one is unchanged.
- **At a dig spot** (deposit, random or Lost Memo spot) the ring itself comes up, through a line in `dig_models.MADE`; at
  scale 1 and not turned.
- **Its count:** row 57 borrows the `ToolTable` link of row 153, the Doldogo Pass, so the game would count it there
  ([formats.md](../game/formats.md), *Save inventory*). `item_counts.py` makes it count on row 57.
- **Whose it is** (`owner_boxes.py`): in a build from an Archipelago seed the box says
  "Obtained: Jeena's" and "Torga Lance" on the next line. A script opens a box with a 32-bit row number, and rows end below 256, so
  the number's upper part says where the text is in the text file; two hooks in the box's set-up read it. Letters the
  game's font may not have are replaced, long names cut. A giver's line names the owner too if it fits. The list of
  waiting boxes (`itemboxes.py`) keeps whole numbers in such builds, bytes in all others.
- Important and unimportant items look the same.

## Property spots
- **The sparkle only shows with an active Child of the right property**, and only once the Child is near. The property comes from
  the active Spectrobe's owned record (`0x812A30F8`, creature row).
- **Property memo spots are not one-time either:** they give again after a reload.
- **Property mineral deposits (`MIN_K_xx`) are one-time per save.** Their record is a bitfield at save `+0x1C8` (RAM `0x812A1704`),
  LSB-first within each byte like the log book. The byte before (`0x812A1703`) holds `0x40`; unknown what it is.
- **Every area's deposits:** number all `MIN_K_xx` spots in StageList order
  (each STG once, skipping `E3_*`); deposit *n* is bit *n* + 6 from `0x812A1704`. There are 100,
  10 per area: Sunny Grassland `WII_SOUGEN` 0-9, Valley of Mist `WII_HUZITYAKU` 10-19, `WII_SANDO`
  20-29, `DOL_KAIROU` 30-39, `DOL_TAKADAI` 40-49, `KOG_SHIELD` 50-59, `KOG_SIREN_A` 60-69,
  `MEN_TYAKURIKU` 70-79, `MEN_SABAKU` 80-89, `BAH_TYAKURIKU` 90-99 (bits 6-105, bytes `+0x1C8` to
  `+0x1D5`). The bits are read on area load. `DOOR_ELEMENT` barriers and `KASEKI_M` spots are not in this run of bits.
- The field script keeps this record: its `get_mm01..10` events run `when treasureDug(n)` (`n` = the `MIN_K` spot's STG section 2 index) `enableKey(158 + deposit)`, and
  its `initialize` event runs `if keyEnabled(k): disableTreasure(n)`, so the bits are `enableKey`'s
  game-data set 3 (keys 158-257; [scripts.md](../game/scripts.md)). `tools/live/sparkles.py` shows deposits as
  `[dug]`/`[not dug]` (`--slot N` from a save, `--near` from the running game).
- **In the randomizer's build** each deposit gives its placed item and no mineral of its
  own: `placed_deposits.py`; [logic.md](logic.md), *Checks give their placed items*.
- The game has one sparkle effect per property (*What a sparkle looks like*). Valley of Mist's Sky deposits look yellowish rather than orange.

## What a sparkle looks like
**What picks the look** (`0x8035B780`, once per spot when the area loads):
1. Contents are the Dark Crystal (item 177): effect `tansa_kira_06`, the dark sparkle.
2. Anything else: the spot's property (STG section 2, 4th number): none `tansa_kira_00`, Fire `_01`,
   Water `_02`, Plant `_03`, Earth `_04`, Sky `_05`.

The name prefix and the TreasureTable row number don't matter, and no per-spot size or colour is
stored. All seven effects are in `EFFECT/common.breff`, not in area files. No script command that sets a
look was found. So showing that a spot holds something important takes a machine-code patch: another property
number would change which Child is needed, and Dark Crystal contents would start the Krawl fight. The effect
number doesn't change the dig (property needed, minigame, `treasureDug(n)`). At most 10 sparkles show at once, nearest first.

**Effects 9-14 (`tansa_point_00-05`) are the glow around an item just dug up**, never the mark of an
undug spot (code at `0x80275654`): no property 9, Fire 10, Water 11, Plant 12, Sky 13,
Earth 14. Property spots in the stage files: Fire 10 (`BAH_TYAKURIKU` only), Sky 30 (`WII_SOUGEN`,
`WII_HUZITYAKU`, `WII_SANDO`), Water 22, Plant 20, Earth 20.

### A new sparkle colour
Code: `memo_sparkle.py`. Each colour is its own pair of
effects in `EFFECT/common.breff`, a parent `tansa_kira_0N` and the child it names, `tansa_kira_0N_0`, with
the colours as plain bytes in the child: a first colour that fades to a pale one in 20 frames, and a
second one that stays. A copy under a new name leaves the game's effects alone. In the list of effect
names (`0x8063B8E0`), numbers 2 and 5-8 name effects that no file has; the dig code asks for 2, and
nothing found asks for 5-8, so a new effect with one of those four names needs no machine code. 5 (red) and 6 (turquoise) are used.

- **The first colour is the centre, the second the glow.** The game's sparkles add their light to the
  picture (byte pattern `01 04 01 00` at +0xF8 of the child), so pink and turquoise look white and mint on grass.
  `01 04 05 00` there covers the ground instead (208 of the 392 effects have it). The new colours use that, so
  deep colours stay deep. On grass the red one's glow looks more pink-red or orange than magenta.
- **The game seems to double these colours, so `80` and up is full brightness** (measured in game pictures; the code that does it wasn't looked
  for). Centre of the turquoise on screen, green part: `FF` and `BF` 220 (no difference), `70` 196, `68` 170, `60` 136, `30` 50; the red one:
  `FF` and `BF` 184, `70` 158, `60` 115. `60` is rather dark, `30` looks like a shadow. Red `70` and `68` look about the same.
  The colours used (centre/glow): red `680000`/`680068`, turquoise `007070`/`006262`.

### Which contents sparkle
**Contents are rolled when the area loads** (`0x801634FC`), not at the dig, and they decide whether
there is a sparkle at all (`0x800BAE74`):

| Contents | Sparkle | Dig |
|---|---|---|
| fossil, mineral, consumable, Kyptos, key item (ItemTable 50-66, 97-177) | yes | normal |
| `TreasureContentsTable` rows 0-5, 8, 9 (item 0, "kind 5": doors, switches, story digs) | **no** | a gimmick action, not the dig |
| any other row with item 0, or a weapon or Lost Memo 1-30 (no kind) | **no** | none |

So a spot can't be emptied by pointing it at TreasureTable row 9 (= contents row 9): it loses
its sparkle and its normal dig (a small animation instead, and only one spot can be dug at a time). Row 7 (Rock Block)
or a row holding a mineral, fossil or consumable keeps both; the deposits use those ([logic.md](logic.md),
*Checks give their placed items*).

## Sparkle hint
Code: `tools/randomizer/sparkle_hint.py`. With the option `sparkle_hint` (on by default), a mineral deposit or random dig spot
sparkles by how much its item matters:

| Item | Sparkle |
|---|---|
| needed: some rule asks for it (of the Expansion Cubes only the copy found first) | red in magenta, as the Lost Memo spots |
| a trap (Archipelago) | red too, so it doesn't give itself away |
| useful: weapons, gear, fossils, Rice Balls, Evolve, Life, Attack and Guard Minerals no rule asks for | turquoise in teal |
| lowest: plain minerals, Lost Memos, Kyptos; an empty check | normal |

- **The tiers** are those of the Archipelago world: `item_tier` in `logic_table.py`, used by both. In a seed file each check has its
  item's real Archipelago tier (`tier`), another player's too. In a seed file without tiers, another player's item is red.
- The colour is **not tied to item boxes**.
- **How many:** 16-21 red and 23-28 turquoise of the 100 deposits with the default options. With both kinds of random spots
  as checks: 1-2 red and 27-34 turquoise deposits, 0-2 and 4-6 fossil spots, 36-39 and 42-46 mineral spots.
- **Beside the others:** a Lost Memo spot is red until its first dig whatever it holds, with or without this
  option. Dark Crystals keep the dark sparkle. A marked deposit loses its property's colour; the right Child is still needed.
- **The mark:** STG section 2 word +0x10, as for the Lost Memo spots (*Lost Memo spots as checks*).
- **A random spot is coloured only until its first dig.** The mark is in the area file, so without more code it would come
  back with the normal finds. A hook at `0x801659C8` (code at `0x8175B700`) looks at the
  spot's row word: if it has a flag number (`spot_checks.py`) and that flag is set, the mark is dropped. Deposits need
  nothing: they never come back.
- **Changes nothing else:** the item fill and every other file stay the same; with the option off, so does the patch.
- Stone Markers and gifts have no sparkle.
