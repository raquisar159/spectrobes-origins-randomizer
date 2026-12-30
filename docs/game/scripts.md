# Story scripts

The format of the game's compiled scripts (`SCRIPT/*`) and every command and condition they use.

Tools: research/decode_all.py, research/script_ops.py, research/game_code.py | See also: [formats.md](formats.md)

The script loader is in `main.dol` (addresses: run `python tools/research/game_code.py find Script_`). The tables in
`tools/research/script_ops.py` are the source of truth; `decode_all.py` uses them to write every script as readable
events in `decoded/SCRIPT/<name>.txt` (gitignored, rebuild with `python tools/research/decode_all.py SCRIPT`).

## How a script works
A script is a list of **events**. Each event has a **condition**; when it holds, the event's
**block** (a list of commands) runs. That's all the control flow there is, plus an `if` command.

Example, `decoded/SCRIPT/wii_sontyou_group_talk.txt` (the Wiitera chief):

```
event 5 getKaseki: when story(0) == 1.3.5
    startItemDialog(145 Mystery Pod)
event 6 showKasekiGet: when (story(0) == 1.3.5 and itemDialogClosed(145 Mystery Pod))
    removeItem(172 Rock Block)
    addItem(112 Torgapod)
    advanceStep(0)
```

So: at story step 1.3.5 the chief shows the Mystery Pod dialog; once it's closed, the game swaps
the Rock Block for a Torgapod fossil and moves the story on one step.

## File layout
All numbers are big-endian `u32`.
1. Header: 7 counts: names, A, B, conditions, commands, blocks, events.
2. Names: `(id, length, text)` each. The id is an **event id** (`talkedTalk01_01`, `A_init`...).
   Several events can share an id and name (`wii_ship_group_talk` uses `SuccessHakkutu` for three
   steps); `enableEvent`/`disableEvent` switch only the last event with that id (from the loader's
   code, not verified in the game; see *One entry per event*).
3. Length: one `u32`, the number of words that follow (sections A to events). The game reads it
   and skips any words left over up to it. It is exact in all 622 files that have it; 34 files
   don't have it (see *Files without the length word*), and the decoder uses the length to tell
   the two apart.
4. Section A: `(kind, count)` pairs. Kind 0 = `count` enemy handles (battle scripts); 0 is the
   only kind in any file.
5. Section B: packages, `(event id, block index)` pairs: `callPackage(id)` runs that block (105 scripts have them,
   2 of them the never-loaded `men_mura_gorge`/`kandel`; in loaded scripts 105 of 106 `callPackage` calls name one,
   `wii_mura_grant` calls a `check_update` it lacks). The decoder doesn't print package blocks.
6. Conditions: opcode, then a fixed number of args (table below).
7. Commands: opcode, then a fixed number of args (table below).
8. Blocks: `count`, then that many command indexes, run in order.
9. Events: `(event id, condition index, block index)`.

Indexes are 0-based within their own section. Command `0x00` is `if (condition, block, block)`;
-1 for "no else". Conditions `and`/`or`/`not` take condition indexes.

## Argument meanings
- **story(line) == a.b.c**: line 0 is the main story; `a.b.c` = chapter.section.step. The
  numbers in [story-progress.md](story-progress.md) (like 6.12) are section.step; Wiitera is chapter 1.
  `advanceChapter/Section/Step(0)` move line 0 on.
