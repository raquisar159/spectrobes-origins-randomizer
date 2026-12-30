# Randomizer logic

The rules of what needs what: regions, entrances, checks, the item pool, the fill, and how checks give their items.

Tools: randomizer/logic.py, randomizer/ids.py, randomizer/fill.py, randomizer/placed_items.py, randomizer/placed_memo_spots.py, randomizer/placed_deposits.py, randomizer/placed_gifts.py, randomizer/gift_lines.py, randomizer/spot_checks.py | See also: [archipelago.md](../archipelago/archipelago.md), [key-items.md](../game/key-items.md), [exits.md](../game/exits.md), [items.md](../game/items.md)

The logic is one table in Archipelago's (AP's) model, kept as plain Python data (dicts, lists, strings), so
our own fill and the Archipelago world ([archipelago-world.md](../archipelago/archipelago-world.md)) read the same thing. `logic_table.py`
holds the rules. `tools/randomizer/logic.py` feeds it from the game files every time, so a seed's shuffled tables
(fossils, evolutions) give that seed's logic.

## How to run
- `python tools/sr.py logic`: counts, then the two checks (below). Exit code 1 if one fails.
- `sr.py logic --region DOL_TAIZYU`: one region's entrances, locations and events with their rules.
- `sr.py logic --spheres`: the vanilla playthrough, sphere by sphere.
- `sr.py logic --on fossil_spots mineral_spots`: change which kinds are checks.
- `sr.py logic --json`: also write the table to `output/logic.json` (gitignored).
- In code: `logic.build(db, options)`, `logic.sweep(table, items)`, `logic.check(table)`, `logic.spheres(table)`.

## What is in the table
| Part | What | Where it comes from |
|---|---|---|
| Regions (94) | one per area; versions of one place share a region (`WII_TYAKURIKU2` → `WII_TYAKURIKU`, `WII_MURAKOWARE`/`WII_MURAEND` → `WII_MURA`, `WII_HAKKUTU2`, `DOL_TYAKURIKU2`); plus `Menu` (origin) and `Planetary Navigation` | `exits.all_stages()`; `EV_*`, `ANOTHER_WORLD`, `SPACE_SHIP`, `MEN_RIDE2` left out (story-only) |
| Entrances (211) | every load zone, named `REGION:EXIT_NAME`; each planet's ship → Planetary Navigation → each landing; one scripted way in (`SLA_TOWER_803` → `SLA_TOWER_TOP`, `moveScript(84)`) | `exits.py`; ship menu table ([area-warp.md](../game/area-warp.md)) |
| Locations | the checks, by kind (next table) | `items.py`, the dig tables (`sparkles.spots`) |
| Events | story milestones `Story a.b.c`, `<Planet> Coordinates` (with `coordinate_items` off; the Krawlosphere always), `Fossil pool N`, `Child: <property>`, `Child: flying`, `Child: flying Water`, `Evolved: <property>`, `Victory` | below |

Each location has `name`, `region`, `kind`, `item` (vanilla), `rule`, `shuffled` and `source`
(script and event, or stage and spot). Names come from the game's own names, so they stay the same
between builds, and each gets a stable ID (*Stable IDs* below).
What a person sees instead is in [names.md](names.md).

### Kinds of checks (options)
Each kind is its own option.

| Kind | Option | Default | Count | Rule |
|---|---|---|---|---|
| Stone Marker (monument) | `monuments` | on | 33 | Cosmokey; plus the property for the 19 behind a barrier, Riding for the 3 across a Light Bridge |
| Mineral deposit (`MIN_K`) | `deposits` | on | 100 | child of its property; Icicle Cavern's ten a *flying* Water child |
| Memo fossil spot (`KASEKI_M`) | `memo_spots` | on | 20 | child of its property, if any |
| Story and talk gift | `gifts` | on | 69 (+1 never) | its story step |
| Random fossil spot, first dig | `fossil_spots` | off | 128 | child of its property, if any |
| Random mineral spot, first dig | `mineral_spots` | off | 1701 | same |
| First awakening of a kind of child Spectrobe | `logbook_checks` (a number, 0-27) | 27 (0 = off) | 27 | story 1.4.13 and that species' fossil |

- A kind that is off keeps its vanilla items (AP: locked items), so the logic doesn't change. The
  two random-spot kinds are left out when off (they are pools, not locations), and so are the log book checks (no item of their own).
- **Log book checks:** the seed picks that many of the 27 kinds; [logbook.md](../game/logbook.md), *Log book checks*.
- **Random spots as checks:** the first dig at each spot gives the check, then the spot goes back to its pool
  ([fossils.md](fossils.md), *First digs as checks*). Option **`dig_spots_per_area`** (1-100, a slider in the window;
  default 100 = every spot): at most that many random spots per area are checks, both kinds together, picked by the seed
  (`logic.keep_some_spots`). It never moves an ID or a flag. 100 leaves the Great Desert its 160 mineral spots too; 99 is
  the most it can be cut to.
- **The Cosmobile** (the menu tool) is handed out twice. The first time (1.1.6, `logic.COSMOBILE`) is a check that still
  hands it over, with the placed item on top, since the Cosmo menu doesn't open without it
  ([key-items.md](../game/key-items.md), *The Cosmobile*). So "Cosmobile" is no pool item and has no ID; an Orange Mineral
  takes its place in the pool. The second (8.0.0) is never a check (kept vanilla). It comes after the goal, and the table's
  rule for it (`Story 1.0.0`) is too early.
