# Story progress

The story's steps: what each one is, what it changes in memory, and which items and keys it gives.

Tools: live/track.py | See also: [items.md](items.md), [key-items.md](key-items.md)

Recorded with `tools/live/track.py` (snapshots before and after each step). The row numbers are used by other pages,
so they have gaps. Addresses are RAM; "save `+X`" is the same offset in `gmdt00.bin` (save block = RAM `0x812A153C`,
see [fossils.md](../randomizer/fossils.md)).

## Where progress lives
- **Story step:** save `+0x174` = chapter (1 Wiitera, 2 Doldogo, 3 Kogoeria, ...), `+0x175` = section, `+0x176` =
  step (RAM `0x812A16B0`-`0x812A16B2`). The tables below show section.step. A new chapter restarts at 0.0, and the
  old value isn't kept elsewhere in the save block. Script built-ins `advanceChapter/Section/Step`
  ([formats.md](formats.md)) presumably write it.
- **Current area number:** save `+0x10F` (RAM `0x812A164B`): 5 Haven Village, 8 Excavation Site,
  9 Dawn Bridge, 0x0A Sunny Grassland, 0x13 ship. `tools/live/zone_log.py` watches it.
- **Event bits:** single bits in save `+0x1D0`-`+0x290`. These are the key bits from `+0x1B5` and the talk-heard bits
  from `+0x1D9`; every story line's position is in [archipelago.md](../archipelago/archipelago.md), *Spotting checks*.
  The Wi-Fi ranking block (`0x806B3E50`, save `+0x8848`) does **not** change in any step here.
- Counters: save `+0x124` (u32; the low byte is `+0x127`) grows by one per defeated enemy; `+0x12B` counts things dug.
- `+0x11A`/`+0x11B` change every step (a timer?) and are left out.
- Key items given by script show up in the inventory (12-byte record per ItemTable row from row 2
  at `0x812A2010`); some handovers are only an event bit (see the Expansion Cube).

## New game
The new game sets up the owned Spectrobes at 0.0 (ActorTable rows 180, 162, 128, 215, see
[evolution.md](../randomizer/evolution.md)), then 0.0 → 0.7 in area 2, 1.0 → 1.8 in area 3, then area 18
(`WII_SIREN`) at 1.8. The game writes slot 3 by itself at 0.0 (right after the name is entered).

| # | Step | Items | Story step / bits set |
|---|---|---|---|
| 218 | From Inception Hill (area 2) into `WII_ISEKI` (area 3), first talk (33) | - | 0.7 → 1.1; `+0x1DD` `00 → 02` (talk 33 heard), log book `+0xA66` `03 → 07` |
| 219 | `WII_ISEKI`: talks with the people there | - | 1.1 → 1.5; `+0x1DE` `00 → E0` (talks 45-47 heard), `+0x1DF` `00 → 20` (talk 53), `+0x288` `00 → 80` (meaning unknown) |
| 220 | Elder at (70, 0) | - | 1.5 → 1.8 |
| 221 | Chamber of Ordeals (area 18): battle lessons, then the elder | - | 1.8 → 1.12 |
| 222 | On the way out: Rice Ball gift, then the save point talk | Rice Balls (seen as a box) | 1.12 → 1.16 → 1.19 |
| 223 | Back on Inception Hill: nine Krawl | - | 1.20 → 1.21, then 2.0 and area 5; free at 2.2 |

## Wiitera: from the village to Radese's quest

| # | Step | Items | Story step / bits set |
|---|---|---|---|
| 284 | Into the chief's house | - | 2.2 → 2.3 |
| 285 | Radese | - | 2.3 → 3.0; `+0x206` `00 → 01` |
| 286 | Excavation Site: talk, then the Rock Block dug at (214, -253) | Rock Block 0 → 1 | 3.0 → 3.4; `+0x201` `00 → 06`; `+0x288` `80 → A0` |
| 287 | Sudden fight, back to Radese | Torgapod 0 → 1; Lost Memo 6 0 → 1; Rock Block 1 → 0 | 3.4 → 3.6; `+0x206` `01 → 05` |
| 288 | Talk in the village, fight on Inception Hill, into the ship | - | 3.6 → 4.0 → 4.3; `+0x1D9` `00 → 0C`; `+0x1E5` `00 → 80`; `+0x289` `00 → 2C` |
| 289 | Lab lesson: fossil cleaned | - | 4.3 → 4.5; `+0x1D9` `0C → 1C`; `+0x289` `2C → FC`; `+0x28A` `00 → FF`; `+0x28B`, `+0x28C` `00 → 1F` |

