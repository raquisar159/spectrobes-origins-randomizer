# Key items and area gates

Which items and story steps open which areas, read from the game's scripts.

Tools: research/decode_all.py, research/exits.py, research/items.py | See also: [archipelago.md](../archipelago/archipelago.md), [scripts.md](scripts.md), [story-progress.md](story-progress.md), [fossils.md](../randomizer/fossils.md)

Everything here was read from `decoded/SCRIPT/` (rebuild with `python tools/research/decode_all.py SCRIPT`); grep a
script name below to see the event. "Likely" marks anything not checked in the game.

## How to read the numbers
- **story `a.b.c`** is the script's `story(0)`: `a` = the planet's chapter (1 Wiitera, 2 Doldogo,
  3 Kogoeria, 4 Menahat, 5 Slayso, 6 Bahmud, 7 back to Wiitera and the Krawlosphere, 8 after the
  ending), `b.c` = the save's per-planet chapter.step that [story-progress.md](story-progress.md) logs. So its row 83
  "W 8.0" is script story `1.8.0`.
- **exit n** of an area is the n-th `EXIT_` entry in that area's list, counted from 0
  (`sr.py exits AREA` prints them in order).
- **route n** (`enableRoute(n)`) = `PlanetTable` row n: 0 Wyterra, 1 Doldogo, 2 Kogoeria,
  3 Menahat, 4 Slayso, 5 Bahmud, 6 Krawlosphere. It sets bit 0 of save byte `+0xA5C + n`
  (`game_ram.PLANET_FLAGS`), and the ship's planet menu lists every planet with that bit; the game
  sets bit 2 once that planet's new-planet cutscene has played.
