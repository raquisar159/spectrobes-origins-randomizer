"""Install Spectrobes: Origins (US, RXXE4Q) cheat codes into Dolphin's Gecko code list.

What it does:
  Writes Thomas83Lin's codes (US versions from the Gecko code database, codes.rc24.xyz) into
  Dolphin's GameSettings\\RXXE4Q.ini. The "combo" entries are wrappers of our own around those codes
  so they can be switched inside the game: hold B, C or B + C, then press a D-pad direction.
  "No Enemies" is our own code. Each combo's description in Dolphin names player 1's own keys,
  read from Dolphin's Config\\WiimoteNew.ini at install time. See docs/game/cheats.md.

How to run (from the project folder, in a normal terminal):
  python tools/live/cheats.py --install     write the codes into Dolphin's GameSettings\\RXXE4Q.ini
  python tools/live/cheats.py --uninstall   remove only our codes from that file
  python tools/live/cheats.py --list        print the codes and which are on by default
  python tools/live/cheats.py --install --off "All Minerals" --off "All Items"   leave codes unticked
  python tools/live/cheats.py --install --on Teleport     tick a code that is off by default
  Then in Dolphin: Config > General > Enable Cheats, and right-click the game > Properties >
  Gecko Codes to tick or untick codes. (randomize.py --play --cheats turns cheats on for one run.)

Notes:
  --off: for tests about the thing a code changes (items, minerals, levels, fossil health). The
  name is the code's name in --list, without " [Thomas83Lin]"; case doesn't matter.
  Run --install again after rebinding keys.
  Codes that change the save find it through the game's own pointer (docs/game/cheats.md).
"""
import argparse
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from live... import ..." works
from live.game_ram import ACTOR_POS, ACTOR_SIZE, PARTY_PTR, PLAYER_STEPS, SAVE, SAVE_PTR, SAVE_SIZE

INI = Path(os.environ.get("APPDATA", "")) / "Dolphin Emulator" / "GameSettings" / "RXXE4Q.ini"
AUTHOR = "Thomas83Lin"

# Wii Remote + Nunchuk buttons as the game stores them at 0x811EA610 (address and C/1 values
# come from Thomas83Lin's Teleport code).
BTN = {"left": 0x0001, "right": 0x0002, "down": 0x0004, "up": 0x0008, "plus": 0x0010,
       "2": 0x0100, "1": 0x0200, "b": 0x0400, "a": 0x0800, "minus": 0x1000,
       "z": 0x2000, "c": 0x4000}
BUTTON_ADDR_CODE = "211EA610"          # Gecko "if 32-bit equal" at 0x811EA610
END_IF = "E0000000 80008000"

# Thomas83Lin's US codes, unchanged. Those that write to the save block (092A..., 032A..., 052A...) name its
# usual place; follow_save below makes them find the real one.
INF_HEALTH = ["0407D0C8 D0030004"]
INF_HEALTH_OFF = ["0407D0C8 D0230004"]              # original game instruction
INF_FOSSIL = ["0423B7C4 D04300F4", "0423B7D8 D04300F4"]
INF_FOSSIL_OFF = ["0423B7C4 D00300F4", "0423B7D8 D00300F4"]   # original game instructions
RALLEN = ["032A9B26 000007CF"]
JEENA = ["032A9BEA 000007CF"]
ALL_SPECTROBES_999 = ["092A2FDC 000007CF", "208300CC 00000000"]
ALL_WEAPONS = ["092A2010 00000001", "202F000C 00000000"]
ALL_ITEMS = ["092A2250 00000063", "2003000C 00000000", "092A2254 00000001", "2003000C 00000000"]
ALL_MINERALS = ["092A2484 00000063", "200B000C 00000000", "092A2488 00000001", "200B000C 00000000"]
ALL_GEAR = ["092A22D4 00000063", "2005000C 00000000", "092A22D8 00000001", "2005000C 00000000"]
# Ours, built on Thomas83Lin's level addresses: level 100 *with* the matching XP, so it sticks.
# His codes write level 0x7CF (1999) but not XP; the game works the level out again from XP
# (level = cube root of total XP, capped at 100 / 1,000,000 XP) the next time XP is gained, so
# the level fell back. (docs/game/cheats.md, "How Level 100 works").
LEVEL_100 = ["092A2FDC 00000064", "208300CC 00000000",   # every Spectrobe record: level 100
             "092A2F68 000F4240", "208300CC 00000000",   # ... and XP 100^3 (0x74 before level)
             "052A9B24 00000064",                        # Rallen level
             "052A9B74 000F4240", "052A9AB0 000F4240",   # Rallen XP (and its second copy)
             "052A9BE8 00000064"]                        # Jeena level (follows Rallen's)