## Dawn Bridge quest chain (Wiitera, after the tutorial)
| # | Step | Items | Story step / bits set |
|---|---|---|---|
| 01 | Gate NPC (Haven Village, south gate) opens the gate | - | 4.13 → 4.14 with `+0x1E6` (`0x812A1722`) `02 → 12` (the talk), then 4.14 → 5.0 a second later, nothing else set |
| 02 | Enter Dawn Bridge: cutscene, forced Krawl fight | - | 5.1 |
| 03 | Boss (Dogan) beaten | - | 5.2; `+0x286` (`0x812A17C2`) `10 → 90` |
| 04 | Talk to Kotetsu (sends you to the bridge guard) | - | 6.0; `+0x1E2` bit 0, `+0x201` `06 → 46`; log book gains actor row 15 |
| 05 | Talk to the bridge guard | - | 6.1; `+0x1E8` bit 0 |
| 06 | Kotetsu: find the apprentice | - | 6.2; `+0x1E8` bit 2 |
| 07 | Excavation Site: Kasa fight starts | - | 6.3 |
| 08 | Rescue Gumark; back at Kotetsu: "Expansion Cube" + Blue Mineral | **no item** (cube) | 6.8; `+0x1E8` bit 7, `+0x201` `46 → 76` |
| 09 | Kotetsu dialogue ends | - | 6.9; `+0x1E9` bit 0 |
| 11 | Ship: cube installed | **Expansion Cube (row 155) 0 → 1**; Incubator boxes 1 → 5 | 6.12; `+0x1DA`, `+0x282`/`+0x283` |
| 12 | Incubator feeding tutorial done | - | 6.13 |
| 13 | Kotetsu: Cosmo Lance, bridge open | **Cosmo Lance (row 9) 0 → 1** | 7.0; `+0x1E9` `01 → 11`, `+0x28F` `06 → 26` |
| 14 | Valley of Mist: boss fight starts (walked in from Sunny Grassland) | - | 7.6; `+0x202` `00 → 08` |
| 15 | Valley of Mist boss beaten | - | 7.7 |
| 16 | Cutscene: Rallen is given a crystal | - (not an inventory item) | 7.10; `+0x202` `08 → 18` |

## Master's Cave to Doldogo's Tree of Life
"W" = chapter 1 (Wiitera), "D" = chapter 2 (Doldogo).

