# Skipping the tutorials

What the `skip_tutorials` option leaves out, what it keeps, and how it works.

Tools: randomizer/skip_tutorials.py (`--skip-tutorials`; "Skip tutorials" in the settings window), randomizer/evolve_lesson.py (always on) | See also: [story-progress.md](../game/story-progress.md), [archipelago.md](../archipelago/archipelago.md) (flag set 7), [scripts.md](../game/scripts.md)

## What it skips
Every help page, the battle lessons and all five Lab lessons are skipped with nothing to press.
**Three things stay**, because the story or a check hangs on them: the Rice Ball step, the first fossil dig and the first planet menu.
What a lesson would have done for the player is left undone: the first fossil waits in the Lab as an uncleaned block, for the
player to clean, wake and put in the team when they like.

It is one on/off option, `skip_tutorials`, "Skip tutorials" in the settings window, on by default.

## Two kinds of tutorial
- **Help pages:** 129 pages (0-128) in one window. Menus show a page the first time (flag set 7 remembers it); scripts
  show one with `startTips(n)` and then **wait for `tipsClosed(n)`**, so a page can't just be left out: the story would stop.
- **Lessons:** story steps in which the player has to do something.

## Lessons
| Step | Lesson | Starts / ends | Leaves behind | Skip? | What the skip changes |
|---|---|---|---|---|---|
| 1.1.8 | Battle lessons with Urag (`wii_siren_tutorial_01`, pages 97-114) | `wii_siren` starts the script; when it ends the story moves on | nothing but the step | **yes** | the script ends at once |
| 1.1.13 | Rice Balls (`wii_iseki_okami`) | a talk, then the item box | 3 Rice Balls; **an Archipelago check** | **keep** | only its help page goes |
| 1.3.2, 1.3.5 | First fossil dig | ends when item 172 (Rock Block) / 112 is in the bag | the first fossil block; **the story waits for the item** | **keep** | only its help page goes |
| 1.4.2-1.4.4 | Cleaning | `wii_ship` opens the Lab, the talk after it waits for the way back | a cleaned fossil | **yes** | the block stays in the Lab |
| 1.4.4-1.4.6 | Waking | same | the first awake child from a fossil; its log book entry | **yes** | the player wakes it later |
| 1.4.6-1.4.13 | Search Team | same | that child in the team | **yes** | the player adds it later. Keys 98-100 are still set by the talks |
| 1.6.9-1.6.12 | Feeding | same | a fed Spectrobe | **yes** | nothing fed; the Expansion Cube is still given |
| 1.10.0-1.10.3 | Evolving | same | an evolved Spectrobe | **yes** | nothing evolved; the Evolve Mineral (a check) is still given |
| 1.11.3-1.11.5 | First planet menu | page 65, then the menu | the step; the planet-menu gift uses it | **keep** | only the page goes |

## Help pages the story waits for
All close by themselves with the skip on.

| Pages | Where |
|---|---|
| 96, 63, 0, 50, 1, 128 | 1.0.5, 1.1.1, 1.1.7, 1.1.15, 1.1.18, 1.1.19 |
| 123, 124, 61 | 1.2.1, 1.2.3, 1.3.1 |
| 44, 48, 117, 116, 126, 65 | 1.4.7, 1.6.8, 1.6.14, 1.8.x, 1.9.2, 1.11.3 |
| 59, 60, 62, 64, 118-122 | later areas, weapons and shield (`men_sabaku`, `dol_iseki`, `dol_numa`, `kog_kamtoga`, `kog_shield_ev_liberation`, monuments, `wii_mura_kajiya`) |

The rest belong to menus: Lab, team, cleaning (70-82), card input (93-95), shops. Page 0 also belongs to the pause menu,
which opens normally. Pages 119 and 121 show with the smith only, not at a Stone Marker.

## How the skip works
- **Pages** (`HelpWindow_SetPage`, 3 instructions): the window starts in the state "closed" and loads nothing. The game's own check then says
  the page is closed, so the scripts go on. The game still notes the page as shown.
