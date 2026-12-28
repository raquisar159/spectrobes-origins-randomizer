# Game file formats

What each file type on the disc holds, the save's inventory, and how `tools/research/decode_all.py` shows the files.

Tools: research/decode_all.py, randomizer/label_picture.py, randomizer/ap_item.py | See also: decoded/INDEX.md, [scripts.md](scripts.md)

Run that script to
build `decoded/` (next to `game/`): a searchable text copy of the game's data. **Search
`decoded/` before decoding a file by hand.** It's gitignored, since it's made from copyrighted
game files, so never commit or share it. Everything is big-endian.

| Type | Count | Status | Where it's described |
|---|---|---|---|
| `DB/*.bin` tables | 60 | **decoded** to `.tsv`, some columns named | [DB tables](#db-tables) |
| `DB/String*`, `DB/Ban*` | 20 pairs | **decoded**: every string, all languages | [String tables](#string-tables) |
| `.LXMF` archives | 1,094 | **decoded**: member list; all in `ARCHIVES.tsv` | [LXMF](#lxmf-archives) |
| `SCRIPT/*` | 656 | events and commands decoded (some conditions unnamed) | [scripts.md](scripts.md) |
| `STAGE/List/**/*.STG` | 150 | sections dumped; fields mostly unnamed | [STG](#stg-stage-lists) |
| `STAGE/**/*.HIT` | 431 | **decoded**: named points (spawns, fossils, doors) + mesh groups | [spawn-points.md](spawn-points.md) |
| `.txt`, `.csv`, `.rmdl`, `.rtsa`, `.r3mt`, `.rsca` | ~1,070 | **converted** from Shift-JIS to UTF-8 | [Text files](#text-files) |
| `sys/main.dol` | 1 | text strings only; code via Ghidra (`tools/research/ghidra/`) | |
| `.AISP`, `.FOS`, `.REF`, `CHARA/MDL/*_PARAM.BIN`, `.KCF`, `.LXDB`, `.lwm`, `.lwmt` | ~800 | **not decoded**: header words, name-like strings, hex | [Undecoded](#not-decoded-yet) |
| `.tpl` (layout textures) | | C8 menu labels read and written (`randomizer/label_picture.py`) | [Textures](#textures-tpl) |
| `.brres` (and backups) | 4,178 | skipped: 3D models, textures, animations (open in BrawlBox); one item model read and rebuilt | [Models](#models-brres) |
| `.xls` | 6 | skipped: the `.csv` beside each holds the same data | |
| Save `gmdt00.bin` / RAM | | log book bitfield (gmdt +0xA66), inventory and weapons (+0xAB8) | [logbook.md](logbook.md), [Save inventory](#save-inventory-and-weapons) |

## DB tables
- Header: 32 bytes: `u32 1`, `u32 row count`, then zeros. Rows start at `0x20` and are a fixed
  size; the file is padded to 32 bytes. The decoder works out the row size from the file size.
- The game reads these tables from `DB/DB.LXMF`, which holds exact copies of the loose `.bin`
  files. Patch `DB.LXMF`, not the `.bin`.
- Named columns come from `KNOWN_FIELDS` in `decode_all.py`. Add a field there when you confirm one.
  Unnamed columns are titled `+offset`, one 4-byte word each. How a word is shown:
  `1.5f` = float; `-1`; `3|7` = two u16s; `10.0.0.0` = four bytes; otherwise a plain number.
- `resolved_name` column: ActorTable (row *r* → English string *r*), ItemTable (string id − 1),
  CreatureTable (its ActorTable row's name).
- Links found so far: CreatureTable row → LearnTable row (same number) → LearnContentsTable →
  SkillTable → SkillContentsTable → AttackTable (see [enemy-data.md](enemy-data.md)); TreasureTable →
  TreasureContentsTable → ItemTable (see [fossils.md](../randomizer/fossils.md)).

## String tables
- `String<Lang>Table.bin` holds null-terminated UTF-8 strings; `String<Lang>TableIndex.bin` has
  one `u32` per string at `0x20 + 4·N`, the string's offset minus `0x20`.
- No language = Japanese; `Eng`, `Fra`, `Ger`, `Ita`, `Esp`, `Dut`, each with a `Pal` (European)
  version. All have 10,746 strings, except Dut/Ger/Ita at 10,617.
- String *N* is the text with id *N*+1 elsewhere. Character, Spectrobe and Krawl names all live
  here: ActorTable row 100 (`E000A_1`) is "Kurag".
- The game loads them loose by name (`DATA/DB/StringEngTable.bin`, not from `DB.LXMF`), so a patch
  can replace the file. Text file header `+4` = size of the rest. Each string ends in a zero; after
  a non-empty string 0-3 more zeros follow (the rule isn't simple alignment: `TEK` takes 4 bytes,
  `Dyrus` 9), and empty strings are one zero byte. Both files end with zeros to a multiple of 32.
  So rewrite one string in place, or add it at the end and move only its index entry
  (`testing.py set_string`).
- `Ban*Table` = profanity filter word lists (one per language).
- Decoded to `decoded/DB/strings/<Table>.txt` as `number<TAB>text`.

## LXMF archives
- Magic `FMXL`, then version bytes (`02000000` in `DB.LXMF`, `01010100` elsewhere), `u32 member
  count` at `0x08`. Members are listed from `0x40`, 32 bytes each:
  - version 2: `u64 size, u64 offset, u64 name offset, u32 size, u32 size`
  - version 1: `u64 offset, u64 alignment?, u64 name offset, u32 0x40, u32 size`
- Member names are full paths such as `DATA/CHARA/MDL/B000_1/B000_1.REF`. Character archives
  bundle a model's `.brres`, `.REF`, `_PARAM.BIN` and sound `.LXMF`.

## SCRIPT
- No file extension. Events, each with a condition and a block of commands; the full layout and
  every opcode are in [scripts.md](scripts.md). `decode_all.py` prints them as readable lines
  (`addItem(112 Torgapod)`), using the tables in `tools/research/script_ops.py`.
- All 656 parse exactly; 34 never-loaded leftovers have no length word ([scripts.md](scripts.md)).
- `SCRIPT/proto.csv` is a readable developer prototype of a battle script.

## STG (stage lists)
- Header: `(u32 count, u32 offset)` per section until the first section starts. The decoder
  guesses each section's entry size from the next section's offset, and shows text as `"…"`.
- `STAGE_*.STG` section 4 lists spawn slots and their `ENE_xx` points (see [spawn-points.md](spawn-points.md)).
- `STAGE_*.STG` section 5 lists stands: 68-byte records `u32 number, char[32] stand, char[32]
  point` (`STAND_KAJIYA`, `NPC_01`); scripts' `addActor`/`moveActor` put NPCs on them
  (`gamedata.stg_stands`, [scripts.md](scripts.md)).
- `STAGE_*.STG` section 0 lists entrances (`ENT_xx` → `PL_xx` player point) and section 1 the
  exits (load zones): one record each, `u32 id, u32 index, u32 destination area, u32 destination
  entrance`, then names (`AREA_xx` trigger, `EXIT_xx`). The area number (the same number as save
  `+0x10F`) is a row of `DB/ScriptTable`, whose `u32 +0` is the `StageList.STG` row to load; it
  equals the area number except rows 15-17 (15 = `WII_KYOKUGEN`, 16 = `WII_SONTYOU`,
  17 = `WII_SAKABA`; `gamedata.area_stages`); the entrance is an index into that area's
  section 0. E.g. Dawn Bridge `EXIT_SOUGEN` → 10, 1 (Sunny Grassland).
  Rewriting them (`randomize.py --warp`) sends the player to the new area.
  `StageList.STG` has a different layout: `u32 count`, then 0x100-byte entries of two paths.

## Text files
- Stage and gimmick `.txt` lists, developer `.csv` sheets and the XML-like `.rmdl`/`.rtsa`/
  `.r3mt`/`.rsca` are text. Most are Shift-JIS with Japanese comments; the decoder writes UTF-8.
- Useful developer sheets: `CHARA/COMMON/CHR_DEFINITION.csv` (every character model and
  which motions it has), `CHR_CMM_ATK.CSV` / `CHR_CMM_CMB.CSV` / `CHR_CMM_MSL.CSV` (attack,
  combo and missile parameters with column names), `KASEKI/GANSEKI/ExcavateStoneList.csv`
  (dig rock layout).

### Stage gimmick lists
Read by `Gimmick_ParseScene` ([game-code.md](game-code.md)).
- `STAGE/Gimmick/List/<planet>/<name>.txt` describes one gimmick: its models, animations and what is there in each state.
- `SCENE "<model>.brres" "word" ...`: the words say how the model is drawn: `shadow`, `effect`, `water`, `bloom`, `p1`-`p7`, `transparent`.
- **`transparent` puts the whole gimmick in a later drawing group**, after the see-through models without the word. Two see-through models that don't
  write depth cover each other in drawing order: the last one drawn wins. `p7` alone changed nothing against a `transparent` model. That `p1`-`p7`
  is the order inside a group is a guess from the numbers; the game itself uses `"transparent" "p5"` (`Doldogo07_water_fall_01.txt`).
- The area lists in `STAGE/List` know the same words, plus `none` (`StageList_SceneWord`).

## Save inventory and weapons
From `Profile_Create` (Ghidra) and save files.

The save keeps one 12-byte entry per ItemTable row (178 rows, from row 0) at `gmdt00.bin`
**+0xAB8 + 12 x row** (RAM `0x812A1FF4`; `game_ram.INV_ENTRIES`). Three big-endian `u32`:

| Offset | What | Read by |
|---|---|---|
| +0 | flags: bit 0 and bit 1 (meaning unknown; maybe "seen"/"new" in the menu) | record methods `+0x28`/`+0x2C`, set by `+0x30`/`+0x34` |
| +4 | count you have now (max 99) | `Item_Have`, script `itemCount`, `itemGivable` |
| +8 | count ever obtained (goes up on every add, never down) | record method `+0x24` |

**Weapons are rows 1-49 of this same block** (Cosmo Sword 1 ... Cosmo Glove 24 ... Sabo Shield 49;
every row's ArmTable link equals its row; `game_ram.WEAPON_ROWS`). An owned weapon reads count 1,
ever-got 1. A save past the glove gift has the Cosmo Glove at 1/1; a new game has only the Cosmo Sword.
There is no separate owned-weapons list.

How the code does it: the game-data object (`Profile_Create`) holds an inventory object at `+0x2D4`
(vtable `0x8063C898`) with 178 records at `+0x2DC` (12 bytes: vtable `0x8063CC18`, pointer to the
save entry, row). It also holds a weapon list at `+0xB34` (vtable `0x8063CB84`), 50 records by
ArmTable row that point back to the weapon's inventory record and to one `u32` each at save
`+0x1314` (all 0 in the saves read; meaning unknown). The weapon records' add (`+0x64`) and take
(`+0x68`) change that same inventory entry: count now, and for an add also count ever got.

**The weapon in Rallen's hand** is a `u32` at save `+0x857C`: its ItemTable row (1 = Cosmo Sword;
`game_ram.EQUIPPED`). Writing it is enough: after the next area load
he holds and uses that weapon. A change in the Equipment menu also moves `+0x8588` from 0 to 22
(meaning unknown; fights work without touching it).

**A weapon's strength** is ArmTable byte `+0x61`, the attack points it adds: Cosmo Sword 5, Cosmo Lance 12, Cosmo Axe 25, most other
axes 27 to 30, blasters 2 to 9. `+0x60` is its property, `+0x65` its type: 1 sword, 2 lance, 3 axe, 4 glove, 5 blaster, 6 shield.
The menu shows Rallen's total: 90 at level 100 with the Cosmo Sword.

**An item is counted under the row that owns its link.** "Add one" (`0x801338A8`) takes the row's kind and its number in that kind's table, and adds to
the record listed for that number. `Profile_Create` fills those lists row by row, so if two rows share a link
the last one gets every count. All 33 `ToolTable` links have an owner. Rows 54-58 (54: the Battle Team Slot, 58: the Search Team Slot), made key items with links 2 and 3,
were therefore counted as rows 153 and 154 (the zone-blocker passes) and stayed at 0 themselves; `item_counts.py`
counts them directly. A made-up key item in any other row needs the same.

**Healing-item list:** at profile `+0xD94`
(vtable `0x8063CAEC`), 12 places of 8 bytes from `+4`, one per `DrugTable` row; the pointer at place + 4 is the item's
inventory record, and list `+0x64` points at the chosen place. Place 0 has row 0's record. A row whose `DrugTable` link is cleared
(rows 54-57, places 5-8) left its place empty: **using the last of a healing item** makes the game look through the later
places for one you hold (`0x800F2E10`), and it read from 0 at `0x80134DD4`. `item_counts.py` puts row 0's record there.
(Not verified inside a fight.) File offset `+0xDE0` is Lost Memo 1's count, not the start of the inventory block.

## Textures (.tpl)
Described here from the pause menu's labels (`LAYOUT/cosmo_menu/top_menu/us.arc`, `US/timg/`).
Nintendo's TPL: header `0020AF30`, picture count, table offset `0xC`; each table entry is two
offsets (picture header, palette header; 0 = no palette).
- **Menu labels** `menu_fnt00`-`05`: 256x32, format 9 (C8: one byte per pixel, an index into the
  palette; 8x4-pixel blocks, left to right, then down). Palette header at `0x14` (count, 0, 0,
  format 2 = RGB5A3, data offset `0x20`); the palette is the colours used, sorted, padded with
  `FFFF` to a multiple of 16; the picture header (height, width, format, data offset, wrap 0/0,
  filter 1/1) follows it, the pixels `0x40` after that. About 100 greys, some partly see-through.
- RGB5A3: top bit set = opaque RGB555; clear = 3 bits alpha, then 4 bits each R, G, B.
- `randomizer/label_picture.py` reads and writes these; it rebuilds all six labels byte for byte.
- Others seen: the item pictures `TOOL_*.tpl` are 128x128 C8 too; `status_fnt_*` are C4 (format
  8), other menu pictures use IA8 palettes (palette format 0).

## Models (.brres)
From `ITEM/MINERAL_BLUE.brres` (one model, MDL0 version 11, two textures). `ap_item.py`
holds the offsets used and reads such a model back into triangles.
- **Offsets count from the header that holds them**, so new data can go at the end of the file: point the
  header there, set the file size (`+8`) and nothing else moves. Blocks start on multiples of 32.
- **Points** (header: data offset `+8`, format `+0x18`, fraction bits `+0x1C`, bytes each `+0x1D`, count `+0x1E`,
  lowest and highest corner `+0x20`): 16-bit numbers; 13 fraction bits reach only 4 units, 12 reach 8. Normals the same (14 bits).
  **Colours differ:** bytes each at `+0x1C`, format `+0x18`.
- **Bone flags** (at a bone's `+0x14`): `0x100` = visible. Hidden among the weapons: only the Cosmo Shield's disc
  (`0x21F`, the others `0x31F`).
- **Model info** (at MDL0 `+0x4C`): corner and face count `+0x10` / `+0x14`, offset of the table from matrix to bone `+0x24`,
  lowest and highest corner `+0x28`. A wrong table offset crashes the game when it draws the model (`0x805931F0`).
- **Drawing:** GX commands: `0xA0` fan, `0x98` strip, `0x90` triangles, then the count and per corner the numbers of its
  point, normal, colour and texture point. The setup commands before them say how wide each number is (`0x50`)
  and the fraction bits (`0x70`). **Front faces are clockwise.**
- **Colour** of the crystals: texture 0 is looked up by which way the surface faces the camera (painted light), then the
  shader (`61 C0`) mixes in the light and vertex colours.

## Ground and wall meshes
The mesh groups of a `.HIT` file (listed from 0x10, [spawn-points.md](spawn-points.md)): `GROUND...` (any case; often several pieces) and `AISLE...` are what Rallen stands on, `WALL...` and
`TREE...` stop him (`WALL..MON..`: enemies only, by its name).
- Group record, 0x30 bytes: name (32), u32 polygon count, u32 offset of the polygons, u32 another offset (not known), u32 id.
- Polygon, **0x90 bytes**: a 16-byte header (a direction?), 16 floats as in the marker meshes (corners f0-f11, normal f12-f14, corner
  count f15), then 0x40 bytes not read. Checked: the sizes add up to the next group, and the ground's height matches Rallen's.

## Minimap models
An area's `STAGE/List/*.txt` names one on its `MINI_MAP` line (relative to `STAGE/Fld/`): an ordinary MDL0 (version 11)
of flat shapes that **land in the area's own coordinates once each piece's bone is applied**, the same as HIT points: x to the right,
z down, y = height. 107 areas have one. The raw points are already in place only for some pieces, so apply the bones.
Read by `randomizer/area_maps.py`. Offsets in the MDL0:
- `+0x10 + 4*i`: section i (a name index). 1 = bones, 2 = point sets, 10 = polygons. `+0x74`: six floats, the finished model's smallest
  and largest x, y, z.
- Bone: matrix number u32 at `+0x10`, 3x4 matrix (floats, already joined with its parents') at `+0x70`.
- Point set: data at `+0x08`, `+0x14` 1 = x, y, z, `+0x18` number format (0 u8, 1 s8, 2 u16, 3 s16, 4 float), `+0x1C` fraction bits,
  `+0x1D` stride, `+0x1E` u16 count.
- Polygon: vertex description (GX CP) at `+0x0C` and `+0x10`; at `+0x24` u32 size, u32, u32 offset (from `+0x24`) of the drawing
  commands; point set number u16 at `+0x48`, its bone's matrix number at `+0x08`. Commands: `0x80` quads, `0x90` triangles, `0x98` strip, `0xA0` fan.

## Not decoded yet
Every one of these has a `.txt` in `decoded/` with its header words, name-like strings and a hex
dump of the start, so you can search them by name.
- `.AISP` (magic `LWAI`, `STAGE/Hit`): probably enemy AI navigation paths for an area.
- `.FOS` (`EXCAVATE`): dig minigame data; the 2.7 MB ones look like voxel/mesh data.
- `.REF` (`CHARA/MDL`): bone/attachment names (`char_root`, `con_te_L`…) and their data.
- `CHARA/MDL/*_PARAM.BIN`: starts with an offset list; probably per-model parameters.
- `.KCF` (magic `LWCM`): camera data. `.LXDB`, `.lwm`, `.lwmt`: few files.