- **The two Rice Ball gifts** are checks through `missables.rice_ball_checks`
  ([archipelago.md](../archipelago/archipelago.md), *Rice Ball checks*): the tutorial's (line 0 == 1.1.13) and the tavern's
  first talk (any chapter; done flag key 21).
- **Card codes are never checks:** the player types each 9-digit code in by hand at the Card Input Machine.
  The 21 Spectrobe codes also have no done flag.

### Item pool
The table's `pool` is the list of items a fill places: one per shuffled check, its vanilla item
(`None` = an empty slot: only the random dig spots and log book checks have them, and the fill leaves only dig spots
empty; such a spot gives its normal find. Elsewhere: *Empty slots*).
- Option **`card_code_items`** (on): the 14 card-code item rewards (5 Galaxy and 5 S weapons; Attack, Guard, Life,
  Super Mineral) join the pool, so any check can hold them; the codes still give them too. Each takes an empty slot
  first, else replaces an Orange or Pink Mineral (`MAKE_ROOM`, from the larger count), and a Lost Memo when neither is left
  (`logic_table.room`). With 222 checks and no empty slots (no log book checks), 14 of the pool's 92 Orange/Pink Minerals
  make room.
- Option **`battle_slots`** (off) adds four Battle Team Slots the same way, before the card-code items.
- Option **`search_slots`** (on) adds two Search Team Slots, between the two.
- **No room:** with gifts, deposits and both kinds of random dig spots off, only log book checks have room, one item each:
  4 for the battle slots, 2 for the search slots, 14 for the card-code items, 20 for all three. With fewer the option is
  switched off, with the reason in the window, the build's output and Archipelago (`item_doors.settle`, `NEW_ITEMS`).
- These items have stable IDs (`ids.py`). The 5 code-only Spectrobes are an evolution-shuffle option instead
  (`randomize.py --no-code-evolutions`, [evolution.md](evolution.md)). The fill (*Item fill*) places the pool.

### Empty slots
With the random dig spots as checks most of the pool is empty slots (1,840 of 2,079). An empty slot that needs an item gets
one from `logic_table.random_filler`: in an Archipelago seed every one, in our own fill those that end up at another kind of
check.
- **Mix** (`FILLER_MIX`): what the unchanged game's 1,543 random mineral spots outside the Great Desert give, "nothing" left out: Blue 22%, Green 14%,
  Yellow 13%, Orange 10%, Pink 4%, Red 2%, Purple 0.3%, Evolve 5%, Life, Attack and Guard 1%, Rice Balls 24%, Kyptos 4%.
  The same everywhere, not per planet: a fill can put any item anywhere.
- **Stacks** (`STACKS`): Blue, Green and Yellow Minerals and Rice Balls come as 1, 2, 3 or 5 (40, 25, 20 and 15 in 100), Mega Rice
  Balls as 1, 2 or 3 (60, 25 and 15). At a dig spot one is dug up, and the script adds the rest with no item box.
  The box names the item without a number.
- Orange and Pink Minerals are what makes room for card-code items and passes. The stacks have their own item names in `ids.json`.

### Progressive items
AP's "progressive" items: the pool holds N copies of one item, and the k-th copy found
gives the k-th item of its group in a fixed order, whichever check it came from. All three options are on by default.

| Option | Item | Copies | Order (ItemTable rows) |
|---|---|---|---|
| `progressive_coordinates` (needs `coordinate_items`) | Progressive Coordinates | 5 | Doldogo, Kogoeria, Menahat, Slayso, Bahmud (167-171) |
| `progressive_shards` | Progressive Shard | 5 | Doldogo, Kogoeria, Menahat, Slayso, Bahmud (162-166) |
| `progressive_cubes` | Progressive Expansion Cube | 4 | Cube 1-4 (155-158) |

- **Logic:** each location of a group's items gets the progressive name (`logic.progressive_name`);
  the table's `progressive` part lists each group's rows and names. Finding one (`logic.gain`) adds
  the next name of its group not yet held, so rules keep naming the items: "Kogoeria Coordinates"
  = holds 2 Progressive Coordinates, and "Kogoeria Shard" (the Shard story exits, `story_exits.py`)
  = 2 Progressive Shards. `fill.collect`, `spheres` and `check` all count copies this way, and a
  progressive item is progression if a rule names any of its group (the Coordinates, Shards
  and Cubes always; in Archipelago only the first Cube, the other three are useful). In an apworld this is
  `state.count("Progressive Coordinates") >= 2`.
- **Why it helps:** the story runs in a line, so a planet's coordinates are useless before its
  chapter. With progressive items, any coordinates found open the next planet.
- **In the game:** a check that holds one runs `placed_items.next_row_cmd`: "if itemCount==(row 1,
  0): addItem, startItemDialog of row 1, else if itemCount==(row 2, 0): ...", nothing once all are
  owned. Owning k copies always means owning rows 1-k, so the game's checks of one row keep working
  (the ship's route events, `coordinates.py`; the Shard gates' `itemCount>(163, 0)`). The item box
  names the row given ("Doldogo Shard" from any boss).
- At a gift, several copies in one event are one chain of ifs (`placed_gifts.next_rows_cmd`), so it doesn't
  matter whether the game counts the first copy before the second is tested; with all rows owned the last
  one's box still opens, since the story waits for a box.
