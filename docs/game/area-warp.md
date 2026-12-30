# Area warp

How the game loads an area, and how to load one by writing RAM.

Tools: live/warp_now.py | See also: [exits.md](exits.md), [game-code.md](game-code.md)

`python tools/live/warp_now.py AREA[:ENTRANCE]` loads any area, on any planet, in about 2-3 s with no restart or
rebuild. It writes the pending pair and posts the area-change event `0x19` (details below).
It refuses an entrance the target's `.STG` section 0 doesn't have (and lists the valid ones).
13 stages list no entrances (`STAGE_NONE`, event stages `EV_*`, VR D/E, MEN_RIDE2); for those it
allows only 0, like the game's script built-in, which always uses entrance 0. Event stages have no
way out (below, *Warping into a place before the story does*).

Addresses are for the US disc (RXXE4Q) in Dolphin and live in `tools/live/game_ram.py`.

## The stage manager (`0x806A7B1C`, fixed; getter `FUN_8018bab8`)
| Offset | What |
|---|---|
| +0x00 | state: 4 = in the area (normal play); during a load it goes 2, then 3, then back to 4 |
| +0x08, +0x0C | current area, entrance (s32 each) |
| +0x10, +0x14 | **pending** area, entrance: `-1, 0` when none |
| +0x34 | a small counter (2 while loading) |

Setter `FUN_8018bc0c(mgr, &pair)` writes the pending pair; `FUN_8018bc54` asks "is one pending?".
`FUN_8018c144` (a state handler) copies pending into current, clears pending to `-1, 0` and sets
state 2 (load). The function at `0x80218cb8` (exit sequence) writes the pending area/entrance into
the save (save `+0x10F` = `AREA`) and then starts that state change via `FUN_8018bc28`.

## What a load zone does
- `Mode_ExitChecker` (pointer at `r13-0x1660` = `0x807829A0`; 12 bytes: u8 off, s32 area,
  s32 entrance) runs every frame from `FUN_8021da18`: it resets to `-1, 0`, then, if Rallen is
  inside an exit's trigger box, stores that exit's destination (`.STG` section 1: area, entrance).
- If one is found and nothing is pending yet, `FUN_8021da18` copies it into the stage manager's
  pending pair.
- Timeline of a crossing: pending is set 0.2-1.0 s before the load (screen fade); state stays 4
  meanwhile; then state 2 with the new current pair and pending cleared, save `+0x10F` changes at
  the same moment, state 3 for ~1 s, then 4. Sometimes the state passes through 5 instead of 2
  (`FUN_8018bc28` picks 5 or 1 depending on `+0x04`).
- Script built-in at `FUN_80148dac` (a script area change) also sets the pending pair (entrance 0)
  and then asks the mode server for mode `0x19`.

## Writing the pending pair is not enough
Writing only the pending pair does nothing: state stays 4 and the pair stays as written. Put it
back to `-1, 0`: while it's set, a load zone can't set its own, and the next load would probably go
to the written area.

The switch from field play to the exit sequence is a mode-transition condition, not the stage
manager. Its vtable is at `0x80645B10` (`dtor 0x802168C0`, check `FUN_80216024`), and the check is
"exit checker's area != -1" (`FUN_80217214`). The pending pair is only read later, by the exit
sequence (`0x80218B58`, `0x80218CB8`). The exit checker resets its area to -1 at the start of every
update (`li r5,-1` at `0x802170D0`), so a single RAM write to it is wiped within a frame.

## How scripted and menu area changes do it
Every non-load-zone area change in `main.dol` does the same two calls:
1. `FUN_8018bc0c(stage_mgr, &{area, entrance})`: set the pending pair.
2. Post event `0x19` to the **mode server**: `server->vtbl+0x24(0x19)` or `+0x28(0x19)`.

| Caller | What | Event call |
|---|---|---|
| `FUN_80148dac` | script built-in: area from its argument (`FUN_8014dcf0`), entrance always 0 | `+0x24` |
| `FUN_803d020c` | another area change (area/entrance from a save-side object, vtbl `+0x58/+0x5c`) | `+0x24` |
| `FUN_803d2a70` | same, entrance from vtbl `+0x6c` | `+0x28` |
| `FUN_8033c584` case 6 | ship destination menu: area from a 5-entry table at `0x805F30BC` | `+0x28` |

