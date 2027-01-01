# Shiny colours

New colours for 86 Spectrobes: all except the Komainu line (`S005`) and the Riding Spectrobe (`S034C`). The build makes the new files on your computer from your own game.
Who gets them and how often: [levels-and-colours.md](levels-and-colours.md), *Rare colours*.

Tools: randomizer/new_colours.py, randomizer/rare_colours.py, research/textures.py | See also: [evolution.md](evolution.md), [card-codes.md](../game/card-codes.md), [code-patches.md](../game/code-patches.md), [hd-textures.md](hd-textures.md)

## The colours
- **Everyone: the opposite hue** (turned by 180 degrees: orange becomes blue), as light and as strong as before.
- **Gorz, Gorgan and Gorberus (S024A/B/C): a gold tint**, because they are grey and turning does nothing. Like metal: dark brown shadows to pale yellow lights, by how light a part is (`GOLD_STEPS`). It
  fades out as a part gets a colour of its own (none left from a chroma of 0.25, where max - min of R, G, B is counted from 0 to 1).

## How the game picks a colour
- A Spectrobe's record holds its creature row (+0) and its colour number (+4, 0 = usual). Both are saved.
- `BodyTable` (in `DB/DB.LXMF`, 96 bytes a row) has six names of 16 bytes per species, one for each colour number 0 to 5. `Body_RowForSkin`
  (`0x801FE608`) adds 16 x the number. The name is the file: `CHARA/<name>.LXMF`. Movements and effects (`_KEY`, `_EFF`) are shared with the plain one.
- Most species use only the first name. Numbers already in use:

| Species | Second looks on the disc |
|---|---|
| 13 evolved forms: S000C S002C S011C S013C S014C S016C S019C S021C S023C S024C S025C S026C S027C | 1 = `_CL` |
| S006A/B/C, S009A/B/C | 1 = `_MT` |
| S005A/B/C | 1 to 5 = `_SV _GD _T01 _T02 _T03`: no number free |

## What one new colour needs
1. **The name** in `BodyTable`, always as colour number 2. It has an ending the game knows (`_MT`, or `_CL` where `_MT` is taken): the evolving screen
   (`0x801EF01C`, `0x801F3354`) finds the colour by looking for these endings in the name.
2. **The model**: a copy of the plain file with its textures recoloured. As in the disc's own colour files:
   - the archive's paths carry the new name (`MDL/S008A_MT/S008A_MT.brres`, `.REF`, `_PARAM.BIN`; `_BLM` and the sound keep theirs), and header word
     0x10 grows by 2 for each added letter;
   - the model inside is renamed too: entry text, `MDL0` name (+0x48) and the entry's number, `(length - 1) * 8 + highest bit of the last letter`.
     Whether the game needs this wasn't tested. 26 of the 86 files grow by 32 bytes for it.
3. **The colours**: turning the hue of the stored colours is enough, so nothing is encoded again. That covers CMPR blocks (377 of 393 textures; the order of a block's
   two colours says which kind of block it is, so it is kept) and RGB5A3 pictures and palettes. A few shine, fire and water textures (RGBA8, IA4) stay as they are.
4. **The menu pictures**: `cosmo_data/pic/spe_L`, `spe_S` and `cosmo_menu/pic2` with the ending added, and the endings in the six
   `MenuSkinEndings` tables (line = colour number).
5. **The evolving screen's pictures** (`LAYOUT/VR/icon_arc`): one small archive per colour, with the picture inside renamed.
6. **The Lab's pictures** are in one archive (`LAYOUT/labo/pic2.arc`): the new ones go at its end (`lab_archive`). One that is missing shows as TV noise.
7. `create="true"` in the Riivolution file, in builds with shiny colours. New files make the disc's file list longer, which needs room in memory
   ([code-patches.md](../game/code-patches.md), *How the heap block works*).

## Limits
- Grey, black and white parts hardly change when the hue turns.
- A build with all of them is about 31 MB bigger. HD texture packs don't match the new textures, so a recoloured Spectrobe shows in normal quality.
- **Setting the number while walking around breaks the child**: it disappears and the game freezes later, with an ordinary Spectrobe too. Set it where
  the record is made or evolves (as *Rare colours* does), or before the save's models load.
- A build for a real Wii has none ([real-wii.md](real-wii.md)). The starting pair and Spectrobes from card codes stay usual.
- A save with shiny ones belongs in the randomizer: the game without it has no such colours. A build without them shows the usual colours.
- An unpacked game folder made by a version before 0.24.0 lacks a few files: Setup asks for the game once more.

## What was checked
- In Dolphin, with a 100% chance and every Spectrobe ticked: awakening a fossil gave a shiny child; child to adult and adult to evolved gave shiny ones, also in the evolving film.
- Right on screen there: the Lab, the pause menu's Line Up, the portrait, the child walking along, one of them in a fight. Saved and loaded again: still shiny.
- The same save in a build without shiny colours loads, and shows the usual colours in the Lab and in a fight.
- Every one of the 86 files was compared with its original: only the paths, the name and the colours differ.
- **Not checked:** the other models on screen, memory to spare in crowded fights, the disc's second looks by awakening.
