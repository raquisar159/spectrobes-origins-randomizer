"""Skip the tutorials (option skip_tutorials, on by default): help pages, battle lessons and Lab lessons.

What it does:
  Three parts, all on with the option: "pages" (every help page counts as read at once and is never drawn),
  "battle" (the lessons with Urag at 1.1.8 end as soon as they start) and "lab" (the story no longer opens the
  Lab for its five lessons, and the Lab never starts one by itself). Talks, items and digs stay as they are.

How to run (from the project folder):
  python tools/randomizer/skip_tutorials.py                 prints the patched addresses and bytes
  python tools/randomizer/randomize.py --skip-tutorials     builds with it

Details:
  Pages: a script waits for tipsClosed(n), so a page can't just be left out. HelpWindow_SetPage starts the window in
  state 2 (closed) with its "load this page" byte not 1; the window's own update then leaves it closed.
  Lab: Lab_PickLesson looks for unseen pages (66, 88, 2, 10, 23) at each opening, so it has to go as well, or the
  lesson would come at the first visit; Lab_CleaningLesson says which lesson the cleaning screen gives (0 = none).
  The talk after each lesson waits for the way back from the Lab (mode14On), so wii_ship_group_talk changes too.
  What each lesson leaves behind, and what was tested: docs/randomizer/skip-tutorials.md.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
from randomizer.gamedata import MEMORY_PATCHES, OUT_FILES, dol_read, game_file
from research.script_ops import Script

PARTS = ("pages", "battle", "lab")
CODE = {"pages": {0x80351EA4: ("38a00001", "38a00002"),      # li r5,2: the state "closed"; as the load byte: don't load
                  0x80351EB4: ("90030030", "90a30030"),      # stw r5: state
                  0x80351EB8: ("90030034", "90a30034")},     # stw r5: next state (the update copies it to the state)
        "battle": {},
        "lab": {0x8020C4A0: ("9421ffc0", "4e800020"),        # Lab_PickLesson: blr (the constructor set "no lesson")
                0x802498C4: ("9421fff0", "38600000"),        # Lab_CleaningLesson: return 0
                0x802498C8: ("7c0802a6", "4e800020"),
                0x8024A648: ("38600001", "38600000")}}       # Lab_WorkDone: don't close the Lab after the first cleaning / waking
LAB_EVENTS = {"finishHakkutu", "finishKakusei", "startLabo", "finishVr", "doRevolution"}    # wii_ship, each moveLabo + advanceStep


def patches(parts=PARTS):
    """{RAM address: bytes}. Stops if main.dol isn't as expected."""
    out = {}
    for part in parts:
        for at, (old, new) in CODE[part].items():
            if dol_read(at, 4).hex() != old:
                raise SystemExit(f"main.dol at {at:08X}: expected {old}, found {dol_read(at, 4).hex()}")
            out[at] = bytes.fromhex(new)
    return out


def _script(name):
    """(path, Script) of the script as this build has it so far."""
    rel = f"SCRIPT/{name}"
    return rel, Script(OUT_FILES.get(rel) or game_file(rel))


def skip_battle_lessons(s):
    """wii_siren_tutorial_01: its first event only ends the script; wii_siren then moves the story on."""
    block = next(bx for ev, _, bx in s.events if s.names.get(ev) == "initialize")
    s.blocks[block] = [s.add_cmd("exitScript")]


def skip_lab_lessons(s):
    """wii_ship: the five lesson steps move the story on without opening the Lab."""
    done = set()
    for ev, _, bx in s.events:
        if s.names.get(ev) in LAB_EVENTS:
            keep = [c for c in s.blocks[bx] if s.cmds[c][0] != 0x1A]    # moveLabo
            if len(keep) != len(s.blocks[bx]) - 1:
                raise SystemExit(f"wii_ship {s.names[ev]}: expected one moveLabo")
            s.blocks[bx] = keep
            done.add(s.names[ev])
    if done != LAB_EVENTS:
        raise SystemExit(f"wii_ship: events not found: {LAB_EVENTS - done}")


def skip_lab_waits(s):
    """wii_ship_group_talk: the talk after each lesson no longer waits for the way back from the Lab (mode14On);
    each of those events also names its exact story step."""
    users = [s.conds[c] for _, c, _ in s.events]
    waits = [i for i, (op, _) in enumerate(s.conds) if op == 0x3C]      # mode14On
    if sum(1 for op, args in users if op == 0x03 and set(args) & set(waits)) != 5 or any(op == 0x3C for op, _ in users):
        raise SystemExit("wii_ship_group_talk: expected five events that wait for a story step and mode14On")
    for i in waits:
        s.conds[i] = (0x00, [])     # true


def skip_tutorials(log, parts=PARTS):
    """The skip_tutorials option (parts: fewer of them, for a test). No randomness: a seed is the same with and without it."""
    MEMORY_PATCHES.update(patches(parts))
    for part, name, change in (("battle", "wii_siren_tutorial_01", skip_battle_lessons), ("lab", "wii_ship", skip_lab_lessons),
                               ("lab", "wii_ship_group_talk", skip_lab_waits)):
        if part in parts:
            rel, s = _script(name)
            change(s)
            OUT_FILES[rel] = s.to_bytes()
            log.append(f"{rel}: {part} lessons skipped")
    if "pages" in parts:
        log.append("help pages count as read at once")


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    for at, data in sorted(patches().items()):
        print(f"{at:08X}: {data.hex()}")


if __name__ == "__main__":
    main()