- **Saves:** no new save data; a save holding rows out of order just gets the missing ones first.
- **IDs:** the progressive names have their own IDs in `ids.json`; the plain names keep theirs (option off).
- **Tracker:** counts "owned/total" per group ([menus.md](../game/menus.md), *Key-item tracker*).

## Rules
A rule is `None` (always), a name (has that item or event), or `("all", ...)` / `("any", ...)`.
Every name a rule uses must be an item some location gives or an event (`check` lists any that isn't).

`logic_table.LATER_RULES` lists rules that a seed's build file may lack. An Archipelago seed made without one still builds
(`placed_items.place_items` knows its table), but a rule can't mend its placement. The Tracker tab adds most of them to
an older build (`add_later_rules`).

- **Gates on load zones:** `GATES` in `logic_table.py`, from [key-items.md](../game/key-items.md) (*Story-step area gates*, Light
  Bridges, King Gate). Each says where the exit must lead, and the build stops if the game files
  disagree. The desert's ways to the ruin tops (`MEN_SABAKU` exits 8-13) are never open, so they're left out.
- **Properties:** `Child: Fire` holds with any fossil item whose child is Fire, or any random fossil
  pool (`Fossil pool N`, an event in every region that has such spots) that can give one.
  `Evolved: Fire` is the same with the evolved form, or always holds if a starting Spectrobe evolves into
  Fire. Both read the seed's `CreatureTable`, so the evolution shuffle is followed.
- **Dawn Bridge** (`BRIDGE`): the bridge inside `WII_HASI` is broken in sections 1.5 and 1.6 (`wii_hasi` event 0:
  gimmick 0, a wall at x 259-424) and repaired at 1.7.0, after Kotetsu's talk. Its 33 far spots (`KASEKI_04`, the memo
  spot, `MIN_46`-`76`), fossil pool 62 there and the exit to Sunny Grassland need `Story 1.7.0`; the Stone Marker is on
  the near side. The player always comes from the village side, also with shuffled doors.
- **Aurora Pass** (`ROCK`, from the game files; not verified in the game): a rock (gimmick 0, wall `GM_WALL_02`) shuts off
  the north of `KOG_SIREN_B` until a flying child digs it away at 3.6.5. Its 10 far spots (`KASEKI_02`, `MIN_02`, `03`,
  `22`-`28`: no way to them over the collision map while the wall stands) and the exit to Shining Plaza need `Story 3.7.0`;
  the other 20 spots don't. The treasures the script switches off before 3.7 (30-32) are the Dark Crystals `TY_01`-`03`,
  never checks.
- **Thunder Crag** (`STONE`): a gap in `DOL_NUMA` that a stone bridges only once a flying child has dug it loose at 2.4.5
  (wall `WALL_STONE`). Its 6 far spots (`KASEKI_01`, `MIN_36`-`40`: no way to them over the collision map while the wall
  stands) need `Story 2.4.5`; the other 37 spots, the memo spot, both fossil pools and the Stone Marker don't. Without the
  rule the only early flying child could lie behind the very dig that needs it. With early entry these spots wait anyway
  (`warp_layout.READY`). An older seed gets the rule in the Tracker tab ("stone" in `LATER_RULES`), but the rule can't mend
  its placement.
- **A flying child** (`FLYER`, from the game files): two story digs are high up and take only a child that flies,
  `DIGW_01` in `DOL_NUMA` (2.4.5) and in `KOG_SIREN_B` (3.6.5, the rock). `Story 2.4.5` needs `Child: flying`, and so does
  every later step. It holds with a fossil item of one of the seven flyers, or a fossil pool that has one. Flying is byte 7
  of the child's `CreatureTable` row ([evolution.md](evolution.md)), not the property Sky (Zappi and Zora walk); child rows
  are never shuffled. The game starts with Komainu, a walker. Of all 116 stage files only Dawn Bridge has another
  flyers-only spot, which its script always switches off; the mazes and holes need a walker.
  - With `gifts` and `memo_spots` both off, all fossils stay where the seed's shuffle put them, and some seeds put no flyer
    in the pools of Wiitera and Doldogo (61-64). Such a seed can't be finished with any placement; the build stops and says
    so (`placed_items.place_items`).
  - The Tracker tab doesn't add this rule to an older build, whose table doesn't say which species its pools hold.
- **Spots out of reach for a walking child** ("out of reach" in `LATER_RULES`; [fossils.md](fossils.md), *Spots out of reach*):
  - *Icicle Cavern's ten deposits* (`FAR_DEPOSITS`) need `Child: flying Water`: a fossil item of Ukabi, Shakin or Tamazoa,
    or a fossil pool that has one. The Stone Marker barrier there still takes any Water child.
  - *Fire Ruins B3's* `KASEKI_02`, `MIN_17` and `MIN_18` (`CLOSED_CAVE`) are no checks, so they never hold a shuffled item.
    Their IDs and names stay.
  - *Older seeds:* an Archipelago seed without the rule builds with the closed cave's spots as checks
    (`build_table`, `spot_rules`), as items may lie there. In an older build the Tracker tab says "needs a flying Water
    child" at the ten deposits, but counts them as reachable with any Water child, and shows the three spots as checks.
