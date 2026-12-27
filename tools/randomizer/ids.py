"""Stable item and location IDs for the logic table (Archipelago's item_name_to_id, location_name_to_id).

What it does:
  Keeps one number per item name and per location name of the logic table (logic.py) in the
  committed file tools/randomizer/ids.json. A new name always gets the next free number at the
  end, so an ID never changes once given: old seeds and a later Archipelago client keep working.
  Events (story steps, coordinates, Victory) get no ID, as in Archipelago.

How to run (from the project folder; needs the game unpacked):
  python tools/randomizer/ids.py              counts, names with no ID yet, and any problem
  python tools/randomizer/ids.py --update     give new names the next free IDs (never renumbers)
  python tools/randomizer/ids.py --find WORD  every item and location whose name holds WORD

Notes:
  Which names get an ID: every location of every kind with every option on (so an option never
  shifts anything), plus the gifts waiting for a patch (logic.PATCH_FIRST); every item those give,
  and every item of the pool (the card-code items, logic.card_code_items) or of an empty slot (logic.filler_weights); with the progressive
  options on, "Progressive X" and also the group's own names (what the option off gives); and the trap items (live/ap_traps.py), which only Archipelago seeds have.
  Not the never-check (logic.NOT_CHECKS: the second Cosmobile handover), nor the item "Cosmobile"
  (it always stays with its check, logic.COSMOBILE). Names that leave the table
  keep their ID forever (listed as "retired"). Library: item_name_to_id(), location_name_to_id(),
  wanted(), problems(). Doc: docs/randomizer/logic.md, *Stable IDs*.

Details:
  Items are numbered from BASE + 1, locations from BASE + LOCATION_OFFSET + 1 (BASE = 0x53500000,
  "SP"; Archipelago wants 1 to 2^31 - 1). New items are added in natural name order, new locations
  in table order (grouped by region). The IDs in the file must run
  without gaps in file order, be unique, and never change.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import json
import re

from randomizer.gamedata import PROJECT

IDS_FILE = PROJECT / "tools" / "randomizer" / "ids.json"      # not from __file__: the .exe has it here too
BASE = 0x53500000
LOCATION_OFFSET = 0x10000          # room for 65,535 items before the first location
ALL_ON = {"fossil_spots": True, "mineral_spots": True,   # every kind gets an ID
          "logbook_checks": 27,                          # every species (logic.LOGBOOK_MOST)
          "zone_blockers": True,                         # and the two passes (zone_blockers.py)
          "area_locks": True,                            # and the two passes (area_locks.py)
          "battle_slots": True,                          # and the Battle Team Slot (team_slots.py)
          "search_slots": True}                          # and the Search Team Slot (the same file)


def natural(name):
    """Sort key: 'Lost Memo 2' before 'Lost Memo 10'."""
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", name)]


def load():
    """{"items": {name: id}, "locations": {name: id}} from ids.json (empty if there is none)."""
    if not IDS_FILE.exists():
        return {"items": {}, "locations": {}}
    data = json.loads(IDS_FILE.read_text(encoding="utf-8"))
    return {"items": data["items"], "locations": data["locations"]}


def save(ids):
    """One name per line, so a git diff shows exactly which names were added."""
    def block(d):
        return ",\n".join(f"  {json.dumps(k)}: {v}" for k, v in d.items())
    text = (f'{{\n"base": {BASE},\n"items": {{\n{block(ids["items"])}\n}},\n'
            f'"locations": {{\n{block(ids["locations"])}\n}}\n}}\n')
    IDS_FILE.write_text(text, encoding="utf-8")


def item_name_to_id():
    return dict(load()["items"])


def location_name_to_id():
    return dict(load()["locations"])


def has_id(location):
    """True for the locations that get an ID: checks, and gifts waiting for a patch."""
    from randomizer import logic
    if location["shuffled"]:
        return True
    m = re.match(r"(\S+): (\S+)$", location["source"])
    return bool(m) and m.groups() in logic.PATCH_FIRST


def wanted(table=None):
    """(item names, location names) that should have IDs, from the table with every option on."""
    from live.ap_traps import TRAPS
    from randomizer import logic
    table = table or logic.build(options=ALL_ON)
    locations = [l for l in table["locations"] if has_id(l)]
    kept = logic.ITEM_NAMES["TOOL_COSMOBILE"]
    items = sorted({l["item"] for l in locations if l["item"] and l["item"] != kept} | {i for i in table.get("pool", ()) if i}
                   | set(logic.filler_weights())
                   | set(seed_fossils())
                   | {n for g in table.get("progressive", {}).values() if len(set(g["rows"])) > 1 for n in g["names"]},   # option off
                   key=natural) + list(TRAPS)
    return items, [l["name"] for l in locations]


def seed_fossils():
    """Every fossil a seed's fossil shuffle can put at a dig spot (fossils.FOSSIL_POOL): the unchanged
    game digs up only some of them, so a seed's fill places names the unchanged table lacks. Only
    plain fossils: cleaned ones come from story scripts, which the shuffle leaves alone."""
    from randomizer.fossils import FOSSIL_POOL, item_ids, item_labels
    from randomizer.gamedata import LxmfDatabase
    db = LxmfDatabase()
    rows, labels = item_ids(db), item_labels(db)
    return [labels[rows[n]] for n in FOSSIL_POOL]


def problems(ids, table=None):
    """Problems as text lines (empty = fine): names with no ID, events with an ID, bad numbers."""
    from randomizer import logic
    table = table or logic.build(options=ALL_ON)
    items, locations = wanted(table)
    out = [f"item with no ID: {n}" for n in items if n not in ids["items"]]
    out += [f"location with no ID: {n}" for n in locations if n not in ids["locations"]]
    events = {e["name"] for e in table["events"]} | {e["item"] for e in table["events"]}
    out += [f"event with an ID: {n}" for n in events if n in ids["items"] or n in ids["locations"]]
    out += shape(ids)
    return out


def shape(ids):
    """File-only checks: IDs run BASE+1, +2, ... in file order (append-only), per part."""
    out = []
    for part, start in (("items", BASE), ("locations", BASE + LOCATION_OFFSET)):
        for i, (name, n) in enumerate(ids[part].items(), 1):
            if n != start + i:
                out.append(f"{part}: {name} has {n}, expected {start + i} (renumbered or edited by hand?)")
                break
    if len(ids["items"]) >= LOCATION_OFFSET:
        out.append("items ran into the location range")
    return out


def update(ids, table=None):
    """Give every new name the next free ID. Returns the added names."""
    items, locations = wanted(table)
    added = []
    for part, names, start in (("items", items, BASE), ("locations", locations, BASE + LOCATION_OFFSET)):
        for n in names:
            if n not in ids[part]:
                ids[part][n] = start + len(ids[part]) + 1
                added.append(n)
    return added


def main():
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__.split("\nDetails")[0])
        return
    from randomizer import logic
    ap = argparse.ArgumentParser()
    ap.add_argument("--update", action="store_true")
    ap.add_argument("--find")
    a = ap.parse_args()
    ids = load()
    if a.find:
        word = a.find.lower()
        for part in ("items", "locations"):
            for n, i in ids[part].items():
                if word in n.lower():
                    print(f"{i}  {part[:-1]:8}  {n}")
        return
    table = logic.build(options=ALL_ON)
    if a.update:
        added = update(ids, table)
        save(ids)
        print(f"added {len(added)} names" + (": " + ", ".join(added[:10]) + (" ..." if len(added) > 10 else "") if added else ""))
    items, locations = wanted(table)
    print(f"{len(ids['items'])} item IDs, {len(ids['locations'])} location IDs in {IDS_FILE.name}")
    retired = [n for n in ids["items"] if n not in set(items)] + [n for n in ids["locations"] if n not in set(locations)]
    if retired:
        print(f"retired (kept, no longer in the table): {', '.join(retired)}")
    found = problems(ids, table)
    print("\n".join(found) if found else "Every item and location in the table has an ID; numbers in order.")
    if found:
        sys.exit(1)


if __name__ == "__main__":
    main()
