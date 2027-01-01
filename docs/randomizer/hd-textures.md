# HD textures

Tools: research/textures.py, research/hd_pack.py, randomizer/hd_textures.py, randomizer/hd_tab.py | See also: [formats.md](../game/formats.md), [settings-window.md](settings-window.md)

The *HD textures* tab makes sharper pictures from your own copy of the game with an AI upscaler, and Dolphin shows them in place of
the game's. The game isn't changed, and it works together with the randomizer. This page explains how that works and what limits it has.

## The HD textures tab
The tab is `hd_tab.py`, the work `hd_textures.py`, in a process of its own with a low priority.

- **Steps:** download Real-ESRGAN (45 MB, checksum compared), unpack seven picture folders of the player's game (with the areas also `Fld`, `Gimmick` and
  `List` of `STAGE`, 1.8 GB), `hd_pack.build()`, move the
  pack to `Load/Textures/RXXE4Q/randomizer-hd`, set `HiresTextures` and (a tick box; only if still 1x) `InternalResolution = 3` in `GFX.ini`.
- **Time and space** on an RTX 5070: about 15 minutes, or about half an hour when the processor is busy with other things; a pack of about 1.7 GB and up to 8 GB in use while it works. Other graphics cards are untested.
- **Landscapes** (the areas): a tick box, off by default, since the gain is modest. `area_files()` reads the stage lists from the player's own
  unpacked files. About 40 minutes more; the pack grows to 3.6 GB. The tab asks for 30 GB free: an estimate, with room to spare.
  Adding them later makes everything again, because the enlarged pictures are deleted once the pack is installed.
- **Remove from Dolphin** deletes only that folder and puts both settings back. Other packs stay.
- **Another pack already in `RXXE4Q`** isn't replaced: the tab says so before it starts and installs beside it. Where both have a picture, either may show.
- **Safety:** waits while Dolphin runs; stops at the upscaler's first error, or when most of a batch comes back broken; installs nothing
  if over 10% of the pictures differ too much. Stop ends the upscaler at once; finished pictures are kept for the next time.