- **Battle:** the first event of `wii_siren_tutorial_01` only ends the script.
- **Lab, scripts:** in `wii_ship` the five steps don't open the Lab. In `wii_ship_group_talk` the five talks after them don't
  wait for `mode14On`, which is true only on the way back from the Lab; without this second change the story sticks at 1.4.3.
- **Lab, code** (4 instructions): the Lab picks a lesson from unseen pages each time it opens (`Lab_PickLesson`, `Lab_CleaningLesson`), so with the
  scripts alone each lesson would come at the player's first visit. `Lab_WorkDone` also closes the Lab after the first cleaning
  and the first waking; that is off too, and the list of fossils opens again as usual.

The skip changes 3 scripts and 7 code words. A save made with it loads in a game without it.

## The evolving lesson
In every build, option or not (`evolve_lesson.py`). **Without an Expansion Cube the lesson at 1.10.0 doesn't start.**
- **Why:** the lesson lets nobody out of the Lab before a child of the search team has evolved, in the Incubator room, and
  `Lab_OwnsCube` keeps that room shut without a Cube. The unchanged game gives one at 1.6.9, but in a randomized seed it can
  lie anywhere (with default options about half of all seeds have none within reach before 1.10.0), and the player would be stuck.
- **Without a Cube:** the Lab opens as usual, B leaves it, the story goes on. With a Cube the lesson is as in the game. The
  feeding lesson always works that way.
- **A Cube found later:** the lesson comes at the next visit to the Lab, in chapter 1 only (steps 1.10.1 and up, 1.11.1 and
  up; the game itself never starts it at a step that ends in 0). After chapter 1 the team may have no child that can evolve,
  and the player would be stuck again. If the feeding lesson is still open too, that comes first and the evolving one
  straight after it, in the same visit. (A visit the player makes at 1.11.1 or later is not verified in the game.)
- **It needs an Orange Mineral too.** A child evolves from level 5, and one Orange Mineral takes it from level 1 to 5.
  The chief gives one just before (1.9.4). That gift stays, with the random item on top (`placed_gifts.py`, `KEEP`):
  without it, with the Cube, only children under level 5 and no Orange Mineral, the lesson asks for one, refuses the Evolve
  Mineral and "Exit" stays "Wrong command". Still possible, as in the unchanged game: feeding the only Orange Mineral
  to a grown Spectrobe before the lesson, with no child at level 5.
- **The feeding lesson has no such trap.** The Blue Mineral of 1.6.7 is enough. With no mineral at all you can go into the
  room and out, leave the Lab, and the story goes on. An Evolve Mineral doesn't count: with only that the lesson goes on
  asking, and "Exit" stays "Wrong command". Having nothing but that one shouldn't happen: the Blue and
  Orange gifts stay, and without a Cube there is no way to feed them away.
- No change to the logic, so seeds keep their item places. A patch built without this fix needs building again.

## Time saved
About 10 to 20 minutes for a player (an estimate). In game time the cleaning lesson takes over 3 minutes and the battle
lessons over 3.5 minutes; waking, team, feeding, evolving and some 40 pages of reading come on top. A player who wants the
first fossil still cleans it later, so that part is partly moved, not saved.

## Side effects and other options
- A new player learns nothing about cleaning, waking, feeding or evolving. Turning the option off is one tick.
- **Fewer Spectrobes at 1.4.13:** one child less in the team. Whether the fights after it get
  noticeably harder is not known.
- **Log book checks** ([logbook.md](../game/logbook.md)): without the waking lesson's free awakening the player has to do it. No check is lost.
- **Starters, fossil and enemy shuffle:** the skip changes no fossil, item or Spectrobe table.
- **Warp shuffle:** the ship's steps 1.4.x, 1.6.9 and 1.10.x still run on the ship, lesson or not, so its rules don't change.

Not verified: whether a help page flashes up for under a second (the game is in that mode for about 1 s); area locks
together with the skip; a Wii.