# Ours, not Thomas83Lin's: no roaming enemies (see docs/game/cheats.md, "How No Enemies works").
# A C2 ("insert code") hook at 0x800E4748, where an area's .HIT collision/point data has just
# been loaded (stb 1 -> +0x14C "loaded" flag; r31 = the object, [r31+4] = the parsed data). It
# walks every point group ([data+8] = table of 16-byte entries: record count, record pointer;
# [data+0x14] = number of groups) and adds 20000 to x and z (+0x40, +0x48) of every 0x60-byte
# point record named TY_* (Dark Crystal) or BTL_* (battle area: enemies pop in around you
# inside its box), and to the corners of its trigger box (record +0x20 = box
# polygons, +0x24 = count; 0x40-byte polygons, see HitFile.move). It only acts on areas loaded
# while it is on. ENE_* enemy spawn points are left alone: story bosses in ordinary
# areas spawn at them. Uses only r0, r4, r6-r12, f0, f1 and LR (the function
# restores LR itself).
# Assembled from tools/research/no_enemies_asm.py (labels and comments are there).
NO_ENEMIES = ["C20E4748 00000026",
              "981F014C 819F0004",
              "2C0C0000 41820118",
              "816C0014 814C0008",
              "48000009 469C4000",
              "7D2802A6 C0090000",
              "3CC00054 60C6595F",
              "2C0B0000 408100F0",
              "810A0000 80EA0004",
              "2C080000 408100D4",
              "80870000 3C004254",
              "60004C5F 7C040000",
              "41820010 5484C23E",
              "7C043000 408200A8",
              "C0270040 EC21002A",
              "D0270040 C0270048",
              "EC21002A D0270048",
              "81870020 80870024",
              "2C040000 40810080",
              "C02C0000 EC21002A",
              "D02C0000 C02C0010",
              "EC21002A D02C0010",
              "C02C0020 EC21002A",
              "D02C0020 C02C0008",
              "EC21002A D02C0008",
              "C02C0018 EC21002A",
              "D02C0018 C02C0028",
              "EC21002A D02C0028",
              "800C003C 5400843E",
              "2C004080 4082001C",
              "C02C000C EC21002A",
              "D02C000C C02C002C",
              "EC21002A D02C002C",
              "398C0040 3884FFFF",
              "4BFFFF80 38E70060",
              "3908FFFF 4BFFFF2C",
              "394A0010 396BFFFF",
              "4BFFFF10 60000000",
              "60000000 00000000"]
NO_ENEMIES_OFF = ["040E4748 981F014C"]   # original instruction, removes the hook
# What does NOT work: hooking Enemy_AddToPoint (0x803B6A44, once taken
# for the script spawn command; field enemies come from btl_* scripts' addEnemyAroundPlayer),
# moving the stage's spawn-point list every frame, and hooking the name lookup Actor_FindByName
# (FUN_800475ac, at 0x8004760C). Moving only ENE_/TY_ points (like --no-enemies) also wasn't enough: most field
# enemies pop in around you inside a BTL_AREA box.
FIRST_SPECTROBE = ["052A2F60 00000071"]  # 71 = Tekka


def in_save(line):
    """Whether a code line writes to the save block's usual place (types 00-09, address in the first half)."""
    word = int(line[:8], 16)
    return word >> 28 == 0 and SAVE <= (0x80000000 | word & 0x1FFFFFF) < SAVE + SAVE_SIZE


