# Credits

This randomizer builds on other people's work. Everyone whose guides, research or tools we used
is listed once under **Contributors**. **References** below cites each source and who made it.

## Contributors
- **30johner**: author of the GameFAQs *Spectrobes: Origins* walkthrough
- **DRayNintendo3** (GameFAQs/GameSpot): Card Input Codes info, credited in 30johner's walkthrough
- **libertyernie**: maintainer of BrawlTools / BrawlBox
- **Cuyler36**: Ghidra GameCube/Wii loader
- **National Security Agency**: Ghidra
- **Dolphin Emulator Project**: Dolphin and DolphinTool
- **Xintao Wang** (xinntao) and contributors: Real-ESRGAN, the AI upscaler
- **shiiion** and contributors: PrimeHack, the Dolphin version for Metroid Prime with mouse and keyboard
- **Eclipse Adoptium**: Temurin Java runtime used to run Ghidra
- **zGlunkus** ([u/zGlunkus](https://www.reddit.com/user/zGlunkus/) on Reddit): author of the
  Spectrobes: Origins file-structure post and the mod guides on Google Docs
- **Thomas83Lin**: author of the Spectrobes: Origins Gecko cheat codes (`tools/live/cheats.py`)
- **RiiConnect24 / codes.rc24.xyz**: hosts the Gecko code database
- **GameHacking.org**: the cheat-code database codes.rc24.xyz takes its codes from
- **tueidj**, **Tempus** and **megazig**: Riivolution, with AerialX
- **devkitPro** and contributors: libogc, the library Wii homebrew is built with
- **Wii Hacks Guide contributors**: the guide to homebrew on a Wii
- **AerialX**: Riivolution and its wiki (the archive is hosted on AerialX's GitHub; the wiki
  pages themselves don't name an author)
- **Archipelago contributors** ([ArchipelagoMW](https://github.com/ArchipelagoMW/Archipelago)):
  the Archipelago multiworld randomizer, its docs and its worlds (incl. APQuest and The Wind Waker)
- **Krista Corkos** and **Christopher Wilson**: the Archipelago logo (© 2022)
- **ZSR and the Ocarina of Time Randomizer staff**: Ocarina of Time Randomizer and its wiki
- **clover**, **Icebound777** and **Pronyo**: Paper Mario 64 Open World randomizer
- **LLCOOLT**: Paper Cut, a Paper Mario: The Thousand-Year Door port with a randomizer
- **KittyPBoxx** and **Sabata** (testing): GBAXG, a Pokémon warp randomizer

## Official testers
- **NAM_Inki** ([u/NAM_Inki](https://www.reddit.com/user/NAM_Inki/) on Reddit): the first test on a real Wii

## References
| Reference | What we used it for | Contributors |
|---|---|---|
| [Spectrobes: Origins – Walkthrough (GameFAQs, v2.55)](https://gamefaqs.gamespot.com/wii/958279-spectrobes-origins/faqs/57606) | Game facts: mechanics, characters, items, types, locations, evolution rules (`docs/randomizer/evolution.md`), the card-input code list (`docs/game/card-codes.md`), the controls list used to pick the cheat button combos (`docs/game/cheats.md`), the Lost Memo and Property Barrier lists used to place and check the fixed fossil spots (`docs/randomizer/fossils.md`). We look things up only; the guide's text isn't copied, because its author reserves anything not credited to others. | 30johner, DRayNintendo3 |
| [r/SpectrobesModding: Spectrobes: Origins file structure](https://www.reddit.com/r/SpectrobesModding/comments/x1y0k0/spectrobes_origins_file_structure/) | What each game folder holds; DB tables are read from `DB.LXMF` | zGlunkus |
| [Spectrobes: Origins Mod Setup Guide, Riivolution method](https://docs.google.com/document/d/1SUT9BRJVAVm8jESGTUhiGJpbO8fJZ6l_D6xDAqrUewk/) | Folder layout for loading replacement files with Riivolution | zGlunkus |
| [Spectrobes: Origins Mod Creation Guide](https://docs.google.com/document/d/1TSKyri138BW37HSBFKlJ5s9fevNb0dChwUu4P-D137w/) and [WiiScrubber method](https://docs.google.com/document/d/18-R6tVEml3i2Ui__5rs_XCnHHOCiVQDRbzE7rJRyCkE/) | Background on the game's file formats and mod setup | zGlunkus |
| [Gecko codes for Spectrobes: Origins, RXXE4Q (codes.rc24.xyz)](https://codes.rc24.xyz/txt.php?txt=RXXE4Q) | All cheat codes in `tools/live/cheats.py` / `docs/game/cheats.md` (US versions; we added button-combo wrappers) | Thomas83Lin, RiiConnect24 / codes.rc24.xyz, [GameHacking.org](https://gamehacking.org/) (source of the codes; shares them for anyone to use) |
| [Riivolution wiki (archive)](https://aerialx.github.io/rvlution.net/wiki/Main_Page/) | Patch XML format that delivers the randomizer's files | AerialX |
| [Riivolution source (rawksd)](https://github.com/AerialX/rawksd) and [libogc](https://github.com/devkitPro/libogc) | How the channel applies files, memory changes and the save folder on a real Wii, for `docs/randomizer/real-wii.md` and `wii_build.py` (read only, no code copied) | AerialX, tueidj, Tempus, megazig; devkitPro and contributors |
| [Wii Hacks Guide](https://wii.hacks.guide/) | Linked in `docs/players/wii-guide.txt` for the Homebrew Channel | Wii Hacks Guide contributors |
| [Dolphin](https://dolphin-emu.org/) | Running and testing the game; `DolphinTool` extracts its files; debugger. Its [source](https://github.com/dolphin-emu/dolphin) (how it handles input and swings), for `docs/randomizer/button-controls.md`; how it names and loads custom textures, for `docs/randomizer/hd-textures.md` and `tools/research/textures.py` (written new, no code copied) | Dolphin Emulator Project |
| [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) | Makes the HD textures (`docs/randomizer/hd-textures.md`); not included here, the settings window downloads it when a player asks for them | Xintao Wang and contributors |
| [PrimeHack](https://github.com/shiiion/dolphin) (source: `SpringballButton.cpp`, `ContextSensitiveControls.cpp`) | How it turns a Wii Remote flick into a key, compared with our way (`docs/randomizer/button-controls.md`); no code copied | shiiion and contributors |
| [Ghidra](https://github.com/NationalSecurityAgency/ghidra) and [Ghidra-GameCube-Loader](https://github.com/Cuyler36/Ghidra-GameCube-Loader) | Decompiling `main.dol` to study the cross-family crash | National Security Agency, Cuyler36 |
| [Eclipse Temurin JDK](https://adoptium.net/) | Java runtime for Ghidra | Eclipse Adoptium |
| [Archipelago](https://github.com/ArchipelagoMW/Archipelago) (docs, `BaseClasses.py`, `Fill.py`, `entrance_rando.py`, worlds `apquest` and `tww`; for traps `smw`, `sa2b`, `celeste_open_world`, `lingo` and `jakanddaxter`; MIT license) | How AP logic, item fill and Dolphin clients work, summarised in `docs/archipelago/archipelago.md` and `docs/archipelago/archipelago-warp-shuffle.md`; how worlds do trap items (`docs/archipelago/archipelago-traps.md`); the world, options and `.apworld` guides for our own world (`docs/archipelago/archipelago-world.md`); death link (`CommonClient.py`, `Options.py`), in `docs/archipelago/archipelago-death-link.md` | Archipelago contributors |
| [Archipelago logo](https://github.com/ArchipelagoMW/Archipelago) ([CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/), as stated in the licence files of its worlds `cv64`, `lufia2ac` and `cvcotm`) | The look of the Archipelago Item (`tools/randomizer/ap_item.py`): its six balls and colours, adapted: made 3D, shaded, stronger colours. Not for commercial use. | Krista Corkos, Christopher Wilson |
| [BrawlTools / BrawlBox](https://github.com/libertyernie/brawltools/releases/) | Listed as a model/texture viewer (optional) | libertyernie |
| [Ocarina of Time Randomizer wiki](https://wiki.ootrandomizer.com/index.php?title=Readme), [PMR-SeedGenerator](https://github.com/icebound777/PMR-SeedGenerator), [Paper Cut](https://github.com/LLCOOLT/paper-cut/releases), [GBAXG](https://github.com/KittyPBoxx/GBAXG) | How other randomizers with a strict story open areas early, compared for `docs/randomizer/warp-shuffle.md`; their pages only, no code read or copied | ZSR and staff; clover, Icebound777, Pronyo; LLCOOLT; KittyPBoxx, Sabata |