| # | Step | Items | Story step / bits set |
|---|---|---|---|
| 81 | Talk to Radese before the cave (not needed) | - | W 7.10, no step; `+0x206` `15 → 95` |
| 82 | Walk to the Valley of Mist north end (~(-668, 34, -592)) | - | W 7.11 |
| 83 | Master's Cave door opens | - | W 8.0; `+0x202` `18 → 38` |
| 85 | Master's Cave: Lost Memos | **Lost Memos 1-4 (rows 67-70) and Lost Memo (row 161) 0 → 1** | W 8.4; `+0x203` `00 → 04` |
| 86 | (cave scene) | - | W 8.5; `+0x203` `04 → 0C`, `+0x28F` `26 → 36` (maybe "can read Lost Memos", unconfirmed) |
| 88 | Pedestal | **Pedestal Data (row 176) 0 → 1** | W 8.7; `+0x203` `0C → 1C` |
| 89 | Zen fossil | **Zenpod (row 110) 0 → 1**; new 13-byte record at `+0x141F` (the fossil?) | W 8.9; `+0x166F` `00 → 04`, `+0x16FF` `04 → 05` |
| 90 | Leave the cave | - | W 9.0; `+0x203` `1C → 3C`. Valley of Mist then has Zorb fights |
| 91 | Back in Haven Village: Jenna's welcome-back scene | - | W 9.1; `+0x1EC` `00 → 10` |
| 92-96 | Radese's house: properties talk, taken to the ship | - | W 9.2-9.5 → 10.0; `+0x207` `00 → 01 → 03 → 07`, `+0x290` `18 → 58` |
| 97-98 | Ship: evolution tutorial | - | W 10.1-10.3; `+0x1DA` `07 → 0F → 1F` |
| 99 | Spectrobe evolved (e.g. Komainu → Torgazar) | new Spectrobe record (row 215 slot) | W 10.4; `+0x1DA` `1F → 3F`, `+0x283` `7F 00 00 → FF FF 03`, log book `+0xA82` `00 → 04`, team table `+0x1D6C`-`+0x1D8C` filled |
| 100-101 | Back in Radese's house, then the village | - | W 10.5 → 11.0; `+0x207` `07 → 17`, `+0x1C7` `40 → 50`, `+0xA5D` `00 → 01` |
| 102 | Kotetsu: Cosmo Glove (50 Blue Minerals) | **Cosmo Glove (row 24) 0 → 1** | W 11.0, no step; `+0x19B` `00 00 → 01 00 01`, `+0x1C6` `00 → 40`, `+0x1FA` `00 00 → 80 0E`, `+0x28F` `36 → B6` |
| 103-106 | Ship cockpit scene, pick Doldogo | - | W 11.1-11.5; `+0x1DA` `3F → 7F → FF`, `+0x289` `FC → FE`, `+0xA5C` `01 01 → 05 05` |
| 107 | Land on Doldogo (area 20) | - | D 0.1; `+0x174` `01 → 02`, `+0x117` `01 → 02`, `+0x1C1` bit 7 (Doldogo visited?) |
| 108-111 | Walk to Verdant Village, into the chief's house | - | D 0.2-0.5; `+0x215` `00 → 02 → 06 → 0E` |
| 112-113 | Chief's talk | - | D 0.6-0.7; `+0x1C2` `00 → 03`, `+0x230` `00 → 04`, log book `+0xA66` `07 → 0F` |
| 114-115 | NPC that blocks the way in area 21 lets Rallen through | - | D 0.8 → 1.0; `+0x217` `00 → 04 → 0C` |
| 116 | Forest Shortcut (area 22): field fight | - | D 1.0, no step; 4 enemies |
| 118 | Tree of Life (area 23): arrive, fight starts | - | D 1.1 |
| 119-120 | Tree of Life fight won (6 enemies) | - | D 1.2-1.3; `+0x22C` `00 → 08` |
| 121-122 | Post-fight cutscene, back at the landing site | - | D 1.4-1.5; `+0x22C` `08 → 18`, log book `+0xA66` `0F → 2F` |
| 123 | Walk into the ship (save point) | - | D 1.7 |

## Side steps and gifts
Single steps out of story order. Where a gift names an item, it is the unmodified game's.

| # | Step | Items | Story step / bits set |
|---|---|---|---|
| 132-133 | Sunny Grassland monument: first-look scene | - | no step; `+0x1EE` `00 → 10`, `+0x27D` `00 → 05` (warps or scene) |
| 136 | Sunny Grassland Light Bridge, riding | - | no step; `+0x202` `b8 → b9` (likely talk 328 heard and key 146) |
| 138 | Tree of Life Stone Marker without the Cosmokey: talk only | - | no step; `+0x27D` `00 → 01` (the talk) |
| 140 | The same marker with the Cosmokey: it opens | Torga Lance | no step; story line 15 `+0x1A1` `→ 02`, `+0x1BD` `00 → 01` (key 64) |
| 186 | Haven Village chief, talk 362 | a fossil (Torgapod); Rock Block taken | 1.3.4 → 1.3.5 → 1.3.6 |
| 187 | The smith, talks 273 to 275 | Cosmo Glove; 50 Blue Minerals paid | story line 13: 0.1.0 → 0.1.4; key 142 set at tip 119 |
| 188 | Doldogo landing, talks 520 and 521 | Lost Memos 11, 12 | 2.2.0 → 2.2.1; key 157 on, then off |
| 189 | `DOL_BOSS`, talks 694 and 695 | Doldogo Shard | 2.7.3 → 2.7.6 → 2.8.0, which loads `DOL_SONTYOU` |
| 190 | The chief, talk 385 | Menahat Coordinates (dialog), Expansion Cube | 3.14.0 → 3.14.3 |
| 191 | Neal on Doldogo, talk 620 | 5 Purple Mineral | 5.6.0, no step; key 89 at the first |
| 194 | First Cosmobile (`wii_iseki_mario` `getCozmolink`) | Cosmobile | 1.1.6 while the item box is open → 1.1.7 when it closes (tutorial) → 1.1.8; nothing given again after an area reload |
| 195 | The chief, talk 385, then ship talks 16 and 17 | - | 3.14.0 → 3.14.3 → 3.14.5 |
| 197 | Kotetsu, talk 132 | Cosmo Lance | 1.6.13 → 1.7.0 |
| 198 | `SLA_TOWER_002`, talk 1241 (line 5 has no speech box) | - | 5.7.6 → 5.8.0; save +0x274 00 → 02 |
| 199 | Neal in `MEN_MURA`, talk 1028 | Blueprints | 4.17.4 → 4.17.7; save +0x259 00 → 30 |
| 226 | Doldogo picked in the ship's planet menu: landing, arrival talk | - | 2.0.1 → 2.0.2; area 19 → 20 |
| 243 | Pushed back from the Excavation Site at 1.3.0 | - | no step; `+0x22C` `18 → 58` (talk 670) |
| 244 | Pushed back from the bridge | - | no step; `+0x22D` `00 → 01` (talk 672) |
| 246 | Tavern keeper's gift | - | 1.3.0, no step; key 21 on, `+0x20F` `00 → 02` (talk 433) |
| 247 | Into the Excavation Site | - | 1.3.0 → 1.3.2 |
| 248-249 | Gate man at the bridge, then pushed back | - | 1.4.13 → 1.4.14 → 1.5.0 |
| 252-253 | Master's Cave door opens in its scene | - | 1.7.10 → 1.7.11 → 1.8.0; `+0x239` `00 → 02` (talk 769) |
| 255 | Into Master's Cave | - | 1.8.0 → 1.8.1 |
| 280 | Kotetsu's shield gift with a Sabopod child, talks 283-285 | a gift | story line 13: 1.3.0 → 1.3.4; `+0x1FC` `00 → 38` |
| 281 | `WII_ISEKI`: tavern gift, talks 63-65 | a gift | 1.1.12 → 1.1.16; `+0x1E1` `44 → 47` |

