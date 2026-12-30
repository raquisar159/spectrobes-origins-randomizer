# Extra key items and locked doors

The options that add items you must find before part of the game opens: planet coordinates, locked side doors, story exits that need a Shard, and area locks.

Tools: randomizer/coordinates.py, randomizer/zone_blockers.py, randomizer/area_locks.py, randomizer/logic.py, randomizer/livekeys.py, randomizer/story_exits.py, research/script_ops.py | See also: [key-items.md](../game/key-items.md), [live-key-checks.md](../game/live-key-checks.md), [logic.md](logic.md), [archipelago.md](../archipelago/archipelago.md)

In the original game only the Cosmokey, the Riding Spectrobe and the fossils (as Child/Evolved
properties) gate anything, so without extra items a fill has only a few spheres ([logic.md](logic.md),
*Item fill*). Archipelago's rules apply throughout: nothing may go out of logic, and any item can arrive at any time,
anywhere.

| Section | Option | Default | New key items |
|---|---|---|---|
| 1. Planet coordinates | `coordinate_items` | on | 5 |
| 2. Zone blockers | `zone_blockers` | off | 2 |
| 3. Story exits | `story_exit_items` | off | 0 (the five Shards) |
| 4. Area locks | `area_locks` | off | 2 |

## 1. Planet coordinates as items
`tools/randomizer/coordinates.py`, option `coordinate_items` (on by default).

**How the game opens a planet.** The Wiitera chief (`wii_sontyou_group_talk`) shows the "<Planet>
Coordinates" item dialog (rows 167-171, never put in the inventory), then `enableRoute(n)` sets
the planet's save bit and the ship's planet menu lists it. Route 6 (Krawlosphere) comes from
`wii_sontyou_mario` `crisisWiitera` at 7.4.0.