def follow_save(lines):
    """The same code, writing to the save block wherever it is now. The block is heap memory: a build with a
    bigger text table has it higher (+0x430), and a fixed address then damages other save data.
    48 = take the game's own pointer to the save (it points at save + 4); DE = go on only if that is an address
    in the Wii's main memory (no save yet: do nothing); then every write counts from the pointer (types 10-19)."""
    out = [f"48000000 {SAVE_PTR:08X}", "DE000000 80008180"]
    for line in lines:
        if in_save(line):
            word = int(line[:8], 16)
            at = (0x80000000 | word & 0x1FFFFFF) - (SAVE + 4)
            line = f"{word & 0xFE000000 | 0x10000000 | at:08X}{line[8:]}"
        out.append(line)
    return out + [END_IF]                  # also puts the pointer back for the codes after this one


def on_player(lines):
    """Lines that count from the played character's object (types 1x, 9x), wherever it is now: the game's own
    pointers lead to it (as in game_ram.player_actor). 58 = follow the next one. Stops at a pointer that isn't an
    address in main memory (no character, as on the title screen)."""
    path = [f"48000000 {PARTY_PTR:08X}"] + [f"58010000 {step:08X}" for step in PLAYER_STEPS]
    return [line for step in path for line in (step, "DE000000 80008180")] + lines + [END_IF]


def combo(*buttons):
    """The game's button bits for these buttons held together."""
    value = 0
    for b in buttons:
        value |= BTN[b]
    return value


def when(buttons, lines):
    """Wrap code lines so they only run while exactly these buttons are held."""
    return [f"{BUTTON_ADDR_CODE} {combo(*buttons):08X}"] + lines + [END_IF]


# After Thomas83Lin's Teleport and Size codes, which used fixed places (0x813A7780 and 0x813A77D0) in the player's
# object; that object moves too. Teleport keeps x, y, z in the cheat engine's own registers 1-3 (his kept only x
# and z) and puts them back in every copy of the position.
TELEPORT = (when(["c"], on_player([f"9221000{n + 1} {ACTOR_POS[0] + 4 * n:08X}" for n in range(3)]))
            + when(["1"], on_player([f"9421000{n + 1} {at + 4 * n:08X}" for at in ACTOR_POS for n in range(3)])))
SIZE = on_player([f"{0x14000000 | ACTOR_SIZE:08X} 3F800000"])     # 3F800000 = 1.0 (normal size)


# Combo buttons were picked for harmless side effects (controls from the 30johner walkthrough):
# B = dash / special attack, C = lock-on, D-pad = camera. Z + D-pad would swap Spectrobes.
COMBOS = [  # (name, buttons, code lines, notes)
    ("Combo B+Up: Infinite Health ON", ["b", "up"], INF_HEALTH,
     ["Stays on until the Infinite Health OFF combo."]),
    ("Combo B+Down: Infinite Health OFF", ["b", "down"], INF_HEALTH_OFF,
     ["Puts the game's own health code back."]),
    ("Combo B+Right: Infinite Fossil Health ON", ["b", "right"], INF_FOSSIL,
     ["Stays on until the Infinite Fossil Health OFF combo."]),
    ("Combo B+Left: Infinite Fossil Health OFF", ["b", "left"], INF_FOSSIL_OFF,
     ["Puts the game's own fossil-health code back."]),
    ("Combo B+C+Up: Give all Items, Minerals and Gear", ["b", "c", "up"],
     ALL_ITEMS + ALL_MINERALS + ALL_GEAR, ["Gives 99 of each. Can't be taken back."]),
    ("Combo B+C+Right: All Spectrobes, Rallen and Jeena Level 100", ["b", "c", "right"],
     LEVEL_100, ["Sets level 100 (the game's cap) and the XP to match, so it stays after fights.",
                 "Can't be taken back."]),
    ("Combo B+C+Down: Give all Weapons", ["b", "c", "down"], ALL_WEAPONS,
     ["Can't be taken back. May stop a cutscene on the third planet from playing.",
      "If stuck there, turn on 'Remove all Weapons' once, then give them again after the cutscene."]),
    # C+Left is a prefix of B+C+Left: pressing it by accident on the way still ends on ON.
    ("Combo B+C+Left: No Enemies ON", ["b", "c", "left"], NO_ENEMIES,
     ["Enemies and Dark Crystals spawn far away. Leave the area and come back to clear it.",
      "Turn OFF before story and boss fights."]),
    ("Combo C+Left: No Enemies OFF", ["c", "left"], NO_ENEMIES_OFF,
     ["Enemies come back the next time you enter an area."]),
]

