# Controls, the Lab and moving ground

How the game reads the Wii Remote and Nunchuk, how the Lab's screens work, and how switches, lifts and turning rooms behave.
Addresses are RAM addresses of the USA version; each has a row in [game-code.md](game-code.md).

## What each movement does
From the game's own help texts (`decoded/DB/strings/StringEngTable.txt`; the numbers are its lines' ids).

| Movement | What it does | Texts |
|---|---|---|
| Remote up and down | "Go!": the child searches near you; in a fight the Spectrobe attacks the enemy with the blue cursor | 4008, 4103 |
| Remote sideways | "Come back!" | 4104 |
| Hold C, point, A on a spot, then remote up and down | sends the child to that spot (holes in walls, places out of reach) | 4005-4007, 4152 |
| "Go!" while an enemy is in the air | the Spectrobe's strong attack | 4112 |
| Remote up and down in the Incubator | a Spectrobe trains with the gear | 3973 |
| Remote up and down with the hammer (aim, A first) | hits the fossil; harder with a faster swing | 4046-4050 |
| Remote on blue notes, Nunchuk on pink notes | wakes a cleaned fossil | 4074 |
| Nunchuk left and right near a child | pets it | 4167 |
| Hold both upward in a fight | shield | 4150 |

## How a swing is read
- `WiiRemote_Read` (`0x80068D24`) reads the remote once a frame into 64 samples; the pointer and the Nunchuk are in the same samples.
- The remote's swing check (`0x800A2DB8`): more than 1.8 g for 12 samples (2 frames) starts a swing, less than 1.1 g for more than 14 ends it;
  more than 4.7 g counts as strong. The direction comes from how the acceleration changes over three samples.
- The Nunchuk's check (`0x800A3EB4`) works the same with its own limits: more than 1.4 g for 6 samples.
- Button bits: Left 1, Right 2, Down 4, Up 8, + 0x10, 2 0x100, 1 0x200, B 0x400, A 0x800, - 0x1000, Z 0x2000, C 0x4000.
- The picture's edges are at 0.8 left and right and 0.5625 up and down in pointer numbers.
- The remote library turns a remote off when its data hasn't changed for 5 minutes (`0x80426F1C`).
- The camera's matrix is written many times a frame, so many reads catch it half done. Read it until the same sound value comes twice.
  After a ride on a platform it is all zeros until Rallen has moved.

## Cleaning a fossil
- **The screen** is one object (vtable `0x8064B398`) with the state, the tool in hand, the percentage and the block's turn. The running
  lesson (`0x80782AEC`) says which tool it wants.
- **The block** is 25 x 25 x 25 cubes of 0xB0 bytes: number = x + 25 y + 625 z; flags at +0xAC: 1 there, 2 open to the air, 8 the fossil itself.
- **From cube to picture:** (x - 12, y - 12, **12 - z**) turned by the matrix at screen +0xB4, camera distance at +0xFEC (130), 1664 pixels focal length.
- **The lesson's order:** scanner (hold A for more than 3 seconds), bomb, laser (done at 50%), hammer (done at 90%), drill (until only dust is
  left), blower. Another tool gives "You cannot change tool right now".

## Awakening a fossil
- A blue note is a *shake* of the remote (up, down, up; one push doesn't count), a pink one any forward push of the Nunchuk.
- A note waits about 4 seconds; a wrong or late one starts the same song over.

## The Lab's menus
- **Which screen:** `0x80696168` is 4 on the Lab Menu (and on Excavate/Awaken), 5 on the Spectrobes menu, 8 on the team screens. Selection lists can't
  tell: those of the screen before stay in memory. On a team screen the list of the team's places has 3 (search), 6 (battle) or 2 (All Spectrobes)
  options. With the longer search bar both teams have 6; then the number `0x6E44` behind the rooms' list tells them apart (1 search, 2 battle).
- **A help page:** its object (vtable `0x8065C908`) stays when the page is closed. It is open when +0x30 isn't 2 and +0x38 isn't -1.
- **Feeding:** stand still within about 10 units, then Z. While walking, or from 20 units, Rallen only holds the mineral out.
- **The Incubator room** needs the Expansion Cube (item 155 in the inventory).
- **2 on the team screens** sets the Spectrobe free for good.
- A Spectrobe at level 100 doesn't eat, so the feeding lesson (1.6.9) can't end with one.

## Saves
- The save file is a plain copy of the game's memory with a short header, neither with a checksum (`Save_BuildFile`).
- A load starts Rallen at the last save point's place (`Save_ResumePlace`), not in the save's current area.

## Switches, the wheel and totems
- **A pillar switch or pedestal** works only with Rallen right against it: 8 units from its middle, not 13. A floor switch works within 6 units.
- **The wheel** (gimmick 9 of `DOL_ISEKI`, vtable `0x806505F0`): the child must touch it and hold A for 5 seconds; a short press only turns it back.
  Its word +0x48: 1 = being worked, 2 = solved, 3 = turning back.
- **Totems:** A beside one picks it up, A again puts it down in front of Rallen. Right up against a pedestal (11 units from its middle) it goes on top.
  The script wants its own totem on each pedestal.
- **Iwadogan's door** (`MEN_ISEKI_C`): the room keeps its own story line, number 7: 0.0.0 the maze, 0.1.0 after its switch, 0.2.0 after both totems.
  Totem 15 on pedestal 13 opens door 6. Walking into zone 5 at 4.7.4 shuts doors 6 and 7, and door 6 being shut starts the fight.

## Ground that moves
In the area's `.HIT` file in memory (*LoadedHit* in [game-code.md](game-code.md)) the last word of each mesh's record is 1 while the mesh counts, and 0 while it doesn't.
- **Turning rooms** (`MEN_ISEKI_C`, `MEN_ISEKI_F`) stand for 6 seconds and turn for 2, and stand still while Rallen or the child is inside. Each has four
  positions with their own walls: states 0, 1, 8, 9 = mesh A; 2, 3, 10 = B; 4, 5, 11 = C; 6, 7, 12 = D. In between only the plain mesh counts,
  which is shut all round.
- **`MEN_ISEKI_F` is a real maze:** each position of a room has several platforms that don't connect, and most lead nowhere. From the south the way is
  room 1, 2, 3, 4, back to 3, 4 again, out.
- **Falling plates** (`SLA_TOWER_201`): all 49 change step together. 21 light up once a round, 28 three times, and one that lights up with Rallen on it falls.
- **Lifts and platforms** start with A while Rallen stands within about 4 units of the middle. The disc on Fire Ruins 1F (`BAH_KAZAN_A`) shows its
  sign on the whole disc, but answers only within about 5 units of (0, 838); the unchanged game does that too.
- **Riding:** only in the 27 areas whose StageTable byte +7 is 1 (`PauseTeam_CanRide` reads it): open ground, no towns, ruins, tower or volcano.
  The child must be with Rallen.

## Fights
- **Attack** = 3 x base (CreatureTable byte 21) x level / 100 + the record's `+0x8C` + 14, at most 999 (`Status_Attack`).
- In an actor: +0x57D4 the movement's number, +0x57E0 its frame, +0x57E8 its length, +0x4F0C the object that points to the attack's row.
- Knocked down, Rallen lies there until the stick moves (his movement is 48 to 54).
- The credits are a screen of their own: mode 36, stage state 3, story 7.10.7.