**Landing moves the story on.** Each landing's `initialize` runs
`if chapter(0) == n-1: advanceChapter(0)` (`dol_tyakuriku` 1, `kog_` 2, `men_` 3, `sla_` 4,
`bah_` 5). So a planet's route that opens early is not harmless: landing on Bahmud while chapter 5
(Slayso) is still going jumps the story to chapter 6 and **skips the rest of Slayso** (its shard,
its gifts, the chief's next step): locations out of logic, maybe a dead story. Landing two chapters
early does nothing to the story, but the planet's story events (all `story(0) == ...`) don't run
and some exits close or open by section in ways the game never planned.

**How the patch works.**
- The chief's event keeps its dialog and story step, but `enableRoute(n)` is swapped for `addItem(row)`: his coordinates
  are an ordinary gift check, and the build puts the placed item there (`placed_gifts.py`). `addItem(167)` keeps the item in
  the inventory and does not open the route by itself.
- New live events in `sys_ship_planet` (the planet-selector script every ship forks,
  `planetMove01: when chapter(0) > 0`), one per planet:
  `when (itemCount>(167, 0) and story(0) >= READY and not planetOpen(1))` → `enableRoute(1)`, `startItemDialog(row)` (the
  message when the route opens). `planetOpen` (condition `0x47`, never used by the game) is the "done" check, so no free
  key is spent. The item can arrive anywhere; the route opens the next time the player is on the
  ship, or at once if they are on it (event conditions are read every frame).
- `READY` = the story step after the chapter's last ship scene, so the route never opens while
  the chapter still has steps: Doldogo 1.11.5 (ship tutorial 1.11.0-1.11.4), Kogoeria 2.9.4,
  Menahat 3.14.8 (ship scenes 3.14.3-3.14.7), Slayso 4.18.2, Bahmud 5.8.8 (ship 5.8.5-5.8.7).
  These are in `coordinates.PLANETS`.
- The forced planet-menu tutorial (`wii_ship` `tutrialMovePlanet`, 1.11.4) first runs
  `if itemCount>(167, 0): enableRoute(1)`, because the route would otherwise open only at 1.11.5,
  after the tutorial menu. Without the coordinates the menu lists only Wyterra, and B closes it cleanly.
- Logic: each landing needs `("all", "<Planet> Coordinates", "Story READY")`; the coordinates
  are progression items and the chief's five steps are gift checks. A vanilla playthrough takes 6 spheres
  instead of 2.
- The Krawlosphere has no coordinates item: its route opens in the 7.4.0 cutscene `crisisWiitera`, at the
  end of the story.

**What the player sees.** The chief talks and hands over whatever the check holds. Without the
coordinates the planet is missing from the ship's menu, so the story waits until they are found.
Holding them early does nothing until the story reaches the chief's step.

**When testing:** setting story 1.11.3 and reloading the ship skips the tips and the menu during the load
(start at 1.11.2 to see the tutorial). `sr.py watch --until menu` sees the planet menu
([menus.md](../game/menus.md), *Planet menu*).

## 2. Zone blockers (block an open load zone on purpose)
`tools/randomizer/zone_blockers.py`, option `zone_blockers` (off).

Four side doors and two new key items, each opening two
doors. Each door shuts only once its planet's story chapter is over, so the story never meets one:

| Door (stage, exit) | Key item | Shut while | Behind it (checks) |
|---|---|---|---|
| Glow Moss Cave (`DOL_NUMA` 1) | Doldogo Pass (row 153) | chapter > 2 | `DOL_DOUKUTU`, `DOL_TAKADAI` (13) |
| Doldogo chief's house (`DOL_TYAKURIKU`/`2` 2) | Doldogo Pass | chapter > 2 | `DOL_SONTYOU` (2) |
| Wiitera tavern (`WII_MURA`/`KOWARE`/`END` 4) | Village Pass (row 154) | chapter > 1 | `WII_SAKABA` (2) |
| Kamtoga's house (`KOG_TYAKURIKU` 2) | Village Pass | chapter > 3 | `KOG_KAMUTOGA` (6) |

**Why "after the chapter":** the game has almost no true side areas. Only the tavern has no story step at all; High Meadow,
the chief's house and Kamtoga's house (the Cosmokey, 3.4.2) are all story stops. Shut only afterwards, a door holds back
the return trips for Stone Markers, memo spots and deposits.

**Why rows 153-154:** the save holds exactly 178 inventory entries (`Profile_Create`: 178 records,
the next object right after; save `+0xAB8` + 12 x 178 ends where `+0x1314` begins), so no item row
can be added. Rows 153-154 (`TOOL_COSMOBILE_EXTEND_1/2`) are ones no script gives or
checks, and they already have Key Items menu slots 2 and 3 (`ItemTable +68`); their name strings
(471-472) are empty, as is every key item's description in the US game.

**How a door works** (stage files and `decoded/`):
- The game's blockers ([key-items.md](../game/key-items.md), *NPC blockers*): `playerEntered(n)` uses row n of the
  stage's `.STG` section 9 (zones), each naming a `.HIT` box; `movePlayer(n)` uses entrance row n
  (section 0, `ENT_xx` → `PL_xx`). `DOL_TYAKURIKU` zone 1 = `EV_02`, a box over the Forest Shortcut
  exit reaching ~50 units in front of it; Rallen goes to entrance 3 (`PL_04`), just outside it.
- Section 9 is the last part of every `.STG`, so a new zone is one 40-byte record (`u32 id, u32
  index, name[32]`) appended at the end, with the count bumped. Ours names the exit's own trigger
  box (`AREA_xx`). No `.HIT` edit.
- Push-back point: the entrance you arrive at coming back out of that door; it stands 20-30 units
  in front of these four doors, facing away. (Not so for the desert ruins: their arrival spots are
  inside the exit box, so a door there would need a new point.)
- Three events in the area's main script: `zbLock` (`chapter(0) > c and not itemCount>(pass, 0)`
  → `closeExit(n)`), `zbPush` (`playerEntered(zone)` and the same → `movePlayer(entrance)`,
  `bindTalkAuto(1 Jeena, talk)`, `repeatEvent()`), `zbOpen` (`chapter(0) > c and itemCount>(pass,
  0)` → `openExit(n)`). The closed exit keeps the area from loading (`closeExit` wins over `initialize`'s own
  `openExit`); the zone gives the push and the line. A pass that arrives mid-visit opens the door at once.
- Jeena's lines: four two-line partner talks no script uses (1262 cave, 1265 chief's house, 1271 tavern,
  1272 Kamtoga's house), cut to one line she says, text rewritten ([scripts.md](../game/scripts.md), *Spare partner
  talks*), for example "Hold it, hyper-boy! We can't go into the tavern without the Village Pass."