## Mode server
Pointer at `r13-0x12A0` = `0x80782D60` (it points into the heap, so read the pointer). vtable `0x80652A10`.
- `+0x04`: the `Mode_Transition` table: `+0x08` pointer, `+0x0C` count (88). Set up in
  `FUN_8021c984` with `vtbl+0x20(from, event, to, kind, flag)`. Event `0x19` goes from modes
  5, 6, 7, 8, 10, 0x25 and 0x26 to mode 6 (the area-change sequence).
- `+0x2C`: the suspended list's count; `+0x20` is the active one's.
- `+0x18`, `+0x24`, `+0x30`: linked lists of the new, active and suspended modes (next at `+4`, mode id at
  `+8`; the list head is the end). `+0x38` (pointer, count): modes that finished in this update only.
  Active modes: field 4, 5; just after a warp 4, 6 for a moment; talk open 4, 16; "Obtained:" item box
  4, 34; Cosmo menu 4, 28. Outside plain field play 5 is suspended too. The small popup for a mineral stays 4, 5.
- `+0x48`: per-event flags (49 events), rebuilt each update by `FUN_802bb9d4` from two lists.
- `+0x54` list A (`ptr, count, capacity`): one-shot events (`vtbl+0x24`); cleared every update by
  swapping in an empty vector, so its buffer is usually **null** (can't be written safely).
- `+0x60` list B (`ptr, count, capacity`): held events (`vtbl+0x28`), stay until removed. Its
  buffer is allocated (cap 8).

Other area changes:
- Entering the VR area (evolution tutorial): stage state 4 → 6 (`FUN_8018bcc0`, unload the
  field) → 0; pending stays `-1, 0`.
- Leaving it: stage state 0 → 1 with pending `19, 0` (`FUN_8018bc68`: set pending, then
  `FUN_8018bc28` picks state 1 when nothing is loaded, 5 when an area is) → 3 → 4, about 2.4 s.
  So stage state 1/5 is the stage manager's own "load the pending area" (5 = unload first).

## Write sequence for a direct warp (what `warp_now.py` does)
1. Check: stage state 4, pending `-1, 0`, list B count 0 and capacity ≥ 1.
2. Pending pair: write `area, entrance` to `0x806A7B2C`.
3. Event: write u32 `0x19` to list B's buffer `[server+0x60]`, then count `1` to `server+0x64`.
4. Wait. The game takes the event out of list B itself; `warp_now.py` only sets count `0` if it's
   still there after the load.
5. Done when the stage state is back to 4 with current = the target.

What could break: the game may push its own held event at the same moment (only the ship menus use
list B); running scripts and cutscenes of the old area are cut off; the entrance must exist in the
target area's `.STG` section 0. A code patch (call `FUN_8018bc0c` + `vtbl+0x24` from a code cave
when a spare word is set, [code-patches.md](code-patches.md)) would avoid every race.

Another way, simpler and riskier: pending pair + stage state `5`. That is the stage manager's own
unload-and-load, but it skips the mode-6 sequence (`0x80218CB8`: writes the save's area, clears
characters and camera), so Rallen, actors or the camera may be left in a bad state.

## Planet trips
The ship destination menu is `FUN_8033c584`. Its steps (`+0x04` of its object): 2 unloads the field
(`FUN_8018bcc0`, stage state 6 → 0) and opens the planet screen; 6 reads the chosen planet index
(`< 0` = cancelled, then 7/8 reload the ship). On a pick it sets pending = (landing area, 0) from a
table and posts event `0x19` with `vtbl+0x28` (held list B).

Landing-area table at `0x805F30C0` (u32 per planet index, entrance always 0):

| Index | Area | Stage |
|---|---|---|
| 0 | 1 | WII_TYAKURIKU (Wiitera) |
| 1 | 20 | DOL_TYAKURIKU (Doldogo) |
| 2 | 33 | KOG_TYAKURIKU (Kogoeria) |
| 3 | 47 | MEN_TYAKURIKU (Menahut) |
| 4 | 66 | SLA_TYAKURIKU (Slayso) |
| 5 | 86 | BAH_TYAKURIKU (Barmudo) |
| 6 | 93 | KB_TYAKURIKU (Crawl Ball) |