- **The Cosmokey before section 3.5 is over** (`MARKER_STEP`): at 3.5.0 the story waits until a Stone Marker is opened.
  Only the marker scripts move that step on (`turtrial_show`), so `Story 3.5.2`, the first step after it in the table, needs
  the Cosmokey. Glow Moss (`DOL_NUMA`) has a marker that asks for no child and no Riding Spectrobe, so one can always be
  opened. With the Cosmokey found early all markers within reach may be open by then, so the build makes A at an opened one
  count too (`livekeys.py`). Warping in right beside an opened marker at 3.5.0 moves the step on without pressing A (talk
  1317 starts by itself).
- **The full team for Kamtoga** (`TEAM_STEP`): at 3.4.0 he waits for a full search team, 3 children and 6 grown Spectrobes. Two starters are
  grown; the others are raised in the Incubator room, which stays shut without an Expansion Cube. So `Story 3.4.2`, the first step
  after it in the table, needs one Cube, and Pedestal Data as all evolving does (below).
  - *Without the rule* no Cube was in reach by then in 149 of 730 seeds with the default options, and in 243 of 577 with `story_exit_items`,
    `zone_blockers` and `area_locks`. Such a game can't be finished.
  - *Not in the rule:* the fossils and Evolve Minerals this takes, as dig spots keep giving both.
  - *Older seeds:* one from before the rule still builds ("full team" in `LATER_RULES`), but the rule can't mend its placement. The Tracker
    tab adds the rule to an older build.
- **King Gate:** `Story 7.2.0` needs `Evolved:` of all five properties.
- **The Cosmo Axe before the `KOG_SHIELD` fight** (`need_story_items`): the door to the fight (`AXE_DOOR`) needs it, so the
  fight, its own gift and every later step do too. By the game's own tip any axe breaks a guard, which is what this enemy
  needs, so a player with another axe may go in earlier than a fill or Archipelago says.
  - *The Tracker tab takes any axe there* (`any_axe`). Only its own copy of the table changes, so it works for older seeds
    too. The fill's table asks for the Cosmo Axe: with eight axes there, all eight would be progression in Archipelago.
  - *Where:* 3.2.0 is reached in the ice cave (`KOG_DOUKUTU`). Its lower level leads only to the fight; the exits to
    `KOG_KUREBASU` and `KOG_SIREN_A` are on the upper level, entered after it (walkthrough, exit heights 45 / 323; not
    verified in the game). In `GATES` the first needs `Story 3.2.0`, the other two `Story 3.2.3` (the fight won).
  - *The rule is on the door, not on step 3.2.0:* the ice cave's own checks come before the fight, also when shuffled load
    zones lead there.
  - *Only while `gifts` is on:* off, the fight gives the Cosmo Axe itself, so no axe is asked for. The unchanged game gives
    it there too, so `spheres()` starts with it (`vanilla_start`).
  - Logic only: the game doesn't stop a player who goes in without an axe.
- **What the story uses** (`need_story_items`), so these are progression:
  - *Pedestal Data* to evolve: every `Evolved:` rule needs it, unless a starting Spectrobe already is one. In the ship's talk
    the partner builds the evolving pedestal from it.
  - *One Expansion Cube* for the King Gate (`Story 7.2.0`): room in the Incubator to raise the five evolved ones. The full team
    (above) already needs it at 3.4.2.
  - *All five Shards and the Cosmo Shield* for `Story 7.3.17`, so for the last boss. The Shards go on their places in
    `WII_KYOKUGEN`.
  - Logic only: no script checks any of them, so the game lets a player go on without, but for the first Cube (*The full team*). In `main.dol` no call was found that
    asks for row 176; evolving without the Pedestal Data is not verified in the game.
- **Planets:** with `coordinate_items` (on by default; `coordinates.py`, [progress-blockers.md](progress-blockers.md) section 1)
  each of the five landings needs `("all", "<Planet> Coordinates", "Story READY")` (READY = the
  step after the chapter's last ship scene, a milestone in `READY_REGIONS`); the coordinates are
  progression items and the chief's five steps are gift locations
  (`WII_SONTYOU <Planet> Coordinates (<event>)`). Off: the coordinates are events at the chief's
  steps, as in the game. The Krawlosphere is always such an event (7.4.0).
- **Story exits with a Shard** (option `story_exit_items`, off; logic in `item_doors.py`, doors in `story_exits.py`): five
  `GATES` also need a Shard: `("all", "Story s", "<Planet> Shard")`, and the first milestone after
  *s* needs it too, so every later step does. With it on the vanilla playthrough can't finish (each
  Shard's own source is behind a gate), so `logic.py --on story_exit_items` reports "goal NOT
  reached" for vanilla items; the fill still finds a placement. Gates and doors:
  [progress-blockers.md](progress-blockers.md), section 3. The five Shards are named by planet ("Doldogo Shard") in
  every table; their locations keep the game's name ("DOL_BOSS Shard (getKaioPart)", same IDs).
- **Side doors with a pass** (option `zone_blockers`, off; logic in `item_doors.py`, doors in `zone_blockers.py`):
  two new key items, the **Doldogo Pass** and **Village Pass** (item rows 153-154), join the pool in place of two filler
  minerals (empty slots first, like the card-code items; the build stops if there is no room). Every location and fossil
  pool in a region reachable only through one of four doors needs its pass: `DOL_DOUKUTU`, `DOL_TAKADAI`, `DOL_SONTYOU`
  (Doldogo Pass), `WII_SAKABA`, `KOG_KAMUTOGA` (Village Pass). Story milestones there don't: the doors shut only after
  their planet's chapter. The unchanged game has no doors, so `spheres()` starts with both passes (`vanilla_start`;
  `fill.placed` clears it), and `check()` counts pool items as items. With `deposits` off, `item_doors.settle` turns it off
  (without them the pool has too few minerals to make room for the passes). Doors: [progress-blockers.md](progress-blockers.md), section 2.
