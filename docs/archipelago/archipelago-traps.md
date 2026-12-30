# Traps

The trap items of the Archipelago world: what they do, when they wait, and the game facts behind them.

Tools: live/ap_traps.py, randomizer/trap_facts.py, randomizer/ap_client_check.py | See also: [archipelago-world.md](archipelago-world.md), [archipelago.md](archipelago.md), [logic.md](../randomizer/logic.md), [enemy-data.md](../game/enemy-data.md), [area-warp.md](../game/area-warp.md)

A trap is an item that does something bad to whoever receives it. In Archipelago (AP) somebody finds
"Spectrobes: Slow Trap" in their own game, and Rallen slows down in yours.

## The five traps
| Trap | The player sees | How | Ends | Risk |
|---|---|---|---|---|
| **Ambush** | Krawl appear around you, the area's usual enemies and level | the client raises item 177 (Dark Crystal) by 1 in RAM | fight won, or area left | the same fight as a dug Dark Crystal; you can lose it |
| **Slow** | half speed for about 15 seconds, dark brown cloud, a sound | status 5 + timer | by itself | none found |
| **Freeze** | Rallen stands still in an ice block for about 4 seconds, a sound | status 2 + timer | by itself, or at the first hit | helpless in a fight, as meant |
| **Poison** | purple cloud, a sound; loses 5% of full health per tick, about 5 ticks | status 3 + timer | by itself | can kill; you then continue from the area's entrance |
| **Return** | loading screen, back at the entrance you came in by | `warp_now` with the current area and entrance | at once | crashes a boss fight, can block a story event (*Return*) |

None of them changes the game files: the client (the program that sits between Dolphin and the AP server)
writes a few bytes. The effects of Slow, Freeze and Poison also end by themselves if the client crashes, because the
game counts them down.

## How they behave
- **Off by default.** `trap_percentage` (0 to 100, default 0) of the Orange and Pink Minerals and the empty slots
  ([logic.md](../randomizer/logic.md), *Empty slots*) become traps, each kind equally often. With the usual options there are
  103 such items, so 25% is 26 traps. **With `fossil_spots` and `mineral_spots` on there are 1,743, so 25% is 436.** The
  option's text says so.
- **No restrictions, and no options for them:** poison may kill, and traps also hit in boss fights. A trap waits only when
  the game can't take it or it could break the save or story.
- **Between two traps** pass at least 3 seconds, and the game must have been ready for half a second. The first waiting trap
  that can happen does; one that can't yet lets the others pass.
- **Return** asks for the area change and counts as happened when the game takes it. If it doesn't within 5 seconds, the request
  is taken back and the trap waits again.
- **Return Traps that waited together count as one:** when one happens, every other Return still waiting counts as happened too, those
  from trap link as well. Going back again would only be another loading screen. The client names each of them, and passes each on that
  came as an item. One that arrives later is a new one.
- **TrapLink** (`trap_link`, default off; `/traplink`): every trap that came as an item is sent on when it happens. A linked one
  is never sent on, and is dropped if the game is closed. Known names: the five above, and Ice, Frozen (Freeze) and Slowness (Slow).
- `live/ap_traps.py` (`Traps`) decides and writes; the client looks about ten times a second while a trap waits or runs.
- `randomizer/trap_facts.py` reads two lists from the scripts into the world's `facts.json`: the 32 area numbers with the ambush
  event, and the story sections each area uses.

## How AP worlds do traps
Read from the AP repository (core and docs at 0.6.7, worlds at 0.6.8).
- **Marking:** a trap is an ordinary item with the classification `trap` ("negative impact on the player"), flag
  `0b100` in the network protocol. The fill treats it like filler. If a player gets a hint for a trap, AP
  marks the hint "avoid" by default.
- **Making room:** traps add no locations. They take the place of part of the filler, never of an item the logic needs.
- **Options, two styles:**
  - A percentage plus one weight per trap: Super Mario World (SMW), Sonic Adventure 2 Battle (SA2B),
    Celeste (Open World). "Replace N% of the junk items with traps", then each trap is drawn by its
    weight (none/low/medium/high). All weights at none = no traps.
  - A percentage or count plus **one** option holding all weights (`TrapWeights`, an `OptionCounter`): Lingo,
    Jak and Daxter. Shorter settings file; 0 switches one trap off.
  - AP's teaching world APQuest has just `trap_chance`, 0 to 100, default 0.