In the unmodified script, a Stone Marker opens again after an area reload and gives its weapon again, even when
the weapon is owned (the count stays 1: a weapon can't be owned twice).

## Steps that happen on their own
Some areas move the story on with a scene or a partner's talk:
- Master's Cave: 1.8.3 → 1.8.4 after Krux's gifts (`getKruxMemo`), 1.8.7 → 1.8.8 after `getSaidanData`.
- Great Desert, `endrideSpeTips`: 4.17.2 → 4.17.3.
- Kogoeria, `KOG_SHIELD` fight (`Cutin2`): 3.2.4 → 3.2.5.
- Tree of Life: 2.2.2 → 2.2.3, 2.3.0 → 2.3.1, 2.5.4 → 2.5.5 → 2.6.0.
- Kamtoga scene: 3.3.2 → 3.3.4.
- Ice ruins front (`KOG_ISEKIMAE`): 3.8.0 → 3.8.1.
- Fire ruins: 6.1.3 → 6.1.4 → 6.2.0 (scene 61, then talk 1289, which opens exit 1).
- Sunny Grassland quest fight (`wii_sougen_ev_quest_battle`): 8.2.0 → 8.2.1 after the last enemy; key 25 set.

## Where the items come from (scripts, `decoded/SCRIPT/`)
- **Expansion Cube:** Kotetsu's talk (`wii_mura_group_talk`, "at step 6.6 → `87 155`") only shows
  the handover. The item is added on the ship by `wii_ship_group_talk` event `talkPartner07`
  (when the partner's talk at story 1.6.9 ends: `advanceStep(0); addItem(155)`); the Incubator
  goes from 1 to 5 boxes at that moment (storage `+0x6B44`, RAM `0x812A9AA7`, see
  [card-codes.md](card-codes.md)). The script does nothing else, and no script command touches Incubator
  boxes, so the boxes come from owning the cube ([scripts.md](scripts.md)). The ship
  script later adds `156`, `158` (more cubes), `152` and `108` (Evolve Mineral) the same way.
- **Cosmo Lance:** free. `wii_mura_group_talk` gives item 9 at step 6.14 (`87 9`); no mineral check.
- **Cosmo Glove** costs 50 Blue Minerals: Kotetsu's own script `wii_mura_kajiya` has
  `removeMineral50` / `getGlove` (`56 97` removeItem Blue Mineral, `55 24` addItem Cosmo Glove),
  and later `55 47` (Cosmo Shield). Matches the walkthrough.