So in code a planet trip is the same pending pair + event `0x19` as any scripted change; no
planet number is passed. Each planet's areas (and its own ship area: 19, 32, 46, 65, 85, 92,
98) are just other area numbers. An area number is a `DB/ScriptTable` row; the stage manager
(`StageMgr_StateLoad`) looks it up with `ScriptTable_GetRow` (`0x8012EFC8`; rows at `0x806A77CC`)
and loads the `StageList.STG` row in that row's `+0` (the same number, except 15-17; see
[formats.md](formats.md)). The StageList side: `Stage_LoadStageListRow` (`0x80034778`) calls
`StageList_GetEntry` (`0x80162204`) and `StageList_LoadStage` (`0x801620C8`), entry = row × 0x100.

### A trip from the Wiitera ship to Doldogo
1. In the ship (area 19:1), opening the planet screen: stage state 4 → 6 → 0 (ship unloaded).
2. Picking Doldogo: pending = `20, 0`; held list B count 0 → 1, buffer[0] = `0x19`.
3. ~0.2 s later: stage state 3, current = `20, 0`, pending cleared, save `+0x10F` 19 → 20.
   The game removes the event itself.
4. ~1.3 s after the pick, still loading: save `+0x174` 1 → 2 and `+0x175/+0x176` 11.5 → 0.0.
5. Then state 4 on Doldogo's landing site.

Save bytes changed by the whole trip (no story flags change):

| Save offset | Before → after | Likely meaning |
|---|---|---|
| `+0x10F` | 19 → 20 | area |
| `+0x113` (u32 at `+0x110`) | 1 → 0 | ? |
| `+0x117` (u32 at `+0x114`) | 1 → 2 | planet of the area? |
| `+0x11B` | 0x0B → 0xFF | ? |
| `+0x174` | 1 → 2 | story **chapter** |
| `+0x175`, `+0x176` | 11, 5 → 0, 0 | story section, step: restart at 0 in a new chapter |
| `+0x1C1` | bit 7 set | probably "Doldogo visited" |

So story progress is (chapter, section, step) at `+0x174..+0x176`. The landing area's script makes this
change: `dol_tyakuriku` runs `advanceChapter` when it loads in chapter 1. The old step isn't kept anywhere
else in the save block.

