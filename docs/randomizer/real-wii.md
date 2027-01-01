# The randomizer on a real Wii

The randomizer can make a folder for an SD card, which the Riivolution channel on a Wii reads. **On a real Wii only the beginning is tested:** all three tests of the guide worked, and the game ran until after the first awakening. The rest has been tried in Dolphin only.

Tools: randomizer/wii_build.py, `randomize.py --wii` | See also: [the guide for testers](../players/wii-guide.txt), [code-patches.md](../game/code-patches.md), [menus.md](../game/menus.md)

It is for solo games. Not there on a Wii: Archipelago, the live Tracker tab, the keyboard and Xbox moves, the shiny colours (**Build for a real Wii** unticks them in the window), and the HD textures. Options are changed in the
settings window on a PC; then the game is built and copied again.

## How it is made
- `randomize.py --wii`, or the window's **Build for a real Wii**, makes the usual build with `keyboard_moves` off. It then writes
  `output/randomizer/Wii SD card/`, whose two folders go to the top of the SD card. With the window's Archipelago section ticked it still makes a solo game, and says so.
- What the channel lists under "Randomizer" (`CHOICES`), and what each choice changes:

| No. | Choice | Changed files | Our code | Skipped start screens |
|---|---|---|---|---|
| 1 | Whole randomizer | yes | yes | yes |
| 2 | Normal start screens | yes | yes | no |
| 3 | Test 1 - start only | no | no | yes |
| 4 | Test 2 - files only | yes | no | no |

- A second option, "Save on the SD card", keeps the save in `spectrobes-randomizer/save-SEED/`, away from the Wii's own save.
- The files' folder is named after the seed and its contents, so two builds on one card never mix.
- `--wii --play --wii-choice N` starts choice N in Dolphin from that same folder. `python tools/randomizer/wii_build.py` checks a finished folder.
- The folder holds parts of the game. Everyone builds it from their own disc; never pass one on.

## What differs from Dolphin
From the channel's [source](https://github.com/AerialX/rawksd) (a little newer than the released 1.06) and the disc's own files.

| Question | Answer |
|---|---|
| Is our code in memory before the game starts? | Yes: the channel writes `<memory>` after the disc's start program (apploader) has run |
| Is the memory we use empty? | Not on a Wii. The build clears every byte of our heap block that no feature writes |
| Is something else in our heap block? | No. The disc's settings (`bi2.bin`, from `0x8175F880`) are above it. The game's start reads two values there; the build refuses a feature that writes to the first 64 bytes (`BI2`) |
| Does the heap block sit in the same place? | Yes: the end of memory comes from the disc's own apploader (`0x81761880`), and the disc's file list doesn't grow: the Wii build adds no files (`create="false"`), so the shiny colours are off in it |
| Do bigger files work? | Yes: the channel moves a file that grew behind the disc's last one |
| Does the save folder have to exist? | Yes, the channel never makes it. The build has it, empty |
| Can the graphics chip read our textures and models (it needs 32-byte steps)? | Yes, checked in a build |
| Does the channel's own text search touch our code? | No: `/dev/di` is at `0x80780ED8`, outside every change |

## Trying it in Dolphin
Fill the game's memory with random junk before the start, since a Wii's memory doesn't start empty, but leave the disc's settings block alone. With junk there, even the
untouched game hangs at a black screen. Played this way: the start, a new game to story step 1.4.0, fights, digs, area changes, the pause menu, saving to the "card" and loading.
Dolphin's strict cache setting (`AccurateCPUCache`) is no use here: with it even the untouched game stops with an error.

## The HOME button
Skipping the start screens switches the HOME button off, on a real Wii as in Dolphin. The patch below is worked out from the code and from tests in Dolphin
([menus.md](../game/menus.md), *HOME menu*); it is not tested on a Wii.
- **HOME should open its menu with every choice.** For choices 1 and 3, which skip the start screens, the same patch switches it on.
- **Reset should do nothing with choices 1 and 2** (back to the HOME menu): in Dolphin a restart loses our code. Choices 3 and 4 don't have that change, so there
  Reset restarts; what the Riivolution channel does then isn't known.

## Only a real Wii can show
- What the HOME menu and its two buttons do (the section above).
- Reading speed. Files come from the SD card instead of the disc, so loads could take longer or films stutter.
- Saving to a real SD card, and the Wii's own system software in general.
- The processor's real caches, which Dolphin only imitates roughly.
- Whether anything the channel leaves in memory disturbs our code later in the game.
- Other ways to load the patch: USB loaders, a Wii U's Wii mode, a Wii mini.
