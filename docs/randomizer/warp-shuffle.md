# Warp shuffle

With this option, load zones lead to other areas. This page gives its rules and limits.

Tools: randomizer/warp_shuffle.py, randomizer/warp_layout.py | See also: [archipelago-warp-shuffle.md](../archipelago/archipelago-warp-shuffle.md), [exits.md](../game/exits.md), [logic.md](logic.md), [progress-blockers.md](progress-blockers.md)

## What it does
Option `warp_shuffle` (off by default) has three values: `off`, `within_planet` (areas trade doors on their own
planet) or `across_planets` (an area can also lie behind another planet's door). `warp_shuffle.py SEED`
prints a seed's doors; a build lists them in the spoiler log.

- 36 doors take part (`DOORS`): the ways from each landing area into its planet.
- An area is entered at its usual entrance. Its way back leads to the door you came through.
- Every area can be reached, and in time for the story: each layout is checked against `SCENES`.
- Over 20 seeds about 14 doors change within planets and 16 across, 3 of those to another planet
  (`--measure`). More isn't possible without letting the player into areas early (below). Wiitera's first doors never
  change (chapter 1 is a straight line), and Bahmud's only change across planets.

## How much it changes
Over 200 seeds per mode, without early entry; every layout was different.

| | `within_planet` | `across_planets` |
|---|---|---|
| Doors that change (of 36) | 7 to 18, about 14 | 10 to 21, about 16 |
| of those, to another planet | none | about 3 |
| Doors that never changed | 17: all of Wiitera and Bahmud, Forest Shortcut 1, Glow Moss Cave 1, Pit of Ruin 1, Dyrus' Camp 1, Great Desert 7 | 5: Dawn Bridge 1, Sunny Grassland 1, Valley of Mist 1, Forest Shortcut 1, Glow Moss Cave 1 |

Most trades stay in three groups: Tree of Life's doors, Kamtoga's Camp's doors and the six desert ruins. Across planets the
Light Bridge (Sunny Grassland 2) changes in 92% of seeds. Under these rules at most 18 doors (within) or 22
(across) can ever change.

## An area's story step travels with it
Each area has the step at which the unchanged game first lets you in (`ENTER`). Whichever door leads
there stays shut until that step; then it opens, also while you stand in front of it, and before it your
partner says "We can't go this way yet". So no area is entered earlier than in the game. Why: some scripts
move the story on or start a boss fight whenever you are there, and entering early can jam the story.
*Early entry*, below, drops this rule.

Doors the story opens one after another (`EARLY`: Tree of Life 1-4, Kamtoga's Camp 1, Shining Plaza 1,
Inferno Heights 1, Fire Ruins 1F 1, Great Desert 1-6) don't wait for their own step, only for the area
behind them. The other story doors open as in the game, whatever is behind them.

- **Tree of Life's roots** (positions from `GM_WALL_01`-`03` in its `.HIT`): the first ones (gimmicks 2, 6) stand
  before exits 2 **and** 3, the second (3, 7) only before exit 3, the third (0, 5, 4, 8) before exit 4. Opening exit 3
  opens the first roots too. The other `EARLY` doors have no second barrier on the way (scripts and walls read).
- The roots block from the front only. With the rule above nobody can stand behind shut roots: the way in there
  is a door that has already opened them.
- The partner's line at exits 2 and 4 is also said in front of the roots (`ROOTS_LINE`). Exit 3 has no line while
  the second roots are shut: no unused event box is left there; the roots are the only sign.
- The story talks at Tree of Life steps 2.3.0 and 2.4.0 start in a box by exit 2's roots in the game, which the way to
  the next area may miss. With the shuffle on they start anywhere in the area (`TALKS_ANYWHERE`), on foot and out of a
  fight, and don't move Rallen to the roots first.
- **Inferno Heights' door** (gimmick 0: 17 shut, 18 opening, 19 open) is opened by the story at 6.0.6. If the area
  behind it has to wait longer, it is shut again until then (`SHUT_AGAIN`), with the partner's line in front of it.
- A Great Desert door that waits can look open (the game's script lights its plate from its usual step on); you only
  stand on the plate and hear the line.
- A desert ruin's door keeps its puzzle: in that puzzle's section (`OWN_PUZZLE`) it is shut until solved.
- `TRIGGERS`: doors where walking through moves the story on (`atExit`). It still works, wherever the door leads.
- Kamtoga's Camp exit 1 is shut again by the game in sections 3.4 and 3.5 (`RECLOSED`); with the shuffle on it stays open.
  This and the desert doors are the only barriers that shut again after an area can first be entered.
- Ice Cavern has two levels: exit 3 (and 2) is on the upper one, entered from Glacier Valley from 3.3.3 on.

## Early entry
Two options that only count with `warp_shuffle` on, both off by default. An area can then be entered before the story gets
there, so far more doors can change. The story itself keeps its order. Enemies there can be much stronger than usual
(level 17 in Green Ruins B1, level 27 in Ice Ruins B2 at story 2.1.0).

| Option | The way to the story's next scene |
|---|---|
| `early_entry_one_chapter` | leads through no area more than one chapter ahead of that scene (side trips can be further) |
| `early_entry_no_limit` | can lead through any area |

Only one can be on. With both, one chapter stays and the build, the window or Archipelago says so. The window shows them
once the shuffle is on.

*Average doors changed of 36, over 20 seeds (`--measure`); in brackets, how many lead to another planet:*

| | Without | One chapter | No limit |
|---|---|---|---|
| `within_planet` | 14.4 | 21.4 | 22.2 |
| `across_planets` | 16.4 (3.4) | 29.9 (17.1) | 32.5 (22.6) |

What the build does so that an early visit can't break anything:
- **Two areas keep their step** (`KEEP_STEP`): Master's Cave (1.8.0) and the Awakening Pool (7.2.0; more in *The Awakening Pool*). Each door also keeps its own step.
- **Ways into the story's places stay shut** until their step, with the partner's line (`INNER`): the six ruins' rooftops, the
  boss rooms behind Green Ruins B1, Ice Ruins B2 and Fire Ruins B3, and the shield room behind Ice Cavern.
- **Events that would move the story also ask for their step** (`GUARDS`, `GUARDED_IF`): the Great Desert's Shard room and vortex, the
  rooftop switches, and the first step of the puzzles in Green Ruins B1 and Ice Ruins B2. These puzzles rest until then.
- **Desert Ruins 4's stairs start as on a first visit** (`STAIRS`), also once the room is solved. In the original game, pressing both roof
  switches sets the room's story line 8 to 1.0.0. From then on `initialize` no longer raises the four stair blocks (gimmicks 13-16), and
  `move_4_int` no longer lowers two of them, so all four start down. Each wheel flips two blocks (red 13 and 15, blue 13 and 16, yellow 14
  and 16), so the usual solution, each wheel once, would then build only half the stairs. In a build without this fix, one more turn of the blue
  wheel finishes them.
- **Doors the game leaves open so early** (`OPEN_BEFORE`: Dyrus' Camp 1, Great Desert 7, Fire Ruins B2 1) are shut until their step.
- **Logic counts some checks later** (`READY`): in six areas a wall or a resting puzzle is in the way until a step. The checks that can be
  reached from the front way in with every wall standing don't wait (`FREE`):

  | Area | Waits for | Doesn't wait |
  |---|---|---|
  | Ice Cavern `KOG_DOUKUTU` | 3.3.3 | everything: all dig spots are on the lower level |
  | Aurora Pass `KOG_SIREN_B` | 3.7.0 | everything but the spots behind the rock (`ROCK`, a rule of their own) |
  | Thunder Crag `DOL_NUMA` | 2.4.5 | all but `KASEKI_01` and `MIN_36`-`40`, across the stone (`STONE`, their rule in every mode); the Stone Marker waits too, though by the collision file it is on the near side |
  | Green Ruins B1 `DOL_ISEKI` | 2.6.0 | only `MIN_01`-`07` |
  | Fire Ruins B1 `BAH_KAZAN_B` | 6.2.3 | all but `MIN_29`, `MIN_30` and the gift Expansion Cube (`VR_CUBE_01`), behind the door that opens at 6.2.3 (gimmick 12, x -607). The Stone Marker needs a child for its element door |
  | Fire Ruins B3 `BAH_KAZAN_D` | 6.4.3 | all but `MIN_28`-`30` and the Stone Marker, behind the story door near (-400, -420) (gimmick 7), and the closed cave, which is no check ([logic.md](logic.md)) |

  The "free" spots are the ones reachable from the door you come in by, not from `ENT_SAVE` (entrance 0 in Aurora Pass and
  Green Ruins B1): the save point in Green Ruins B1 is behind the walls. The Tracker tab gives an older build the same rules
  (`free_checks`); an Archipelago seed without them still builds ("free checks" and "fight doors" in `logic_table.LATER_RULES`).

  Two kinds of doors look alike in the collision files of the Fire Ruins. The doors that shut for a fight (four steps in the gimmick file) stand
  open until it starts, so they don't count as walls. Story doors (three steps) are solid from the start.
- **The partner says so at walls the story removes later** (`WALLS`, `ICE_CAVE`): "We can't go this way yet. Let's carry on
  with our mission first.", once per approach, not in a fight. It is added only if the seed lets the player in before that
  step, which can happen without early entry too (Glacier Valley from 3.3.0). The event is `warpWall`; at the ice cave it is
  `warpNotYet1`.

  | Place | Said until | Where |
  |---|---|---|
  | Thunder Crag, the gap | 2.4.1: from then on the story's own talk plays there | the game's zone 0 |
  | Glacier Valley 1, the ice cave | 3.3.3, when it opens | a new zone before the unseen wall; the name sign's box is moved with it |
  | Aurora Pass, the rock | 3.6.3: then the story's own scene plays there | the game's zone 0 |

  The walls themselves look as before: no boulder is drawn at the ice cave.
- **And at three puzzles that don't react yet** (`PUZZLES`): the same line and event (`warpWall`), only with an early-entry option on.
  Without one, the tunnel of Green Ruins B1 works from the day you can come in.

  | Place | Said until | Where |
  |---|---|---|
  | Green Ruins B1, the first child tunnel: the child walks up but won't go in | 2.6.0, when its puzzle wakes (`GUARDS`) | the game's zone 8 |
  | Fire Ruins B1, the shut door: its green switch can be pressed, nothing opens | 6.2.0: then the story's own talk plays there | the game's zone 2 |
  | Fire Ruins B3, the shut door: the blue switch can be pressed, nothing opens | 6.4.0: then the story speaks there | the game's zone 4 |

  No line: Green Ruins B1's second tunnel, the two switch rooms of Fire Ruins B1, and the single switches.
- The ways back out are open at every step (scripts read), so an early visit can't trap the player.
- All events that could move the main story in an area entered early start only at their own story step, apart from the
  Stone Markers at 3.5.0, where the game means any marker.

Nothing can be entered early before 1.7.0: Dawn Bridge is the first shuffled door, and it is broken until then.

**Lifts and plates in early areas:**
- **Fire Ruins 1F's lift only takes A from the very middle:** at (2, 841) it goes down; at (5, 841) and further off A does
  nothing, though the sign with the area's name is up. With shuffled doors the story's way can lead over it, so a player
  could think it is shut. Why is unknown: the door's zone in the file is x -25 to 25, z 813 to 863. Not compared with the
  unchanged game; the shuffle itself only changes where a door leads.
- The Great Desert's plates need A too, from the middle.

**Enemies met early:** at story 2.1.0, a team of about level 10 can beat the level 17 enemies in Green Ruins B1's hall with the save point, which
lies behind the walls. No enemies were met in the part of Green Ruins B1 an early visitor can walk. The level 27 enemies in Ice Ruins B2 are too
strong for such a team. That fight starts in the middle of the floor you arrive on, at about (92, 22), so you can walk straight into it; on the
walkway above it no fight starts. Its zone is a slanted band across the room from the north to the south wall: the shut north door can be reached
without a fight, the ways west of the band can't, and you can't run from the fight. A lost fight puts you back at the floor's entrance, with the story
unchanged, so it is no trap.

**Not verified in the game:** the story after 7.5.2 with early entry, and the insides of the desert ruins at their own steps after an early visit.

## Talks that turn the player back
Some of the game's own talks put Rallen back in front of a door while the story is elsewhere. With another area behind that door, the
story can need just that way. Each of these two events never runs while its door leads elsewhere (`TURN_BACK`):

| Door | Event | Turns back | Without the fix |
|---|---|---|---|
| Kamtoga's house, `KOG_TYAKURIKU` exit 2 | `DoNotEnterKamtogaHouse` ("I'm not going to ask for his help, and that's final!") | after 3.2.13 and before 3.3.7 | the player is stuck for good if Glacier Valley lies there, which the story needs at 3.3.0: 10 to 38 of 100 seeds, depending on the options, with or without early entry |
| Great Desert's camp gate, `MEN_SABAKU` exit 7 | `DoNotEnterCamp` | all of section 4.16 | by the script, stuck too if the Shard Pedestal's room lies outside the desert: 0 to 4 of 100 seeds, only `across_planets` |

- The fix changes no seed's doors or logic, but it is part of the built game: a game built without it still turns the player back.
- The other events of this kind are harmless (scripts read): Haven Village and the landing areas have no shuffled doors, and in Master's Cave (1.8)
  and Dyrus' Camp (4.1.8, 4.8.5) the story goes on in that same area.

## The Awakening Pool
Its script ends section 7.2 at every load. Reached by another door than Mt. Awakening's, it took the story from 7.2.0 to 7.3.2 and
skipped all of Mt. Awakening. Mt. Awakening's last talk ends the section itself, so with the shuffle on the pool's own line waits for 7.2.6
(`POOL_IF`): an early visit changes nothing, and the pool's story starts at 7.3.0.

## What the story check can't see
The logic checks that every story step's area can be reached. It can't see barriers that depend on something other than the
story step, or anything only the running game does. It takes for granted that the ship reaches every planet whose chapter
has begun.

## In the files
- Load zone record in the area's `.STG` (section 1, 80 bytes): area number at +8, entrance at +12. Only
  these two change; exit numbers stay, so `openExit(n)`, `closeExit(n)` and `atExit(n)` mean the same door.
- Scripts: every `openExit(n)` of a waiting door is wrapped in `if story >= step`; `initialize` ends with
  "open or shut"; event `warpOpen<n>` opens it live; `warpNotYet<n>` is the partner's line
  (`need_message.py`, `STORY_TALK`).
- Logic: `apply_logic` moves the entrances and sets their steps; `scene_events` adds each story visit to
  the story chain (`Visit <step>` events), so the fill knows every area the story needs.

## Known flaws
- **Some waiting doors can be walked past.** Where the unchanged game never shuts a door it has no barrier there either: the
  line plays and nothing loads, but Rallen walks on beyond the exit. Seen at Kamtoga's Camp 0 (open snow), Thunder Crag 1
  (dark cave), Icicle Cavern 1 (blank blue tunnel) and Sunny Grassland 2 (open hillside). He doesn't fall and can walk back,
  in the directions tried. Solid: Kamtoga's Camp 2, Inferno Heights 1. By the door lists nearly every seed has such a door.
- A plate in the Great Desert can ignore the first A: Desert Ruins 6's did at 4.13.0, and worked at the second, from its middle. Why is unknown.
- A whole game with doors shuffled across planets is not verified. One with doors shuffled within planets, without early entry, can be played
  to the credits: 16 changed doors, each used both ways (with infinite health and level 100).

## Not together with
`story_exit_items`, `zone_blockers`, `area_locks`: their doors and lines are tied to the usual areas.
`settle()` switches them off and the build says so.

## Not shuffled
- The starting area, Dawn Plains (`WII_TYAKURIKU`), and the way from it to Dawn Bridge: must stay out of the shuffle.
- Ships and landings, Slayso's tower, the Krawlosphere and the finale.
- Boss arenas and places a scene moves you to.
- Doors inside villages and to houses, Doldogo's landing area, the tops of the desert ruins.
- Glacier Valley exit 1 <-> Ice Cavern's upper level (the only way up).
- The name signs at doors need no change: the one at Inferno Heights shows the new area (Fire Ruins B2).
