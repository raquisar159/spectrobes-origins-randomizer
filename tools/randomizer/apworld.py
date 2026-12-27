"""Archipelago world: write its facts file from the game, and pack the .apworld file.

What it does:
  Without a flag, packs apworld/spectrobes_origins/ into output/spectrobes_origins.apworld, the
  file Archipelago loads, together with the randomizer files the world shares (SHARED): the logic
  table, the seed's shuffles, the door layout, the doors that need an item and the fixed IDs. Needs no game files.
  With --facts, first reads the game again and rewrites data/facts.json: area names, exits, dig
  spots, gifts, fossil names, list sizes and the options list. Only names, rules and counts, no
  game data, so the file is committed.

How to run (from the project folder):
  python tools/randomizer/apworld.py            pack output/spectrobes_origins.apworld
  python tools/randomizer/apworld.py --facts    also refresh facts.json (needs the game unpacked)
  python tools/randomizer/apworld.py --out DIR  pack into another folder (e.g. a test custom_worlds)

Notes:
  Run --facts after a change to options.py, to what logic.read_facts() reads, or to the lists the
  shuffles use. The world itself is
  described in docs/archipelago/archipelago-world.md. Library: facts(), pack().
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import json
import zipfile

from randomizer.gamedata import PROJECT as ROOT     # right in the .exe too, where __file__ is not in tools/

HERE = ROOT / "tools" / "randomizer"
NAME = "spectrobes_origins"                 # folder in the zip and file name: must match, lower case
SOURCE = ROOT / "apworld" / NAME
FACTS_FILE = SOURCE / "data" / "facts.json"
SHARED = {HERE / "logic_table.py": "logic_table.py", HERE / "seed_plan.py": "seed_plan.py",
          HERE / "warp_layout.py": "warp_layout.py", HERE / "item_doors.py": "item_doors.py", HERE / "ids.json": "data/ids.json",
          HERE / "names.py": "names.py", HERE / "names.json": "data/names.json",
          **{ROOT / "tools" / "live" / n: n for n in ("ap_boxes.py", "ap_game.py", "ap_traps.py", "game_ram.py", "dolphin_mem.py")}}    # the client's
# Archipelago's packing format, which its own "Build APWorlds" adds too (that button only exists
# when Archipelago runs from source, so we pack the file ourselves).
CONTAINER = {"version": 7, "compatible_version": 7}
# Archipelago picks the seed itself. The "test" group is never offered.
LEFT_OUT = {"seed"}


def option_facts():
    """The options the world offers, as plain data (options.py is the one list)."""
    from randomizer.options import OPTIONS
    return [{"name": o.name, "group": o.group, "kind": o.kind, "default": o.default, "label": o.label, "help": o.help,
             "low": o.low, "high": o.high, "choices": [[v, o.labels[v]] for v in o.values]}
            for o in OPTIONS if o.group in ("game", "checks") and o.used and o.name not in LEFT_OUT]


def shuffle_facts(db):
    """What seed_plan.seed_facts needs to repeat a seed's shuffles: how long each shuffled list is
    (enemies, spawn points: only their random draws matter), the fossils, and the evolution lines'
    creature rows with their property numbers."""
    from randomizer import evolution, fossils, logic, randomize, spawns
    from randomizer.gamedata import ActorTable
    from research.items import item_names
    actors = ActorTable(db.table("ActorTable"))
    families = [slots for _, slots in sorted(actors.enemy_families().items())]
    kept = spawns.keep()
    points = [len([n for n in names if n not in kept.get(hit, ())]) for hit, names in spawns.spawn_points_by_hit().items()]
    ids, names = fossils.item_ids(db), item_names(db)
    allowed = sorted(ids[n] for n in fossils.FOSSIL_POOL)
    present = {item for entries in fossils.pool_entries(db).values() for _, item, _ in entries} & set(allowed)
    lines, codes = evolution.lines(db), evolution.code_rows(db)
    code_forms = [codes[n] for n in evolution.CODE_POOL]
    ct = db.table("CreatureTable")
    element = lambda row: ct[evolution.FIRST + row * evolution.ROW + evolution.ELEMENT]
    rows = sorted({r for forms in lines.values() for r in (forms[1], forms[2])} | set(code_forms))
    return {"enemy_families": [len(slots) for slots in families],
            "enemies_together": sum(actors.name(s) not in randomize.FIXED for slots in families for s in slots),
            "spawn_points": [n for n in points if n >= 2],
            "fossils": {str(r): names[r] for r in allowed}, "pool_fossils": sorted(present), "tutorial_fossil": 112,
            "lines": [[name[:4], lines[name][1], lines[name][2]] for name in sorted(lines)],
            "code_forms": code_forms, "starter_rows": list(evolution.STARTER_ROWS),
            "elements": {str(r): element(r) for r in rows}, "properties": [None, *logic.PROPERTIES]}


def facts():
    """Everything in facts.json, read from the unchanged game and options.py."""
    from randomizer import logic
    from randomizer.check_flags import check_flags
    from randomizer.gamedata import LxmfDatabase
    from randomizer.received_items import boxes, gives
    from randomizer.trap_facts import trap_facts
    db = LxmfDatabase()
    return {"logic": logic.read_facts(db), "shuffle": shuffle_facts(db), "options": option_facts(),
            "flags": check_flags(db), "gives": gives(db), "boxes": boxes(db), "traps": trap_facts()}


def facts_text(data):
    """JSON with one entry per line, so a git diff shows exactly what changed."""
    def block(value, depth):
        pad = " " * depth
        if depth < 4 and isinstance(value, dict) and value:
            return "{\n" + ",\n".join(f"{pad} {json.dumps(k)}: {block(v, depth + 1)}" for k, v in value.items()) + f"\n{pad}}}"
        if depth < 4 and isinstance(value, list) and value and isinstance(value[0], (list, dict)):
            return "[\n" + ",\n".join(f"{pad} {json.dumps(v)}" for v in value) + f"\n{pad}]"
        return json.dumps(value)
    return block(data, 0) + "\n"


def pack(folder):
    """Write NAME.apworld into the folder; returns its path."""
    files = {p.relative_to(SOURCE).as_posix(): p for p in sorted(SOURCE.rglob("*"))
             if p.is_file() and "__pycache__" not in p.parts}
    files.update({where: p for p, where in SHARED.items()})
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"{NAME}.apworld"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for where, path in files.items():
            text = path.read_text(encoding="utf-8")
            if where == "archipelago.json":
                text = json.dumps({**json.loads(text), **CONTAINER}, indent=4)
            z.writestr(f"{NAME}/{where}", text)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\nDetails")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--facts", action="store_true", help="read the game again and rewrite facts.json first")
    ap.add_argument("--out", type=Path, default=ROOT / "output", help="folder for the .apworld (default: output/)")
    a = ap.parse_args()
    if a.facts:
        text = facts_text(facts())
        FACTS_FILE.parent.mkdir(parents=True, exist_ok=True)
        FACTS_FILE.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {FACTS_FILE.relative_to(ROOT).as_posix()} ({len(text) // 1000} KB)")
    out = pack(a.out)
    print(f"packed {out.name} ({out.stat().st_size // 1000} KB) into {out.parent.name}/")


if __name__ == "__main__":
    main()
