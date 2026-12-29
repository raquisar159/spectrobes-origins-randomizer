# Enemy data

Where the game keeps its enemies, how areas spawn them, and how the randomizer swaps them.

Tools: randomizer/randomize.py, randomizer/area_enemies.py | See also: [spawn-points.md](spawn-points.md), [scripts.md](scripts.md)

## Summary
- `randomize.py` shuffles enemy variants within each Krawl family (always on), or with `--cross-family` all normal
  enemies across families. A swap moves whole ActorTable entries *and* the matching LearnTable rows, so each enemy
  keeps its own attacks.
- Table edits go into `DB/DB.LXMF`, not the loose `.bin` files.
- Spawn *locations* stay the game's own ([spawn-points.md](spawn-points.md)).
- Which enemies each area uses is in its battle script, by **CreatureTable row**: e.g. `btl_dol_numa` runs
  `addEnemyAroundPlayer(h, 34 Znail)`.
- `--area-enemies` changes the families of the field fights. `--story-enemies` does the same for story, liberation
  and quest fights.
- A field fight starts from a Dark Crystal (item 177), or from a script that waits for the player to walk into a
  `BTL_AREA` zone.

Nothing about this game's file formats turned up online, so everything here was worked out by reading the files.

## DB tables are read from `DB/DB.LXMF`, not the `.bin` files
According to the [r/SpectrobesModding file-structure post](https://www.reddit.com/r/SpectrobesModding/comments/x1y0k0/spectrobes_origins_file_structure/),
editing the loose `.bin` files does nothing, except for `BanTable*.bin`.
- 60 of the `.bin` tables appear **byte-for-byte inside `DB.LXMF`**, for example ActorTable at offset 0x9a0,
  CreatureTable at 0x26e00, ItemTable at 0x2ef80, and TreasureTable at 0x63b80. The `Ban*` and `String*` tables are
  not in it.
- `DB.LXMF` starts with the magic `FMXL`, then `02`, then what looks like 0x4b (75) entries.
- So a table edit has to be written into `DB.LXMF` at that table's offset. Same-size edits are simple; resizing a
  table would mean understanding the LXMF header.

## Enemy types: `DB/ActorTable.bin`
- Header: `u32 1`, `u32 count` (317), then from offset 0x20 there are 56-byte entries.
- Enemies are `E000A_1` … `E025_1` (ids 101-186). Bosses are `B000_1` … `B012_1` (ids 90-100). The letter is the
  variant (A/B/C… = colour/strength) and `_1/_2/_3` is the size or stage.

| Bytes | Meaning |
|---|---|
| 0-15 | name, e.g. `E005A_1` |
| 16-19 | actor ID (enemies 101-186) |
| 20-31 | three reference numbers that go up with the ID (probably links to other tables) |
| 32-33 | kind: 6 = normal enemy, 7 = boss, 2/3 = Spectrobe |
| 34-51 | family/model refs (shared within an enemy family, e.g. `0x20` for E000) |
| 52-55 | float: **shadow size**, not model size |

## Swapping actors across families
- Editing ActorTable inside `DB.LXMF` works.
- The game finds an enemy's attacks from the *first* creature row whose actor has the spawning name
  (`FUN_800dbcb0`). Moving ActorTable entries across families without their LearnTable rows leaves a name with
  another enemy's attacks, and crashes in a fight (e.g. `Invalid read from 0x81800000, PC = 0x80036140`). Variants
  of one family can be swapped without this.
- Each enemy has its own resource files: `CHARA/<E005A_1>.LXMF` (model), `CHARA/<E005A>_EFF.LXMF` (effects),
  `CHARA/<E005>_KEY.LXMF` + `CHARA/KEY/<E005>/<E005>_MOT.LXMF` (family animations), and for some enemies
  `AUDIO/effect/E0xxA.csv` (sounds). No per-area preload list exists: enemy files load by name at spawn, so any
  family works in any area.

## Spawn points: stage files
- `STAGE/List/Informations/STAGE_<PLANET>_<AREA>.STG`: the header is (count, offset) pairs, one per section.
  Section 4 lists spawn slots: `SPAWN_01 → ENE_01` and so on. Decoded in
  `decoded/STAGE/List/Informations/<file>.txt` (`python tools/research/decode_all.py`).
- `STAGE/Hit/<planet>/<stage>.HIT` holds the named 3D positions (`ENE_01`…), so a spawn's location is a point in
  the collision file.

## Which enemy spawns where: compiled scripts
The scripts are decoded ([scripts.md](scripts.md); readable copies in `decoded/SCRIPT/*.txt`). An area's battle
script names its enemies by CreatureTable row: `btl_dol_numa` adds four `34 Znail` before chapter 7 and
`35 Gigaznail` from then on (`addEnemyAroundPlayer`, then `changeEnemyLevel` late in the game). 120 `btl_*` scripts
exist. The enemy commands are `addEnemy*`, `reserveEnemy` + `popEnemy` (spawn slot) and
`changeEnemyLevel`/`changeEnemyThink`. There are about 2,700 spawn commands across the scripts that parse (10
don't).

`SCRIPT/proto.csv` is a readable developer prototype that shows the logic the real scripts follow (`CreateEnemy`,
`CreateGroup`, `PopEnemy`, `WaitChangedState`).

## Per-area enemies

### Where enemies come from
- **Field fights:** the area script's event `Treasurebattle` (`when itemCountRose(177)`) (item 177 `TOO_TEKIYOSERU`, "attract
  enemies", the Dark Crystal pickup) forks the area's `btl_<area>` script. Slayso's tower floors fork
  `btl_sla_fNNN` from their `battle` event instead (before chapter 8). A field script has at most 10 enemy handles.
  `bah_kazan_b` forks `btl_bah_kazan_b`, which doesn't exist on the disc (see below).
- **Everything else:** story and post-game "liberation" waves (`*_ev_liberation*`), quest, special and free
  battles, Menahut's ruins (`btl_men_iseki_*`), Slayso's door fights, Krawl Ball zones, boss scripts. Same
  commands, same creature rows.

### Creature rows and levels
- The spawn command's argument is a CreatureTable row. `Script_addEnemyAroundPlayer` passes it to `Db_CreatureRow`
  (`0x8012EA74`): table directory +0xB4, 56-byte rows. `EnemyKind_FromCreature` (`0x801FE86C`) then takes the row's
  word 0 as the ActorTable row. So the enemy shown is *whatever sits in that ActorTable row* (after any ActorTable
  shuffle), and the row's own data (level) comes with the creature row.
- Several creature rows can share one actor (rows 218-231 are stronger copies of normal enemies for special
  battles; rows 1/2 are Galgor at two levels).
- **CreatureTable bytes 16-17 are the base level**: E000A_1 (Inception Hill's first enemy) 3, Gigaznail 52, Galgor
  12 and 65 for the refight row. A spawn without `changeEnemyLevel` uses that; `changeEnemyLevel(h, n)` sets an
  absolute level (Gigaznail 52 → 67 after chapter 8; Wiitera's fields step 5, 7, 9... by chapter).
- So a late row dropped into an early area arrives at its own late level, unless that spawn has a
  `changeEnemyLevel`.
- With the ActorTable shuffle, entries move and creature rows stay, so a swapped-in late enemy fights at the slot's
  early level.

### `--area-enemies`
`tools/randomizer/area_enemies.py`.
- **Which scripts:** `field_scripts()` finds them from the area scripts: a `btl_` script forked by an event whose
  condition contains `itemCountRose(177)`, or by an event named `battle` (Slayso's floors), plus
  `wii_tyakuriku_ev_revenge` (see "How a field fight starts"). Scripts with `reserveEnemy` are boss fights and stay
  (`btl_kog_boss_boss`, `btl_sla_f500_boss`, `btl_sla_f800_boss`). That gives **48 scripts**, including the three
  Krawl Ball zones (`btl_kb_zone_0N_TY`).
- **Pool:** families E000-E016, creature rows 21-112 (normal enemies). Never added: bosses, the big one-size
  E017-E025 (story and quest only), the special-battle copies 218-231.
- **Map:** per script, each family in it gets a different new family, not one already in that script. Among those, a
  random one whose rows all come within 5 base levels of the rows they replace (`LEVEL_GAP`); if none does, one
  that comes closest. Each row then becomes the new family's row with the closest base level.
- **Only unlevelled spawns need a close level:** 492 of the 663 field spawns get a `changeEnemyLevel` in the same
  block (`levelled()`), so their row's base level doesn't matter.
- **Order and spoiler:** its own random stream (`{seed}-area-enemies`), run after the `FEATURES`, so it changes no
  other result. The spoiler has one line per script, `Thunder Crag (btl_dol_numa): Znail -> ... (lv 15->18), ...`,
  with the enemies ([names.md](../randomizer/names.md)) in those ActorTable rows *after* any enemy shuffle.
- **Patch:** scripts are loose files, so the changed `SCRIPT/btl_*` go into the Riivolution folder; each edit is
  the creature word of a command in place (`Script.cmd_offsets`), no size change.
- **`--area-enemy-pool`:** `any`, `same_planet` (families the unmodified game's field fights on that planet use;
  planet = the script name's prefix, the Krawl Ball zones count as their own) or `other_planets` (families they
  never use). E005 is on every planet, so it never comes with `other_planets`; E014 is Menahut's only.
- **`--area-enemy-mix`:** each spawn command picks its own family (closest-level row again), so a fight that had 1
  family can get up to 6.
- **Order of preference** for a new family: in the pool and new to the script, in the pool, new to the script, any.
  A family outside the pool comes only when nothing in it is within 5 levels; the spoiler marks it `*`.

### What the game does with the new rows
- The level of an unlevelled spawn is the new row's bytes 16-17. Levelled spawns show the script's level.
- No unmodified field fight spawns more than 2 families at once. With the mix a fight can have many
  more kinds; memory is then the limit (*Memory for enemies in a fight*, below).
- The script's "chapter" is the planet (save `+0x174`). So a save at Doldogo section 1.7 runs every area's
  chapter-2 branch.

### `bah_kazan_b` and its missing script
In the unmodified game, a Dark Crystal outside zones 6 and 8 of `bah_kazan_b` forks the missing
`btl_bah_kazan_b`. After that, item 177 is no longer taken (the next Dark Crystal does nothing) and reloading the
area hangs on NOW LOADING (stage state 5). Both real Dark Crystal spots (`TY_01` in zone 6, `TY_02` in zone 8) are
inside the rooms, so this needs a crystal raised elsewhere.

The fix (always on, `tools/randomizer/fixes.py`): names-list entry 14 `btl_bah_kazan_b` becomes `btl_bah_kazan_a`
(same length, one byte), so the fork runs the next area's field fight (4 Pyrowag, base level 48). A new `SCRIPT/`
file would not load: the Riivolution folder patch uses `create="false"`.

### How a field fight starts
- **`BTL_AREA` boxes are only named zones.** Each stage's `.STG` section 9 lists its zones (`EV_01`, `EV_MON_01`,
  `BTL_AREA_01`...); a zone's index there is the `n` of the script conditions `playerEntered(n)`, `playerIn(n)`,
  `playerLeft(n)` ([scripts.md](scripts.md)). E.g. `WII_TYAKURIKU` zone 4 = `BTL_AREA_01`. Nothing in `main.dol`
  names them, and no box gives item 177: only Dark Crystals do (dig spots `TY_xx`, `.STG` section 3, TreasureTable
  row 84).
- **What the boxes do:**
  - Inception Hill `BTL_AREA_01`: `wii_tyakuriku_ev_revenge`, forked by the area's `battle` event at story 1.4.0,
    2.9.0, 3.14.0 and in chapters 4-6 (once per area load), spawns 2 then 4 enemies on `playerEntered(4)` and
    exits; it changes no story state. It is the only repeatable walk-in fight; `area_enemies.py` changes it. This
    is why Inception Hill's enemies vanish when its box is moved ([cheats.md](cheats.md)).
  - Most boxes start story or post-game "liberation" waves (`*_ev_liberation*`, `ev_sudden`, `ev_march`) at one
    story step or in chapter 8, and Menahut's desert quest fights: `area_enemies` leaves these alone
    (`story_enemies` changes them).
  - Some areas only use a box as a room for the Dark Crystal fight: `BAH_KAZAN_B` forks `btl_bah_kazan_b_3` /
    `_5` when the crystal is dug in zone 6 / 8 (`BTL_AREA_03` / `_05`), and starts a room fight on entering them
    only at section 6.2 or in chapter 8.
  - Krawl Ball zones and `wii_sando` use `playerEntered` on theirs for their own events.
  - 13 stages' boxes are checked by no script (e.g. `DOL_TAIZYU`, `DOL_TAKI`, Slayso floors).
  - The 14 `*_free_battle` scripts (most wait on a box) are forked by no script and named nowhere in `main.dol`:
    probably unused leftovers.

### Story, liberation and quest fights
- **How many:** 200 scripts spawn enemies outside the field fights: post-game liberations (`*_ev_liberation*`, 109
  scripts, 1,233 spawns, 1,026 of them levelled), Menahut's ruins (`btl_men_iseki_*`, 13 scripts), other `btl_*`
  (quest, Krawl Ball, Slayso doors; 35), boss scripts (23) and other events (`ev_sudden`, `ev_sneak_game`, special
  battles; 20). Rows: 1,891 normal (E000-E016), 136 special copies (rows 218-231), 55 big one-size enemies
  (E017-E025).
- **The story watches handles, not kinds:** every enemy condition takes a handle or a count (`enemyDead`,
  `enemyHpEmpty`, `enemyActive`, `enemyCount==/</>`, distance checks; [scripts.md](scripts.md)); none reads which
  enemy it is. So a different family does not stop a story step. Exceptions, kept vanilla:
  `kog_shield_ev_liberation` (Samzaras, `enemyAction1A(0) or enemyDead(0)`, an action id other families may never
  use) and the tutorials (`wii_siren_tutorial_*`, training checks like `goComboCommand`).
- **AI modes are generic:** `changeEnemyThink` uses mode 4 for every family and 3 for a few sneak and special
  fights (E000, E002, E003, E007, E018), so a new family takes the mode.
- **Text:** some dialogue names the enemy ("the Kasa whose level has risen" at the Excavation Site, from the
  walkthrough); a swap only makes the text wrong.
- **Which scripts change** (`--story-enemies`, `story_enemies` in `area_enemies.py`): `story_scripts()` takes every
  script that spawns a normal enemy (rows 21-112) outside the field fights: 163 scripts, 1,703 spawns. Left as they
  are: scripts with `reserveEnemy` (boss scripts, and the liberations and rescues that hold a big or reserved enemy
  back, such as `wii_hasi_ev_liberation`), `kog_shield_ev_liberation`, `wii_siren_tutorial_*`, the never-loaded
  files without a length word, and what isn't in the real game (`zako_test`, `btl_e3_*`).
- **Which spawns:** only normal rows. In a script that changes, its big enemies (E017-E025), special copies
  (218-231) and boss rows keep their row. With `--cross-family` a normal row can itself have become a big enemy:
  see "Enemies behind a wall".
- **Same rules as the field fights:** one family map per script, unlevelled spawns within 5 levels, its own random
  stream (`{seed}-story-enemies`), one spoiler line per script.
- **Pool and mix** (`area_enemy_pool`, `area_enemy_mix`) count here too. A planet's families are those of its
  *field* fights. Mix gives at most 4 families per block (`MIX_LIMIT`; the unmodified story blocks reach 4 too),
  because these waves are bigger: up to 100 spawns (`wii_siren_ev_Kurag100`). Waves of two blocks that overlap
  could still load more.
- It edits the script as the build has it so far, so another feature's change to the same script stays.

## Memory for enemies in a fight
With `--area-enemy-mix` a fight can ask for more kinds of enemies than fit in memory. The original game then loads the next one's files over
its own program: a crash, or an enemy that never appears, so the fight can't end. Every build prevents this (`tools/randomizer/enemy_memory.py`).

- **Why:** a character's files (model, `_KEY`, `_EFF`) share one block in the memory pool `MOTION` (13.7 MB). For an ordinary enemy the game
  always reserves 1 MB, though its files need 0.15 to 0.95 MB, and it never checks whether it got the block. Each *kind* (name and variant, not
  family) needs its own block. In the Great Desert, after Rallen, Jeena, the Spectrobes and the story characters, there is room for 3 or 4.
- **The unmodified game doesn't run into it:** the Great Desert fights where it showed have 1 kind there, and 4 and 7 with the mix.
- **The fix:** an enemy reserves the size of its own files, so more kinds fit. If there is still no room, it waits and asks again every frame, also
  in the pool `LAY_MARIONE`, as the game does for some characters, until a beaten kind has given its block back.
- Which enemies a seed has stays the same.
- **The fight with the most kinds, the 100 Krawl Challenge (below), reaches its end** with the mix, also when enemies have to wait.
- **Not known:** the other fight scripts with more kinds than fit. They should end too: a waiting enemy only holds back later waves, and a wait
  ends when a beaten kind leaves. Only a fight whose last enemies all wait with nobody left to beat could stand still.

## The 100 Krawl Challenge
In the scripts it is `Kurag100`. It lies behind the door in Sanctum Ruins.

- **What opens it:** Kotetsu's talk in Ancient Village after the last boss (8.9.6; `wii_mura_group_talk`, talk 302) turns on keys 35, 258 and 259.
  With key 35 on, `wii_iseki` opens the door to `WII_SIREN` when Sanctum Ruins loads.
- **What starts it:** `wii_siren` looks at key 35 when `WII_SIREN` loads (at 1.1.8 the tutorial comes first) and runs `wii_siren_ev_Kurag100`:
  `startChallenge()`, the first 5 enemies, key 36 on. The game is then in mode 10, not in a fight mode (7, 8), so `in_fight` stays False.
- **The end:** at 100/100 "SUCCESS!" with the time, then Retry / Quit. Quit brings Rallen to Sanctum Ruins and turns key 36 off. If he is
  beaten, he starts again from 0. There is no reward but the best time.
- **Which option changes its enemies:** `--story-enemies` (with `--area-enemy-mix`), not `--area-enemies` alone.
- **Waves:** eight blocks (5, 10, 15, 25, 15, 10, 5, 15 enemies). Some of a block's waves come in while the one before is still being fought, the
  last 15 all at once. With the mix at most 6 kinds are there at once.

Not verified in the game: the challenge with the mix and normal health and attack.

## How much damage a hit does
From `Hit_Damage` (`0x80200B48`), and it fits hits in the game. Not verified in the game: guarding, burns, weak or resistant hits, and every
skill except 0 and 10.

**damage = attack² / defence x power / 30, plus a random 0 to 20% of that** (whole numbers, rounded down at each step).
1. **Attack:** level x CreatureTable byte `0x15` x 3 / 100, + 14 for a Spectrobe or 10 for anyone else, + what minerals added (record `+0x8C`),
   + skills; then the weapon's strength (ArmTable `+0x61`). A burnt attacker keeps 80%.
2. **Defence:** level x byte `0x16` x 3 / 100, + 10, + record `+0x90`, + skills; then the armour's ArmTable `+0x64`. It is multiplied by:
   - the target's own percent for this kind of hit: CreatureTable `0x17`, `0x18`, `0x19`, `0x1A` for hit types 2, 3, 4 and 1 (x 1.1 in some cases);
   - its property: 75% if weak to the hit, 125% if strong against it or of the same one, else 100% (ElementTable). A hit without a property takes the weapon's;
   - guarding: 200%. Burnt: 80%. Skills after that.
3. **Power** is AttackTable byte `+0x26`; the row also has the property (`+0x20`), hit type (`+0x21`), status effect (`+0x33`) and its chance (`+0x34`).
4. **Skills** (record `+0xA0`: one word per skill number; how much each does: the table at `Skill_Row`) add to or take from the result last.
   Skill 10 is +30% attack and defence.

- **A hit without a property does 45% less to some enemies.** The game looks up three "less damage from this property" skills
  (-10, -15 and -20%) in `0x805E312C`; the row for "no property" says skill 0 three times, and the enemy tested has skill 0. So Rallen's plain sword
  does about 100 where the sum gives 174 to 208. It looks like a slip in the game.
- Attack counts twice (squared), defence once: double the attack is four times the damage.

## Enemies behind a wall
Some big enemies can end up behind an area's wall, where there is no ground, and the fight then doesn't end until
they are hit from inside. Seen with a Grapatar (`E023_2`) behind the east wall of `WII_HUZITYAKU` (area 11).

- **How it gets out: by a jump.** It is rare. Grapatar stands right on the wall line; ordinary enemies stop 7-11
  units short of it.
- **Starting places are not the cause:** the game traces a line from the player and stops the enemy at the wall
  (`Spawn_StopAtWall`).
- **Why it stays out:** walls stop bodies from the inside only, so an enemy that comes to the player walks back in.
  The big ones that keep their distance don't. Without ground below it, an enemy stays at the height it had.

| Four of a kind put behind the wall | Still there after 20 game seconds |
|---|---|
| One member each of E000-E017 | 0 of 72 |
| E024 Windorix | 0 of 4 |
| E021 Pentagos | 1 of 4 |
| E018 Sardogan, Pygodan; E025 Thundorix | 2 of 4 each |
| E023 Grapatar, both | 3 of 4 each |

Not tested: E019, E020 and E022, which no shuffle moves.

**Fix:** `area_enemies.WALL_STRAYS` (E018, E021, E023, E025). `story_enemies` never picks a row that is one of them
after the shuffles; with only `--cross-family` on, just the spawns that became one get another row.

**Not covered:** the scripts `story_enemies` leaves alone (`reserveEnemy`), field fights, and the fights where the
unmodified game itself uses these enemies.
