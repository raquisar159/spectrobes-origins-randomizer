# Settings window, options and settings files

Tools: randomizer/window.py, randomizer/options.py, randomizer/settings.py, randomizer/check_count.py, randomizer/setup.py, randomizer/theme.py, randomizer/still_picture.py, randomizer/scroll_area.py, randomizer/progress.py, randomizer/make_icon.py, randomizer/build_exe.py, randomizer/seed_file.py | See also: [check-tracker.md](check-tracker.md), [logic.md](logic.md), [archipelago.md](../archipelago/archipelago.md)

How the program's window works, what a settings file looks like, how to add an option, and what is in the `.exe`.

## The window
- **`Randomizer.pyw`** (project folder): double-click to open the window. `.pyw` = Python without a
  console window. Needs Python 3 installed; the `.exe` (*The .exe*, below) doesn't.
- **`window.py`**: the window (tkinter, part of Python's standard library). It has a seed box with a
  dice button, a tick box, drop-down or slider per option, and Build + play as the main button, with Build,
  Build + install, Build for a real Wii ([real-wii.md](real-wii.md)), Uninstall and the rest smaller below it. Build messages show at the bottom. Hover over an option to see its help line. A
  seed change asks first, because saves would get other adult and evolved Spectrobes. It
  remembers the last settings in `output/settings.yaml` and can load or save any `.yaml` file.
- **What is on at first:** the defaults in `options.py`.
  They hold for the command line and the Archipelago world too. A saved file names every option, so it keeps its own values; only a first
  start, "Reset to standard" and options a file doesn't name use them. `--NAME` and `--no-NAME` both work, whatever the default is.
- **Only rows that matter show.** Lists in `options.py` say how; option names,
  settings files, flags and the Archipelago world know nothing of them:
  - `SECTIONS`: the window's boxes and the order in them: what gets shuffled, what doors need, and game tweaks that
    shuffle nothing apart. Only the window uses it; the `group` of an option still decides its place in a settings file.
  - `ONLY_WITH`: where new enemies come from, and mixing them, show only with "Other enemies in each area" or "... in story fights" on; card-code Spectrobes only with "Shuffle evolutions"; the two "Enter areas early" options only with shuffled load zones.
  - `ONE_OF`: at most one can be on; ticking one unticks the other (the two "Enter areas early" options; "Key items at any check" and "Key items
    in important places").
  - `MERGED`: "Find planets, Shards and Cubes in order" and "Locked doors that need an item" are drop-downs that each set three options:
    All, None, or a tick for each. The list stays open while you tick, and a mix shows as "2 of 3".
    "Second looks from the game" and "Shiny colours" are drop-downs of the same kind, with a tick for each Spectrobe. The first tick sets a chance of 10% if it was 0.
    It is kept on top, as Tk's own drop-down lists are: Windows gives a window without a title bar no owner, and Tk's `transient` would put it
    underneath, where no tick can be clicked. It closes when another program comes in front, and help boxes show below it.
  - `NEEDS`, `NOT_WITH`: an option another setting switches off is greyed out, and its help says why; it keeps its value.
    "Battle team slots need an item", "Extra search team slots are items" and "Card-code weapons are items" too, when there is no room for their items (`item_doors.NEW_ITEMS`).
    For the locked doors these are `item_doors.settle`'s rules.
- **A live number of checks** beside Build + play (`check_count.py`): "249 checks", new at every tick or slider move.
  With weights it is an average and the range, "About 205 checks (180 to 222, the seed decides)", also in the weights editor while a slider
  moves. Only eight kinds of options change it; the average is over the same 400 seeds each time, so it doesn't flicker.
- **Reset to standard** (bottom row): lists what is changed, also hidden options, asks, and puts every option and weight back.
  The seed and the player name stay.
- **The Tracker tab** (`tracker_tab.py`): the last build's checks and area maps while you play ([check-tracker.md](check-tracker.md)).
- **The Keys tab** (`keys_tab.py`): which keyboard key or controller button does which swing, a check box to switch them off, and whether the running game takes them ([button-controls.md](button-controls.md)).
- **The HD textures tab** (`hd_tab.py`): makes and installs sharper pictures ([hd-textures.md](hd-textures.md), *The HD textures tab*). Changes no seed or setting here.
- **Dark mode** (`theme.py`): the tick box beside the tabs switches at once and is kept in `output/window.json`; a first start follows
  Windows' own light or dark setting. Light is Windows' own look; it can't be recoloured, so dark is Tk's "clam" look in our colours.
  - Colours set by hand must have a light and a dark one (`theme.COLORS`; the map's are `tracker_tab.MAP`). A new pop-up calls `theme.dress(self)`.
  - Windows' own file pickers and message boxes stay light.
  - "Clam" crosses its tick boxes with an X; ours are small pictures with a tick mark, as in the light look (`theme.tick_boxes`).

### The Archipelago section
- A tick box, off at a first start. Off: its options are hidden and saved at their defaults, and what
  was picked waits in `output/archipelago-off.yaml`; loading a file that uses them turns it on. Your name there goes in
  every saved file (`name:`; "Player" if empty, 16 characters at most, as in Archipelago). *Save .yaml...* and *Load .yaml...* are there too.
- **Options:** traps, trap link, death link, accessibility and progression balancing: the `multiworld` group in
  `options.py` (a build ignores them). The last two are Archipelago's own, so our world doesn't define them.
  Progression balancing is a slider from 0 to 99; files may also say `disabled` (0), `normal` (50) or `extreme` (99).
  A new option of the world goes in both places.
- **Open the Archipelago client** goes through Archipelago's Launcher
  (`setup.start_client`); the folder comes from the optional box in Setup (`archipelago_dir` in `config.json`), else from the installed
  Archipelago, and it says so if Archipelago or our world is missing or the world has another version.
- **Make the shared game...** is for the host. It lists the players' `.yaml` files beside the `.exe` and
  in the folders there (or in a folder you pick), runs Archipelago's own generator on copies of them, and puts the server's zip and the player's own
  `.apspectrobes` beside the `.exe`. When it fails, the log shows the generator's reason. Every player's game must be in that Archipelago.
- **Play the shared game** takes the only `.apspectrobes` file beside the `.exe` (asks when there are none or several) and starts Archipelago's
  launcher with it, so the client builds and starts that game. When an Archipelago server runs on this computer (port 38281 is taken), this and
  *Open the Archipelago client* also give the client `localhost:38281`, unless the file has an address of its own. Needed because Windows links no program to that file type.

### Drawing
- **Columns:** each group puts its options in as many columns as fit the window's width, up to 4 (`Window.arrange`).
  It opens at 1150x900 or what the screen has room for (`opening_size`).
  The rows move once the size has stopped changing for 0.08 s, counted only while the window isn't busy drawing (`Window.pause`).
- **The screen's scaling:** `theme.real_pixels` tells Windows that the program scales itself; otherwise Windows stretches a picture of it
  and the words are soft. Letters follow by themselves, but every size in pixels must go through `theme.px()`. It uses the main screen's
  scaling: on a second screen with another one, Windows still stretches.
- **The build buttons always show:** with little room the log shrinks to three lines (`LOG_LEAST`), then the options scroll
  (`Window.make_room`, `scroll_area.py`). While they do, the wheel moves the page and never changes a drop-down under it. The Keys and
  HD textures tabs don't scroll.
- **A progress bar for the build**, in the free space right of the lower buttons (`BuildBar`). It shows the real state:
  `randomize.build` names each stage of `progress.py`, and the slow loops (markers, team slot crystals, item pictures) report each
  finished piece. The first build after the program starts takes about 20 s, later ones about 2 s, as the pictures are kept. In a narrow
  window only the percentage shows, then "Finished" or "Failed". A new slow step in the build needs a stage or `progress.part`, or the
  bar stands still. "Play the shared game" builds in Archipelago's client, so the bar doesn't show that one. The HD textures tab has
  its own bar.
- **Resizing draws only what changed** (`draw_only_changes`): Tk tells Windows to draw every widget again at each step. Without
  that, a step on the Randomizer tab takes about 8 ms, not 75-105.
- **Moving waits for the screen** (`Window.moved`): for each step of a move, Windows works through every widget, hidden ones and other
  tabs too, and with some 300 of them it falls behind. So each step waits for the next picture (`DwmFlush`). Others met this limit
  without a fix ([wxWidgets 23160](https://github.com/wxWidgets/wxWidgets/issues/23160)). To measure it, count `DwmFlush` returns: the
  program itself answers in 1-3 ms all along.
- **A picture is dragged, not the widgets** (`still_picture.py`): waiting alone is not enough on a busy computer. There Windows took 17 ms per picture with no
  widgets, 33 with 100, 69 with 300 and 118 with 600. Hidden and unmapped widgets count too; only taking them out of the window (`SetParent`) helps. So while a
  mouse button is down, a picture of the inside covers the window and the widgets are elsewhere: about 58 pictures a second, not 14. A new size or letting go
  brings them back.
- **Help boxes:** the mouse crossing a drop-down's edge reports "enter" twice, so a second box must not open over the first.

## The code behind it
- **`options.py`**: **the one list of options**. Each has a name (its key in a settings file),
  kind, default, label, help and group (`game`, `checks`, `multiworld`, `test`). Kinds: `bool` (tick box), `int`
  and `text` (a box), `range` (a slider between `low` and `high`), `picks` (a drop-down of names to tick: `all`, `none` or `Leo, Gorz`), `choice` (a drop-down: `choices` are values or `(value, label)` pairs; the
  value goes in settings files and flags, e.g. `starters: original` / `--starters original`, the
  label in the window; anything else stops with a message). `randomize.py`'s flags, the
  window and settings files are all made from it. `used=False` marks an option the build doesn't
  use yet (none today): the window greys it out, and settings files keep it.
- **`settings.py`**: reads and writes settings files shaped like Archipelago's player YAML
  (`name`, `game`, then the options under the game's name). It's our own small reader, because
  the standard library has no YAML. Options can have weights (*Weights*, below). Unknown names and bad weights stop with a message naming the line.
  `randomize.py --settings FILE` builds from one, and `--save-settings FILE` writes one.
- **`setup.py`**: first-time setup. It checks the game file is RXXE4Q (`DolphinTool header -j`)
  and that the Dolphin folder has DolphinTool.exe and Dolphin.exe, saves the game file and DolphinTool in
  `config.json`, and unpacks only `NEEDED`. A saved folder that loses its Dolphin.exe brings the Setup screen back. DolphinTool can't extract `sys/main.dol` alone, so it extracts the whole partition
  to a temporary folder (at least 3.7 GB for a moment) and keeps about 235 MB. Takes one or two minutes.
- **`randomize.run(opts, ...)`**: one build. The command line (`main`) and the window both call it.
  It chooses the seed, rolls the options that have weights, then sets the switches (FEATURES, `evolution.CODE_FORMS`, `evolution.STARTERS`) for one build and puts them back, so the
  window can build again. The spoiler log's third line lists every option.
- **`gamedata.USER_DIR`**: where `config.json`, `game/` and `output/` live. That's the project folder,
  or `%LOCALAPPDATA%\Spectrobes Randomizer` once packaged (PyInstaller sets `sys.frozen`).
  `gamedata.dolphin_user_dir()` finds Dolphin's user folder: `<Dolphin>\User` for a portable
  Dolphin (`portable.txt`), else `%APPDATA%\Dolphin Emulator`, else `Documents\Dolphin Emulator`.

## Weights
An option can have several values with weights instead of one value, and each seed picks one. The rules are Archipelago's
(`Generate.py` `get_choice`, `Options.py`, version 0.6.7):
```yaml
Spectrobes Origins:
  area_enemies: {true: 50, false: 50}   # on one line
  area_enemy_pool:                      # or one value per line
    any: 10
    same_planet: 30                     # three times as likely as any
    other_planets: 0                    # never
  starters: [original, evolved]         # a list: equal chances
  mineral_shuffle: random               # any value
  dig_spots_per_area: random-low        # numbers only: random-low, -middle, -high,
                                        # random-range-10-30, random-range-low-10-30 (-middle, -high)
```
- **Weights** are whole numbers from 0; a value's chance is its weight out of their total. The `random` words can have weights too.
  Numbers also take `low`, `high` and `default`. If only one value can come up, the option simply has that value.
- **`starters: random` still means random adults**, as in our Archipelago world, where that value is called `random_adults`
  (accepted here too). For any pair, give all three values weights.
- **Rolled from the seed** (`options.roll`): each option has its own random stream, made from the seed and its name, so giving
  another option weights changes no other roll. Without a seed in the file, the build picks the seed first. The `seed` can't have weights.
- **The spoiler log** lists each rolled value and its weights under the options line; the build prints them too.
- **Flags win** over the file, weights or not. `--save-settings` keeps the weights and writes the seed, so that file gives the same game.
- **In the window:** the main window sets one value per option, a number's slider too (or typed in the box beside it, also in the editor: `number_box`). The "weights..." link beside an option (not those in `options.NO_WEIGHTS`, where leaving it to the seed makes no sense) opens a small editor: a slider from 0 to 100 per value (further if the
  file has a higher weight), with the chance it gives beside it. An option with weights shows them in place of its
  tick box or drop-down; "Use one value" in the editor goes back. Weights are kept in saved files and between starts. After loading a
  file, the window names every option in it that it can't show, and so won't use or save.
- **Archipelago's own entries** (`settings.ONLY_ARCHIPELAGO`), other games' sections, and weights for `name` and `game` are stepped over,
  so a file made for Archipelago loads.
- **Not supported:** Archipelago's `triggers` (such a file stops with a message) and random values as command-line flags.
- **`--ap-seed` builds** roll nothing: Archipelago has rolled their options already.

## Adding an option
1. Add an `Option` to `options.py` (a new name; never rename one once released), and its name to a box in `SECTIONS`.
2. Make `randomize.run()` (or the feature it calls) use it. Set `used=True` once it does.
3. A feature that reads a new game folder or file adds it to `setup.NEEDED`, or a new player's build fails.
4. A project file the window reads while running goes in `build_exe.DATA`, or the `.exe` won't have it.
5. One that does nothing alone goes in `ONLY_WITH`, one whose value the seed shouldn't pick in `NO_WEIGHTS` (*The window*).

The flag, the tick box (or drop-down) and the settings-file line come by themselves. The
`checks` group must match `logic.OPTIONS` and `fill.OPTIONS`.

## The .exe
`python tools/sr.py build_exe` makes `output/exe/Spectrobes Randomizer.exe` (about 12 MB) from
`Randomizer.pyw` with PyInstaller, which packs Python in.
- **What it writes** goes in `%LOCALAPPDATA%\Spectrobes Randomizer` (`gamedata.USER_DIR`): `config.json`, `game/`, `output/`.
- **What differs when packed** (`gamedata.PACKED`): `PROJECT` is the temporary folder the `.exe` unpacks itself to; the version in the
  spoiler log comes from `built_from.txt` instead of git; and `gamedata.own_dlls()` goes around every program we start, since
  Dolphin would otherwise look for DLLs in our temporary folder before Windows' own.
- **The check** (`--check FILE`; every build runs it): only Python, Tcl/Tk and the files in `build_exe.DATA` may be inside, and no part
  may name this computer, its user, its folders or the git name and email. A build that fails is deleted. `--list FILE` shows everything inside.
- **Windows may warn** (SmartScreen: "Windows protected your PC"; some antivirus programs too), because the file has no paid
  signature.
- **Archipelago builds:** the client starts the `.exe` with `--ap-seed FILE --play`
  ([archipelago-world.md](../archipelago/archipelago-world.md)). `Randomizer.pyw` then runs `seed_file.py` instead of the window: errors are printed for the client, since a
  windowed program would stop with a box. It carries an empty file named after our Archipelago world's version, which the client looks for.
- **The icon** (`icon.ico`: file, window and taskbar) is our own drawing, made by `python tools/randomizer/make_icon.py` (needs Pillow).
  The taskbar shows 24 pixels at 100% scaling, 30 at 125%, and so on. `window.sharp_icon` loads that exact size: Tk's own pick is
  another size, which the taskbar squeezes and blurs.
- **Not in it:** the rest of the command line, and the research tools.

## A release
One `.zip` with six files:
- `Spectrobes Randomizer.exe` from `output/exe/`;
- `START HERE.txt` = [start-guide.txt](../players/start-guide.txt);
- `REAL WII.txt` = [wii-guide.txt](../players/wii-guide.txt), for testers with a real Wii;
- `CREDITS.txt` and `LICENSE.txt` = `CREDITS.md` and `LICENSE`, since both licences ask for them to go along;
- `spectrobes_origins.apworld` from `python tools/sr.py apworld`, for shared games only. Pack it from the same code
  as the `.exe`: both must have the same version.