**Logic:** the passes join the item pool in place of two filler minerals; every location and
fossil pool behind a door needs its pass; story steps behind it don't (the story is there before
the door shuts), so the unchanged game stays beatable. IDs 1397751950-51.

**Room in the pool.** A pass takes the place of a single mineral, and only the deposits have one to spare (Stone Markers
hold weapons, gifts give no single mineral). With deposits off, `placed_items.py` keeps the option off in the fill.

## 3. Story exits that also wait for an item
`tools/randomizer/story_exits.py`, option `story_exit_items` (off by default). It needs checks that give placed items:
each Shard's own source is behind a gate.

The game's story gates close exits in the area's `initialize` (`dol_taizyu`: `closeExit(1..4)` by section,
with door gimmick states set to 36 when open). Making one also need an item means rewriting that
branch and adding a live event (`openExit` plus the gimmick states) for an
item that arrives mid-visit, since `initialize` is read once at load ([live-key-checks.md](../game/live-key-checks.md)). Every
area is hand-written differently, so each gate is its own small patch. The story waits on the item, so the logic rule is
"story step and item".

| Exit | Opens at | Needs | Door |
|---|---|---|---|
| `DOL_TAIZYU` 2 → `DOL_TAKI` | section 2.3 | Doldogo Shard (162) | gimmicks 2, 6 → 36 |
| `DOL_TAIZYU` 4 → `DOL_ISEKI` | after 2.5.3 | Kogoeria Shard (163) | gimmicks 0, 5, 4, 8 → 36 |
| `KOG_KUREBASU` 1 → `KOG_DOUKUTU` | 3.3.3 | Menahat Shard (164) | gimmick 1, a boulder: 35 shut, 36 open (gimmick 0 is a fossil, gimmick 2 the crevasse cover) |
| `KOG_ISEKIMAE` 1 → `KOG_HEKIGA` | section 3.8 when the area loads; the build's live event from 3.7.2 | Slayso Shard (165) | gimmick 0: 17 shut, 18 opening, 19 open; also opened mid-visit by `battleEnd` (3.7.1) |
| `BAH_KAZAN_A` 1 → `BAH_KAZAN_B` | 6.1.3 | Bahmud Shard (166) | none (lift platform); also opened by `bah_kazan_a_group_talk` (6.1.4) |