- **Graphics card:** the upscaler picks it, since on a laptop number 0 can be the slow built-in one.
- **Not offered:** choosing kinds of pictures other than the areas, the model, the size, or a resolution other
  than 3x (Dolphin's own settings do that).

## Sharing
The textures belong to the game's owners, and an upscaled one is still their picture. **Never commit or upload dumped, exported or
upscaled textures.** Packs for other games are shared openly by fans, but that is not permission. Scripts that make the pack from a player's
own copy of the game hold no game data: the way this randomizer works too.

## How Dolphin swaps textures
| | Dolphin's custom textures (used here) | New textures in the game's files (Riivolution) |
|---|---|---|
| Changes the game | no | yes, replaced files |
| Size limit | the graphics card; 4x and 8x worked | the Wii's: 1024x1024 a texture, and its small memory (general Wii knowledge, not tried) |
| Formats | PNG or DDS, full colour | the game's own, e.g. 256 colours in most menu pictures |
| Work | a folder of pictures | a writer for each file type, and memory trouble in big areas |
| With the randomizer | separate folder, nothing to merge | the same files as the randomizer's: each would need merging |
| Works on a real Wii | no | yes |

- **Folder:** `Load/Textures/RXXE4Q/` in Dolphin's user folder; subfolders are fine.
- **Settings:** Graphics > Advanced: *Load Custom Textures* (`HiresTextures` in `GFX.ini`, `[Settings]`), *Dump Textures*
  (`DumpTextures`, writes to `Dump/Textures/RXXE4Q/`), *Prefetch Custom Textures* (`CacheHiresTextures`: loads all at the start,
  so not for a big pack). All off by default. HD textures only show at a raised internal resolution, such as 3x.
- **Next to the randomizer:** both work together. Pictures the randomizer makes itself ("Key Items",
  the Archipelago Item) have contents of their own, so names of their own: without an HD version they simply stay as they are. The "Key Items"
  label has one: `built_label()` in `tools/research/hd_pack.py` draws it as the build does. A picture
  the randomizer moves to another item keeps its name and its HD version.
- **What Dolphin takes** (version 2612): any PNG, always unpacked to 4 bytes a pixel; DDS as BC1, BC2, BC3,
  BC7 or plain, sides a multiple of 4, smaller copies inside. With a `.png` and a `.dds` of one name only one counts.

## Names
`tex1_<width>x<height>[_m]_<hash of the pixels>[_<hash of the palette>]_<format>.png`. The hash depends only on the contents, so names are
the same in every run, on every computer, and in every seed. A picture used in ten places needs one file. `textures.py` works the names
out from the game's files, so nobody has to play the whole game to collect them.

**Checked** against Dolphin's own dump of Haven Village: 331 of 352 names match exactly. Of the other 21:
- 9 differ only in `_m`. Dolphin adds it when the game asks for smaller copies, which the texture itself doesn't show. A pack can hold both names.
- 2 have the same pixels but a palette we don't match (format 10).
- 10 are not in the files as such; 4 of these are 64x1024 and look by size like text drawn by the game.

What can go wrong:
- **Palette textures:** the same picture with another palette has another name. `$` in place of the palette's hash matches any palette
  (from Dolphin's source, not tried), but then all of them look the same.
- **Mipmaps** (smaller copies for far away): a texture with `_m` can bring its own as `_mip1`, `_mip2`, ... or inside a DDS. A plain PNG
  loads without them; `hd_pack.py` makes them.
- **Animated ones:** pictures shown one after another each need their own file. Films are videos: never replace their frames.
- **Changed colours:** if a mod changes one pixel, the name changes and the HD version no longer shows.

## What textures there are
`python tools/sr.py textures count` (about 5 seconds). 42,052 textures, 12,339 different ones; leftover files not counted.
Size = the longer side in pixels.

| Kind | Different | up to 64 | to 128 | to 256 | over 256 | Megapixels | Gain |
|---|---|---|---|---|---|---|---|
| Areas | 5,681 | 455 | 1,358 | 1,926 | 1,942 | 610 | small to medium: 1,364 are 512x512 |
| Menus and text | 4,728 | 1,607 | 1,386 | 723 | 1,012 | 104 | **biggest**: shown flat and close; 7 languages |
| Effects | 475 | 341 | 73 | 42 | 19 | 8 | small: soft on purpose |
| Spectrobes | 469 | 17 | 8 | 444 | 0 | 29 | medium |
| Enemies and bosses | 394 | 32 | 58 | 303 | 1 | 21 | medium |
| People and other characters | 321 | 3 | 132 | 168 | 18 | 18 | medium, faces most |
| Items, weapons, fossils | 271 | 66 | 116 | 38 | 51 | 17 | medium |

Models are nearly all CMPR (compressed, blocky up close); menus are mostly C8 (256 colours).

## How the pack is made
`python tools/sr.py hd_pack --upscaler FOLDER` makes it in `output/hd-pack/RXXE4Q/` from the command line; `--areas` adds the landscapes.
The upscaler is [Real-ESRGAN ncnn](https://github.com/xinntao/Real-ESRGAN) (BSD-3 / MIT, a portable zip).
Left out: effects (but for the snowflake), and menus in the six languages the US game doesn't read.

- **Models** (`recipe()`): `realesr-animevideov3` for menus (the others put scribbles into small numbers with soft shadows),
  `realesrgan-x4plus` for areas, enemies, bosses, stone and the fossils' item cards (the anime model wipes grass and stone grain away and turns rough skin into glassy streaks),
  `realesrgan-x4plus-anime` for the rest: crisp lines that suit the game's drawn look.
- **Transparency** is enlarged apart from the colour, so see-through edges are sharp too.
- **Pictures 8 pixels thin crash the upscaler and the NVIDIA driver with it** (Windows restarts the driver: the whole PC hangs for
  seconds). The program then writes noise for the rest of the batch and reports no error. A 16 pixel border round each picture
  prevents it. **Don't run it while you play.**
- **Batches:** 48 pictures at a time. The upscaler starts anew for each batch, so batches of 8 take ten times as long on a busy processor.
- **Priority:** the upscaler always runs at normal priority; at a low one it can stand still.
- **Check:** each result is made small again and compared with the original; one that differs too much gets the difference back
  (`give_back()`), and one that is still wrong is only plainly enlarged.
- **Shared pictures:** 33 are in an item and in an area. `by_file()` keeps the item's at 4x, with all the smaller copies the area needs.

### Letters, digits and stone
Some pictures need more than the upscaler alone:

| Picture | What goes wrong | What the pack does |
|---|---|---|
| Running text: name keyboard, talks, boxes, menus | it is drawn from the letter sheets in `FONT/*.brfnt`, not from the menu pictures | `textures.py` reads them (195 sheets); the `debug` fonts are left out |
| Level numbers and counts | the upscaler makes most digits crisp but too bright | all digits get `give_back()`, so a set of ten is made one way: crisp, and as bright as the game's |
| The glass buttons of the name keyboard | their see-through colours have only 16 shades, and the upscaler draws a line at every step | `smooth_steps()` blurs the steps first, by no more than half a shade |
| Fossils, rocks, and their icons in the Lab and in Excavated Items | the models for drawings wipe the grain away | the photo model, and `give_back()` |
| The speech bubble | the upscaler thins the cream line of the box's corner, which the game stretches along the whole box, so the tail looks pasted on | `give_back()` |
| The cloths over Haven Village (`S15_cloth_01`) | four share 256x256 pixels: a coarse weave, and holes that are there or not | `cloth()` takes the old weave off, enlarges 4x, and draws finer threads and smooth tears |
| The walls of the first Stone Marker's cave | one soft picture (`s01_04_najia_03`, the left half of 256x512): an upscaler finds nothing to sharpen | `rocky()` enlarges it 4x and adds the grain of a cliff of the same area (`s01_04_cliff_04`, its part without grass) |
| Light blue squares in the air where it snows | a snowflake close to the camera: its picture (`LAYOUT/effect/snow.tpl`, 8x8) isn't fully see-through at its rim, so the edge shows, also without the pack | `flake()` draws it at 64x64, fading to nothing before the edge, without the upscaler. Checked in Kamtoga's Camp; other snowy areas are not verified in the game |
| See-through colours on something drawn solid, such as the shine of the player's ship | the colours there do show, so replacing them makes stripes | `drawn_solid()` in `textures.py` finds such materials, and their colours are kept. It reads every model: five leftover ones in `KASEKI` are of format version 9 (all others: 11), with tables that stand earlier, and `layers()` reads both |
| The item cards of fossils | the models for drawings wipe the grain away | the photo model alone: `give_back()` would bring back the dots in the blue background |

- **Always in the pack:** the two pictures of the village's cloths and the cave's, also without the landscapes (`ALWAYS` in `hd_pack.py`). The tab
  then unpacks only their three small files of `STAGE` (2 MB).
- **The Rock Block stays soft:** all blocks share one 512x512 sheet (`EXCAVATE/kaseki_512_F.tpl`), stretched wide over the cube.
- **Edges of stone:** the photo model takes a border of repeated pixels for a pattern and draws it inwards as stripes. Stone gets a mirrored
  border (`bordered(mirror=True)`), and so do large area pictures (below).
- **No new detail:** the icons are 124x84 pixels and the cards 128x128. They get grain and clean edges, but nothing that the game doesn't have.
  The fossil cards that the build draws itself (`fossil_pictures.py`) aren't in the pack.
- **An installed pack doesn't change by itself:** it has to be made again.

### Areas (ground, walls, trees)
- **At 2x, not 4x:** about 85% of the ground on screen uses copies smaller than the original picture, 3% the 2x one and 6% the 4x one.
- **Which:** 3,059 pictures, 307 megapixels, about half of what is in `STAGE/`. The game's stage lists never name the other files. The
  grey pictures (light, shadow, masks) stay as they are.
- **Lost grain:** the model smears parts of grass, so `give_back()` adds what got lost at the original's own size back in.
- **Flicker:** each picture gets its smaller copies (`_mip1`, ...). Dolphin uses them even where the game's texture has none.
- **Seams:** nearly all area textures are set to repeat, but not all have edges that fit. Where both hold, the border is filled from the other
  side of the picture.
- **Edges:** with a border of repeated pixels, the outermost 2 to 4 pixels come out as short streaks on grass, earth and rock, and a band of
  about 100 pixels along the edge gets too grainy. So area pictures of 128 pixels and up (`MIRROR_FROM`) go on as in a mirror on the sides that
  don't repeat. In some smaller ones that costs grain in the middle, so those keep the plain border. Enemies and bosses do too, as they
  hardly have the streaks. The difference is small and hard to see in the game.
- **Loading** is no slower. Dolphin loads the pictures in the background, so some ground can come in just after arriving.

### File size
Pictures are stored as **gently rounded PNG** (`small()` in `hd_pack.py`): a little over half the size, with no visible difference.
- The lowest bits of an AI picture are noise, which PNG can't compress. Colours go to steps of 4 of 255 where a picture is
  busy, of 2 where it is smooth. The transparency of solid pictures goes, and so does the colour of see-through parts 8 pixels or more
  from anything seen.
- Compression level 6: 9 is 8% smaller but takes 8 times as long to write.
- **DDS** (BC1, BC3) would be smaller still and use about half the graphics memory (193 MB against 408-412 MB after three areas), but leaves blotches on dark cloth.

## What the pack can't mend
- **Faint squares round sparkles and fireflies** come from the raised resolution: the game blurs a small copy of the picture for its glow, made for
  the Wii's size. Dolphin's graphics mods "All Games Blurred Bloom" (round and small) and "All Games Native Resolution Bloom" (the wide, soft
  glow of the Wii) take them away. Tick one of them and "Spectrobes Origins" in the game's properties, *Graphics Mods*, with "Enable Graphics
  Mods" on. Turning "Scaled EFB Copy" off instead makes the whole picture coarse.
- **The game's own, also without the pack:** the straight lower edge of a dig's glow, and Rallen's boxy shadow.
- **Known limit:** for a picture that several files share, only the materials of the one file it is taken from are looked at.

## Making your own pictures
1. `python tools/sr.py textures export WORD output/hd-sample/original` writes the originals under their Dolphin names.
2. Make new pictures with the same file names. For the upscaler:
   `realesrgan-ncnn-vulkan.exe -i ORIGINALS -o NEW -n realesrgan-x4plus-anime -m models`.
3. Put them in `Load/Textures/RXXE4Q/` in Dolphin's user folder, and switch on *Load Custom Textures* and a 3x internal resolution.

Plain enlarging with a filter makes no visible difference: new detail has to come from an AI model or from redrawing.

## Limits and open questions
- How AI-upscaled areas look while moving, and whether far ground flickers.
- Speed and graphics memory in a long game with thousands of HD textures.
- Where Dolphin finds the 10 textures that aren't in the files, and whether effects can be done without looking wrong.
- The scan symbol beside the A button stays soft.
