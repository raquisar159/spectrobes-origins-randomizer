# Spectrobes: Origins Randomizer

A randomizer for the Wii game *Spectrobes: Origins* (USA version, game ID `RXXE4Q`), played in the
[Dolphin emulator](https://dolphin-emu.org/) or on a real Wii. It shuffles what you find and what you fight, so every
playthrough is different. Play alone, or with others through [Archipelago](https://archipelago.gg/).

**Not tested yet:** the optional buttons for Xbox-type controllers. The keyboard keys do the same moves.
On a real Wii only the beginning of the game is tested: it runs. Save often, and please report problems under *Issues*.

**No game files are included.** You need your own copy of the game.

## Play
1. Download the `.zip` under **Releases** and unpack it.
2. Open `START HERE.txt` in it and follow the steps ([the same guide online](docs/players/start-guide.txt)).

You need a 64-bit Windows 10 or 11 PC, your own copy of the game (USA) as a file, and a recent Dolphin.
You don't need Python. Windows may warn about the program because it isn't signed.

**On a real Wii:** *Build for a real Wii* in the program's window makes a folder for an SD card. You play it with your own game disc,
on a Wii with the Homebrew Channel and the Riivolution channel. `REAL WII.txt` in the `.zip` has the steps ([the same guide online](docs/players/wii-guide.txt)).
Solo games only, and without shiny colours, HD textures and the live tracker. You still need the PC and Dolphin to build the game.

**With others:** the `.zip` also holds `spectrobes_origins.apworld` for shared Archipelago games. The last part of the guide has the steps.

## What it can shuffle
You choose in the program's window:
- **items:** gifts, Stone Markers, mineral deposits, dig spots, key items
- **fossils:** which Spectrobe a dig spot gives
- **evolutions:** what each child Spectrobe grows into
- **passive skills:** the skill each adult and evolved Spectrobe has built in
- **colours:** now and then a Spectrobe gets other colours than usual, from the game or made new
- **the starting pair:** random, the game's own, or already evolved
- **enemies:** other families in each area, in story fights, or across the whole game
- **load zones:** which door leads where, within a planet or across planets

Enemies always trade places with others of their own family; that has no switch. Where enemies stand never changes.

Every seed can be finished: the randomizer checks that before it builds. The *Tracker* tab shows which checks you can reach.

## Find your way
| You want to | Go to |
|---|---|
| play | [the start guide](docs/players/start-guide.txt) |
| know how an option or a tab works | [docs/randomizer](docs/README.md#the-randomizer) |
| know how shared games work | [docs/archipelago](docs/README.md#archipelago) |
| learn how the game works inside | [docs/game](docs/README.md#the-game) |
| look at the code | [tools/](tools), and [apworld/](apworld/spectrobes_origins) for the Archipelago world |

## Run it from the source
Needs Python 3 on Windows; no other packages.
- `Randomizer.pyw` opens the window. The first time, it asks for your game file and your Dolphin folder.
- After that, `python tools/randomizer/randomize.py --play` does the same without the window
  (`--seed N` picks a certain seed).
- `python tools/sr.py` lists every tool; `python tools/sr.py NAME --help` explains one.
- `python tools/sr.py build_exe` makes the `.exe` (needs PyInstaller, and Pillow for the HD textures tab);
  `python tools/sr.py apworld` packs the Archipelago world.

## Licence and credits
Our own code is under the MIT licence; [LICENSE](LICENSE) lists what isn't covered by it. The Archipelago
Item's look adapts the Archipelago logo (CC BY-NC 4.0: credit, no commercial use). The project builds on many
other people's work: see [CREDITS.md](CREDITS.md). It is made with a lot of help from Claude, Anthropic's AI assistant.

A fan project, not connected to the makers or publishers of Spectrobes. *Spectrobes: Origins* belongs to its owners.
