# Map positions

Where the player's position, facing and camera are in RAM, and some useful spots on the maps.

Tools: live/game_ram.py, research/exits.py --save | See also: [exits.md](exits.md)

`python tools/live/game_ram.py` reads the player's position from RAM. `python tools/live/zone_log.py` logs it at area
changes (raw log in `output/zones.csv`). Load zones are in [exits.md](exits.md).

## Rallen's position
x, y, z sit in the played character's object (Rallen's or Jeena's), four copies at `+0x2D40`, `+0x2DD0`, `+0x2E30` and
`+0x3030` (`game_ram.ACTOR_POS`); writing them all teleports him. His facing is at `+0x4094`. The object is on the heap, so
it moves; three pointers from the party lead to it (`game_ram.player_actor`).
`game_ram.find_position` (used by `position()` and `teleport()`) follows them every time and checks the copies: not all
zero (the game zeroes them while an area loads), real numbers under 100000, and within 5 of each other. Otherwise
`position()` gives (0, 0, 0) with a note on stderr, `teleport()` raises and writes nothing, and `facing()` gives 0 when
nobody is in play (e.g. on the title screen).
- **Usual place:** the object at `0x813A4AD0`, so x at `0x813A7810`, its copies `+0x90`, `+0xF0` and `+0x2F0`, the
  facing at `0x813A8B64`.
- **Moved runs:** some runs have the object shifted (by `+0x80` up to `+0x440`). In those the usual place reads 0, and
  a write there reads back but moves nobody. The shifts fit an earlier heap block that grew; which block is not known
  (a `dolphin_mem.py dump` of a moved run beside a normal one would show it).
- During a load the copies read as real for most of it, then zero or unlike for a frame or two, also just after it
  ends: read again.
- Not tried with Jeena or in a fight.

## Camera
Its view matrix (3x4 big-endian floats) is at `0x8079B800`; the third row (`+0x20` x, `+0x28` z) is the camera's
backward axis, so it looks along (−x, −z). Copies of its rows sit around `0x8069A270`. Not checked after an area load
or on another planet. These addresses, with readers, are in `tools/live/game_ram.py`. `sparkles.py --near` uses the
camera to say whether each spot is ahead, left, right or behind on screen.

## Other points
- Rallen's facing: radians (float); 0 = facing +z, forward is (sin, 0, cos) in x/z. `zone_log.py` logs it in degrees.
- Inception Hill Lost Memo spot `KASEKI_M_01`: (−715.8, 72.0, 274.6) in the `.HIT`; the ground
  under it is at y ≈ 65.5. Teleporting there works (he drops to the ground).
- Sunny Grassland Sky mineral ring `MIN_K_01`-`10`: around the big tree, about (−118, 7, 71); the
  middle is inside the trunk. Standing spot that works: (−100, 8, 72).
- Valley of Mist Sky deposits: `MIN_K_03`-`07` around (335, −24, −255), stand at (345, −10, −255);
  `MIN_K_08`-`10` around (161, −19, −344), stand at (172, 0, −340).
- Save points: `python tools/research/exits.py --save` lists all 35 (every area's `SAVE_01` trigger area,
  `SAVE` on the ship). Sunny Grassland's is at about (328, −37, −220).
- Don't teleport to (246, −595) in `BAH_KAZAN_B`: it is an invisible floor over a chasm, and enemies spawned there
  can't be reached.