- **Length:** Jak and Daxter lets the player set the trap length in seconds (`TrapEffectDuration`).
- **In the client (SMW):** received traps go into a queue. A trap waits while the game is in the wrong state or
  while the same trap is still running, and goes back into the queue.
- **TrapLink:** a shared convention, not part of the protocol document. When a trap hits one player, everyone who
  switched TrapLink on gets it too. The client sends a `Bounce` with the tag `TrapLink` and `time`, `source` and
  `trap_name`; others look the name up and ignore those they don't know. SMW, SA2B and Celeste have it. They
  never resend a trap that came by TrapLink, so it can't loop.
  Names several games share: Slow Trap, Stun Trap, Ice Trap, Poison Trap (SA2B).

## Status effects
Each character has a status record. Two fields matter: `+0x98` the effect and `+0x9C` a timer.

| Effect | Number | Game's timer | What it does |
|---|---|---|---|
| none | 0 | - | |
| Burn | 1 | 300 | lowers defence (walkthrough: about 20%); nothing outside a fight (from the code) |
| Freeze | 2 | 300 | speed x 0.0 |
| Poison | 3 | 600 | in a fight, every 100 counts: 1/20 of full health |
| Stun | 4 | 300 | shock when attacking (walkthrough); nothing outside a fight (from the code) |
| Slow | 5 | 150 | speed x 0.5 while standing, moving and in a few other states |
| Sleep | 6 | 300 | a hit also sets an action, so writing the effect is probably not enough (not verified) |

- `Status_SetSick` (`0x802002A4`) sets both when a hit lands. While one effect runs, only a higher number replaces it.
- `Status_TickSick` (`0x80200810`) runs once per character update: timer minus 1, and at 0 it clears the effect. The
  only exception: during the stun shock itself the timer rests. The code never counts faster for any effect or action.
- **So a trap sets its own length**: write the timer, then the effect. The timer counts 30 per second, so Slow for
  15 seconds is 450 and Freeze for 4 seconds is 120. The game's own poison lasts 20 seconds, burn 10.
- The timer rests in the pause menu, so pausing doesn't wait a trap out.
- The end of a fight clears a running effect, so a trap that lands late in a fight is cut short.
- Dolphin's speed-up shortens effects in real time: the timer counts game updates.
- `Actor_Update` (`0x8006C9C0`) turns the effect into a speed: 1.0 normal, 0.5 slow, 0.0 frozen. It is the general
  update of a character, not a fight's, and works in the field too.
- **Poison takes health only during a fight.** The damage code (`0x8006D950`, inside `0x8006CF6C`) is skipped unless
  the party's current fight (`+0x2374`, asked through `0x800A00BC`) is set.
- **Poison kills:** at 20 health the next tick ends the game.
- **A hit ends Freeze**, so in a fight it is often shorter than 4 seconds. Hits don't end Slow or Poison.
- The plain write is enough: cloud, ice block and sound come with it.
- Saving keeps the effect: after loading, the timer goes on from where it was.
- After an area load the effect goes on, but its cloud is gone. The timer also runs on during the load.
- Some bosses use the same effects (Drilzon poisons Rallen), so a trap can find one running.

**The Poison Trap in the field: the client takes the health itself.** While its poison runs, the client
follows the timer, also across an area load. Each time the timer passes 500, 400, 300, 200 or 100:
- **a fight is on** (the party's `+0x2374` is not 0): do nothing, the game takes the health;
- **no fight:** lower live health by 1/20 of the maximum, rounded down, and not below 0. At 0 Rallen dies, as in a fight.

So a poison that starts in the field and runs into a fight never counts a tick twice. If the client closes, the cloud stays
until the timer ends, but the field ticks stop.

**Where Rallen's record is:** `0x812A9AA8`, inside the save block; the character on screen uses it directly (its
pointer at `+0x78E4`), not a copy. Level `+0x7C`, health `0x812A9B28`, effect `0x812A9B40`, timer `0x812A9B44`.
Jeena's is `0x812A9B6C` (her character points there too; effect `0x812A9C04`, timer `0x812A9C08`).
The save block can lie elsewhere (`game_ram.save_at`).

**Health has two values:** the live one, a float in the character object (`+0x4F84`, maximum `+0x4F88`), and the saved one in
the record. The live one is copied over the saved one, so a trap that changes health must write the live one. Writing 0
there once ends the game without a hit, in the field and in a normal fight. Continue then goes back to the area's entrance,
with the defeated-enemy count from before.

