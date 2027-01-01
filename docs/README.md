# Documentation

Just want to play? Read [the start guide](players/start-guide.txt); you don't need anything else here.
Want to help test it on a real Wii? Read [the guide for testers](players/wii-guide.txt).

The other pages explain how the randomizer and the game work, for people who are curious or want to change something.
Names in capitals such as `WII_SOUGEN` are the game's own names for areas; [names.md](randomizer/names.md) has the readable ones.

## The randomizer
What each part does and how it is built.

| Page | What it is about |
|---|---|
| [Settings window](randomizer/settings-window.md) | the window, the options, settings files with weights, the `.exe` |
| [Logic](randomizer/logic.md) | which checks and items there are, what needs what, how items are placed |
| [Fossils and dig spots](randomizer/fossils.md) | what the dig spots give, and how that is shuffled |
| [Evolution](randomizer/evolution.md) | which Spectrobe grows into which, and the evolution shuffle |
| [Levels, passive skills and rare colours](randomizer/levels-and-colours.md) | faster levelling, a limit on enemy levels, shuffled skills, other colours when awakening and evolving |
| [Shiny colours](randomizer/shiny-colours.md) | new colours for 86 Spectrobes, made from your own game |
| [Warp shuffle](randomizer/warp-shuffle.md) | doors that lead to other areas |
| [Extra key items and locked doors](randomizer/progress-blockers.md) | doors that need an item, and which places suit that |
| [Battle team slots](randomizer/team-slots-lock.md) | team slots that need an item |
| [Search team slots](randomizer/team-slots.md) | extra slots for child Spectrobes |
| [The longer search bar](randomizer/team-slots-longer-bar.md) | how those extra slots are drawn |
| [Skipping the tutorials](randomizer/skip-tutorials.md) | what the option leaves out |
| [Keys and buttons](randomizer/button-controls.md) | playing without swinging the controllers |
| [On a real Wii](randomizer/real-wii.md) | the SD card folder, and what differs from Dolphin |
| [Tracker tab](randomizer/check-tracker.md) | how it knows what you can reach |
| [HD textures](randomizer/hd-textures.md) | sharper pictures, made from your own game |
| [Stone Markers](randomizer/marker-scenes.md) | how a marker shows the item it really gives |
| [Readable names](randomizer/names.md) | what areas, checks and enemies are called |

## Archipelago
Shared games, where everyone's items are spread over everyone's games.

| Page | What it is about |
|---|---|
| [Our Archipelago world](archipelago/archipelago-world.md) | the `.apworld`, the client, and how to test them |
| [How Archipelago works](archipelago/archipelago.md) | its logic, and what that means for this game |
| [Locked doors](archipelago/archipelago-locked-doors.md) | doors that need an item, in shared games |
| [Warp shuffle](archipelago/archipelago-warp-shuffle.md) | shuffled doors in shared games |
| [Traps](archipelago/archipelago-traps.md) | trap items and trap link |
| [Death link](archipelago/archipelago-death-link.md) | dying together |

## The game
What was found out about *Spectrobes: Origins* itself. Useful for other mods too.

| Page | What it is about |
|---|---|
| [File formats](game/formats.md) | what the game's files hold and how to read them |
| [Story scripts](game/scripts.md) | the script language and its commands |
| [Story progress](game/story-progress.md) | the story's steps and how the game counts them |
| [Addresses](game/game-code.md) | known functions and data in the game's code and memory |
| [Where new code goes](game/code-patches.md) | free places for patches |
| [Areas and exits](game/exits.md) | every load zone and where it leads |
| [Map positions](game/map-positions.md) | where things stand in an area |
| [Going to an area directly](game/area-warp.md) | how the game loads an area |
| [Every item source](game/items.md) | gifts, deposits, dig spots and codes, by area |
| [Key items and gates](game/key-items.md) | what each key item opens |
| [Key items checked at area load](game/live-key-checks.md) | why some doors open only after leaving and coming back |
| [Enemies](game/enemy-data.md) | their data, and what makes them crash elsewhere |
| [Enemy spawn points](game/spawn-points.md) | where fights start |
| [Log book](game/logbook.md) | how the game records which Spectrobes you found |
| [Menus](game/menus.md) | how the menus are built |
| [Controls, the Lab and moving ground](game/controls-and-lab.md) | how buttons, the Lab and moving platforms work |
| [Card codes](game/card-codes.md) | the 35 codes and what they give |
| [Cheats](game/cheats.md) | cheat codes and how the randomizer adds them |