# (name, lines, notes, enabled by default, combo buttons or None)
CODES = [(n, lines, notes, True, b) for n, b, lines, notes in COMBOS] + [
    ("Remove all Weapons (use if stuck on planet 3)", ["092A2010 00000000", "202F000C 00000000"],
     ["Thomas83Lin's fix for the planet-3 cutscene: deletes all weapons while on."], False, None),
    # Thomas83Lin's codes as they are: active all the time while ticked.
    ("Inf Health", INF_HEALTH, [], False, None),
    # On from boot, with no combo needed: level 100, all items and infinite fossil health. No Enemies stays a combo (off until pressed).
    ("Inf Fossil Health", INF_FOSSIL, ["On by default: part of the test start. While ticked, the B+Left OFF combo can't turn it off."],
     True, None),
    ("Level 100 (always on)", LEVEL_100,
     ["On by default: part of the test start. Rallen, Jeena and every Spectrobe stay at level 100.",
      "Untick it for tests about levelling up."], True, None),
    ("Rallen Level 999 Max Attack", RALLEN, [], False, None),
    ("Jeena Level 999 Max Attack", JEENA, [], False, None),
    ("All Spectrobes Level 999", ALL_SPECTROBES_999, [], False, None),
    ("All Weapons", ALL_WEAPONS, ["May stop a cutscene on the third planet from playing."], False, None),
    ("All Items", ALL_ITEMS, ["On by default: part of the test start (99 of each)."], True, None),
    ("All Minerals", ALL_MINERALS, ["On by default: part of the test start (99 of each)."], True, None),
    ("All Gear", ALL_GEAR, ["On by default: part of the test start (99 of each)."], True, None),
    ("Teleport", TELEPORT,
     ["Press C to save your position, press 1 to teleport back (same area only, and not before the first C)."], False, None),
    ("1st Character Size Modifier 32bit", SIZE,
     ["Edit the last 8 digits of the line that starts with 14002E80: a float, 3F800000 = normal size, 40000000 = double."], False, None),
    ("First Spectrobe Modifier", FIRST_SPECTROBE,
     ["Edit the last 2 digits of the third line to a Spectrobe number from docs/game/cheats.md (71 = Tekka).",
      "Spectrobes don't show in the database until you evolve them in the incubator."], False, None),
]
# Last: codes for the save block follow it (once per code: its end line ends the button check too), then the combos
CODES = [(n, follow_save(lines) if any(map(in_save, lines)) else lines, notes, on, b) for n, lines, notes, on, b in CODES]
CODES = [(n, when(b, lines) if b else lines, notes, on, b) for n, lines, notes, on, b in CODES]


WIIMOTE_INI = INI.parent.parent / "Config" / "WiimoteNew.ini"
BIND_KEYS = {"a": "Buttons/A", "b": "Buttons/B", "1": "Buttons/1", "2": "Buttons/2",
             "minus": "Buttons/-", "plus": "Buttons/+", "up": "D-Pad/Up", "down": "D-Pad/Down",
             "left": "D-Pad/Left", "right": "D-Pad/Right", "c": "Nunchuk/Buttons/C",
             "z": "Nunchuk/Buttons/Z"}
WII_NAMES = {"a": "A", "b": "B", "1": "1", "2": "2", "minus": "-", "plus": "+", "up": "D-pad Up",
             "down": "D-pad Down", "left": "D-pad Left", "right": "D-pad Right",
             "c": "C (Nunchuk)", "z": "Z (Nunchuk)"}
KEY_NAMES = {"CLICK 0": "Left click", "CLICK 1": "Right click", "CLICK 2": "Middle click",
             "UP": "Up arrow", "DOWN": "Down arrow", "LEFT": "Left arrow", "RIGHT": "Right arrow",
             "LCONTROL": "Left Ctrl", "RCONTROL": "Right Ctrl", "LSHIFT": "Left Shift",
             "RSHIFT": "Right Shift", "LMENU": "Left Alt", "RMENU": "Right Alt",
             "RETURN": "Enter", "SPACE": "Space", "TAB": "Tab", "BACK": "Backspace",
             "ESCAPE": "Esc"}


