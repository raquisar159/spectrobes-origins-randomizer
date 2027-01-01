"""Front door to every tool: lists them all, or runs one by its name without its folder.

What it does:
  With no tool name, prints one line per tool (the first line of its header), grouped by folder,
  and the everyday commands. With a name, runs tools/<group>/<name>.py with the rest of the line,
  from the project folder, so `sr.py exits WII_SOUGEN` is `python tools/research/exits.py WII_SOUGEN`.
  The tools themselves stay where they are; docs that name their full paths are still right.

How to run (from the project folder):
  python tools/sr.py                        list every tool and the everyday commands
  python tools/sr.py NAME [ARGS...]         run that tool, e.g.  python tools/sr.py track snap before_boss
  python tools/sr.py NAME --help            how to run that tool

Notes:
  The list is read from the tools' own headers each time, so a new tool shows up by itself.
  Libraries (LIBRARIES below: other tools import them, nothing to run) are listed but can't be run.
  A new library file goes into LIBRARIES too.
"""
import ast
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
PROJECT = TOOLS.parent
GROUPS = {"randomizer": "builds the patch", "live": "the running game in Dolphin",
          "research": "reads and decodes the game"}
LIBRARIES = {"gamedata", "theme", "still_picture", "scroll_area", "progress", "exe_check", "asm", "need_message", "spawns", "area_enemies", "fixes", "mineral_stack", "xp_rate", "enemy_limit", "rare_colours", "passive_skills", "missables", "placed_deposits", "dig_models", "made_models", "kyptos_models", "marker_scenes", "item_models", "fossil_pictures", "riding_item", "randomizer_text", "item_counts", "enemy_memory", "team_slots", "team_bar", "slot_picture", "memo_sparkle", "sparkle_hint", "testing", "script_ops", "logic_table", "owner_boxes", "built_checks", "seed_plan", "warp_layout", "item_doors", "ap_game", "check_tracker", "story_areas", "check_count", "tracker_tab", "keys_tab", "hd_tab", "hd_textures", "ap_traps", "ap_boxes"}

EVERYDAY = """\
Everyday:
  sr.py randomize --help             build a patch from the command line
  sr.py cheats --help                install the bundled cheat codes in Dolphin
  sr.py watch --until free           follow the running game; stops once the player can move again
  sr.py track snap NAME / diff A B   a bare snapshot / what changed between two
  sr.py warp_now AREA[:ENTRANCE]     load any area right now (testing saves only)
  sr.py game_code find WORD|ADDRESS  look up a game address or function in docs/game/game-code.md
  sr.py exits AREA / items AREA      load zones / item sources of one area (all areas is long)"""


def tools():
    """{name: (group, path)} for every tools/<group>/<name>.py."""
    return {p.stem: (p.parent.name, p) for g in GROUPS for p in sorted((TOOLS / g).glob("*.py"))}


def first_line(path):
    """The first line of a tool's header (its docstring)."""
    doc = ast.get_docstring(ast.parse(path.read_text(encoding="utf-8"))) or ""
    return (doc.splitlines() or [""])[0]


def show_list(found):
    width = max(len(n) for n in found)
    for group, about in GROUPS.items():
        print(f"{group}/  ({about})")
        for name, (g, path) in found.items():
            if g == group:
                print(f"  {name:{width}}  {first_line(path)}" + ("  [library]" if name in LIBRARIES else ""))
        print()
    print(EVERYDAY)
    print("\nRun one: python tools/sr.py NAME [ARGS...]    How to run it: python tools/sr.py NAME --help")


def main():
    if {"-h", "--help"} & set(sys.argv[1:2]):   # --help prints the header at the top of this file
        print(__doc__)
        return
    found = tools()
    if len(sys.argv) < 2:
        show_list(found)
        return
    name = sys.argv[1].removesuffix(".py")
    if name not in found:
        close = [n for n in found if name.lower() in n]
        sys.exit(f"No tool called {name!r}." + (f" Did you mean: {', '.join(close)}?" if close else "")
                 + " (python tools/sr.py lists them all)")
    group, path = found[name]
    if name in LIBRARIES:
        sys.exit(f"{name} is a library: other tools import it, there is nothing to run. "
                 f"Its header explains it: tools/{group}/{name}.py")
    sys.exit(subprocess.call([sys.executable, str(path), *sys.argv[2:]], cwd=PROJECT))


if __name__ == "__main__":
    main()