- **Area locks** (option `area_locks`, off; `area_locks.py`): two new key items, the **Bridge Pass** and **Cave Pass**
  (item rows 55-56), join the pool as the zone-blocker passes do (and `vanilla_start` with them). Entrances: `WII_MURA`
  exit 2 needs the Bridge Pass, `WII_HUZITYAKU` exit 1 the Cave Pass (with their story step). The story needs both, so the
  first milestone after 1.5.0 and 1.8.0 needs its pass (`item_doors.area_needs`). The bridge also needs story 1.4.13, with
  or without the option: the game keeps its gate shut in 1.2-1.4 (`GATES`).
  Needs `gifts`: without them none to 4 checks come before the bridge.
  Needs `deposits` or random dig spots, for room in the pool. Else `item_doors.settle` turns it off.
- **Battle team slots** (option `battle_slots`, off; `team_slots.py`): battle slots 3-6 are shut, and each of the four
  **Battle Team Slot** items (one row, 54, counted) opens the next. The rules name the copies "Battle Team Slot 1" to "4";
  `Story 7.2.0` (King Gate) needs the third. The first three are *needed*, the fourth *useful* (`COPIES_NEEDED`). Design and
  lock: [team-slots-lock.md](team-slots-lock.md).
- **Search Team Slots** (option `search_slots`, on): two copies of one row (58), both *useful*; no rule names them
  ([team-slots.md](team-slots.md)).

### Story milestones
Story line 0 is a chain of events `Story a.b.c`: each needs the one before it and is reached in
one region. `MILESTONES` holds the steps the gates need, placed in the gate's own area (so a gate
never waits on a place behind itself), plus each planet's arrival and the chief's coordinate steps.
Dig spots that are only on in a version of the area the story opens later need that step (1.4.9 and 1.4.13,
`LATE_VERSIONS`; [fossils.md](fossils.md), *Switched-off spots*).
Every gift at `story(0) == s` adds a milestone at *s* in its own area (generated). A rule "story at
least *s*" needs the first milestone at or after *s*: a bit strict, never too loose.
The steps are approximate (from [key-items.md](../game/key-items.md)): where a step is reached is the area of the gate or
gift that needs it; `GIFT_STEPS` gives steps `items.py` can't see (ship talks, the blacksmith on
story line 13, Neal); talk gifts with no step need their planet's arrival. The Cosmo Shield also asks for the three species
the blacksmith wants to see (`GIFT_SPECIES`).
The two Expansion Cube digs need no rule of their own: getting into `BAH_KAZAN_B` (6.1.3) or
`WII_SANDO` (7.2.0) is enough, and the first area's fire barrier hides only its Stone Marker.

## The checks
`check(table)` (and `sr.py logic`): with every item every region and location is reachable, the
goal (`Victory` in `KB_BOSS`, after `Story 7.8.3`) is reached, every rule name exists and every
name is unique. `spheres(table)` plays the unchanged game: each sphere collects the vanilla items
of everything reachable. With the default options that takes 6 spheres; with `coordinate_items`
off 2 (the Riding Spectrobe from Menahat opens the Ancient Village side). Taking away the Cosmokey loses
the 33 Stone Markers and everything after step 3.5.0, and taking away Riding loses the ending.

## Stable IDs
Archipelago's server and client speak only in numbers (`item_name_to_id`, `location_name_to_id`),
so a number must mean the same thing in every later version. `tools/randomizer/ids.py` keeps them
in the committed `tools/randomizer/ids.json`, one name per line.
- **Who gets one:** every location of every kind with every option on (2,085 location IDs, the 1,832 random
  spots and 27 log book checks too, so an option never shifts anything), plus the `PATCH_FIRST` gifts; every item those
  give, every item of the `pool` (the 14 card-code items, *Item pool*), and every plain fossil a
  seed's fossil shuffle can put at a dig spot (`ids.seed_fossils`: 8 the unchanged game never digs up). Not events, not the
  second Cosmobile handover, not the item "Cosmobile".
- **Numbers:** items from `0x53500001`, locations from `0x53510001`, in file order. A new name gets
  the next number at the end; a name that leaves the table keeps its number ("retired"). Numbers run without gaps, and a
  number in the file never changes.
- **Items are names, not game rows:** a cleaned fossil shares its ItemTable row with the plain one,
  and `5 x Purple Mineral` is one command run five times, so rows can't be IDs.
- **Run:** `sr.py ids` (counts and problems), `sr.py ids --update` after the table gains names
  (then commit `ids.json`), `sr.py ids --find WORD`.