## Ambush: item 177
- 30 area scripts have the event `Treasurebattle: when itemCountRose(177)`: take the item back, start the
  area's `btl_<area>` fight. The client adds 1 to the item's count (record at `0x812A2844`)
  ([enemy-data.md](../game/enemy-data.md), *How a field fight starts*).
- It works again and again in one area, and follows the enemy shuffles. The fight starts about 0.15 seconds after the
  write, walking, riding or with the child Spectrobe out searching.
- **Areas without the event** (towns, the ship, most boss rooms, Slayso's tower): nothing happens there. The trap waits for
  an area that has it. An item 177 left over does no harm: the game clears it when a script starts (`0x8018C030`).
- **One known jam:** `BAH_KAZAN_B` forks a script that isn't on the disc and then hangs on loading. Every build fixes that
  (`fixes.py`). Leave the area out if the client ever runs with an unpatched game.
- With the No Enemies cheat on: not verified.
- **Written at the wrong moment, an ambush is lost, not late:** during a fight the script takes the item back and no second
  fight follows (`KOG_SHIELD`'s story fight goes on too). In an area without the event nothing happens,
  and the next area's script clears the item. So the client must wait; the game doesn't queue it.
- **An Ambush can come before Rallen can fight:** a new game starts in area 2, which has the ambush event, and the client
  doesn't look at the story for it (not verified in the game). After a jump in the story to 1.0.6 such an ambush kills him in
  about 9 seconds. Retry works and the trap doesn't come back. `in_fight` reads False during these early ambushes; why is not known.

## Return
- The stage manager holds the current area and entrance. Warping to that same pair reloads the area where you came in,
  so the trap can never carry you past a gate or into a place you haven't been.
- Digs, checks and items stay: they are flags in the save block, not part of the loaded area.
- `warp_now.py` waits until the game accepts a warp and takes its request back if it doesn't.
- About 2 seconds of loading; a child Spectrobe out searching is back beside Rallen. In a normal fight the fight is gone and
  Rallen keeps his health: there it helps the player.
- **In a boss fight the game crashes** (`DOL_BOSS`, boss Drilzon, story 2.7.1). It
  stays on NOW LOADING; `script_busy` stays `3, 0, 5, 5`. Behind the game window Dolphin shows a warning: "Invalid read from
  0x00000004, PC = 0x800a6398". The function there (`0x800A6374`) looks up a name in a list, and the list's address is 0.
  Loading the arena at the same step from another area works, and so does Continue after dying in the fight. So the cause is
  the reload **from inside** the fight, not the step.
- **In a story fight it can block the story** (`KOG_SHIELD`, Samzaras):

| Return at | What happens |
|---|---|
| 3.2.1, right at the start | fight goes on normally |
| 3.2.2 | enemy back and attacking, but Rallen has no weapon; another Return doesn't help, leaving the area does |
| 3.2.5 | no weapon either. After leaving and coming back the weapon works, but the boss stays at exactly 80% health until story 3.2.3 is written |

  A guess why the boss stays at 80%: `Cutin2` (3.2.3) switches its behavior (`changeEnemyThink(0, 0)`), and loading at 3.2.5 sets the
  first one (`4`) again. A guess why the weapon is gone: the reload keeps something of the old fight.
- **After a story talk it can block the story** (`DOL_BOSS` at 2.7.3, after beating Drilzon): the far door is shut after the reload, and the
  next talk lies behind it. The win opens the door; a load opens it only when the section is past 2.7 (`dol_boss`, `initialize`).
- **After a desert tower's button it can cut off the film and skip a boss** (`MEN_ISEKI_E_TOP`): the button's step ends the section (4.11 to
  4.12), so the story no longer uses the tower, but the film of the ruin rising out of the sand only starts then.

| Return | What happens |
|---|---|
| right after the button's step | a view of flat sand, then NOW LOADING: no film |
| after the film, at the foot of the lift | back at the top; **the button works again and moves the story from 4.12.0 to 4.13.0, past boss Savonek** |
| once the tower is left | film and lift in full (about 34 seconds); the trap strikes in the next area the story doesn't use |

  All six towers have the same script. Walking back up from the ruin at 4.12.0 should let the button count twice as well, trap or not (not verified
  in the game).

## When a trap must wait
**A trap is held in a queue while any of these is true**, then fired. It is never dropped, only late (Return Traps that waited together count as one).
Health never counts, and fights hold back only Ambush (any fight) and Return (its own rule below).

| Wait while | How the client knows | Where |
|---|---|---|
| an area loads | `stage_state`: state is not 4, or a pending area is set | `game_ram.py` |
| talk, item box, menu, movie or cutscene | `modes`: the active list is not the field's `4, 5` or a fight's `4, 7` or a boss fight's `4, 8` (seen: scene before a fight `4, 32`, just after a fight `4, 9` for 2 seconds, pause `4, 28`, game over `4, 19`, loading `4, 6` and `4, 37`) | `game_ram.py` |
| the area's script is busy | `script_busy`: anything but `4, 0, 0, any` | `game_ram.py`; doesn't see busy forks |
| no save is loaded (title screen) | no area script, or area number 0 | `game_ram.py`; not a sure test for the title screen |
| the same kind of trap still runs | the effect's timer is not 0; for Ambush any fight is on (`+0x2374`) | above |

Extra rules per trap:
- **Slow, Poison, Freeze:** none. They fire in any fight, bosses included, at any health.
- **Ambush:** only in areas with the event (few boss areas have it; `KOG_SHIELD` does), and never during a fight: it would be lost.
- **Return:** never in a boss fight, and never while a story event of this area is under way. The mode list can't tell: a story fight
  shows `4, 7` like a normal one, after a talk it is the field's `4, 5`, and between the box and the tip at 3.2.4 `4, 7` shows for 0.04 seconds.
  So besides mode `4, 8`, Return is held while the area's scripts, with those they fork, name the
  section some story line is in (`2.7`, `3.2`), by one of its steps or as a whole (`section(0) == 2.7`). In every other place it
  fires, normal fights included.
  - **Once the story used the area, Return waits until it is left** or loaded again, also when that section is over.
  - It also waits while the game holds Rallen still (`game_ram.held_still`): the mode list shows the field during a film like the tower's.
  - It covers all the failures above, and side stories too (other lines, nearly all used in one area). Half of the 96 main sections hold
    4 areas or fewer, the most is 43 (3.5).
  - **Line 15 is left out:** it only remembers which Stone Markers were used, and 36 areas ask for it in every state it has, so Return would never
    fire there.
  - Not covered: conditions on a whole chapter or a range (`section(0) > 2.7`).

`game_ram.position()` picks a wrong address in the boss arena, so don't build trap timing on it.

**No loss, no repeat:** the client keeps a list of the traps that happened, per seed, in a small file in Archipelago's folder. It is **not**
the save's counter of received items: Retry would then repeat every trap since the area was entered, and
a trap that waits would hold back the items after it. So a new game in the same seed doesn't repeat them either, nor does the same multiworld hosted
a second time; on another computer they all come again.

## Traps in your own checks
Your own items are given by the patched game, not by the client ([logic.md](../randomizer/logic.md), *Checks give their placed items*). A trap
isn't something the game can hand over, so the client fires it. The check holds the "Archipelago Item" (`ap_item.py`), so you see its
model as for any item of another player, but an item box only at gifts and Stone Markers ([logic.md](../randomizer/logic.md), *Items without a box*). The check's done flag
goes to the server, the server sends the trap back to you, and the client fires it like any other. AP's setting `items_handling` says
whether the server also sends you items from your own world (`0b010`); the client skips your ordinary own items, which the game gave
already. Without the client, nothing happens. Seeds built without AP have no traps.

## Names and IDs
- `ids.json` has `Ambush Trap`, `Slow Trap`, `Freeze Trap`, `Poison Trap` and `Return Trap` (1397751961 to 1397751965). An ID never
  changes once released.
- They need no ItemTable row in the game.
- They replace Orange and Pink Minerals (`logic.MAKE_ROOM`) and empty slots, as the passes and code items do. Fossils, Rice Balls and
  upgrade minerals are never replaced: some are needed by the logic, the rest are what players want.

## Testing hint
Jumping past story 1.1.6 in a new game leaves Rallen without the Cosmobile (item 152) and unable to fight. Adding the item in
memory brings back only the pause menu. What works: story 1.1.6 and `warp_now WII_ISEKI`, so that the game hands it over itself.

Not known: what exactly the reload keeps of the old fight.
