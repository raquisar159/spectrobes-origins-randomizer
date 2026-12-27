# Enemy spawn points

How an area finds the points where enemies appear, and the file that holds them.

Tools: randomizer/spawns.py, randomizer/testing.py | See also: [enemy-data.md](enemy-data.md)

## How an area finds its spawn points
1. `STAGE/List/Informations/StageList.STG`: `u32 count` (119), then 0x100-byte entries:
   the area's list `.txt` path (0x80 bytes) and its `STAGE_*.STG` path (0x80 bytes).
2. The list `.txt` (Shift-JIS, e.g. `STAGE/List/01Wiitera/STG1_06_SOUGEN.txt`) names the
   models (`SCENE`), camera collision (`CAM_HIT`) and the collision file:
   `HIT "01Wiitera/STG1_06_SOUGEN.HIT"` (relative to `STAGE/Hit/`).
3. Section 4 of the `.STG` lists spawn slots: `SPAWN_01 → ENE_01`, ….
4. The `.HIT` file holds each `ENE_xx` point's position. Several areas share one `.HIT`
   (e.g. `STAGE_WII_TYAKURIKU` and `..._TYAKURIKU2`).

All 486 spawn slots of the 62 areas with enemies resolve to a point in their `.HIT`
(469 distinct points in 59 `.HIT` files).
`tools/randomizer/gamedata.py` has `stage_list()`, `stage_hit_path()`, `stg_spawn_points()`, `HitFile`.

## `.HIT` format (the named-point part)
Big-endian.
| Offset | Meaning |
|---|---|
| 0x00 | magic `0F 0F 0F 0F` |
| 0x04 | number of mesh groups (collision: `WALL`, `GROUND`, `TREE`…), listed from 0x10 as `(count, offset, id, 0)` |
| 0x08 | number of point groups |
| 0x0C | offset of the point-group table: `(count, offset, id, 0)` per group |

Each point is a 0x60-byte record:
| Bytes | Meaning |
|---|---|
| 0x00-0x1F | name (`AREA_01`, `ENE_01`, `KASEKI_01`, `MIN_01`, `DOOR_ELEMENT_01`…) |
| 0x20 | offset of its marker mesh |
| 0x24 | number of polygons in it (6 = box, 9 = box + arrow tip) |
| 0x28 | id |
| 0x30 | vec4, always (0,0,0,1) so far |
| 0x40 | **position** (x, y, z, 1.0) |
| 0x50 | **rotation** in radians (x, y, z, 1.0), usually only y (facing) |

Marker mesh polygons are 64 bytes: corners (f0,f1,f2), (f4,f5,f6), (f8,f9,f10), (f3,f7,f11),
then a normal (f12-14) and the corner count f15 (4.0, or 3.0 with the 4th corner left at zero).
The box sits on the point (probably an exporter's marker). Whether the game uses it is
unknown, so `HitFile.move()` drags it along with the point.

Leftover files like `_STG1_06_SOUGEN.HIT`, `*.HIT.true`, `*.HIT.new` aren't named by any list
`.txt`, so they're probably unused.

## Randomizer feature: `spawn_shuffle` (`tools/randomizer/spawns.py`)
Within each `.HIT`, the spawn points trade position + facing. Enemies only move to spots the
designers placed in the same area, so they stay on walkable ground.

The area's `.HIT` is probably read when the area loads, so load a normal save to see the change, not a save state.

## Other ways enemies appear
- **Dark Crystals** (dark sparkles; picking one up starts a fight): the `TY_xx` points, which
  `.STG` section 3 sends to TreasureTable row 84 (item `TOO_TEKIYOSERU`). 191 `TY_` points in 36
  `.HIT` files. Area scripts have a `Treasurebattle` event: when item 177 (`TOO_TEKIYOSERU`) is
  gained it forks the area's `btl_<area>` script, the same enemies as its normal fights.
- **Story and event fights** are started by scripts (`addEnemy*`, `reserveEnemy` + `popEnemy`; see
  [scripts.md](scripts.md)). Their spawn slots: "Story bosses" below.
- **Battle areas** (`BTL_AREA_xx`, 88 in 43 `.HIT` files): a point at (0,0,0) with a large
  trigger box. Walking inside can make field enemies pop in around the player, through a script
  that waits on the zone ([enemy-data.md](enemy-data.md), "How a field fight starts").
  In Inception Hill these, not the `ENE_` points, are where the enemies come from: moving the box
  away removes them, moving only `ENE_`/`TY_` points doesn't. See [cheats.md](cheats.md), "How No Enemies works".

## Story bosses
Story bosses in ordinary areas (not the `STAGE_*BOSS*` arenas) and scripted fights spawn at `ENE_xx` points:
`popEnemy(h, slot)`, `addEnemyToPoint(h, creature, slot)` and `addEnemyAroundPoint(h, creature, slot)` all hand the
slot to `FUN_803B67A8`, 0-based into the area's `.STG` section 4 (slot 5 = `SPAWN_06` = `ENE_06`). They use
224 of the 469 points. Moving one can put a fight out of reach (Dawn Bridge's boss lands across the broken bridge).

The feature `spawn_shuffle` (`tools/randomizer/spawns.py`) lets the `ENE_` points of an area trade places. It leaves alone
every point a story script uses: `keep()` reads them from the scripts. 38 areas have two or more points left to shuffle.

## Test aid: `--no-enemies` (`tools/randomizer/testing.py`)
Moves every `BTL_xx` point with its box (except in boss arenas) and every `TY_xx` point 20000 units sideways, so no
field enemies or Dark Crystals appear. `ENE_xx` points stay put, because story bosses in ordinary areas spawn at
them.

Setting the `.STG` spawn-slot count to 0, or moving points 5000 units down, does not work.