## Item fill
`tools/randomizer/fill.py` is AP's assumed fill ([archipelago.md](../archipelago/archipelago.md), *How items get
placed*) on this table, built from the seed's own tables (its fossil and evolution shuffle).
- **Run:** `sr.py fill --seed N` (left out: `randomize.py`'s last seed). Writes
  `output/fill-spoiler.txt` (the progression items found in each sphere, then every location's
  item; `*` = locked) and `output/fill.json` (every location and its item, by name and stable ID:
  what a patch step or the apworld reads). `--key-items-anywhere`: key items at any check. `--key-items-at-gifts`: both key
  item options off, so the Cosmokey, Riding Spectrobe and planet coordinates (`fill.KEY_ITEMS`: `Progressive Coordinates`,
  or each planet's own with `progressive_coordinates` off) go only to story gifts and Stone Markers. `--on`/`--off` as
  `logic.py`.
- **How:** progression = every pool item a rule names (Cosmokey, Riding Spectrobe, the fossils, the story's items);
  each goes, in random order, to a free check reachable when holding every progression item not yet
  placed (and the vanilla items of locked locations); then filler fills the rest. Each result is
  played through (`fill.playthrough`): the goal and every location must be reached (accessibility
  "full"), else it is thrown away. Same seed and options = same placement.
- **Retries:** a dead end tries again with a derived stream (`SEED-fill-1`, `-2`, ... up to 20),
  then stops with `FillError` listing each attempt.
- **In the build:** `randomize.py` runs the fill for kinds that have a patch (next section);
  `sr.py fill` on its own fills every kind as a plan. Both fill options are build options:
  `--no-card-code-items` leaves the 14 code items out of the pool (the checks keep
  their Orange/Pink Minerals), `--no-key-items-anywhere` keeps the key items at story gifts and
  Stone Markers.
- **Key items in important places** (`key_items_important`, on by default): for the items in `logic_table.WAY_ITEMS`,
  everything that opens the way but the fossils (Cosmokey, Riding Spectrobe, coordinates, Shards, passes,
  Cosmo Axe and Shield, Pedestal Data, Expansion Cubes, Battle Team Slots). They go only to the 33 Stone Markers and the 31
  gifts in `IMPORTANT_GIFTS`: 19 that give a key item in the unchanged game, 5 tools or weapons, 7 story fossils. Not the 31
  Lost Memo and 7 small mineral and Rice Ball gifts.
  - Only one of it and `key_items_anywhere` can be on (`options.ONE_OF`; it wins, `item_doors.settle`). With both off, key
    items go to story gifts and Stone Markers.
  - It needs gifts as checks: every Stone Marker needs the Cosmokey, so the first key items need a gift.
  - With fewer gifts in the list, seeds with all locked doors often can't be filled.
- **Left out:** AP's swap step on a dead end (the retry is enough), progression balancing,
  and a "useful" tier (it would only change labels).
- **Seeds are short:** most gates are story steps and the random fossil pools give every property, so
  few items gate anything. Typically 4-7 spheres with the default options, 2-4 with
  `coordinate_items` off, 5-10 with `story_exit_items` on too.

## Checks give their placed items
`tools/randomizer/placed_items.py`, run by every build (`randomize.py`): it builds the table from
the seed's own tables, fills it (`fill.fill`, the build's seed) and patches each check of a kind in
`PATCHED` to give its placed item. A kind with no patch would be filled as off (vanilla, locked; there is none), so
the build's seed is beatable as the game really plays. The build's spoiler gets a *placed items*
part (each patched check: old item -> new, the commands) and the fill's spheres, and
`output/randomizer/fill.json` the placements by stable ID. Options `monuments`, `deposits`, `memo_spots`, `gifts`,
`fossil_spots` and `mineral_spots` all off: no fill at all.

| Kind | Patch |
|---|---|
| Stone Marker (33) | `GetItemInfo` (runs when the marker opens): its `addItem(weapon)`, `startItemDialog(weapon)` become the placed item's commands and box. `changedMonument` (runs once per area load) becomes `if keyEnabled(56-88): setGimmickState(g, 181)` (used: talk only) `else` its old commands, so a marker can't be opened again for a second copy |
| Mineral deposit (100) | `placed_deposits.py`. A mineral, fossil, Rice Ball or Kyptos is buried there: the spot (`STAGE_*.STG` section 3) points at the TreasureTable row that always holds it, so it digs up as usual, no item box. Anything else: the spot holds a Rock Block (row 7), and the area script's `get_mm01`-`10` (`when treasureDug(n)`) takes it back, gives the item and shows its box. The event's own `enableKey(158-257)` stays. Once only by the game's own `initialize` (`if keyEnabled(key): disableTreasure(n)`) |
| Random fossil / mineral spot, first dig (1,832) | `spot_checks.py`: until the spot's flag is set, it holds the placed item (minerals, fossils, food: no box) or a Rock Block that isn't added; an event in the area's script sets the flag and gives any other item with its box ([fossils.md](fossils.md), *First digs as checks*) |
| Log book check (0-27) | `placed_logbook.py`: one event per kind in `sys_ship`, once its log book bit is set ([logbook.md](../game/logbook.md)) |
| Script gift (67) and Cube dig (2) | `placed_gifts.py`, *Script gifts* below |
| Lost Memo spot (20) | as at a deposit: a mineral, fossil or food item is buried there; anything else is a Rock Block that an event on `treasureDug` swaps for the item and its box; its own sparkle until the first dig; later digs by option `memo_spots_after` ([fossils.md](fossils.md), *Lost Memo spots as checks*) |

The game's own "used" check of a Stone Marker in `initialize` (`itemCount>(weapon, 0)` → 181) never sticks, not even
unmodified, so every marker opens again on each area load ([archipelago.md](../archipelago/archipelago.md), *Flags of our
own*). Asking the key in `initialize` doesn't stick either, which is why the check sits in `changedMonument`. Edits to a
patched file while Dolphin runs are read on the next area load if the size stays the same; a smaller file gives "The disc
could not be read".

**Deposits, what to know:**
- **Box only for important items** (random dig spots too): weapons, key items, Shards and cleaned fossils get the item box;
  minerals, fossils and food look and dig like any other (also *Items without a box*).
- **Which row holds what:** TreasureTable rows 10-60 hold one item each (fossils 10-38, minerals
  39-50). The fossil shuffle also changes the fixed fossil spots' rows, so a few species can end up in none;
  those go into one of the nine fossil rows no spot uses (`SPARE_ROWS`).
- **Why row 7, a Rock Block, and not the empty row 9:** the game makes no sparkle for contents without an item, and treats
  digging row 9 as a gimmick action instead of a normal dig (read from code at `0x800BAE74`, `0x8035BB18`): no sparkle,
  one dig at a time, the "things dug" counter (save `+0x12B`) doesn't go up.
  A Rock Block (item 172) is a normal find, and the only one that shows no pickup notice
  (`0x801E8264` skips it). The script's `removeItem(172)` takes it back. The one script that
  reacts to getting one is in the Excavation Site, which has no deposits.
  With gifts on, `WII_SANDO` has one too (`takeRockBlock`, for its Cube dig): after a boxed deposit there both
  take the block. That is harmless: a take only subtracts if there is enough (`0x80133FAC`; read, not verified in the game).
- **Its look:** the game's rainbow key-item cube instead of the rock cube a buried fossil has. Weapons show their own model,
  Lost Memos a floppy disk and cleaned fossils the rock cube, and these rise like a fossil
  ([fossils.md](fossils.md), *What a dug-up item looks like*).
- **A story Rock Block is lost by digging a deposit,** and that is harmless. You can carry only one, so the dig adds nothing
  and `removeItem` takes the player's own. The story gives one at 1.3.2 and the chief takes it at 1.3.5, but his script
  (`wii_sontyou_group_talk`) never checks for it: the Torgapod and the next step come anyway.
- The mineral rows 42/43/45 stay, since a plain spot in `DOL_TAKADAI` uses row 45.
- A deposit already dug in an old save gives nothing (its key is set, so it never shows).
- `randomize.py --deposit-test` puts a mineral, a fossil, two Progressive Shards and a weapon at Sunny
  Grassland `MIN_K_01`-`05` (dig with a Sky Child): a sure way to have one
  of each kind close together. The spoiler's *placed items* part shows them; its *Every location* doesn't.

**Two progressive items dug at the same moment.** The game works out all conditions, then runs every event of a frame,
and only then works off what they queued ([scripts.md](../game/scripts.md), *Order of events and commands*). So two events
would both see Shard 162 missing and give it twice.
- The progressive deposits of one area wait for each other (`placed_deposits.one_at_a_time`; random dig spots and Expansion
  Cube digs of the same area wait in the same line, `take_turns`), and `2 x Progressive ...` in one check is one command
  that gives two different rows (`next_row_cmd`).
- **The same fault once more, in the very same frame** (two spots dug in one frame, or two log book awakenings that count as
  the Lab closes): waiting for the other to start isn't enough, so of the events ready in one frame only the first in the
  script starts (`one_at_a_time`).

**How an item is given** (`Recipes`; any script command can give any of these):
- An item, a weapon, a plain fossil, a Lost Memo, a key item: `addItem(row)` (ItemTable row), box
  `startItemDialog(row)`. `N x Item` = `addItem` N times (as the game does).
- A cleaned fossil: `addCleanStone(fossil row, n)` with its box item (rows 146-151, "Zen Fossil"
  and so on); the game shows the box first and gives on `itemDialogClosed`, a marker does both at once.
- One name can be several rows (4 Expansion Cubes 155-158, 5 Shards 162-166): each placement of
  the name copies the commands of one vanilla check of that name, in table order, so every row is
  still given once. Names no check gives (card-code rewards, dig items) are looked up in ItemTable.

### Items without a box
(`logic.shows_box`, `logic.always_card`, `Recipes.take`, `ap_seed.TheirItem`.)

**At gifts and Stone Markers every item has its box**, the lowest tier, another player's filler and traps too. A trap's has the
ring of balls and its name ("Rallen's Ambush Trap"). Expansion Cubes 3 and 4 are dug up, so they follow the rule for dig spots.

At dig spots, deposits and the log book there is no "Obtained:" box for:
- the **lowest tier** (`LOWEST_TIER`: the seven plain minerals, Lost Memos, Kyptos), also in a seed
  without Archipelago;
- another player's item that Archipelago calls filler, of any game, and **every trap**, ours or theirs. The build file says
  each item's tier; in a file without tiers our game's items and traps go by name and another game's items keep their box.

The item is given and the check sent as usual. What to know:
- **Nothing waits for such a box.** Only story gifts wait for one (*Script gifts*, *The wait*); Stone Markers, dig spots and
  the log book don't.
- **The lessons' own boxes stay:** the chief's fossil and the Blue, Orange and Evolve Mineral of the lessons are the script's
  own gift, on top of the placed item's box. The same item placed there shares its box. Neal's later Purple Minerals on
  Doldogo keep theirs.
- **Checks that are off** are as in the game, box included.
- **At a dig spot** such an item is still a Rock Block that the script swaps (a Lost Memo, an Archipelago Item), so it rises
  as its own model. The sparkle doesn't go by the box either, but by the tier ([fossils.md](fossils.md)).
- Of ten deposits dug with one swing, one find is often left behind. The original game does this too, and the find isn't
  lost ([fossils.md](fossils.md), *Many spots dug at once*).

### Script gifts
(`placed_gifts.py`, `itemboxes.py`.)
- **One event, several checks** (Krux's Lost Memos 1-4 and disk): all placed items are given, then
  one box per different item. The game alone shows only the last: `Script_DoItemBox` (`0x8014A258`) opens
  each box without waiting for the one before (no original script opens two at once: this gift
  gives Lost Memos under one box). With `itemboxes.py` a box that can't open yet goes on a waiting list and
  opens once the one before it is closed. The script itself must not wait: an area's loading screen lasts
  until its script has nothing left to do (`0x8018C280`), and a box only opens after loading (a waiting script freezes).
  Boxes of one event can come in another order than its gives.
- **The wait:** an event that waited for `itemDialogClosed(old item)` waits for the last new box. For
  a progressive item the row is only known in play, so the wait names each row it can have ended on.
  Talk gifts with no other condition also ask that their own talk was heard and the next one wasn't,
  so another box in the same area can't set them off.
- **Shown first, given after the box** (cleaned fossils, coordinates): given with the box; the later
  event keeps only its story step.
- **Tutorial gifts:** the chief's fossil, the Blue Mineral (1.6.7), the Orange Mineral (1.9.4) and the Evolve Mineral
  (1.10.1) are still given by the script, which needs them right after; the placed item comes on top. The table
  names the chief's fossil as the fossil shuffle left it.
- **First Cosmobile** (1.1.6): the scene and the Cosmobile come as in the game, then the placed item and its box. Only the
  story step waits for the box, since the next step (1.1.7) opens a tutorial.
- **Riding Spectrobe** has no box in the game: the placed item gets one (its name and picture: [fossils.md](fossils.md),
  *Item box picture*), and the story step waits for it.
- **Gifts you can get again:** Neal's Doldogo minerals (key 89) and the tavern's Rice Balls (key 21)
  give the placed item once, then the game's own. The tavern keeper offers the Rice Balls after you leave and come back.
  Neal gives once per visit: his own minerals come back after the area reloads.
- **Expansion Cubes** are four checks. Cubes 1 and 2: where the game announces them (`wii_mura` 1.6.6,
  the chief at 3.14.2), not on the ship, where the give has no box and a talk starts at once. Cubes 3
  and 4: the dig gives the item by script (keys 22 and 23); the ship talk that
  installed the Cube never starts. The ship's own four gives are taken out. The two spots hold a Rock
  Block, which the script takes back (`takeRockBlock`; its model shows on the ground after the dig): a spot whose contents
  row has item 0 gets no record (`0x800BAE74`), so no sparkle and no dig (read from the code).

### Gift lines
(`gift_lines.py`.) What the givers say doesn't name the original item. 84 talk lines (`gift_lines.LINES`, by talk and line
number) are rewritten in `StringEngTable` when the gifts are shuffled; no other talk uses their strings.
- **19 name the placed item**, at or near the hand-over. **64 are neutral**: follow-up talks, and scenes that
  give several items (the villagers' two Lost Memos each).
- **Progressive items** go by their group ("a Shard", "a set of planet coordinates", "an Expansion Cube"):
  the copy is only known in play, and its item box shows it.
- **Fit:** the game doesn't wrap text; the lines are wrapped to 4 rows of 30 characters.
- **Unchanged because still true:** the Blue, Orange and Evolve Mineral lines (tutorial gifts, still given). The talks of
  Cubes 3 and 4 never start.
- **Kotetsu's talk 128 ends early** (`gift_lines.CUTS`): lines 5-16 go on about the Cube in the Incubator, so after line 4
  comes the last line, Jeena's call back to the ship. The talk's sixth `TalkContentsTable` row becomes a copy of its last
  one and `TalkTable` counts 6 lines.
- **Talk 1241** line 5 ("Please take {i} with you.") has its speech box when the talk starts at 5.7.3, where
  `sla_f002_group_talk` moves the speaker (partner 10) into place; a story set straight to 5.7.6 shows none.
- **Still shows the Cube:** the ship scene's animation while Jeena names the placed item.
- **Still name the original item:** Radese's later Shard scenes, the glowing fossils in the vision scenes, tutorials,
  and hints by other villagers.

## Shuffled load zones
Option `warp_shuffle`, off ([warp-shuffle.md](warp-shuffle.md)). `warp_layout.apply_logic` changes only `to` and `rule` of
the entrances that move (names stay, so IDs do too). The story chain gets more steps (`STEP_FROM`) and an event
`Visit a.b.c` for every scene in an area that moves, which the next milestone needs; so the fill can't put an item the
story needs behind that scene. `build()` refuses it together with `story_exit_items`, `zone_blockers` or `area_locks`.

## Limits
- **Steps not verified in the game:** most milestone areas and the `GIFT_STEPS` steps.
- **Exits that close again:** `KOG_TYAKURIKU` exit 1 (closed again at 3.4-3.5), `MEN_MURA` exit 1
  (the big fish), `MEN_SABAKU` exit 14 (open only 4.15.0-4.15.3), `WII_SONTYOU` at 7.10. AP's rule
  is that nothing can go out of logic; the table uses the step where each first opens.
- **Soft logic** (AP allows it): fights need no levels or minerals (only 3.2.0 the Cosmo Axe), and evolving needs only the
  line.
