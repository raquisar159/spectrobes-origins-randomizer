# Stone Marker scenes

What a Stone Marker shows when it is opened, and how the randomizer makes it show the placed item.

Tools: randomizer/marker_scenes.py and marker_lines.py (called by placed_items.py); uses randomizer/item_models.py, dig_models.py, made_models.py, ap_item.py, slot_models.py, tracker.py | See also: [fossils.md](fossils.md), [formats.md](../game/formats.md), [logic.md](logic.md), [code-patches.md](../game/code-patches.md)

The weapon above an opened marker is part of that marker's own scene file, so in the unmodified game it is always the marker's
*original* weapon. The build writes a changed copy of the file that shows the placed item. No machine code, no script change.
This applies to every build with `monuments` on.

## What draws it
- **The scene file:** each of the 33 markers has its own, `STAGE/Gimmick/Fld/<planet>/STGp_aa_Sxxx.brres` (297-351 KB;
  `Sxxx` = the Spectrobe on the stone). The marker's list `STAGE/Gimmick/List/<planet>/<Xxx>_Monument.txt` names it on its
  `SCENE` line. `01Wiitera/STG4_06_S013.brres` is an unused copy.
- **What is in it:** one model with the stone, its lid with the Spectrobe's mark, light effects *and the weapon*, plus
  the animations and a camera. The root bone holds the marker's place and turn in the area.
- **The weapon's bones:** `WPN_center` (moves it) -> `Sxxx_SET` (its size) -> `BUKI_00` (the mesh). Two scenes have
  two parts: S017 (`BUKI_00`, `BUKI_01`) and S031 (`WEP_PG_S031_01`, `_02`).
- **It is the marker's original weapon** (all 33): the scene's weapon is the one its script gives in the unmodified game.
  31 meshes match the weapon's own file (`WEAPON/WEP_*_R.brres`) in 99-100% of their points, S003 in 98%, S028 in 82% (probably
  one part is moved). Gauntlets are left out of the scenes.
- **Nothing in the script picks the model:** the script only sets the marker's state and gives the item. So changing the item
  leaves the scene as it was.

## The scene, step by step
From the state table (`GimmickStateTable`, rows 177-181) and S027's animations. All 33 lists have the same frame ranges.

| Row | Frames | What happens |
|---|---|---|
| 177, 178 | | the stone alone; the stone reacts |
| 179 | 30-299 | the lid goes (195); the weapon grows from 1% to full size (180-208), fades in (206-220) and tilts (219-270: X -20, Z 25 degrees) |
| 180 | 300-327 | a white flash (301-320) and the weapon goes; `GetItemInfo` runs as this begins, so the item box opens here |
| 181 | 329 | after the show; no weapon |

So the item is clearly visible for about 80 frames, just before the box names it. It spoils nothing.

## What the build does
For each shuffled marker, `marker_scenes.install` writes a changed copy of its scene file: the item's mesh and texture take the weapon's
place under the same bones and in the same material, and the weapon's other parts are emptied. Stone, mark, light, camera and
movement stay the game's own. A marker that gives its own weapon keeps its file.

| Placed item | Share of markers | What it shows |
|---|---|---|
| Minerals | 43% | the game's own 3D crystal, the one that rises from a dig spot |
| Weapons | 22% | the real 3D weapon, looking as it does at its own marker |
| Lost Memos | 13% | the floppy disk of `made_models.py` |
| Fossils (unexcavated) | 11% | the game's own 3D stone, from the cleaning game |
| Progressive items | 6% | Coordinates and Expansion Cube: their picture (the same for every step). Progressive Shard: a neutral cube, since which Shard it becomes is only known in the running game |
| Cleaned fossils | 3% | the same 3D stone |
| Kyptos | under 1% | the game's own 3D drum, as at a dig spot |
| Battle and Search Team Slot | with their options only | their own crystal in 3D (`slot_models.py`) |
| Passes (Doldogo, Village, Bridge, Cave) | with their options only | the game's rainbow key-item cube; their letter cards stay in the item box and the Key Items panel |
| Other key items | 1% | the item box's own picture, as a small upright card (the Riding Spectrobe's is drawn: [fossils.md](fossils.md), *Item box picture*) |
| Rice Balls | 1% | the game's own 3D Rice Ball |
| Another player's item | Archipelago only | the Archipelago ring, as at dig spots |

The shares are for the default options. The pictures are `LAYOUT/common/info_win/item_pic/*.tpl`, 128x128, with no transparent
parts, so a card shows its blue background too.

- **Size and place:** the cameras stand at very different distances, so an item is placed by what the camera sees at frame 290 (item
  and camera stand still from 270 to 320), not in units. A weapon then looks the same at every marker. Cards, the disk, the
  ring and the cube are 62% of the screen's height, turned a little, with a back.