## Warping across planets
The write sequence is the same as within a planet. Set the pending pair to any area of the other planet
(e.g. `20, 0` for Doldogo's landing site).

- A warp does not change the chapter or step (`+0x174..+0x176`); they stay at the old planet's values. Only
  `+0x10F` (area) and `+0x11A` (a 16-bit value that keeps counting up, probably play time) change. No story flags
  or items change.
- A save made after a cross-planet warp loads fine, and the warp keeps working from it. Saving also changes
  `+0x133` and `+0x13F` (probably last-save info).
- Planet-wide data (music, enemy sets, the planet's ship area) may expect arrival through the landing site;
  prefer the `*_TYAKURIKU` landing area (entrance 0) first.

## Warping into a place before the story does
A boss fight or scene starts only at its own story step, so arriving early starts nothing. But some
places trap you, and some move the story on just by loading. The warp shuffle reaches none of these.

| Place | Arriving early | Way out |
|---|---|---|
| Boss arena 30 `DOL_BOSS` | empty, no fight | **none**: exit 0 is on, but a door stands before it (gimmick 0, opened only after 2.7) |
| Boss arenas 44 `KOG_BOSS`, 91 `BAH_BOSS` | empty, no fight | front door probably open: 44's script opens its door (gimmick 0 to 19) at every load, 91's shuts its own only in the fight (not verified in the game) |
| 97 `KB_BOSS`, 99 `ANOTHER_WORLD` | empty | **none** |
| 84 `SLA_TOWER_TOP` | empty, and moves the story on (below) | **none** |
| Event stages 100-110 (`SPACE_SHIP`, `EV_*`) | no scene; it plays only at its exact step | **none** |
| 18 `WII_SIREN`, 64 `MEN_RIDE2` | nothing | **none** |
| 12 `WII_DOUKUTU` before 1.8.4 | nothing before 1.8.0; from there its talks open the way out | shut until 1.8.4 |

Event stage `EV_SHIP_05` has no collision either: Rallen walks through the walls.

"None" = no exit opens at that step. Another warp or loading the save gets you out; saving there would not.
The list comes from shut **exits** (`closeExit`). A door that is only a gimmick, as in area 30, isn't in it, so other
areas may trap an early arrival too.

**Loading these moves the story on** (their script's `initialize`), so the rest of that part is skipped:

| Area | When | What |
|---|---|---|
| Landing areas 20, 33, 47, 66, 86 | the story is in the chapter just before theirs | next chapter starts |
| 69, 72, 76, 80, 84 (`SLA_F100`, `F200`, `F500`, `F800`, `SLA_TOP` scripts) | **any** step before their own section (5.2, 5.3, 5.4, 5.5, 5.6), also in chapters 1-4 | one section on, at every load |
| 93-97 (Krawlosphere) | sections 7.4, 7.5, 7.6, 7.7, 7.8 in turn | one section on |
| 15 `WII_KYOKUGEN` | section 7.2 | 7.3 starts, Mt. Awakening's fights are skipped |

Desert ruin roofs (56-61): their switch moves the story on with no step check. The game keeps you off them
at the wrong time (shut exits, a barrier at the lift); only a direct warp gets there.

**The warp shuffle** keeps an area shut until the game's own first step for it and doesn't move arenas, event
stages, landing areas, Slayso, Krawlosphere or roofs. Awakening Pool can lie behind another door than Mt. Awakening's, so its script then waits for
7.2.6 ([warp-shuffle.md](../randomizer/warp-shuffle.md), *The Awakening Pool*).
Only `warp_now.py` can do harm.

## A save with another planet's story
There is no "planet" in the story bytes: `+0x174` is the story **chapter**, `+0x175` the section, `+0x176` the
step. It looks like a planet because each chapter plays on one. What decides what:

| Thing | Decided by |
|---|---|
| Planet of the area, its name, loading picture, planet on the save slot | the area: `StageTable` row, byte +4 planet (7 = a ship), +5 planet a ship stands at (likely) |
| People and scenes | the area's scripts, by story step: you see that area as it is at that point of the story |
| Enemies | the area's scripts; a few pick by chapter or step (Great Desert, chapters 7-8) |
| Ship's planet menu | the planet you pick and the opened routes (save `+0xA5C`), not the story |
| Music | the area, it seems (Haven Village plays its own at 2.1.0). The code that picks it wasn't found |

So a mixed save should behave like a normal visit to that area at that story step. The one risk is landing on
the planet of the **next** chapter by the ship's menu, which starts that chapter (above).

## Why a warp fails

| What `warp_now.py` prints | Cause |
|---|---|
| state stays 4, pending never taken | A talk or an "Obtained:" box is open, often started by a story step just set. The game takes event `0x19` only while one of modes 5, 6, 7, 8, 10, 0x25, 0x26 is active (in a talk they are 4, 16; in an item box 4, 34), so it waits |
| stuck in state 5 (`BAH_KAZAN_B`) | The old area's script never ended, so `0x8018C2BC` never unloads it: a Dark Crystal had started a script that isn't on the disc ([enemy-data.md](enemy-data.md); fixed in the randomizer's builds) |
| stuck in state 3, `WII_DOUKUTU:1` from the ship | The new area's script opened several item boxes during the load and waited for one to be closed; a load ends only when the script is idle (`0x8018C280`) |
| stuck in state 3, `DOL_TAIZYU` | A script file in the built patch was replaced while Dolphin ran; Dolphin then warns "The disc could not be read" (likely the reason the load stops) |
| stuck in state 3, `DOL_BOSS:0` reloaded during its boss fight (2.7.1) | The game crashes: `0x800A6374` reads a list whose address is 0. Dolphin says so in a separate warning window. Loading the arena from outside the fight works ([archipelago-traps.md](../archipelago/archipelago-traps.md), *Return*) |
| "not in normal play (stage state 3)" | Another load (a door, a save) is still running; retry |

- Warping to the same area and entrance is not a problem.
- Some loads take close to 30 s: slow is not stuck.
- Rallen at (0, 0, 0) is not a failed warp ([map-positions.md](map-positions.md), *Rallen's position*).

`warp_now.py` waits up to 10 s until no load is running and a mode that accepts the event is active, else writes
nothing and says why; it takes its event and pending pair back if the game hasn't taken them in 10 s; it gives a
started load 60 s; and it names the likely reason when a load is stuck.
