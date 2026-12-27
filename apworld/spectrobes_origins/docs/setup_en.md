# Spectrobes: Origins setup guide

Works on Windows, with the USA version of the game in Dolphin.

## You need
- Archipelago 0.6.7 or newer.
- `spectrobes_origins.apworld`.

## Install the world
Double-click `spectrobes_origins.apworld`, or put it in Archipelago's `custom_worlds` folder. Then
restart the Archipelago Launcher.

## Make a settings file
Either use *Generate Template Options* in the Launcher, or a settings file saved by the randomizer's
own window: both use the same option names. Archipelago skips the randomizer's other options (its
seed, cheats, test aids) with a warning, and picks the seed itself. Options that can't work
together, such as shuffled doors with `story_exit_items`, `zone_blockers` or `area_locks`, are switched off with a warning too.

For the starting pair, Archipelago's list says `random_adults` where the randomizer says `random`.
Both words work and mean the same: two random adult Spectrobes.

## Generate
Put every player's file in Archipelago's `Players` folder and press *Generate*. The zip in the `output` folder
holds a file ending in `.apspectrobes` for each Spectrobes player.

## Play
You need the randomizer too: `Spectrobes Randomizer.exe`, opened once to set it up with your own copy of the game and your Dolphin.
(Or its project folder: open `Randomizer.pyw` in it once. That way needs Python 3.)
The randomizer and the world must be the same version; it says so if they aren't.

1. Close Dolphin. Double-click your `.apspectrobes` file. The first time, Windows asks for a program: choose *ArchipelagoLauncher*
   in Archipelago's folder. (Or use *Open Patch* in the Launcher.)
2. The first time, choose `Spectrobes Randomizer.exe` (or `Randomizer.pyw` in the project folder). The client then builds the game and starts Dolphin.
3. If the client isn't connected yet, type the server's address at the top of its window.
4. Choose **New Game** in the game. Saves from other games are always refused, so that seeds can't get mixed up.
5. Play. The client sends what you find and gives you what others find for you. The client's window lists every item
   you receive. Important ones (weapons, key items, Coordinates, Shards, Expansion Cubes, cleaned fossils) also show the game's own
   "Obtained: ..." box once you are walking about freely; minerals, uncleaned fossils and Lost Memos don't. If many arrive at once, some
   are only listed in the window.

Don't use Dolphin's *Emulation > Reset*: it takes the randomizer out of the game. To start over, close Dolphin and type `/play`.

To go on another day, double-click the same file again and load your save. `/play` in the client builds and starts the game once more,
`/randomizer PATH` changes which randomizer it uses, for example after you moved the `.exe`. To build without the client:
`python tools/randomizer/randomize.py --ap-seed FILE` in the project folder.

You may play without the client for a while: once it is connected, it sends and gives everything that is due.
**Death link** (`death_link: true` in your settings file, off by default): when you die, so does everyone else who has it on,
and the other way round. Type `/deathlink` in the client to turn it on or off.

**Key items in important places** (`key_items_important`, on by default): what opens the way for you is only at Stone
Markers and 31 important gifts, or in another player's game at one of their priority locations (`priority_locations` in their
settings file; without any, your key items stay out of their game). Other players' needed items also stay away from your small checks.

**Traps** (`trap_percentage`, 0 by default): that part of the filler items (Orange and Pink Minerals, and what fills the empty checks) becomes traps for you, in your game or another
player's. With the usual options 25 makes about 26 traps; with `fossil_spots` and `mineral_spots` on it makes over 400, so choose 1 or 2.
- *Ambush Trap*: a Krawl fight starts. *Slow Trap*: half speed for 15 seconds. *Freeze Trap*: you can't move for 4 seconds.
  *Poison Trap*: you lose about a quarter of your health, which can kill. *Return Trap*: back to the entrance of the area.
- A trap in your own game looks like another player's item. Only the client makes traps happen: without it they wait.
- A trap waits when the game can't take it: during a talk, a menu or a loading screen, and an ambush until you are in an area with
  such fights. A Return Trap also waits in boss fights and while the story is using the area you are in.
- **Trap link** (`trap_link: true`, off by default): when a trap strikes you, everyone else who has it on gets one like it, and the other way
  round, also in other games that have it. `/traplink` in the client turns it on or off.

If you die and choose Retry, items you got since entering the area are given again by themselves.
