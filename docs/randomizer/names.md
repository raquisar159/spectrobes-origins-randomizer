# Readable names

What an area, a check or an enemy is called wherever a person reads it.

Tools: randomizer/names.py | See also: [check-tracker.md](check-tracker.md), [archipelago-world.md](../archipelago/archipelago-world.md), [logic.md](logic.md)

One table, `tools/randomizer/names.json`, is the only source: the Tracker tab, the spoiler log and our
Archipelago world read it through `names.py`. To look a name up, use `sr.py names --find WORD`.

## Codes stay the keys
Only what is shown is readable. The logic table, `ids.json`, `facts.json`, `fill.json` and an Archipelago seed's build file
keep the codes (`WII_SOUGEN KASEKI_03`, `E000A_2`), so names don't affect IDs, seeds or saves. In code, use the code; call
`names.area`, `names.enemy`, `names.location`, `names.title` (a check without its area) or `names.readable` (a whole text) only when showing it.

## What the names look like
| What | Example | Where the name comes from |
|---|---|---|
| Area | Sunny Grassland | the game; "Sealed Chamber (Doldogo)" where areas share a name |
| Enemy | Grapatar | the game; "(2nd version)" where two share a name |
| Random dig spot | Sunny Grassland: fossil spot 3 (southwest) | ours: the game's spot number, and the side of the area |
| Deposit, Lost Memo spot | Sunny Grassland: deposit 7 (south) | ours, the same way |
| Gift | Haven Village: gift from Kotetsu (was Cosmo Glove) | the game's names for who gives it and what it was in the unchanged game |
| Find in a story scene | Master's Cave: story find (was Lost Memo 2) | ours, with the game's item name |
| Stone Marker | Dawn Bridge: Stone Marker | the game |

- **Number and side:** the side comes from the spot's position in the game's files: the area
  that has spots is cut in three by three, with north at the top of the Tracker tab's map.
- **Whose name it is** stands behind each entry: `game` (the game's own text), `ours`, or `both`.
- **Who gives a gift** is the hand-made list `GIVERS` in `names.py`, by script.

## Archipelago
Generated games show the readable names. The client goes by ID, so a game generated with codes as names works with the
client and randomizer too. Its server keeps the codes, but the client shows the readable names there: in the lines about
items and hints, in `!missing`, and `!hint_location` takes them (`client.py`, `update_game`). Other players' clients and the
server's own window show such a game's codes. A settings file that lists checks by codes (`exclude_locations`,
`priority_locations`) must use the readable names for a new game. Changing a name in the table changes it in later games.

## Codes that are shown on purpose
- The number in item names such as "S017 Pepepod".
- File names and codes in the spoiler log's build notes (`SCRIPT/wii_mura`, `STAGE/...`, weapon codes, zone boxes such as
  `AREA_03`), which are for finding faults. Lines about enemies give the area's name first, with the file in brackets:
  "Thunder Crag (btl_dol_numa): ...", because an area can have several.

`Menu` and `Planetary Navigation` in the Archipelago world aren't areas. The option `--place` takes an area's code.

## Changing a name
Change the rule in `names.py` and run `sr.py names --update`. Every check, area and enemy needs a name of its own that shows
no code, and `names.json` must match what the game's files give.
