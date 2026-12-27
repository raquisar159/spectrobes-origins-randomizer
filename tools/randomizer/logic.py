"""Randomizer logic table: every region, entrance, location and rule, in Archipelago's model.

What it does:
  Builds one table (plain Python data: dicts, lists, strings) of what needs what, the shape
  Archipelago uses (docs/archipelago/archipelago.md, docs/randomizer/logic.md): regions = the game's areas, entrances =
  every load zone plus the ship's planet trips, locations = the checks (Stone Markers, deposits,
  memo spots, story and talk gifts, and optionally the first dig at random spots),
  events = story steps, planet coordinates and "has a child / evolved Spectrobe of a property".
  Most of it is read from the game files (exits.py, items.py, the dig tables); the gates (facts
  from docs/game/key-items.md) and the code that builds the table are in logic_table.py. Then it checks the table: with every item,
  every location must be reachable, and the unchanged game (vanilla items) must reach the goal.

How to run (from the project folder; needs the game unpacked):
  python tools/randomizer/logic.py                 counts, then both checks
  python tools/randomizer/logic.py --region DOL_TAIZYU   one region: entrances in/out, locations
  python tools/randomizer/logic.py --spheres       the vanilla playthrough, sphere by sphere
  python tools/randomizer/logic.py --on fossil_spots --off gifts   change which kinds are checks
  python tools/randomizer/logic.py --warp-shuffle within_planet --seed 7   with shuffled load zones
  python tools/randomizer/logic.py --json          also write the table to output/logic.json

Notes:
  Kinds of checks (options, docs/randomizer/logic.md): monuments, deposits, memo_spots, gifts, fossil_spots,
  mineral_spots. A kind that is off keeps its vanilla items (locked); the two random spot kinds
  are left out when off (they need a done-flag patch that doesn't exist yet). Card codes are never
  checks: they are typed in by hand. Option card_code_items (on): the 14
  card-code item rewards join the item pool ("pool": one item per check): empty slots first,
  else in place of common minerals.
  Rules are None (always), an item or event name (has it), or ("all"/"any", rule, rule, ...).
  Story steps are approximate where docs/randomizer/logic.md says so. Library: build(), read_facts(),
  and everything in logic_table.py (sweep(), check(), ...).
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import json
import re
import struct

from randomizer import warp_shuffle
from randomizer.logic_table import *    # the table's data and code that need no game files

ROOT = Path(__file__).resolve().parents[2]
JSON_OUT = ROOT / "output" / "logic.json"


# ---- reading the game ----

def species_elements(db):
    """{"S004": (child property, evolved property)} for every Spectrobe line (seed's db or vanilla)."""
    from randomizer.evolution import lines
    ct = db.table("CreatureTable")
    elem = lambda row: PROPERTIES[ct[0x20 + row * 56 + 6] - 1] if 1 <= ct[0x20 + row * 56 + 6] <= 5 else None
    return {name[:4]: (elem(forms[0]), elem(forms[2])) for name, forms in lines(db).items()}


def starter_evolved(db):
    """Properties of the evolved forms the two new-game Spectrobes are or evolve into
    (evolution.given_starters: adult rows, or evolved rows with --starters evolved)."""
    from randomizer.evolution import _rows, given_starters
    rows = _rows(db)
    ct = db.table("CreatureTable")
    out = set()
    for start in given_starters:
        line = rows[start][1]
        evolved = start if rows[start][2] == 2 else next(r for r, ln, form, _ in rows if ln == line and form == 2)
        e = ct[0x20 + evolved * 56 + 6]
        if 1 <= e <= 5:
            out.add(PROPERTIES[e - 1])
    return out


def fossil_pools(db):
    """{TreasureTable row: {"S004", ...}} for the random fossil pools."""
    from randomizer.fossils import POOL_ROWS, item_ids, pool_entries
    names = {i: n for n, i in item_ids(db).items()}
    return {row: {names[item][6:10] for _, item, w in entries
                  if w and names.get(item, "").startswith("STONE_S")}
            for row, entries in pool_entries(db, POOL_ROWS).items()}


def tutorial_fossil_name(db):
    """The fossil the chief's tutorial gives in this seed: the fossil shuffle gives it the same swap as
    Torgapod's (item 112) dig spots (fossils.tutorial_fossil), read from the dig table."""
    from research.items import item_names
    from randomizer.gamedata import LxmfDatabase
    rows = [struct.unpack(">I", t[i + 12:i + 16])[0]
            for t in (bytes(LxmfDatabase().table("TreasureContentsTable")), bytes(db.table("TreasureContentsTable")))
            for i in range(0x20, 0x20 + 16 * struct.unpack(">I", t[4:8])[0], 16)]
    old, new = rows[:len(rows) // 2], rows[len(rows) // 2:]
    return item_names(db)[next((n for o, n in zip(old, new) if o == 112 and n != 112), 112)]


def child_names():
    """{"S006": "Leo"}: the English name of each line's child form (never shuffled)."""
    from live.game_ram import CHILD_ACTOR
    from randomizer.evolution import english_names
    from randomizer.fossils import FOSSIL_POOL
    english = english_names()      # name number = ActorTable row + 1
    return {name[6:10]: english(CHILD_ACTOR + 3 * int(name[7:10]) + 1) for name in FOSSIL_POOL}


def card_code_items():
    """The 14 item rewards of the card codes (entries 21-34, docs/game/card-codes.md)."""
    from randomizer.cardcodes import ITEMS, REWARDS
    return [REWARDS[i] for i in ITEMS]


def read_facts(db=None):
    """Everything the table needs from the game, as plain data that also fits in a JSON file
    (apworld.py stores the unchanged game's for the Archipelago world).
    db: the DB tables (a seed's, after its shuffles); None = the unchanged game."""
    from live.sparkles import PROPERTY, randomized_db, spots, stages
    from research import exits, items
    from randomizer import coordinates
    from randomizer.gamedata import GAME
    from randomizer.story_exits import SHARDS, shard_name
    from research.script_ops import Script
    db = db or randomized_db(None)
    all_stages = exits.all_stages()
    leads = lambda area, ent: ((all_stages[area].name, all_stages[area].entrances.get(ent, (None, None))[0])
                               if area in all_stages else (None, None))
    chief = Script((GAME / "SCRIPT" / coordinates.CHIEF).read_bytes())
    chief_events = {}
    for ev, _, bx in chief.events:      # the event that ran enableRoute(n), by route n
        for cx in chief.blocks[bx]:
            if chief.cmds[cx][0] == 0x33:
                chief_events[str(chief.cmds[cx][1][0])] = chief.names[ev]
    gifts = []
    for r in items.script_rows(db):
        region = region_of(r["stage"])
        script, event = re.match(r"(\S+): ([^\s;]+)", r["source"]).groups()
        if not region:
            raise ValueError(f"gift with no area: {r}")
        label = ITEM_NAMES.get(r["item"], r["item"])     # the game's name: "Shard" stays in the check's name,
        item = shard_name(region) if label == "Shard" and (script, event) not in CUBE_GIVES else label   # but five items have it
        at = re.search(r"story\(0\) == (\d+\.\d+\.\d+)", r["need"])
        gifts.append([r["stage"], r["kind"], label, item, at and at.group(1), script, event])
    names = {**items.item_names(db), **SHARDS}     # the five "Shard" rows by planet
    rows = sorted({c[5] for c in CUBES} | {r for _, group in PROGRESSIVE.values() for r in group})
    return {
        # [area number, stage, [[exit, stage it leads to, entrance there]]]
        "stages": [[n, st.name, [[name, *leads(area, ent)] for area, ent, _trig, name in st.exits]]
                   for n, st in all_stages.items()],
        # {stage: [[dig spot, property it needs, TreasureTable row, switched on, its only item]]}
        "spots": {stage: [[name, PROPERTY[prop], row, bool(active), found[0][0] if len(found) == 1 else None]
                          for name, _pos, prop, row, active, found in spots(db, stage)] for stage in stages()},
        # [stage, kind, the game's item name, the logic's, story step it is given at, script, event]
        "gifts": gifts,
        "tutorial_fossil": tutorial_fossil_name(db),
        "chief_script": coordinates.CHIEF, "chief_events": chief_events,
        "coordinates": [list(p) for p in coordinates.PLANETS],
        "item_names": {str(r): ITEM_NAMES.get(names[r], names[r]) for r in rows},
        "children": child_names(),
        "card_code_items": card_code_items(),
        "pools": {str(row): sorted(sp) for row, sp in fossil_pools(db).items()},
        "elements": {s: list(pair) for s, pair in species_elements(db).items()},
        "starter_evolved": sorted(starter_evolved(db))}


def build(db=None, options=None, seed=None, doors=None, rules=None, closed_cave=False):
    """The logic table (build_table) of these DB tables: a seed's, after its shuffles; None = the
    unchanged game. seed: picks which spots are checks with dig_spots_per_area, and the doors with
    warp_shuffle, unless doors gives them (an Archipelago seed's). rules, closed_cave: see build_table."""
    return build_table(read_facts(db), options, seed, doors, rules, closed_cave)


# ---- command line ----

def show_region(logic, name):
    for e in logic["entrances"]:
        if name in (e["from"], e["to"]):
            print(f"  {'out' if e['from'] == name else 'in '} {e['name']} -> {e['to']}  [{e['rule']}]")
    for x in logic["locations"] + logic["events"]:
        if x["region"] == name:
            tag = x.get("kind", "event")
            print(f"  {tag:12} {x['name']}: {x['item']}  [{x['rule']}]")


def main():
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__.split("\nDetails")[0])
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("--region")
    ap.add_argument("--spheres", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--on", nargs="*", default=[], choices=[k for k, v in OPTIONS.items() if isinstance(v, bool)])
    ap.add_argument("--off", nargs="*", default=[], choices=[k for k, v in OPTIONS.items() if isinstance(v, bool)])
    ap.add_argument("--spots-per-area", type=int, default=ALL_SPOTS)
    ap.add_argument("--warp-shuffle", default="off", choices=warp_shuffle.MODES)
    ap.add_argument("--seed", type=int, help="for --warp-shuffle and --spots-per-area")
    a = ap.parse_args()
    logic = build(options={**{k: True for k in a.on}, **{k: False for k in a.off},
                           "dig_spots_per_area": a.spots_per_area, "warp_shuffle": a.warp_shuffle}, seed=a.seed)
    if a.region:
        show_region(logic, a.region.upper())
        return
    kinds = {}
    for l in logic["locations"]:
        kinds.setdefault(l["kind"], [0, 0])[0 if l["shuffled"] else 1] += 1
    print(f"{len(logic['regions'])} regions, {len(logic['entrances'])} entrances, "
          f"{len(logic['events'])} events")
    for k, (on, off) in kinds.items():
        print(f"  {k:13} {on:3} checks" + (f", {off} kept vanilla" if off else ""))
    problems = check(logic)
    print("\n".join(problems) if problems else "Check with every item: every region and location reachable, goal reached.")
    order, beaten = spheres(logic)
    print(f"Vanilla playthrough: {len(order)} spheres, "
          f"{sum(map(len, order))} of {len(logic['locations'])} locations, goal {'reached' if beaten else 'NOT reached'}.")
    if a.spheres:
        for i, sphere in enumerate(order, 1):
            print(f"\nSphere {i}:")
            for l in sphere:
                print(f"  {l['name']}: {l['item']}")
    if a.json:
        JSON_OUT.parent.mkdir(exist_ok=True)
        JSON_OUT.write_text(json.dumps(logic, indent=1), encoding="utf-8")
        print(f"wrote {JSON_OUT.relative_to(ROOT)}")
    if problems or not beaten:
        sys.exit(1)


if __name__ == "__main__":
    main()