- **property** (child Spectrobe's element, `childElement==`): 1 Fire, 2 Water, 3 Plant, 4 Sky,
  5 Earth ([fossils.md](../randomizer/fossils.md)).
- **key n** (`enableKey`/`keyEnabled`): a one-bit save flag (game-data set 3).

## Key items
`ItemTable` rows 152-177 are the tools and story items. "Checked by" lists every script condition
on the item; most story items are checked by nothing: the story step moves on instead.

| Row | Name | Given (script, event, story) | What it unlocks | Checked by |
|---|---|---|---|---|
| 152 | Cosmobile (`TOOL_COSMOBILE`, no name) | `wii_iseki_mario` `getCozmolink`, 1.1.6; taken away by `wii_sontyou_mario` `goIseki` at 7.10.0, given back by `wii_ship_group_talk` `talkPartner14` at 8.0.0. In the build the 1.1.6 handover is also a check: the placed item comes on top ([logic.md](../randomizer/logic.md), *Script gifts*) | The Cosmo menu (Line Up, Equipment, Settings): the game's code only opens it when you own this (*The Cosmobile*, below) | no script; game code at `0x80216318`, `0x802163E4`, `0x800D4B6C` |
| 153-154 | `TOOL_COSMOBILE_EXTEN` (two rows, no name or text); in the build the Doldogo Pass and Village Pass (`zone_blockers.py`, [progress-blockers.md](../randomizer/progress-blockers.md) section 2) | never given by a script | none found: the last `ItemTable` column is 2 and 3 (152 has 1), so likely unused Cosmobile upgrades | none; the search for game code that passes 153/154 as a constant found nothing, but it misses constants kept in small data |
| 155 | Expansion Cube 1 | `wii_ship_group_talk` `talkPartner07`, 1.6.9 | Incubator boxes 1 → 5 ([scripts.md](scripts.md)) | none |
| 156 | Expansion Cube 2 | `wii_ship_group_talk` `talkPartner02`, 3.14.4 (ship, after Kogoeria) | more Incubator room (likely) | none |
| 157 | Expansion Cube 3 | dig spot `BAH_KAZAN_B` treasure 1 (picking it up runs `bah_kazan_b_group_talk` `getExtraRoom`: key 144); the ship installs it (`bah_ship_group_talk`, when key 144) | more Incubator room (likely) | `itemCountRose`, `itemCount==` (hides the dig spot once owned) |
| 158 | Expansion Cube 4 | dig spot `WII_SANDO` treasure 0 (`wii_sando_group_talk` `getExtraRoom`: key 145); ship installs it (`wii_ship_group_talk`, when key 145) | more Incubator room (likely) | same as 157 |
| 159 | Riding Spectrobe (`TOOL_RIDE_SPECTR`; Pegatinum in the walkthrough) | `men_sabaku_group_talk` `endrideSpeTips`, 4.17.2 | Riding (switch to Pegatinum like a child Spectrobe: hold Z, left/right on the +Control Pad): the only way over Light Bridges (below). Owning the item is enough, at any story step. No name or picture in the game: the build adds both ([fossils.md](../randomizer/fossils.md), *Item box picture*) | no script checks it: the bridges react to `playerRiding()` |
| 160 | Blueprints (`TOOL_CARDINPUT`) | `men_mura_group_talk` `getInputCube`, 4.17.4 | Nothing found. Owning it does not add Card Input to the ship's lab menu; the story does (`men_ship_group_talk` `tryCardinput`, `moveCardInput()` at 4.17.9) | none (scripts or game code) |
| 161 | Lost Memo (disk) | many NPC talks (`items.py`); `dol_sontyou_salia`, `wii_doukutu_group_talk` and others | the memo fossil and deposit spots it describes | none (only dialogs) |
| 162-166 | Shard (Doldogo, Kogoeria, Menahat, Slayso, Bahmud) | each planet's last fight: `dol_boss_group_talk` 2.7.5, `kog_boss_group_talk` 3.11.5, `men_kakera_group_talk` 4.16.8, `sla_top_group_talk` 5.6.8, `bah_tyakuriku_group_talk` (talk 1286, after 6.6.0) | story only | none |
| 167-171 | Doldogo / Kogoeria / Menahat / Slayso / Bahmud Coordinates | **dialog only**, never in the inventory: the Wiitera chief (`wii_sontyou_group_talk`) shows the dialog, then `enableRoute(n)`: Doldogo 1.10.5, Kogoeria 2.9.3, Menahat 3.14.1, Slayso 4.18.1, Bahmud 5.8.4 | **The planet in the ship's menu** (route n) | none: the route bit is what counts |
| 172 | Rock Block | first dig, `WII_HAKKUTU` (`wii_hakkutu_ev_search`, 1.3.2) | The chief swaps it for a Torgapod at 1.3.5 ([scripts.md](scripts.md)) | `itemCountRose` (story) |
| 173 | Mystery Mineral | **dialog only**: `wii_huzityaku_group_talk` `getEvolutionalyMineral`, 1.7.9 (story-progress row 16: Rallen is given a crystal, not in the inventory) | evolution (story); not checked | none |
| 174 | Cosmokey (`TOOL_MASTER_LICE`) | `kog_kamtoga_group_talk` `getMasterLicence`, 3.4.2 (Kogoeria) | **Every Stone Marker (monument)**: 34 `*_monument` scripts check it (below) | `itemCount>(174, 0)` |
| 175 | Geo | **dialog only**: `wii_kyokugen_group_talk`, after 7.3.17 | story only | none |
| 176 | Pedestal Data | `wii_doukutu_group_talk` `getSaidanData`, 1.8.7 (Master's Cave) | story only | none |
| 177 | `TOO_TEKIYOSERU` (no name) | dig spots: Dark Crystals | starts a Krawl fight: 30 area scripts react to `itemCountRose(177)`, then `clearItem(177)` | internal, not a key item |

**Other unused rows** (from `decoded/DB` and `decoded/SCRIPT`; not checked in game).
The save has exactly one entry per row (178, [formats.md](formats.md)), so no row can be added. Besides
153-154, these rows have an empty name and nothing gives them (no script item command, no
`TreasureContentsTable` row, enemies drop nothing):
- **54-60** `DRUG_NEGI` ... `DRUG_NINNIKU` (seven condiments): consumables linked to `DrugTable`
  rows 5-11 (cures or buffs, no healing), so likely shown and usable in the item menu, which would
  use one up. As a key item, clear that link (row +48) first.
  The randomizer uses rows 54 (Battle Team Slot, [team-slots-lock.md](../randomizer/team-slots-lock.md)), 55-56 (area-lock passes,
  [progress-blockers.md](../randomizer/progress-blockers.md) section 4), 57 (Archipelago Item, `ap_item.py`, [fossils.md](../randomizer/fossils.md))
  and 58 (Search Team Slot, [team-slots.md](../randomizer/team-slots.md)). Free: 59 and 60.
- 138-142 `STONE_S029`-`S033`: fossil rows past the last species (S028 Aopod): never given; as an
  item they may reach the Incubator, so avoid.
- Row 0 (`NULL`) and 124 (`STONE_S015`, empty name but in one dig spot) are not free.

Weapons and gloves: `itemCount>` on the 7 gloves and 2 shields (35 scripts each) only show the
glove/shield tips at monuments (`wii_sougen_monument` `turtrial_show`). Each monument's
`initialize` also checks its own weapon (`wii_sougen_monument`: Spika Axe) and shows the monument
as already opened if you own it, so a shuffled monument weapon would need a different "done" check.
None of them gates an area.

## Item and Spectrobe gates (locations, not areas)
- **Stone Markers (monuments)**: each gives a weapon (`items.py` lists them as `monument`). A
  monument opens only with the **Cosmokey** (`changedMonument`: `itemCount>(174 Cosmokey, 0)` →
  gimmick state 178, else 177 = just a talk), read only at area load; every randomizer build
  adds a live check ([live-key-checks.md](live-key-checks.md)). 36 monument scripts; the two in `wii_huzityaku` and
  `e3_*` are a test stage and the E3 demo.
- **Property barriers** (`DOOR_ELEMENT_01`): a small cave a **child Spectrobe of one property**
  opens (`elementDoorGimmick: when not keyEnabled(k) and childElement==(p) and childAtSpot(n)`,
  then gimmick → 18 and `enableKey(k)`, the done flag). In most areas the event is only switched on
  after that area's first Krawl fight (`elementDoorGimmickOn: when scriptExited(btl_...)`). Behind
  each is a Stone Marker, so its weapon needs the property **and** the Cosmokey. All 19 match the
  walkthrough's list:

| Area (stage) | Property | Key | Opens after |
|---|---|---|---|
| Inception Hill (`WII_TYAKURIKU`) | 4 Sky | 37 | `btl_wii_tyakuriku` |
| Excavation Site (`WII_HAKKUTU`) | 5 Earth | 38 | `btl_wii_hakkutu` |
| Dawn Bridge (`WII_HASI`) | 1 Fire | 39 | `btl_wii_hasi` |
| Sunny Grassland (`WII_SOUGEN`) | 3 Plant | 40 | `btl_wii_sougen` |
| Valley of Mist (`WII_HUZITYAKU`) | 2 Water | 41 | `btl_wii_huzityaku` |
| Ancient Village (`WII_TIHOUMURA`) | 5 Earth | 42 | `btl_wii_tihoumura` |
| Forest Shortcut (`DOL_KAIROU`) | 3 Plant | 43 | `btl_dol_kairo` |
| Glow Moss Cave (`DOL_DOUKUTU`) | 4 Sky | 44 | `btl_dol_doukutu` |
| Green Ruins B1 (`DOL_ISEKI`) | 3 Plant | 45 | always |
| Long Snowfield (`KOG_SETUGEN`) | 2 Water | 46 | `btl_kog_setugen` |
| Icicle Cavern (`KOG_SIREN_A`) | 2 Water | 47 | `btl_kog_siren_a` |
| Ice Ruins B1 (`KOG_ISEKI_A`) | 2 Water | 48 | always |
| Desert Ruins 2 (`MEN_ISEKI_B`) | 1 Fire | 49 | always |
| Desert Ruins 3 (`MEN_ISEKI_C`) | 2 Water | 50 | always |
| Desert Ruins 4 (`MEN_ISEKI_D`) | 3 Plant | 51 | always |
| Desert Ruins 5 (`MEN_ISEKI_E`) | 5 Earth | 52 | always (Rallen in point 11) |
| Desert Ruins 6 (`MEN_ISEKI_F`) | 4 Sky | 53 | always |
| Fire Ruins B1 (`BAH_KAZAN_B`) | 1 Fire | 54 | always |
| Fire Ruins B3 (`BAH_KAZAN_D`) | 1 Fire | 55 | always |

- **Property deposits and memo fossil spots** (`MIN_K_*`, `KASEKI_M_*`) need a child of their
  property too; `items.py` prints it as `[needs Sky]` and so on.
- **The King Gate** (`WII_TIHOUMURA`, story 7.1): `SuperSpeCheck` sets key 140 only when
  `hasSpectrobe(2, p)` holds for all five properties, i.e. one **evolved Spectrobe of each
  property** in the team (not the lab, [scripts.md](scripts.md)). `openTheKyokugenKingGate` / `GateOpen2` then
  open it. The gate (gimmick 0) is a solid wall in front of exit 1
  (`EXIT_SANDO` → `WII_SANDO` → `WII_KYOKUGEN`) from the start of the game until section 7.2; the
  exit itself is never closed. This is the one story gate that needs something the randomizer
  could shuffle (evolutions, [evolution.md](../randomizer/evolution.md)).
- **Light Bridges** (riding, item 159): stage gimmicks `RIDE_WALL_01` ("a wall a riding
  Spectrobe can pass") with a `RIDE_AREA` zone. Only four areas have one (the stage files; the
  walkthrough's list agrees):

| Area | What is across | Needs too |
|---|---|---|
| Sunny Grassland (`WII_SOUGEN`, `Wii06_Ride01`) | exit 2 `EXIT_TIHOUMURA` → **Ancient Village** | - |
| Tree of Life (`DOL_TAIZYU`, `Doldogo03_R_BRIDGE`; two ride areas) | Stone Marker: Torga Lance | Cosmokey |
| High Meadow (`DOL_TAKADAI`, `Dol08_Ride01`) | Stone Marker: Totsu Glove | Cosmokey |
| Glacier Valley (`KOG_KUREBASU`, `Kogo05_Ride01`) | Stone Marker: Shaka Axe | Cosmokey |

  The Ancient Village's only other exit is behind the King Gate, so **the Ancient Village, and
  through it `WII_SANDO` and `WII_KYOKUGEN`, need riding**: the logic rule for chapter 7.

  **High Meadow's bridge can't be seen over the water in the original game.** It is drawn before the swamp's water, which covers it: gone
  over dirty water (before 2.6), pale and green over clean water. Every build fixes this (`tools/randomizer/fixes.py`): it adds
  `"transparent" "p7"` to the bridge's `SCENE` line, so it comes after the water ([formats.md](formats.md), *Stage gimmick lists*). Over clean
  water the bridge is then brighter than in the original game; the water looks the same. The other three show fully as they are, Tree of
  Life's also over its dirty water.

## NPC blockers
Events that push Rallen back (`movePlayer`) when he walks into a zone at certain story steps:

| Script, event | Area | Blocks while | Ends by |
|---|---|---|---|
| `wii_iseki_group_talk` `dontgo_to_tyakuriku1`, `…2` | `WII_ISEKI` zone 0 (way to Inception Hill) | 1.1.2-1.1.6, and 1.1.8 | story moves on |
| `wii_mura_group_talk` `DoNotEnterHakkutu`, `…2` | `WII_MURA` zone 2 (Excavation Site way), stand point 9 | 1.1.1-1.2.x; again at section 7.10 and post-game line 14 at 0.5 | story 1.3.0 |
| `wii_mura_group_talk` `DoNotEnterTyakuriku`, `…2`-`…4` | `WII_MURA` zone 0 (Inception Hill way, the ship), stand point 7 | 1.1.1-1.3.x; again at 7.10 and post-game 0.5 | story 1.4.0 |
| `wii_mura_group_talk` `DoNotEnterHasi` | `WII_MURA` zone 1 (way to `WII_HASI`), stand point 3 | 8.6.3 only (post-game) | story |
| `dol_tyakuriku_group_talk` `DoNotEnterKairo` | Doldogo landing site, zone 1 (way to Forest Shortcut), stand point 3 | 2.0.1-2.0.5; again at 2.1.7 and 8.3.0 | at 2.0.8 NPC 67's talk 499 (`putTalk05`/`talkPartner03`) opens exit 0 and moves to 2.1.0 (story-progress rows 114-115) |
| `men_sabaku_group_talk` `whatIsThis` | `MEN_SABAKU` zone 5 | before 4.14, once (`talkHeard(1123)`) | a hint, not a real block |
| `wii_sougen` `no_Ride_Spe` / `have_Ride_Spe` | `WII_SOUGEN` zone 0 (the Light Bridge) | until key 146 | hint talks about riding (item 159), not a block: talk 328 plays, the bridge still works when riding |

## Story-step area gates
Exits a script closes until a story step. Version swaps (an area keeping its tutorial copy's
exit, `*_TYAKURIKU2`, `WII_MURAKOWARE` before chapter 2) are left out: the same place, another
stage. "Opened by" is the event that opens it; the step after it is when the exit stays open.

| Area | Exit (n → where) | Closed while | Opened by |
|---|---|---|---|
| `WII_ISEKI` | 1 → `WII_SIREN` | always, except 1.1.8 or key 35 | `wii_iseki_mario` `getCozmolink` (1.1.6) |
| `WII_HUZITYAKU` (Valley of Mist) | 1 → `WII_DOUKUTU` (Master's Cave) | section 1.7 | `wii_huzityaku_group_talk` `talkPartner02` (talk 333) → 1.8 (story-progress row 83) |
| `WII_DOUKUTU` (Master's Cave) | 0 → `WII_HUZITYAKU` | before 1.8.4 | `wii_doukutu_group_talk` `talkPartner06` (talk 341) |
| `WII_TIHOUMURA` | 1 → `WII_SANDO` (the King Gate's wall, not a closed exit) | until section 7.2 | evolved Spectrobe of each property at 7.1 (above) |
| `WII_SONTYOU` | 0, 1 closed; 2 → `WII_MURAEND` open | 7.10 (and post-game line 14 at 0.5) | story |
| `DOL_TYAKURIKU` | 0 → `DOL_KAIROU` | section 2.0 | NPC 67 at 2.0.8 (above) |
| `DOL_TAIZYU` (Tree of Life) | 1 → `DOL_MEGUMI` | before 2.2 | story section 2.2 |
| `DOL_TAIZYU` | 2 → `DOL_TAKI` | before 2.3 | section 2.3 |
| `DOL_TAIZYU` | 3 → `DOL_NUMA` | before 2.4 | section 2.4 |
| `DOL_TAIZYU` | 4 → `DOL_ISEKI` | before 2.5.4 | story after 2.5.3 |
| `DOL_NUMA` | 1 → `DOL_DOUKUTU` | before 2.4.5 dig | `unlockedGimmick_2`: dig spot `DIGW_01` at 2.4.5 (`treasureDug(0)`) |
| `DOL_BOSS` | 1 → `DOL_TYAKURIKU` | until the boss talk | `endQuestTalk` (talk 696/697) |
| `KOG_TYAKURIKU` | 1 → `KOG_KUREBASU` | before 3.3, and 3.4-3.5 | `kog_tyakuriku_group_talk` `talkedangryRallen` (talk 768) |
| `KOG_KUREBASU` | 1 → `KOG_DOUKUTU` | before 3.3.3 | story |
| `KOG_ISEKIMAE` | 1 → `KOG_HEKIGA` | before 3.8 | `battleEnd` (`kog_isekimae_ev_liberation1` won at 3.7.1) |
| `KOG_BOSS` | 1 → `KOG_TYAKURIKU` | until the boss talk | `endQuestTalk` (talk 872/873) |
| `MEN_MURA` | 1 → `MEN_SABAKU` | section 4.1 | `men_mura_matt` `talkedgateOpen` (talk 918); closed again by `talkedBigFishCrisis`, reopened by `talkedBigFishQuest` |
| `MEN_SABAKU` (desert) | 1-6 → `MEN_ISEKI_A`-`F` | sections 4.2-4.14: ruin n opens at section 4.(2n+1) | each ruin's gimmick (`gmk_men_sabaku` `Iseki?GimmickEnd`) |
| `MEN_SABAKU` | 14 → `MEN_RIDE` | always, except 4.15.0-4.15.3 | `men_sabaku_group_talk` `talkedgoodByeNeal` |
| `MEN_SABAKU` | 7 → `MEN_KAKERA` | sections 4.2-4.15 | `battleEnd2` (`btl_men_sabaku_boss02` at 4.15.10) |
| `MEN_SABAKU` | 8-13 → `MEN_ISEKI_*_TOP` | always (tops are reached from inside) | - |
| `MEN_ISEKI_A`-`F` | 1 → the ruin's top | until Neal's talk in it | `men_iseki_?_group_talk` (talks 1188, 1191, 1198, 1204, 1210, 1215) |
| `SLA_F100`/`F200`/`F500`/`F800` | 0 (entered from 0) | until the floor's gimmick | `endExpressEv` (gimmick 2 → 37) |
| `SLA_TOP` | 0 | until the boss talk | `endQuestTalk` (talk 1281/1282) |
| `BAH_TYAKURIKU` | 1 → `BAH_KAZAN_A` | from 6.0.2 | `talkedletsGoKazan` (talk 1284) |
| `BAH_KAZAN_A` | 1 → `BAH_KAZAN_B` | before 6.1.3 | `talkedletsGoBossArea` (talk 1289) |
| `BAH_BOSS` | 1 → `BAH_TYAKURIKU` | until the boss talk | `endQuestTalk` (talk 1321/1322) |
| `KB_ZONE_01`/`02`/`03` (Krawlosphere) | the way on | until the zone's boss | `battleEnd1` (7.6.4, 7.7.3, 7.8.3; post-game line 14 too) |

With the randomizer option `story_exit_items`, five of these also need a Shard (`DOL_TAIZYU` 2
and 4, `KOG_KUREBASU` 1, `KOG_ISEKIMAE` 1, `BAH_KAZAN_A` 1; [progress-blockers.md](../randomizer/progress-blockers.md), section 3).

Planets themselves are gated by **routes**: the Wiitera chief gives each one after the planet
before it is done (Key items, rows 167-171); route 6 (Krawlosphere) comes at 7.4.0
(`wii_sontyou_mario` `crisisWiitera`). `planetOpen(n)` (condition `0x47`) is never used.

## Not known
- What exactly unlocks the Card Input Machine (a flag `moveCardInput` sets, or the story step).
- Whether Expansion Cubes 2-4 (rows 156-158) give more Incubator room.

## The Cosmobile
From the code: mode events 16 and 17 open modes 28 and 29 (`Mode_Cosmobile`, the Cosmo menu) only when item 152 is
owned; which button sends 17 is not known. Without it a character model function also switches two parts off
(probably the Cosmolink and its weapon). Giving it twice changes nothing (`ToolList_Add`). Items 159 and 161 are
asked for by game code the same way. Addresses: `sr.py game_code find Cosmobile`.
(Opening the menu without the item was not tried in the game.)

A scan of `main.dol` for `li r4, 152..177` before a call finds only memory sizes and screen positions, but it
misses row numbers kept in small data, and the game does ask for some key items that way.

## Behaviour of gates in the game
- **Exit numbering**: in `DOL_TAIZYU` at story 2.2.0, `EXIT_TAKI` (exit 2) loads nothing and `EXIT_MEGUMI` (exit 1)
  loads `DOL_MEGUMI`. At 2.3.0 `EXIT_TAKI` loads `DOL_TAKI` and `EXIT_NUMA` (exit 3) loads nothing. At 2.4.1
  `EXIT_NUMA` loads `DOL_NUMA`.
- **Routes**: setting Slayso's byte (`+0xA60`, row 4) to `01` makes the ship's Planetary Navigation list Slayso,
  after a short new-planet cutscene that turns the byte to `05`. The chief's `enableRoute(1)` sets Doldogo's byte
  (`+0xA5D`).
- **King Gate**: in `WII_TIHOUMURA` before 7.2, Rallen is pushed back to x ≈ -392 (the gate) on the way to
  `EXIT_SANDO`. At 7.2.0 he stands there and the exit loads `WII_SANDO`. The 7.1 opening event itself was not
  checked.
- **Riding**: with item 159 at Doldogo 1.7, Pegatinum mounts at the Sunny Grassland bridge, the bridge appears, and
  riding across reaches the Ancient Village load zone.