def read_bindings():
    """Player 1's controls from Dolphin: ("emulated", {button: expression}), ("real", {}),
    ("none", {}) or None when the settings file isn't there."""
    if not WIIMOTE_INI.exists():
        return None
    values, inside = {}, False
    for line in WIIMOTE_INI.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("["):
            inside = line.strip() == "[Wiimote1]"
        elif inside and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    source = values.get("Source", "1")
    if source == "2":
        return "real", {}
    if source == "0":
        return "none", {}
    return "emulated", {b: values.get(k, "") for b, k in BIND_KEYS.items()}


def key_name(expr):
    """Turn a Dolphin binding like `Click 1` or LCONTROL into a readable key name."""
    plain = expr.replace("`", "").strip()
    for op, word in (("|", "or"), ("&", "and")):
        if op in plain:
            return f" {word} ".join(key_name(part) for part in plain.split(op))
    if not plain:
        return "(not bound)"
    if plain.upper() in KEY_NAMES:
        return KEY_NAMES[plain.upper()]
    if plain.upper().startswith("NUMPAD"):
        return "Numpad " + plain[6:]
    return plain.upper() if len(plain) == 1 else plain


def combo_text(buttons, names):
    """'hold X + Y, then press Z' for a combo (the last button is the press)."""
    held, press = buttons[:-1], buttons[-1]
    return f"hold {' + '.join(names(b) for b in held)}, then press {names(press)}"


def describe_combo(buttons, bindings):
    """Description lines Dolphin shows for a combo. Its box shows about 5 lines, so player 1's
    own keys come first, then the Wii Remote buttons, then a short note on updating them."""
    if bindings is None:
        mine = "Your keys: unknown (Dolphin's controller settings weren't found)."
    elif bindings[0] == "real":
        mine = "Your keys: player 1 uses a real Wii Remote, so use the buttons below."
    elif bindings[0] == "none":
        mine = "Your keys: player 1 has no controller set up in Dolphin."
    else:
        mine = f"YOUR KEYS: {combo_text(buttons, lambda b: key_name(bindings[1][b]))}."
    return [mine,
            f"Wii Remote: {combo_text(buttons, WII_NAMES.get)}. Hold only these.",
            "Rebound your keys? Run 'python tools/live/cheats.py --install' again to update this."]


OWN_CODES = {"Combo B+C+Left: No Enemies ON", "Combo C+Left: No Enemies OFF"}   # not Thomas83Lin's
CREDIT_LINES = {"Combo B+C+Right: All Spectrobes, Rallen and Jeena Level 100":
                "Combo and XP lines by the Spectrobes: Origins randomizer, level addresses by Thomas83Lin."}


def entry_name(name):
    """Header line text: Dolphin reads a trailing [..] as the code's Creator, not its name."""
    return name if name in OWN_CODES else f"{name} [{AUTHOR}]"


RETIRED = {"No Enemies helper (keep ticked)",
           "Combo B+C+Right: All Spectrobes, Rallen and Jeena Level 999",
           f"Combo B+C+Right: All Spectrobes, Rallen and Jeena Level 999 [{AUTHOR}]"}   # codes we used to install; removed on --install


def our_names():
    """Every code name this tool owns (bare, with creator, and retired), for removal."""
    # [Gecko] headers carry "[Thomas83Lin]"; the enabled/disabled lists must use the bare name
    # (Dolphin matches them against the name without the creator). Older installs wrote the
    # full form there too, so both are recognised when removing.
    return {entry_name(n) for n, *_ in CODES} | {n for n, *_ in CODES} | RETIRED


def read_sections(text):
    """Split an INI into [(section, [lines])], keeping everything in order."""
    sections, current = [], (None, [])
    for line in text.splitlines():
        if line.startswith("[") and line.rstrip().endswith("]"):
            sections.append(current)
            current = (line.strip()[1:-1], [])
        else:
            current[1].append(line)
    sections.append(current)
    return sections


def strip_ours(section, lines):
    """Remove our entries from a [Gecko] or [Gecko_Enabled]/[Gecko_Disabled] section."""
    names, out, skipping = our_names(), [], False
    for line in lines:
        if line.startswith("$"):
            skipping = line[1:].strip() in names
            if section != "Gecko":
                if not skipping:
                    out.append(line)
                skipping = False
                continue
        if not skipping:
            out.append(line)
    return out