- **item**: `ItemTable` row (names printed by the decoder). Same numbers as `addItem`.
- **creature**: `CreatureTable` row, the enemy kind for `addEnemy*`/`reserveEnemy`
  (`btl_dol_numa`: 34 Znail, 35 Gigaznail in Doldogo's swamp). Sure from code: the
  command looks it up with `Db_CreatureRow` ([enemy-data.md](enemy-data.md), "Per-area enemies"); changing it is not verified in the game.
- **h**: a handle the script picks (0, 1, 2...) for an enemy or actor, used by later commands.
- **slot**: `popEnemy(h, slot)` puts enemy `h` at spawn slot `slot` (0-based: slot 5 = `SPAWN_06`
  = `ENE_06`, see [spawn-points.md](spawn-points.md)). This is how story bosses are placed.
  `addEnemyToPoint(h, creature, slot)` and `addEnemyAroundPoint(h, creature, slot)` take the same
  slot: all three hand it to `FUN_803B67A8(stage, &slot, mode)` (mode 1 = around the point).
- **event**: an event id from the names list (`enableEvent`, `forkScript`...).
- **partner** and **stand** (from the files, likely): `addActor(partner, stand, n)`
  puts talk partner `partner` (the N of `talk(N)`, `bindTalk(N, ...)`; one number per character
  in the whole game: Neal is 8) on row `stand` of the stage's `.STG` section 5, which names a
  stand and its point (`STAGE_WII_MURA`: stand 0 = `STAND_KAJIYA` at `NPC_01`, the blacksmith).
  `moveActor(partner, stand)` moves it later. Checked by name on 20+ characters on all five
  planets (Radese → `STAND_RADESE_01`, Salia → `STAND_SALIA`, fisher → `STAND_TURIBA`). In the game, talking to the
  blacksmith Kotetsu, Rallen stands at (-398.5, -38.8, 426.2) facing −x, so `NPC_01` (-414, -35, 427) is 15.5
  straight ahead (the usual talking gap). `addActor`'s third number is open (0, 1, 3, 4, 6 seen). A character can be added by
  the area's main script (`dol_sontyou` adds Salia) and the ship's partner 1 is only moved.
  `items.py` uses this for talk gifts' positions (`gamedata.stg_stands`).

## How sure we are
- **yes**: the name comes from the game's own debug print inside that command's code
  (`addItem( %d )` and so on, printed via `Script_DebugPrint`). Arg counts are from the parser, so
  they're exact for every opcode.
- **likely**: worked out from what the code does and checked against real scripts (e.g.
  `talkEnded(2, 360)` always follows `bindTalk(2, 360)`; story numbers line up with
  [story-progress.md](story-progress.md)).
- **?**: arg count known, meaning not. Conditions have no debug prints; none of the 103 is `?`. The table's last column says what each run function checks even where the
  meaning is open. Names ending in `?` are guesses from nearby code.

## Answers this gave
- **Expansion Cube**: `wii_ship_group_talk` event `talkPartner07` gives it when the partner's
  talk at story 1.6.9 ends: `advanceStep(0); addItem(155 Expansion Cube)`. No command in the whole set changes Incubator
  boxes, so the 1 → 5 boxes come from owning the item, not from the script.
- **Items and flags each event gives**: grep `decoded/SCRIPT/` for `addItem(`, `removeItem(`,
  `advance`, `enableKey(`, `enableRoute(`, `enableTreasure(`, `openExit(` and so on.

## Talk records
The TalkServer (pointer at `0x80782C08`,
r13-0x13F8; vtable `0x8064FB34`) keeps a sorted map from partner number h to that partner's talk
record, filled as an area's `addActor` lines run. The map's header is TalkServer `+8`; its `+0`
is the root node. A node is `+0` left, `+4` right, `+8` parent, `+0xC` h, `+0x10` record
(`FUN_8028A580` looks h up). `game_ram.talk_records(d)` reads it. Record bytes:

| Offset | Size | Meaning |
|---|---|---|
| `+0x50` | u32 | talk (message) number bound to h, e.g. `0x1F6`; 0 when none |
| `+0x54` | u8 | 1 while a talk is bound (TalkServer `+0x3C`, bind), 0 after an unbind (`+0x40`) |
| `+0x55` | u8 | 1 once that talk has ended (condition `0x19` `talkedTo`); back to 0 at the next bind |
| `+0x58` | u32 | talk mode, the bind's third argument (3 for village talk) |
| `+0x5C` | u8 | asleep: 1 after `sleepActor`, 0 after `wakeupActor` (condition `0x20`). `bindTalkAuto` to a sleeping partner holds Rallen for good: the talk never starts |

Writing `+0x5C` alone stops talking but leaves the talk prompt drawn: the real commands also
refresh it (`FUN_8028CC84`). The map is empty on the title screen; h0 and h1 are probably Rallen and Jeena (the ship's script moves one or the other by `master`).

## Spare partner talks
Options that add a line of their own rewrite a partner talk
(`TalkTable` +0 high half = 88, said by Rallen or Jeena) that no script uses. "No script uses it": its
number is in no `bindTalk`, `bindTalkAuto`, `bindTalkArea`, `talkHeard` or `talkEnded` of any file in
`SCRIPT/`, and no other talk shares its lines or strings.

| Talks | Lines in the game | Used by |
|---|---|---|
| 869, 870, 1221, 1222, 1276, 1323 | 1 | `story_exits.py` (`need_message.SPARE_TALKS`, `STORY_TALK`); 1323 also `area_locks.py` (same text) and `warp_shuffle.py` (never on with these) |
| 672, 769 | 1 | `area_locks.py` |
| 670 | 1 | free |
| 1262, 1265, 1271, 1272 | 2, cut to 1 | `zone_blockers.py` |
| 685, 1187, 1192, 1206 | 2 | free |
| 1211, 1264 | 2 | free by the scripts, but the number also stands in the game's code (`li`), use not looked up |
| 28, 220, 319, 320, 327, 509, 761, 848, 857, 863, 1304 | 2-8 | free; `TalkTable` +0 low half is 0, not 2 as in most lines said on the move (meaning unknown) |
| 30, 31 | 1 | avoid: "no time to go back to the ship" lines, perhaps started by the game's code (a guess) |

1262, 1265, 1271 and 1272 are not in main.dol's code either (no `li`, `addi` or compare with those numbers).
`need_message.set_line` rewrites a talk and cuts it to one line. Two modules must not rewrite the same talk or string.

## Shut exits and event zones
- `closeExit(n)` clears the exit record's open flag (`+0x10`) and switches on the exit's own wall
  (`+0x14`); `openExit(n)` does the opposite. `atExit(n)` needs that flag, so it is **always false at a
  shut exit**.
- `playerEntered` / `playerLeft` / `playerIn` (n) use the stage's event zones: STG section 9, the file's
  last section, 40-byte records `u32 id, u32 number, char[32] box name in the .HIT`. They ignore the
  exits' flags, so they work in front of a shut exit. A record added at the end works in the game.
- Each exit has a box `AREA_nn` (the load zone) and `AREA_nn_NAME` (the exit's name sign), but doors
  can stop the player before both: a door's wall is the `.HIT` mesh `GM_WALL_nn` that its gimmick's
  list file names (`OBJ_HIT "wall"`; 0x90 bytes per face, corners from `+0x10`).
- An event switches off when it fires; `enableEvent` from a second event (`when not playerIn(n)`) arms
  it again once the player has left. With `repeatEvent` and a small box, walking along its edge
  fires it every few seconds. If the event starts a talk, add `talkedTo(h)` (the talk is over) to the
  second event: during a talk `playerIn` can read false with the player still in the box, which armed
  the event again (`need_message.py`; the reason isn't known).

## One entry per event
- `enableEvent`, `disableEvent` and `eventEnabled` name an event by id. The parser keeps a map per
  kind, event id to entry (`+0x28`, `+0x34`, `+0x40`), and `ScriptParser_MapInsert` (`0x80145FD8`)
  **keeps the first entry and ignores later ones** with the same id. `Script_ParseEvent` then links
  only the entry in the map to its event.
- A second entry is never linked: the command does nothing and `eventEnabled` reads false (so `not
  eventEnabled(0 initialize)` is true from the first frame). No original script has a second one
  (all 656 checked: 1275 ids, none twice in a kind).
- Several blocks or conditions may use the same entry. `Script.add_cond` / `add_cmd` share it, so
  features needn't care.

## Files without the length word
All 656 scripts parse exactly. 34 have no
length word after the names; read without it, each one comes out exact and makes sense
(`wii_siren_ax_battle`: `when true(): addEnemyToPoint(0, 14, slot 0)`; `when enemyDead(0):
exitScript()`). They look like the output of an older script compiler:
- 13 of them don't parse at all with a length word read (run out of data, or 2 words left over): `btl_kog_siren_b_event`,
  `btl_kog_siren_b_event2`, `kog_isekimae_ev_quest_battle`, `kog_kurebasu_free_battle`,
  `kog_test`, `men_mura_gorge`, `men_mura_kandel`, `men_sabaku_ev_last_quest_battle`,
  `sla_f001_mario`, `wii_hakkutu_free_battle`, `wii_hasi_free_battle`, `wii_hasi_free_battle1`,
  `wii_hasi_free_battle2`. None was cut short: each file ends exactly.
- 21 "parse" by chance with a length word read, as nonsense: `btl_E000A_1/_2`,
  `btl_E005A_1/_2`, `btl_E006A_1/_2`, `btl_E008A_1/_2`, `dol_doukutu/megumi/numa/takadai/taki_free_battle`,
  `kog_setugen_free_battle`, `wii_huzityaku/sougen/tyakuriku_free_battle`, `dol_taizu_ev_rescue`
  (a misspelled copy of `dol_taizyu_ev_rescue`), `men_sabaku_ev_special_battle`,
  `wii_sando_ex_ev_liberation` (the real ones are `..._liberation1`-`3`), `wii_siren_ax_battle`.

**Never loaded (sure from the files, not tried in game):** the game's loader `Script_Load`
always reads the length word, so it would misread all 34. And nothing starts them: a script is
started by name from another script's names list (`forkScript`, `moveScript`), and none of the 34
names is in any script's names list, in `ScriptTable`, or in `main.dol`. For example `men_mura`
starts 15 villagers' scripts but not `men_mura_gorge` or `men_mura_kandel`; no `*_free_battle`
script is started at all (areas use `btl_<area>` instead). `kog_test` only forks two other
scripts. So they are development leftovers. The decoder decodes them and marks them; the
randomizer (`spawns.py`, `area_enemies.py`, `items.py`) skips them.

## How the opcodes were named
- `Script_ParseCommand` (`0x80143D98`) is a `switch` on the command opcode. Each case reads its
  args with `Script_ReadWord` and builds an object; the object's vtable `+0xC` is its run function,
  which calls `Script_DebugPrint` with the command's name. Following ctor → vtable → run → print
  named all 95 commands.
- `Script_ParseCondition` (`0x80141EF0`) is the same for conditions; their run functions return
  true/false and print nothing, so they were read one by one (decompile the run function: the
  vtable is set in the constructor the parser calls).
- Conditions: each parser case calls a constructor that stores the vtable; its
  `+0xC` is the run function (a few constructors first store a base vtable `0x806A7A70`; take the
  `0x8064xxxx` one). Ten opcodes (`0x01 0x1F 0x21 0x25 0x26 0x2E 0x4F 0x54-0x56`) build an object
  whose run is `li r3,0`: always false, left over. The run functions call singletons found by
  the source-file string in their constructor: StageServer (`r13-0x1D8C`), TalkServer
  (`r13-0x13F8`), PlayerServer (`r13-0x13E8`), Mode_Manager (`r13-0x12A0`, `+0x2C` = "mode id is
  active"), Mode_Scratchpad (`r13-0xBB0`), the party/entity list (`r13-0x1C74`; entity slots
  `+0x4` player, `+0xC` ?, `+0x14` child Spectrobe).
- Game-data sets: `FUN_80153F3C(set, n, on)` writes them; `enableKey` uses set 3 and
  `enableMeet` set 0, so condition `0x2D` is `keyEnabled` and `0x5B` is `meetEnabled` (`0x15` compares
  story lines). Condition `0x17` reads set 6, which no script command writes.
- Singleton vtables (stored first by each constructor): StageServer `0x8063289C` (ctor
  `0x80033E50`), TalkServer `0x8064FB34` (ctor `0x80290BC4`), PlayerServer `0x80650790` (ctor
  `0x8029C12C`). Mode_Scratchpad (vtable `0x8065E048`) is a shared blackboard of plain fields
  with get/set methods; Mode_ConnectDS writes `+0x14`, Mode_Challenge `+0x24`, and script state
  changes count `+0x1C`. Its writers named `0x5C`, `0x5D` and `0x65`.
- The tutorial `wii_siren_tutorial_01` waits on one condition per lesson, and its tips
  (`TipsTable` rows 97-109 -> `TipsContentsTable` -> `StringEngTable`) say what each lesson asks
  (attack, "Go!", combo "Go!", lock-on "Go!"): that names `0x51`, `0x52`, `0x53`, `0x62`, and
  `0x4E` comes from the tip before `battleStart`. `FUN_803029F8` is "==", which matters for `0x32`/`0x34`
  (state 3 left, state not 3). `0x05`'s 118 named scripts all end with `exitScript()`.
  `0x3A` reads the same save-side entrance [area-warp.md](area-warp.md) found for area changes.
- `0x19`, `0x20`: the talk records are in RAM, reached through the TalkServer's partner map (see *Talk records*).
- Child, stage and save ops: the `moveSave` class prints its mode's
  own name (`Script_DebugPrint`): modes 3 and 4 are `moveSaveLonely()` (story 4.17.7, Rallen alone)
  and `moveSaveForE3()` (the `e3_` demo scripts). `0x4D`'s run code (`0x801BA714`, not a Ghidra
  function) only prints `startHint( %d )`. `0x40`: the party vtable is `0x80635690`
  (`PuppetSharedManager.cpp`); its `+0xC0` leads to the spot setter `0x80076ADC`.
- Code-only conditions (`0x31`, `0x47`, `0x5A`): Ghidra plus the vtables read from `main.dol`. The game-data object (`Profile`, vtable `0x8063C518`, built in `FUN_8012F678`) gives `+0x14` the save-side object and `+0x1C` the inventory; the DB table directory (`0x806A7538`, 16 bytes per table in `DATA/DB` file order) tells which table each lookup reads (PlanetTable has the 10 rows `0x47` indexes).
- Talk ops: `op03` (run `0x8019390C`)
  queues kind 18 on the runner with the running event (`FUN_8014EFFC`); the handler
  (`0x801490B4`) sets that event's byte `+0x10` to 1, as `enableEvent` does (`disableEvent`: 0,
  `eventEnabled` reads it). Events switch off when they fire (`wii_hasi_monument` waits for
  `not eventEnabled(0 initialize)`, and `initialize` never disables itself), so `repeatEvent`
  lets an event fire again: it ends 234 scripts' blocks for save points, Dark Crystal battles and
  `update_actor`. `op15` calls the `DebugAlert.cpp` singleton (`r13-0x1778`) with (event, 180),
  an empty function in this build: a debug alert of the event name (`START_step1`, `ok`, `ng`),
  3 scripts. `0x17` and `0x5F`: see their rows; their uses are mostly in packages.
- **Order of events and commands:** each frame
  `Script_Update` (`0x80140344`) first works out **every condition of the script** (`0x8014784C`), then goes through the
  events in order and runs the block of each one whose condition held (`0x80140B60`, `0x80140CE0`). An `if` picks its branch at once, but `addItem`, `enableKey`, `startItemDialog`
  and most others only join the script's queue; `Script_RunQueue` (`0x8014AA74`) works that off afterwards and
  stops at one that waits, such as an open item box. So a condition never sees what an
  earlier command of the same frame does. To wait for another event's commands: `eventEnabled(it)`
  (goes off as it starts) or `keyEnabled(k)` with its `enableKey(k)` queued last. That holds from the next frame on:
  two events that become ready in the same frame both run, whatever the first one switches off. To let only one
  start, the later one's condition must also say `not (the first one's condition)` (`placed_deposits.one_at_a_time`).
- `0x34`'s list belongs to the Wii Remote pointer
  manager (`SpePointer.cpp`), found from its constructor's allocations; `0x5A`'s weapon byte is the
  weapon's property (ArmTable `+0x60`, set on every `WEP_*_S0nn_` weapon); `0x5F`'s groups are the
  12 Spectrobe slots (save `+0x8354`), seen in the saves' records (`+0xC8`) with some Spectrobes
  in slots 12+.
- Which area a script runs in: `spawns.script_stages()` (`tools/randomizer/spawns.py`). A script
  belongs to the longest `ScriptTable` name it starts with (`btl_` dropped). That name runs in the
  stage whose `.STG` is named after it (`wii_kyokugen` -> `STAGE_WII_KYOKUGEN`); `ScriptTable`
  rows mostly equal stage numbers, but rows 15-17 and 111-115 don't, so a row adds its stage only
  when no script is named after that stage (`wii_mura` also runs in `WII_MURAKOWARE`).

## Commands (opcode, name, args, how sure)

| Op | Name | Args | Sure | Notes |
|---|---|---|---|---|
| `0x00` (0) | `if` | cond, block, block | likely |
| `0x01` (1) | `enableEvent` | event | yes |
| `0x02` (2) | `disableEvent` | event | yes |
| `0x03` (3) | `repeatEvent` | - | likely |
| `0x04` (4) | `empty` | - | yes |
| `0x05` (5) | `empty` | - | yes |
| `0x06` (6) | `moveScript` | n | yes | go to area n (`ScriptTable`/stage row, entrance 0): queued for the runner, whose handler calls `Script_ChangeArea` (`0x80148DAC`); `moveScript(108)` = `bah_event_01`. Likely, from code ([live-key-checks.md](live-key-checks.md)) |
| `0x07` (7) | `exitScript` | - | yes |
| `0x08` (8) | `forkScript` | event | yes |
| `0x09` (9) | `callPackage` | event | yes |
| `0x0A` (10) | `addActor` | partner, stand, n | yes |
| `0x0B` (11) | `bindTalk` | h, n | yes |
| `0x0C` (12) | `advanceChapter` | n | yes |
| `0x0D` (13) | `advanceSection` | n | yes |
| `0x0E` (14) | `advanceStep` | n | yes |
| `0x0F` (15) | `openExit` | n | yes |
| `0x10` (16) | `closeExit` | n | yes |
| `0x11` (17) | `movePlayer` | n | yes |
| `0x12` (18) | `moveActor` | partner, stand | yes |
| `0x13` (19) | `playScene` | n | yes |
| `0x14` (20) | `setGimmickState` | n, n | yes |
| `0x15` (21) | `debugAlert` | event | likely |
| `0x16` (22) | `changeMaster` | - | yes |
| `0x17` (23) | `sleepActor` | h | yes |
| `0x18` (24) | `wakeupActor` | h | yes |
| `0x19` (25) | `moveChildAdventure` | - | yes | the child goes through a small passage on its own (condition `0x33` `childAdventure`) |
| `0x1A` (26) | `moveLabo` | - | yes |
| `0x1B` (27) | `moveExcavate` | - | yes |
| `0x1C` (28) | `moveSave` | - | yes |
| `0x1D` (29) | `enableKey` | n | yes |
| `0x1E` (30) | `disableKey` | n | yes |
| `0x1F` (31) | `addEnemyAroundPlayer` | h, creature | yes |
| `0x20` (32) | `addEnemyAroundEnemy` | h, creature, h | yes |  |
| `0x21` (33) | `addEnemyToPoint` | h, creature, slot | yes |
| `0x22` (34) | `addEnemyToPointAtRandom` | h, creature | yes |
| `0x23` (35) | `reserveEnemy` | h, creature | yes |
| `0x24` (36) | `popEnemy` | h, slot | yes |
| `0x25` (37) | `bindTalkAuto` | h, n | yes |
| `0x26` (38) | `bindTalkArea` | h, n | yes |
| `0x27` (39) | `changeActorThink` | h, n | yes |
| `0x28` (40) | `endChildAdventure` | - | yes |
| `0x29` (41) | `unbindTalk` | h | yes |
| `0x2A` (42) | `empty` | - | yes |
| `0x2B` (43) | `addEnemyAroundPoint` | h, creature, slot | yes |
| `0x2C` (44) | `putItOnTable` | n, n | yes |
| `0x2D` (45) | `changeEnemyThink` | h, n | yes |
| `0x2E` (46) | `playMovie` | n | yes |
| `0x2F` (47) | `startChildInvite` | n | yes |
| `0x30` (48) | `endChildInvite` | - | yes |
| `0x31` (49) | `callSE` | n, n | yes |
| `0x32` (50) | `movePlanetSelector` | - | yes |
| `0x33` (51) | `enableRoute` | n | yes |
| `0x34` (52) | `disableRoute` | n | yes |
| `0x35` (53) | `startLonely` | - | yes |
| `0x36` (54) | `endLonely` | - | yes |
| `0x37` (55) | `addItem` | item | yes |
| `0x38` (56) | `removeItem` | item | yes |
| `0x39` (57) | `startTips` | n | yes |
| `0x3A` (58) | `empty` | - | yes |
| `0x3B` (59) | `makeMood` | n | yes |
| `0x3C` (60) | `startBattle` | - | yes |
| `0x3D` (61) | `startItemDialog` | item | yes |
| `0x3E` (62) | `moveCardInput` | - | yes |
| `0x3F` (63) | `addCleanStone` | n, n | yes |
| `0x40` (64) | `enableMeet` | n | yes |
| `0x41` (65) | `disableMeet` | n | yes |
| `0x42` (66) | `moveSaveOnly` | - | yes |
| `0x43` (67) | `moveSaveAndChange` | - | yes |
| `0x44` (68) | `connectDS` | - | yes |
| `0x45` (69) | `otukaresama` | - | yes |
| `0x46` (70) | `enableTreasure` | n | yes |
| `0x47` (71) | `disableTreasure` | n | yes |
| `0x48` (72) | `changeEnemyLevel` | h, n | yes |
| `0x49` (73) | `moveSaveLonely` | - | yes |
| `0x4A` (74) | `moveSaveForE3` | - | yes |
| `0x4B` (75) | `backTitle` | - | yes |
| `0x4C` (76) | `startChallenge` | - | yes |
| `0x4D` (77) | `startHint` | n | yes |
| `0x4E` (78) | `pushNPCTask` | h, n, n, n | yes |
| `0x4F` (79) | `clearNPCTask` | h | yes |
| `0x50` (80) | `aroundCircle` | - | yes |
| `0x51` (81) | `aroundFan` | - | yes |
| `0x52` (82) | `killEnemy` | h | yes |
| `0x53` (83) | `killAllEnemy` | - | yes |
| `0x54` (84) | `stayEndChild` | - | yes |
| `0x55` (85) | `moveChild` | n | yes |
| `0x56` (86) | `clearItem` | item | yes |
| `0x57` (87) | `credit` | - | yes |
| `0x58` (88) | `recoverParty` | - | yes |
| `0x59` (89) | `lockInput` | - | yes |
| `0x5A` (90) | `unlockInput` | - | yes |
| `0x5B` (91) | `movePlayerNoFade` | n | yes |
| `0x5C` (92) | `moveChildSummonLocate` | - | yes |
| `0x5D` (93) | `sleepChildAI` | - | yes |
| `0x5E` (94) | `wakeupChildAI` | - | yes |

## Conditions (opcode, name, args, how sure)
| Op | Name | Args | Sure | What the run function checks |
|---|---|---|---|---|
| `0x00` (0) | `true` | - | yes | run returns 1 (`0x80146318`) |
| `0x01` (1) | `false` | - | yes | always false: the parser builds one shared object whose run is `li r3,0` (`0x80146310`) |
| `0x02` (2) | `not` | cond | yes |  |
| `0x03` (3) | `and` | cond, cond | yes |  |
| `0x04` (4) | `or` | cond, cond | yes |  |
| `0x05` (5) | `scriptExited` | event | likely | the named script, forked earlier with `forkScript`, has ended. Its record: `+0x6E8` set at load (`0x801406E4`), ready (`0x80140464`), `+0x6F0` clear (set when a command puts the script in state 1 `0x801406F4` or 2 `0x801407B4`). All 118 scripts named in uses end with `exitScript()`; `battle: forkScript(btl_sla_f800_boss)`, then `battleEnd1: when scriptExited(btl_sla_f800_boss)` |
| `0x06` (6) | `story==` | n, n, n, n | likely |  |
| `0x07` (7) | `story>` | n, n, n, n | likely |  |
| `0x08` (8) | `story<` | n, n, n, n | likely |  |
| `0x09` (9) | `story>=` | n, n, n, n | likely |  |
| `0x0A` (10) | `story<=` | n, n, n, n | likely |  |
| `0x0B` (11) | `chapter==` | n, n | likely |  |
| `0x0C` (12) | `chapter>` | n, n | likely |  |
| `0x0D` (13) | `chapter<` | n, n | likely |  |
| `0x0E` (14) | `chapter>=` | n, n | likely |  |
| `0x0F` (15) | `chapter<=` | n, n | likely |  |
| `0x10` (16) | `section==` | n, n, n | likely |  |
| `0x11` (17) | `section>` | n, n, n | likely |  |
| `0x12` (18) | `section<` | n, n, n | likely |  |
| `0x13` (19) | `section>=` | n, n, n | likely |  |
| `0x14` (20) | `section<=` | n, n, n | likely |  |
| `0x15` (21) | `storyChanged` | n | likely | story line n's (chapter, section, step) differs from the copy taken when the stage loaded (`FUN_8029D91C`); `update_actor: when (storyChanged(0) or talk?(8))` |
| `0x16` (22) | `atExit` | n | likely | the player stands in stage exit n's zone (StageServer `+0x50`); used by `Field_exit` events |
| `0x17` (23) | `talkHeard` | n | likely | talk (message) n has been heard before: n < a count (`0x806A7860`) and n is in game-data set 6. Villagers' `check_update` packages say `if not talkHeard(71): bindTalk(15, 71) else bindTalk(15, 72)` (first line once, then the short one); 82 scripts |
| `0x18` (24) | `talkEnded` | h, n | likely |  |
| `0x19` (25) | `talkedTo` | h | yes | a talk with partner h has just ended: byte `+0x55` of h's talk record (see *Talk records*), set to 1 by the end-of-talk cleanup and back to 0 when the script binds h's next talk. In the game it goes 0 -> 1 -> 0 per talk (h61, h66 in `DOL_TYAKURIKU`). Hence 65 `update_actor: when (storyChanged(0) or talkedTo(h))` (refresh what h says after each talk) |
| `0x1A` (26) | `gimmickChangedTo` | n, n | likely |  |
| `0x1B` (27) | `playerEntered` | n | likely | player was outside zone n last frame and is inside now (StageServer `+0x138`) |
| `0x1C` (28) | `playerLeft` | n | likely | player was inside zone n last frame and is outside now |
| `0x1D` (29) | `playerIn` | n | likely | player is in zone n (only while the stage is in state 4) |
| `0x1E` (30) | `scriptIdle` | - | yes | the area's script has nothing in progress: StageMgr state 0, or 4 with no script or `Script_IsBusy` false (`+0x6E9` clear, nothing queued at `+0x50` (count `+0x54`), no wait running at `+0x640` (kind `+0x644`, 0 = none), no busy fork in the list at `+0x6CC` (ptr, count)). In the game (`game_ram.script_busy`): in free play state 4, queue 0, wait 0; busy while an area loads (states 5, 6, 2, 3; queue 15 -> 0 with waits) and for the frames an event runs (queue 2-11, wait kinds 43, 62). An element door's cutscene doesn't hold it busy. The fork list is not verified in the game. Used as `addActor: when scriptIdle()`, with `enemyCount==(0)` and the table gimmicks |
| `0x1F` (31) | `false1F` | n | yes | always false (same object as `false`; arg read, ignored) |
| `0x20` (32) | `actorAsleep` | h | yes | partner h is asleep (can't be talked to): byte `+0x5C` of h's talk record, set by `sleepActor`'s TalkServer method and cleared by `wakeupActor`'s (nothing else writes it). With it set on every villager, none can be talked to; cleared, talks work again. Used as `if not actorAsleep(20): sleepActor(20)` / `if actorAsleep(20): wakeupActor(20)` |
| `0x21` (33) | `false21` | n | yes | always false (arg ignored) |
| `0x22` (34) | `childLine==` | n | likely | child Spectrobe's CreatureTable byte 4 (line) == n |
| `0x23` (35) | `childElement==` | n | likely | child Spectrobe's CreatureTable byte 6 (element) == n; `elementDoorGimmick` events |
| `0x24` (36) | `childByte7==` | n | likely | child Spectrobe's CreatureTable byte 7 == n: 0 walks, 1 flies ([evolution.md](../randomizer/evolution.md)) |
| `0x25` (37) | `false25` | - | yes | always false |
| `0x26` (38) | `false26` | - | yes | always false |
| `0x27` (39) | `treasureDug` | n | likely | the area's dig spot n (STG section 3 entry n, whose +4 names the spot; the same n as `enableTreasure`/`disableTreasure`; only in `KOG_SIREN_B` is that not section 2's order) was picked up this visit (not just dug up: the find can still lie there); true once. Run function: StageServer (vtable `0x8063289C`) `+0x88` = `0x80036618` -> `0x801676DC`: entry n of the stage list at `+0x5C`, byte `+0x15`. All 108 uses checked against the STG files: 100 are `get_mm01..10` = `MIN_K_01..10` (mineral deposits), each then `enableKey(158..257)`, the one-time deposit record ([fossils.md](../randomizer/fossils.md)); the rest gate story digs: `DOL_NUMA` `DIGW_01` (story 2.4.5), `KOG_SIREN_B` `DIGW_01` (n = 33; 3.6.3/3.6.5), `MEN_SABAKU` `DIGG_01..06` (ruins gimmicks) |
| `0x28` (40) | `gimmickLinkRose` | n | likely | StageServer `+0x100` (`0x80036544` -> `0x80167474`): gimmick n has a linked object (`+0x170`); true when that became so since the last check; `change_state_table_01` |
| `0x29` (41) | `gimmickLinkedToRose` | n, n | likely | StageServer `+0x100` (`0x80036544` -> `0x80167474`): gimmick n has a linked object (`+0x170`) whose `+0x18` == m; true when that became so; `move_table01`, `enable_Table01` |
| `0x2A` (42) | `gimmickLinked` | n | likely | StageServer `+0x100` (`0x80036544` -> `0x80167474`): gimmick n has a linked object (`+0x170`) now; `not gimmickLinked(13)` -> `change_table_state_case01_R` |
| `0x2B` (43) | `gimmickLinkedTo` | n, n | likely | StageServer `+0x100` (`0x80036544` -> `0x80167474`): gimmick n has a linked object (`+0x170`) whose `+0x18` == m, now |
| `0x2C` (44) | `playerInteracting` | n | likely | PlayerServer (vtable `0x80650790`) `+0x34` = its action (`+8`): kind (`+4`) == 6 and target (`+8`) == n; `run_switch`, `run_up_elevator`, `checkedMonument`, `SwitchBoot` |
| `0x2D` (45) | `keyEnabled` | n | likely | n is in game-data set 3, the set `enableKey`/`disableKey` write (`FUN_80153F3C(3, n, 1/0)`) |
| `0x2E` (46) | `false2E` | - | yes | always false (run `li r3,0`, `0x8013E68C`) |
| `0x2F` (47) | `enemyDead` | h | likely | enemy h's object is gone, or its state (`+0x28`) >= 8; false if h was never set |
| `0x30` (48) | `enemyHpEmpty` | h | likely | enemy h's byte `+0x78`; `emptyLifeBoss: when enemyHpEmpty(0)` vs `deadBoss: when enemyDead(0)` |
| `0x31` (49) | `enemyAction1A` | h | likely | enemy h's current action id == 0x1A: `FUN_8026C46C` -> `FUN_8026B070` finds the enemy's actor (`FUN_801397E0`(enemy `+0x38`, kind 3)), and `Actor_ActionIs` (`0x801387A4`) compares its action (`+0x34` -> `+0x188` -> `+0xC`) with 0x1A (the player checks use the same function with 6, 13, 16). Only use: Samzaras in `kog_shield_ev_liberation` at 3.2.2, `c31(0) or enemyDead(0)` starts the Cosmo Axe scene, which the walkthrough says comes "after enough fighting" against its guard. What action 0x1A is (probably a guard-broken or tired pose) is open |
| `0x32` (50) | `childAdventureEnded` | - | likely | PlayerServer action state (`+0`) was 3 at the last check and is not now (true once; `FUN_803029F8` is "=="); `exit_child_adv_case02` in the ruins gimmick scripts |
| `0x33` (51) | `childAdventure` | - | likely | PlayerServer action state (`+0`) == 3, the state `moveChildAdventure` starts (the child goes through a small passage on its own); `exit_child_adv_case01: when (childAdventure() and childLeft(3))`, `move_child_ev0A_case_01: when (childAdventure() and childEntered(1))` |
| `0x34` (52) | `pointerMarked` | n | likely | player 1's Wii Remote pointer has mark (2, n): PlayerServer action state != 3, InputDaemon (`r13-0x18F8`) `+0x18`(0) `+0x28`(0) true (its pointer is on), and the pointer (`SpePointerMgr_Get` `0x8003ACB8` -> `+0x14`(0); `SpePointer.cpp`, 0x140 bytes, one per player) has an entry (2, n) in its mark list (`+0x14` array, `+0x18` count; `SpePointer_AddMark` `0x803C20CC` adds up to 6, no duplicates). Never used. In the game (`game_ram.pointer_marks`), clicking a door in the targeting view (hold the target key; Sunny Grassland's monument door) added (2, 0), kept while that target stayed selected and cleared on backing out. Nothing else added any mark: title, file-select and in-game menus (so not menu highlighting), pointing at or clicking the partner, the child or a door without selecting it, and clicking four enemies in a Dark Crystal fight. The pointer's has-mark method (vtable `+0x24`, `0x803C21A0`) skips kind-2 entries. So it likely means "a door or gimmick target n is selected"; what n is (0 here) and which code adds it are open (the add is a virtual call) |
| `0x35` (53) | `childEntered` | n | likely | as `playerEntered`, for the child Spectrobe |
| `0x36` (54) | `childLeft` | n | likely | as `playerLeft`, for the child |
| `0x37` (55) | `childIn` | n | likely | as `playerIn`, for the child |
| `0x38` (56) | `gimmickState==` | n, n | likely |  |
| `0x39` (57) | `gimmickLinkFell` | n | likely | StageServer `+0x100` (`0x80036544` -> `0x80167474`): gimmick n has a linked object (`+0x170`) no more: true when that stopped since the last check; `open_WayDoor01_case02`, `rotation_Bridge_case03` |
| `0x3A` (58) | `enteredAt` | n | likely | the entrance the area was entered by == n: game data `+0x14` -> vtable `+0x5C`, the save-side entrance ([area-warp.md](area-warp.md): `FUN_803D020C` reads area and entrance from vtable `+0x58`/`+0x5C`). Fits every use: `bah_tyakuriku` at 6.1.1 places Salia by `enteredAt(0)` (`ENT_SHIP`) or `enteredAt(1)` (`ENT_KAZAN_1F`); `sla_f800` closes exit 0 behind you when `enteredAt(0)` |
| `0x3B` (59) | `master==` | n | likely | the player entity's ActorTable row == n (which character is master; see `changeMaster`) |
| `0x3C` (60) | `mode14On` | - | sure | Mode_Manager has mode 0x14 active: true on the way back from the Lab, never in normal walking; the talk after each Lab lesson waits for it (`SuccessHakkutu`; [skip-tutorials.md](../randomizer/skip-tutorials.md)) |
| `0x3D` (61) | `mode19On` | - | likely | Mode_Manager has mode 0x19 active |
| `0x3E` (62) | `enemyFartherThan` | h, n | likely | enemy h is in state 4 and its distance (`FUN_8026C504`) > n |
| `0x3F` (63) | `enemyNearerThan` | h, n | likely | same, distance < n |
| `0x40` (64) | `childAtSpot` | n | likely | the child Spectrobe has arrived at point n: party method `+0xC0`(child, n) reads the child's `+0x188` object, `+0x30` set and `+0x34` == n. Only the child's go-to-point task (`AgentThinkField.cpp`, run `0x801AA3A0`) sets them, with its target's id, when it arrives; reset clears them. Every `elementDoorGimmick` (`childElement==(e) and childAtSpot(0..9)`) and `go_ChildWay` (`if childAtSpot(0): moveChildAdventure()`). Read with `game_ram.child_at_spot`: the child object is party `+0x78` -> `+0x14` -> `+0x14` (party at `0x8078238C`); the spot object is that `+0x4A60` (`+0x30` arrived, `+0x34` spot), and `+0x7813` must be set (the child is out). At the `WII_HASI` and `WII_SOUGEN` doors the right-element child set (1, 0) for two frames, the door event ran in the same frame, then the reset gave (0, -1). A child of the wrong element never goes to the spot, so it never sets them |
| `0x41` (65) | `enemyActive` | h | likely | enemy h exists and its state (`+0x28`) == 4; `wait_enemy_training_appear`, `battleStart` |
| `0x42` (66) | `eventEnabled` | event | likely | the event record's byte `+0x10`: `A_destroy` runs `disableEvent(A_destroy)`, and `Destroy` waits for `not eventEnabled(A_destroy)` (enable/disable queue at `+0x338`/`+0x350`) |
| `0x43` (67) | `enemyCount==` | n | likely |  |
| `0x44` (68) | `enemyCount<` | n | likely |  |
| `0x45` (69) | `enemyCount>` | n | likely |  |
| `0x46` (70) | `mode1AOn` | - | likely | Mode_Manager has mode 0x1A active; `end_planetselector` |
| `0x47` (71) | `planetOpen` | n | likely | planet n (PlanetTable row: 0 Wyterra, 1 Doldogo, 2 Kogoeria, ... 10 rows) has bit 0 of its save byte set: game data `+0x14` (the save-side object at `+0xC`, vtable `0x8063CC50`) `+0x1C`(n) = entry n of a 10-entry list of one-byte flags (vtable `0x8063CD38`), `+0x10` = bit 0. [story-progress.md](story-progress.md) lists these bytes: save `+0xA5D` 00 -> 01 back in Radese's house (Doldogo opens), `+0xA5C/+0xA5D` 01 -> 05 when picking Doldogo in the ship. Never used |
| `0x48` (72) | `lonely` | - | likely | PlayerServer sub-state (`FUN_8038BAEC(+0xCC)`) == 1; pairs with `startLonely`/`endLonely` (the child left behind): `comeBackYotai: when playerEntered(9)` -> `startLonely()`, `comeOnYotai: when (playerLeft(10) and lonely())` -> `endLonely()`, `wii_iseki` start: `if lonely(): endLonely()` |
| `0x49` (73) | `tipsClosed` | n | likely |  |
| `0x4A` (74) | `itemCount==` | item, n | likely |  |
| `0x4B` (75) | `itemCount>` | item, n | likely |  |
| `0x4C` (76) | `itemCount<` | item, n | likely |  |
| `0x4D` (77) | `childOut` | - | likely | player not busy (`FUN_801B2608`); the child's entity slot (`+0x14`, `FUN_80138F80`) is set, not hidden (`FUN_8013897C`) and alive (`FUN_80137F74`). Save points: `appair_save_point: when (enemyCount==(0) and childOut()) and not inBattle()`, `disspair_save_point` the opposite |
| `0x4E` (78) | `battleSpectrobeOut` | - | likely | the same check for entity slot `+0xC` (`FUN_80138F48`), the battle Spectrobe; `battleStart: when (battleSpectrobeOut() and enemyActive(3))`; tutorial `wait_enemy_training_appear`, after the tip "a battle Spectrobe will automatically be summoned" |
| `0x4F` (79) | `false4F` | - | yes | always false |
| `0x50` (80) | `itemCountRose` | item | likely |  |
| `0x51` (81) | `playerAttacked` | - | likely | player entity: `FUN_8006AEC4` (state 0x17, or vtable `+0x208`) became true after being false; tutorial `judge_training_weapon`, after the tip "Press the A Button to attack" |
| `0x52` (82) | `goCommand` | - | likely | the last child command (`+0xC`, `+0x10`) == (1, 1) (`FUN_801B38C4`; 0x53 = (1, 10), 0x62 = (1, 2)); tutorial `judge_training_indicate` ("give the Go! command"), which also accepts `goComboCommand` and `goLockOnCommand` |
| `0x53` (83) | `goLockOnCommand` | - | likely | same, (1, 10); the only check of tutorial `judge_training_lockon` (lock on, then "Go!") |
| `0x54` (84) | `false54` | - | yes | always false |
| `0x55` (85) | `false55` | - | yes | always false |
| `0x56` (86) | `false56` | - | yes | always false |
| `0x57` (87) | `itemDialogClosed` | item | likely | true for one frame: mode `0x22` (item box) finished and the box was this item's |
| `0x58` (88) | `mode18On` | - | likely | Mode_Manager has mode 0x18 active |
| `0x59` (89) | `mode1BOn` | - | likely | Mode_Manager has mode 0x1B active |
| `0x5A` (90) | `itemGivable` | n | likely | whether item n can still be given: ItemTable row n by its kind (`ItemRow_Kind`: the first set field of `+0x2C`..`+0x44`); kinds 1 and 3-6 are always true, no kind false. A weapon (`+0x2C`, ArmTable row) is true only when you have none of it (`Item_Have` false); if it has a property (ArmTable byte `+0x60` = 1-5, set on every Spectrobe weapon `WEP_*_S0nn_`, e.g. `WEP_SW_S004_` 1, `WEP_SH_S018_` 3) it also needs the save flag (`+0x18`(line) -> `+0x3C`) of the first StoneTable line of that property (creature byte 6; lines 1, 8, 15, 26, 21 for properties 1-5). Never used; what that line flag is (maybe the line's first awakening) is open |
| `0x5B` (91) | `meetEnabled` | n | likely | n is in game-data set 0, the set `enableMeet`/`disableMeet` write |
| `0x5C` (92) | `dsConnectOk` | - | likely | Mode_Scratchpad `+0x14` == 1; Mode_ConnectDS writes `+0x14` (`0x803B4FC0`); `SuccessedDSConect` |
| `0x5D` (93) | `dsConnectFailed` | - | likely | Mode_Scratchpad `+0x14` == 2; `FailedDSConect` |
| `0x5E` (94) | `playerRiding` | - | likely | PlayerServer state == 2; `RideOn: when playerRiding()`, `RideOff: when not playerRiding()` |
| `0x5F` (95) | `hasSpectrobe` | n, m | yes | the player has a Spectrobe of form n (0 child, 1 adult, 2 evolved) and property m (1-5): one in the 12 Spectrobe slots: game data `+0x70` (`Profile_SpectrobeGroups`) gives the child group (slots 0-5) for n = 0 and the adult group (slots 6-11) for n = 1-2; slot -> record is save `+0x8354` (record index + 1), each record keeps its slot at `+0xC8`; records in slots 12+ (the ship's lab: a team Spectrobe moved into the lab goes from slot 7 to, for example, 13) never count; the record must have `+0x38`() == n and `+0x34`() == m. Used by `wii_tihoumura` `SuperSpeCheck` (key 140 only with `(2, 1)`-`(2, 5)` all true; the walkthrough: the gate needs "an Evolved Form of each property"), its gates lit per `(2, m)`, and stronger enemies per `(2, m)` in `men_iseki_a_ex_ev_liberation`. Spectrobes in the lab don't count |
| `0x60` (96) | `cozmolinkFull0` | - | likely | list 0 of game data `+0x6C` is full (count >= limit); `fullCozmolinkCheck` |
| `0x61` (97) | `cozmolinkFull1` | - | likely | same, list 1 |
| `0x62` (98) | `goComboCommand` | - | likely | same, (1, 2); the only check of tutorial `judge_training_relay` (knock the Krawl into the air, then "Go!": the strong combo attack) |
| `0x63` (99) | `cozmolinkChanged0` | - | likely | list 0 of game data `+0x6C`: a value changed since the last check; never used |
| `0x64` (100) | `cozmolinkChanged1` | - | likely | same, list 1; tutorial `judge_training_change` |
| `0x65` (101) | `challengeQuit` | - | likely | Mode_Scratchpad byte `+0x24`, set and cleared by Mode_Challenge (`0x803C6ED4`); `break_challenge` |
| `0x66` (102) | `inBattle` | - | likely | a battle object exists (`FUN_80369428`) and it (`+0x60`), `FUN_80272DFC` `+0x50` or StageMgr (`FUN_8018C490`) says busy; save points vanish on `(not enemyCount==(0) and not childOut()) and inBattle()`; doors and save points wait for `not inBattle()` |