- Every door-opening command in the area script (in `initialize` and in `battleEnd`) is wrapped
  in `if itemCount>(Shard, 0)`, with the shut state in the `else`; `initialize` ends with "own it:
  `disableEvent(live)`, else `closeExit(n)`"; a new event `liveShardExitN` (`when itemCount>(Shard)
  and <the story condition> and not eventEnabled(initialize)`) opens exit and door mid-visit.
- At `KOG_ISEKIMAE` the talk that ends 3.7.2 waits until the door is open (state 19), so the door must be able to open before 3.8. The live event
  does that from 3.7.2 on, also for a player who comes back later with the Shard (`Gate.loaded`). It leaves a door alone that is
  already opening or open (`Gate.door`).
- Other scripts that open a gated exit get the same wrap (`Gate.also`): `bah_kazan_a_group_talk` runs `openExit(1)` when
  its 6.1.4 talk ends, which would let you into `BAH_KAZAN_B` without the Shard.
- The Shards are all named "Shard" in the game: they are renamed (string ids 480-484, entries 479-483 in
  `decoded/DB/strings/StringEngTable.txt`) and in the logic to "Doldogo Shard" and so on. The boss area's popup and the
  key-item tracker show these names (the tracker's names are its own text, `tracker.ITEMS`, not the string table).
- The item rows that can gate a door are few. Pedestal Data (176) is in the inventory and never checked or taken by a
  script. Geo (175) and Mystery Mineral (173) are only shown in dialogs, never added to the inventory.
- Logic: the exit's rule is "Story s and Shard"; the first story milestone after s needs the
  Shard too (the story crosses every one of these gates).
- With `gifts` off the fill keeps each Shard at its own gift.

**The ice cave's boulder** (`KOG_KUREBASU` 1, `show_boulder`). The door is gimmick 1 (`Kogo05_Door_01.txt`, model
`STG3_05_ROCK`, wall `GM_WALL_01`), but the original game never shows it: the model is off in both states and
`kog_kurebasu` always sets 36. With the option on, the model is drawn in the shut state and the gimmick is 35 until story
3.3.3 **and** the Shard (`Gate.by_story`). The model (a rough grey ball) comes out **black** as it is: its material waits
for a light the area doesn't have. So the light is switched off and it gets its own ice-blue colour
(`BOULDER_TINT`; channel control `0x702` → `0x700` in the `.brres` material, same file size). Gimmick 2 is the crevasse
cover (`Kogo05_Ice.txt`), which follows the story only, as in the original game. There is no opening animation or sound,
and with the option off the boulder is not shown.

**"You need it" message** (`need_message.py`): walk up to a gate whose story step is reached, without the Shard, and Jeena
says "We need the ... Shard to go this way." Once per approach, not in a fight, silent with the Shard owned. It uses the
words of five partner talks no script uses (869, 870, 1221, 1222, 1276). It doesn't say where the Shard is, there is no
"it's open now" message, and it is in English only.
- Where it is said: the exit's name-sign box at `KOG_KUREBASU` and `BAH_KAZAN_A` (a new event zone; at
  `KOG_KUREBASU` the box is reshaped to reach 40 in front of the boulder's wall, so the name sign shows a
  little earlier too). At the other three a door stops the player first, so an unused zone's box is moved in front of it
  (`Gate.front`): `EV_03` at the roots `GM_WALL_01` (415, -18), about 650 units before `EXIT_TAKI`; `EV_04`
  at the roots `GM_WALL_03` (44, -87); `EV_01` at the ruins door `GM_WALL_01` (7, 186).
- To keep a line from repeating when the bubble is closed without walking off, it checks `talkedTo`
  (`need_message.py`, Notes).
- Nor is it said while the partner sleeps (`awake`): a talk with a sleeping partner never starts and holds Rallen for good.
- To reuse it elsewhere: `add_zone` or `put_box`, `set_line` with a spare talk, `add_event`.

**"Not yet" message** (`need_message.STORY_TEXT`, talk 1323): at a gate whose story step isn't reached, with or without the
Shard, Jeena says "We can't go this way yet. Let's carry on with our mission first." Once per approach, not in a fight.
Once the story is there, the Shard line takes over, so only one of the two is ever said.
Only at `DOL_TAIZYU` 2 and 4 and `KOG_KUREBASU` 1 (`Gate.early`). Not at the other two (from the scripts and map data; not
verified in the game): at `KOG_ISEKIMAE` rocks in `KOG_SIREN_B` block the way until 3.7, then a fight starts on arrival and
its end opens the door, with a scene (talk 858) the line could talk over; at `BAH_KAZAN_A` the message box lies inside the
boss's own zone, first entered at 6.1.1. Story-locked exits without a Shard have no line.

## 4. Area locks: the game's own blockers
`tools/randomizer/area_locks.py`, option `area_locks` (off by default). Two areas are locked with the blockers the game
already has ([key-items.md](../game/key-items.md), *NPC blockers* and *Story-step area gates*), so the lock looks like the
game's. It needs gifts as checks, and deposits or random dig spots for room; `placed_items.py` turns it off otherwise.

| Lock | Blocker | Locks | ItemTable row (was) | Name string id (decoded entry) | Key item |
|---|---|---|---|---|---|
| B | `wii_mura_group_talk` `DoNotEnterHasi` (`WII_MURA` zone 1, stand point 3); the game uses it only at 8.6.3 | `WII_HASI` and most of Wiitera past the village | 55 (`DRUG_WASABI`) | 373 (372) | Bridge Pass |
| D | `WII_HUZITYAKU` (Valley of Mist) exit 1, made like a story exit (`story_exits.Gate`) | Master's Cave and its Lost Memos (rows 67-70, 161) | 56 (`DRUG_SYOUGA`) | 374 (373) | Cave Pass |

The item rows are cut consumables linked to `DrugTable` rows 5-7 (row +48): the link is cleared so the item menu doesn't
offer to use one up. +68 (Key Items menu picture, ToolTable row) is set too. That link belongs to rows 153-154, so without
`item_counts.py` the game counts a picked-up pass as row 153 or 154 and it opens nothing
([formats.md](../game/formats.md), *Save inventory*). The game's own menus list no key items
([menus.md](../game/menus.md)); the key-item tracker and the passes' item boxes show them (`tracker.box_pictures`).

**Lock B (bridge).**
- One event in `wii_mura_group_talk`, a copy of the game's own push-back (zone 1 → stand point 3), when the pass is missing
  and the game's own blocker on that zone isn't on. Exits are never closed, as with the game's own push-backs. All three
  Haven Village versions have the zone.
- Door: village gimmick 0 (`Wii03_BridgeDoor`: 17 shut with a wall, 18 the opening with its camera, 19 open).
  `initialize`'s 19 becomes 17 without the pass; `alShutB` (`wii_mura`) shuts it again when the story's own opening (talk
  108 at 1.4.13, talk 292 at 8.1.1) reaches 19, so the story still moves on; `alDoorB` plays 18 when the pass arrives,
  except in sections where the game keeps the door shut itself (1.2-1.4, 7.10, 8.0-8.1, section(14) 0.5).
- The shut gate is a wall (`HASI_DOOR_01`, about (403, 406) to (482, 354)) and zone 1 (`EV_02`) lies past it, turned like
  the gate, so the push-back would never fire. `EV_02` is moved to 22 in front of the gate (to 5 past it) in
  `STG1_03_MURA.HIT` (also `WII_MURAEND`) and `STG1_15_MURAKOWARE.HIT`; stand point 3 is 32 in front, outside it. The
  game's own user of zone 1 (`DoNotEnterHasi`, 8.6.3, gate open) then pushes back at the gate. Only the box's corners move
  (along the gate's normal); each face keeps its normal, which points into the box, so the near corners must stay in front
  and the far ones past (otherwise the box is inside out and nothing fires).
- So that the opening isn't replayed when the village loads with the pass held, the live event needs `alHeldB` off: an
  event that never fires (`not true()`), switched off only by `initialize`'s first lines when the pass isn't held. The game
  links only one entry per event ([scripts.md](../game/scripts.md), *One entry per event*), so `script_ops.py` shares such
  entries: a second `disableEvent` or `eventEnabled` entry for the same event never runs or holds from the first frame.
- With the pass held before 1.4.13, Jeena says the "not yet" line (talk 1323) at the gate (`alWaitB`).

**Lock D (Master's Cave).**
- `talkPartner02`'s `openExit(1)` needs the pass, `initialize` closes the exit without it, a live event opens it, and the
  `need_message` line is on zone 1 (`EV_02`, in front of the door, the story's own `opensesame` zone).
- Door: gimmick 0 (`Wii07_Door`, 17 shut, 18 opening, 19 open). `initialize`'s `setGimmickState(0, 19)` becomes 17 without
  the pass; at 1.7.11 `talkPartner02` shuts it again (17) in place of `openExit(1)`, after the story's opening; the live
  event plays 18 and opens the exit. The opening itself (1.7.10, `opensesame`) is left alone: the story waits for 19.

**Lines:** talks 672 and 769 (one line each, no script uses them), "We need the ... Pass to go this way."
The zone blockers, story exits and these locks each have talks of their own ([scripts.md](../game/scripts.md), *Spare
partner talks*).

**Logic:** the bridge needs the Bridge Pass, Master's Cave Story 1.8.0 and the Cave Pass; the first milestone after 1.5.0
(the story first crosses the bridge) and 1.8.0 needs that pass too. No shuffled deposit is reachable before the bridge
(Haven Village and the Excavation Site have none; the first are in `WII_SOUGEN`). Gifts and Lost Memo spots give places for
the Bridge Pass: before the bridge are the Cosmobile, two Rice Ball gifts, the first Stone Marker and two memo spots
(`WII_TYAKURIKU`, `WII_HAKKUTU`).

Lock B doesn't clash with the zone blockers: they use `WII_MURA` exit 4 (the tavern), not zone 1,
though both edit Haven Village's scripts (`wii_mura` and `wii_mura_group_talk`).

## The King Gate and other story items
- The game's King Gate (`SuperSpeCheck`, `WII_TIHOUMURA`, section 7.1) asks for five evolved properties, which follows the
  evolution shuffle. None of these options changes its script.
- Shards, Pedestal Data, Geo and Mystery Mineral gate nothing in the game. The logic still asks for the first two
  ([logic.md](logic.md), *Rules*).
- The Expansion Cubes and their live checks: [live-key-checks.md](../game/live-key-checks.md).