def build_ini(existing, install=True, bindings=None, off=(), on=()):
    """The game's Gecko .ini text with our codes added (or, install=False, taken out), other codes kept.
    Codes named in `off` (lowercase) are put in the unticked list whatever their default, those in `on` in the ticked list."""
    sections = read_sections(existing)
    wanted = {"Gecko": [], "Gecko_Enabled": [], "Gecko_Disabled": []}
    if install:
        for name, lines, notes, enabled, buttons in CODES:
            text = (describe_combo(buttons, bindings) if buttons else []) + notes
            if buttons:
                text.append("Code and combo by the Spectrobes: Origins randomizer." if name in OWN_CODES
                            else CREDIT_LINES.get(name, "Combo by the Spectrobes: Origins randomizer, "
                                                        "code by Thomas83Lin."))
            wanted["Gecko"] += [f"${entry_name(name)}"] + lines + [f"*{n}" for n in text]
            ticked = (enabled or name.lower() in on) and name.lower() not in off
            wanted["Gecko_Enabled" if ticked else "Gecko_Disabled"].append(f"${name}")
    out, seen = [], set()
    for section, lines in sections:
        if section is None:
            out += lines
            continue
        out.append(f"[{section}]")
        if section in wanted:
            seen.add(section)
            kept = [l for l in strip_ours(section, lines) if l.strip()]
            out += kept + wanted[section] + [""]
        else:
            out += lines
    for section, lines in wanted.items():
        if section not in seen and lines:
            out += [f"[{section}]"] + lines + [""]
    return "\n".join(out).strip() + "\n"


def install(off=(), on=()):
    """Write our codes into Dolphin's RXXE4Q.ini (backing up the old file first); `off`: names to untick, `on`: to tick."""
    off, on = {n.lower() for n in off}, {n.lower() for n in on}
    unknown = (off | on) - {name.lower() for name, *_ in CODES}
    if unknown:
        raise SystemExit(f"no such code: {', '.join(sorted(unknown))} (python tools/live/cheats.py --list)")
    INI.parent.mkdir(parents=True, exist_ok=True)
    old = INI.read_text(encoding="utf-8") if INI.exists() else ""
    if old:
        shutil.copy2(INI, INI.with_suffix(".ini.bak"))
        print(f"Backed up the old file to {INI.with_suffix('.ini.bak').name}")
    bindings = read_bindings()
    INI.write_text(build_ini(old, bindings=bindings, off=off, on=on), encoding="utf-8")
    print(f"Installed {len(CODES)} codes into {INI}")
    print("Ticked: " + ", ".join(n for n, _, _, default, b in CODES
                                  if (default or n.lower() in on) and not b and n.lower() not in off))
    if off:
        print("Left unticked for this test: " + ", ".join(n for n, *_ in CODES if n.lower() in off))
    print("Button combos with player 1's current keys:")
    for name, lines, notes, enabled, buttons in CODES:
        if buttons:
            print(f"  {name}\n      {describe_combo(buttons, bindings)[0]}")


def uninstall():
    """Take only our codes out of Dolphin's RXXE4Q.ini."""
    if not INI.exists():
        print("Nothing to remove")
        return
    INI.write_text(build_ini(INI.read_text(encoding="utf-8"), install=False), encoding="utf-8")
    print(f"Removed our codes from {INI}")


def show(bindings=None):
    """Print every code, whether it's on by default, and its button combo."""
    for name, lines, notes, enabled, buttons in CODES:
        print(f"[{'on ' if enabled else 'off'}] {entry_name(name)}")
        if buttons:
            print("       " + describe_combo(buttons, bindings)[0])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--install", action="store_true")
    g.add_argument("--uninstall", action="store_true")
    g.add_argument("--list", action="store_true")
    ap.add_argument("--off", action="append", default=[], metavar="NAME", help="with --install: leave this code unticked")
    ap.add_argument("--on", action="append", default=[], metavar="NAME", help="with --install: tick this code")
    a = ap.parse_args()
    install(a.off, a.on) if a.install else uninstall() if a.uninstall else show(read_bindings())