- **The game's own models** (`item_models.py`): minerals `ITEM/MINERAL_*.brres`, Rice Balls
  `ITEM/ONIGIRI_1`-`4`, fossils `EXCAVATE/S0xxA_STONE.brres`. The marker's material shows one plain texture, so the crystals' colours and shine
  are worked out for the pose they are shown in and painted on: the shine doesn't slide as the item tilts. The disc has no stone
  for S015 and S029-S033; none is a placed item. The fossils' fronts face away in their files, so they are turned around
  (`FOSSIL_TURN`, as in the game's own item pictures).
- **See-through minerals** (`_painted()`, `_crystal()`): the inside of the far walls first, then the front, as the Rice Balls are drawn.
  A spot is clearest where it faces the viewer; the rim, the shine and the edges between two faces are more solid and lighter (`_edges()`;
  not where a triangle has under 10 pixels: Attack, Guard, Life and Super Mineral). The metal beads stay solid. The texture is
  RGBA8, 128x128; two scenes (S005, S029) would pass `MOST` with it and get 128x112.
- **See-through Rice Balls**, with a slight blue tint (`_see_through()`): the inside of the glass, the
  red balls (furthest first), then the outside, in one mesh in that order. The texture (RGB5A3) says how solid each spot is. The scene's
  weapon material becomes a blended one: blend on, no depth writes, no alpha test, backs hidden; its shader passes on texture x fade (S003 and S020 do that already); its entry
  moves from the `DrawOpa` list to `DrawXlu`, after the ground's shadow and before the black cube that fades the picture.
- **The two team slot items** (`slot_models.py`, `--png FILE` draws both from five sides): the drawing of `slot_picture.py`
  made solid, with its own sizes and colours, so a change to the drawing changes the model too. Six-sided crystal, slot and symbol on front and back.
  The crystal is slightly see-through and the band has no streak of light. They are drawn as the Rice Balls are,
  solid parts first; unlike theirs their material writes depth (`SeeThrough.hides`), so the metal hides what is behind it. The crystal's own back edges,
  band and lower cap show through it.
  The texture is RGBA8, since RGB5A3 looks grainy, and 128x112: at 128x128 the scene S005 would pass `MOST`.
- **Kyptos** (`item_models._drum`): the drum of `kyptos_models.py`, without its stand. Its picture is used eight times around
  the drum and its shine depends on the side, so the texture (512x256) holds eight copies of the picture, each with its own side's shine painted on. Where
  the file would pass `MOST`: four copies, and no faces that point away from the viewer. Its corners follow several bones
  (`Shape.triangles(world)`).
- Every item at a marker has an item box, a trap too ([logic.md](logic.md), *Items without a box*).
- **The picture in the item box** isn't part of the scene: [fossils.md](fossils.md), *Item box picture*.
- **The camera:** the `SCN0` animation: place, aim and a 31.4 degree view, the same angle in all 33.
- **The 16 weapons without a marker** (Cosmo and card weapons) come from `WEAPON/WEP_*_R.brres`, held like a weapon of their
  kind and 92% of the screen's height. Several textures are joined into one of 256x256. The Cosmo Shield has colours only: they become a texture.
- **Markers off (`monuments`):** the loop over markers in `placed_items.py` doesn't run, so no scene file is written and the marker
  stays as in the unmodified game.
- **Not touched:** the `*_monument` scripts, `livekeys.py`, `doneflags.py`, the Archipelago world and client.

## What is said at a marker
Code: `tools/randomizer/marker_lines.py`. The game's own lines call whatever a marker gave a weapon ("We got a new weapon!").

All 33 markers share the same talks (read from their scripts), so one set of lines has to be right for any item: the player's
own, another player's, a trap or a real weapon. The new lines name no item; the item box does that. No script and no talk table changes, only the texts.

| Talk | When | Line | Now |
|---|---|---|---|
| 1312-1315 | not open yet | all | unchanged, they name no weapon |
| 1316 | the first marker ever (story line 15 at 1.0.1) | 0, Jeena | "So this is what was sealed inside! The Cosmokey really works!" |
| | | 3, Rallen | "Wow, so I guess we're the first to open this marker since ancient times." |
| | | 6, Jeena | "Let's go tell Kamtoga that we opened a stone marker!" |
| | | 1, 2, 4, 5, 7 | unchanged, they fit any item |
| 1317 | every later one | 0, Jeena | "That's another stone marker opened!" |
| | | 1, Rallen | "You never know what you'll find in these things!" |
| 1318 | already opened, playing Rallen | 0, Jeena | "Rallen, we've already opened this stone marker." |
| 1319 | already opened, playing Jeena | 0, Rallen | "Jeena, forget about this stone marker. We already opened it." |
| 882 | Kamtoga, after the first marker (3.5.1) | 0, Rallen | "Kamtoga, we opened a stone marker!" |
| 439 | the information dealer in the tavern | 0 | "Hey, great to see ya again. Whoa! You opened one of those stone marker things!?" |
| | | 1 | "I have a few tidbits about those markers if you're interested." ("those kinds of weapons" pointed at line 0) |
| goal hint | story 3.5.1 | | "You opened a stone marker! Go talk to Kamtoga!" |

- **Unchanged:** what people say markers hold ("Legendary Weapons are scattered about the planets"), Kamtoga's
  other lines about Legendary Weapons, and the goal hint before the first marker ("collect new weapons").
- **The talk can't name the item:** the shared talks would need one of their own per marker, and the box has just named it.
- With `monuments` off the game's own lines stay.
- The line said while playing as Jeena (1319) hasn't been seen in the game.

## Limits and risks
- The fade-in and the white flash with another item's model are not verified in the game.
- A build has 33 scenes, or fewer (10.5 MB, 1 second); with `monuments` off, none.
- **Memory:** a file grows by 21 KB (typical) to 82 KB, at most to 409 KB (S029 with the Galaxy Lance); the game's own go up to 351 KB.
  The biggest one loads and plays. How much more would fit is not known, so `marker_scenes.MOST` keeps every file under 410,000 bytes: new data takes
  the weapon's old places, triangles are written as strips, and a big fossil in a big scene gets a texture of half the size.
- **Odd scenes:** S003 and S020 have a different weapon shader, S020 has no fade; S005, S020 and S029 are lit by the scene's lights.
- The build reads game files that Setup unpacks (`setup.py`, `NEEDED`).
