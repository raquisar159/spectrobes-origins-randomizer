# Cheats

Cheat codes for the US game (`RXXE4Q`), with button combos to switch them in the game, and how they work.

Tools: live/cheats.py

Cheat codes by **Thomas83Lin**, US versions from the Gecko code database
([codes.rc24.xyz](https://codes.rc24.xyz/txt.php?txt=RXXE4Q)). The button-combo wrappers are ours. Dolphin runs them
through its Gecko code engine.

## Setup
1. `python tools/live/cheats.py --install` (from a normal terminal) writes all codes into
   `%APPDATA%\Dolphin Emulator\GameSettings\RXXE4Q.ini`. Anything already in that file is kept, with a backup saved
   as `RXXE4Q.ini.bak`. `--uninstall` removes only our codes.
2. Turn cheats on:
   - for one run: `python tools/randomizer/randomize.py --play --cheats` (with `--state N` if you like), or
   - for good: Dolphin > Config > General > **Enable Cheats**.
3. To switch codes on or off: right-click the game in Dolphin > Properties > **Gecko Codes**, then tick or untick.

## In-game button combos (ticked by default)
Hold the first button(s), then press the D-pad direction. Hold only those buttons: any other held button stops the
combo.

**Your own keys are shown in Dolphin.** Select a combo in Properties > Gecko Codes: its description starts with
player 1's own keys, then the Wii Remote buttons, e.g. "YOUR KEYS: hold Right click, then press Up arrow".
`cheats.py --install` reads them from Dolphin's `Config\WiimoteNew.ini` (`[Wiimote1]`) and also prints them. The text
doesn't update by itself: **after rebinding keys, run `--install` again.** With a real Wii Remote the description
says to use its buttons; a gamepad shows Dolphin's own button names (e.g. `Button 1`). Key names are not put in the
code names, because Dolphin remembers ticks by name.

| Combo | Effect | Undo |
|---|---|---|
| **B + Up** | Infinite health (Rallen, Jeena, Spectrobes) **on** | B + Down |
| **B + Down** | Infinite health **off** (restores the game's code) | - |
| **B + Right** | Infinite fossil health **on** (excavation) | B + Left |
| **B + Left** | Infinite fossil health **off** | - |
| **B + C + Up** | 99 of every item, mineral and gear | can't be undone |
| **B + C + Right** | All Spectrobes, Rallen and Jeena to level 100, with matching XP (ours, built on Thomas83Lin's addresses; see below) | can't be undone |
| **B + C + Down** | All weapons | can't be undone; see warning |
| **B + C + Left** | No enemies **on** (ours, not Thomas83Lin's; see below) | C + Left |
| **C + Left** | No enemies **off** | - |

Why these buttons: in this game every button already does something. B (dash, or a special attack in battle), C
(lock-on) and the D-pad (camera) have the mildest side effects. Z + D-pad would switch Spectrobes. The controls come
from 30johner's GameFAQs walkthrough.

**Warning (Thomas83Lin):** having all weapons may stop a cutscene on the third planet from playing. If you get stuck,
tick "Remove all Weapons" in Dolphin's Gecko list until the weapons are gone, untick it, watch the cutscene, then
give the weapons again.

**No enemies (our own code):** while on, every area you *enter* has no field enemies and no Dark Crystals. The area
you're standing in keeps its enemies until you leave it and come back; the same goes for switching it off. C + Left
is the start of B + C + Left, so pressing it by accident on the way still ends on ON. **Story and boss fights still
happen and can be won with it on.** It moves only the battle areas and Dark Crystals, not the enemy spawn points that
story bosses use. It works in the Slayso tower too.

**Level 100 (our change):** Thomas83Lin's level codes write level 1999 (`0x7CF`; the menu shows 999) but not the XP
behind it. The next time a character gains XP the game works the level out again from XP, so it drops back to normal
after one fight. The combo sets level 100 instead, the game's real cap, plus 1,000,000 XP (100³), so it stays.

## Ticked by default without a combo
`--install` also ticks level 100 (`Level 100 (always on)`), 99 of every item, mineral and gear (`All Items`,
`All Minerals`, `All Gear`) and infinite fossil health (`Inf Fossil Health`). They are on from boot.

- To leave one unticked: `python tools/live/cheats.py --install --off "All Minerals"`, or untick it in Dolphin's
  Properties > Gecko Codes. `--on Teleport` ticks a code that is off by default.
- While `Inf Fossil Health` is ticked, the B + Left combo can't turn it off.
- The always-on level 100 blocks the Incubator feeding tutorial (a level-100 Spectrobe won't eat): untick it before
  that tutorial (after the Expansion Cube on Wiitera) and lower the levels again.

## Always-on codes (unticked by default)
Thomas83Lin's codes; those that change the save or the player find them first (below), the rest are as published.
While ticked, they're active the whole time: Inf Health, Rallen/Jeena Level 999 Max Attack, All Spectrobes Level 999
(really 1999, rewritten every frame, so it holds only while ticked), All Weapons, Teleport (C saves your position,
1 teleports you back within the same area), 1st Character Size Modifier, First Spectrobe Modifier.
- Don't tick **Inf Health** together with the B + Down combo: the always-on code turns it back on every frame.
- **Character Size Modifier:** edit the last 8 digits of the line that starts with `14002E80` in Dolphin's code
  editor. It's a float: `3F800000` = normal, `40000000` = double size.
- **First Spectrobe Modifier:** edit the last 2 digits of the third line to a Spectrobe number from Thomas83Lin's
  list (in the code database link above, e.g. `71` = Tekka, `8C` = Ryza). Spectrobes don't show in the database until
  you evolve them in the incubator.

## Left out
- **Quick level up in Incubator:** only exists for the European (PAL) game; porting it needs the PAL game file.
- The PAL code list in circulation (`RXXP4Q`) doesn't work on the US game. Its addresses point at unrelated
  instructions in the US `main.dol`.

## Notes
- Cheats work on save states made without them.
- A fight that stays stuck (the child Spectrobe doesn't come back) also happens with no cheats on.

## Dolphin quirk
In the `[Gecko]` section, a trailing `[Name]` on a code's `$` line is read as its **Creator**, not part of its name.
So `[Gecko_Enabled]` must list the name *without* it (`$Combo B+Up: Infinite Health ON`), or nothing gets ticked.
`cheats.py` handles this.

## How the combos work
The game keeps the held Wii Remote/Nunchuk buttons at `0x811EA610` (address taken from Thomas83Lin's Teleport code).
Each combo is a Gecko "if equal" (`211EA610 <buttons>`) around his code lines, closed with `E0000000 80008000`.
Button values: Left 0001, Right 0002, Down 0004, Up 0008, + 0010, 2 0100, 1 0200, B 0400, A 0800, − 1000, Z 2000,
C 4000. The "off" combos write back the game's original instructions (`0x8007D0C8`: `D0230004`; `0x8023B7C4` and
`0x8023B7D8`: `D00300F4`), which were read from the US `main.dol`. The "on" codes write `D0030004` at `0x8007D0C8`
and `D04300F4` at `0x8023B7C4` / `0x8023B7D8`.

## How the codes find the save
The save block is heap memory. Usually it starts at `0x812A153C`, but it can lie higher (0x430 higher in a build
with a bigger text table), and codes with fixed addresses then write over other save data. `cheats.follow_save` puts
three things around such a code:
- `48000000 807825BC`: take the game's own pointer to the save (it points at save + 4).
- `DE000000 80008180`: go on only if that is an address in main memory. Before there is a save it is 0: nothing is
  written.
- Writes of type 1x instead of 0x: the address counts from the pointer (old address - save start - 4).
  `E0000000 80008000` ends it.

The lists in `cheats.py` keep Thomas83Lin's addresses; the change is made when the codes are put together. The
addresses on this page are the usual places. With the save there, the all-items, minerals and gear codes write `0x63`
(99) at `0x812A2250`, `0x812A22D4` and `0x812A2484` onwards, and the weapon code writes 1s from `0x812A2010`. The pointer is the same after Retry and after restarting Dolphin. (Retry
with these codes on is not verified in the game.)

**Teleport and Character Size** follow the played character's object, which moves by its own amount:
`48000000 8078238C`, then `58010000 000000NN` (follow the next pointer) for +0x78, +4 and +0x14, as in
`game_ram.player_actor`, each with the `DE` check. In that object x, y, z stand four times (+`0x2D40`, +`0x2DD0`,
+`0x2E30`, +`0x3030`) and the size at +`0x2E80`. C keeps x, y and z in the engine's registers, 1 writes them to all
four. The registers last until Dolphin's game is closed, so pressing 1 before the first C goes to 0, 0, 0. (Teleport
as Jeena and Character Size are not verified in the game.)

## How Level 100 works
- **Spectrobes:** 132 records, `0xCC` bytes apart. Level at `0x812A2FDC + n×0xCC` (Thomas83Lin's address), total XP
  `0x74` bytes earlier (`0x812A2F68 + n×0xCC`; the name starts `0x30` before the XP, as in
  [evolution.md](../randomizer/evolution.md)). **Level = cube root of XP**: level 6 needs 216 (some creatures need
  80% or 120% of that: [evolution.md](../randomizer/evolution.md), *What a Kyptos does*).
- **Rallen:** level `0x812A9B24`, XP `0x812A9B74` (same cube rule), a copy of the XP at `0x812A9AB0`. **Jeena's**
  level (`0x812A9BE8`) is set to Rallen's when he levels.
- The game caps at **level 100 / 1,000,000 XP**: with level 999 and 999³ XP written in, one fight leaves both at 100
  with XP cut to 1,000,000. 1999³ wouldn't even fit in the 32-bit XP value.
- A second copy of a Spectrobe record sits near `0x812AB854` (XP) / `0x812AB8C8` (level); what it's for is unknown
  and the combo doesn't touch it.

## How No Enemies works
A C2 ("insert code") hook at `0x800E4748`, the moment an area's `.HIT` data has finished loading (the game sets the
"loaded" byte at +0x14C). It walks every point group and moves every point named `TY_*` (Dark Crystal) or `BTL_*`
(battle area) 20000 units sideways, along with the corners of the point's trigger box, the same move `HitFile.move()`
makes. OFF writes the game's own instruction back (`981F014C`). The code is built by
`tools/research/no_enemies_asm.py`, which also prints its disassembly to check the jumps.

- Most field enemies come from **`BTL_AREA_xx` boxes**: big trigger boxes (in Inception Hill x −184..417,
  z −285..511) whose point sits at (0,0,0). Walking inside makes enemies pop in near you. Moving only the
  `ENE_`/`TY_` points does *not* stop them. 43 `.HIT` files have 88 such boxes. The box only marks a zone; a script
  waiting for the player to enter it spawns the enemies ([enemy-data.md](enemy-data.md), "How a field fight
  starts").
- `ENE_*` enemy spawn points are **not** moved: story bosses in ordinary areas spawn at them (the Dawn Bridge boss
  uses `ENE_06`), and moving them puts the boss out of reach.
- Hooking the script spawn commands doesn't work: `0x803B6A44` is an enemy-side function (`Enemy_AddToPoint`), not
  the script command (`Script_addEnemyToPoint_cmd`, `0x8013DEB4`), and field enemies come from the area's `btl_*`
  script with `addEnemyAroundPlayer` ([scripts.md](scripts.md)). Moving the stage's spawn-point list every frame and
  hooking the point lookup by name (`FUN_800475ac`, `Actor_FindByName`) don't work either.
- In a C0/C2 code, don't touch r4, r6 or r15 while Dolphin's code handler still needs them; that crashes the game at
  `0x8000198C`.
- Leaving and re-entering an area from a **save state** brings the same enemies back, so test from a fresh boot.
