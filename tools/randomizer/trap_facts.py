"""Trap facts: in which areas an Ambush Trap works, and where the story could be hurt by a Return Trap.

What it does:
  The Archipelago client (live/ap_traps.py) holds a trap back while it can't work or could block the
  story. Two things it can't see in the game's memory, so they are read from the area scripts here:
  - ambush: the areas whose script starts a fight when item 177 (Dark Crystal) goes up by one
  - story: for each area, the sections of the story lines (0 = main story) that its script, with the
    scripts it forks, asks for. While the story is in such a section, the area is in use.
  apworld.py --facts stores both in the world's facts.json, so the client needs no game files.

How to run (from the project folder; needs the game unpacked):
  python tools/randomizer/trap_facts.py       prints both lists, with the area names

Notes:
  A section counts if the script asks for one of its steps (story== 2.7.3) or for just that section
  (section== 2.7), not if it only asks for a range or a chapter. Doc: docs/archipelago/archipelago-traps.md, "When a trap must wait".
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from live.ap_traps import AMBUSH_ITEM, TRAPS
from randomizer.gamedata import GAME, area_stages
from randomizer.spawns import DEBUG_SCRIPTS, script_table
from research.script_ops import COMMANDS, CONDITIONS, Script

MONUMENTS = 15      # this story line only remembers which Stone Markers were used


def scripts_of(name):
    """The area's script and every script it forks, those forked by them too."""
    seen, todo = {}, [name]
    while todo:
        name = todo.pop()
        path = GAME / "SCRIPT" / name
        if name in seen or not path.is_file():      # one forks a script that isn't on the disc (fixes.py)
            continue
        s = seen[name] = Script(path.read_bytes())
        todo += [s.names[args[0]] for op, args in s.cmds if COMMANDS[op][0] == "forkScript" and args[0] in s.names]
    return list(seen.values())


def trap_facts():
    """{"names": the traps, "ambush": [area numbers], "story": {area number as text: [[line, chapter, section]]}}"""
    ambush, story = [], {}
    for area, (script, (stage, _)) in enumerate(zip(script_table(), area_stages())):
        if not area or script in DEBUG_SCRIPTS or Path(stage).stem.startswith(("STAGE_NONE", "STAGE_E3_")):
            continue
        scripts = scripts_of(script)
        conds = [(CONDITIONS[op][0], args) for s in scripts for op, args in s.conds]
        if any(name == "itemCountRose" and args[0] == AMBUSH_ITEM for name, args in conds):
            ambush.append(area)
        used = sorted({tuple(args[:3]) for name, args in conds
                       if (name.startswith("story") and len(args) == 4 or name == "section==") and args[0] != MONUMENTS})
        if used:
            story[str(area)] = [list(u) for u in used]
    return {"names": list(TRAPS), "ambush": ambush, "story": story}


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        return
    found = trap_facts()
    name = lambda area: Path(area_stages()[int(area)][0]).stem.removeprefix("STAGE_")
    print(f"ambush works in {len(found['ambush'])} areas: " + ", ".join(map(name, found["ambush"])))
    for area, used in found["story"].items():
        print(f"{name(area):16} " + " ".join((f"line {n}: " if n else "") + f"{c}.{s}" for n, c, s in used))


if __name__ == "__main__":
    main()
