"""Item fill: decides which item each check gives, checks the seed is beatable, writes a spoiler log.

What it does:
  Archipelago's assumed fill (docs/archipelago/archipelago.md, *How items get placed*) on our logic table
  (logic.py), built from the seed's own tables (its fossil and evolution shuffle). Progression
  items (every item a rule names: Cosmokey, Riding Spectrobe, fossils, axes) go first, each into a
  check that is reachable assuming the player has every progression item not yet placed; then
  the rest (filler) fills the checks left. Every result is played through sphere by sphere: every
  check reachable and the goal reached, or it is thrown away.

How to run (from the project folder; needs the game unpacked):
  python tools/randomizer/fill.py                 the last build's seed (output/seed.txt)
  python tools/randomizer/fill.py --seed 1234     that seed
  python tools/randomizer/fill.py --key-items-at-gifts   Cosmokey, Riding and the planet coordinates
                                                  only at story gifts and Stone Markers (default, as in a build:
                                                  what opens the way only at the important places)
  python tools/randomizer/fill.py --key-items-anywhere   key items at any check
  python tools/randomizer/fill.py --off deposits  change which kinds are checks (logic.py options)
  Writes output/fill-spoiler.txt (sphere by sphere, then every location) and output/fill.json
  (each location and item by name and stable ID, for a later patch step or Archipelago).

Notes:
  Run on its own, a plan: every kind is filled, though only some kinds have a patch that makes
  the game give the item. randomize.py's build fills only those (placed_items.py).
  Same seed and options = same placement. A seed that can't be filled is tried again with a
  derived random stream ("SEED-fill-1", "-2", ...), up to ATTEMPTS times, then stops with an error.
  Locations not shuffled keep their vanilla item (locked). Library: fill(), playthrough(),
  spoiler(). Doc: docs/randomizer/logic.md, *Item fill*.

Details:
  Accessibility is "full" (every location reachable), which assumed fill gives anyway once every
  check is reachable with every item (logic.check). Left out for now (docs/randomizer/logic.md): AP's swap
  step on a dead end (a retry instead), progression balancing, and a "useful" tier.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import json
import random

from randomizer import logic, names
from randomizer.logic_table import KEY_ITEMS, KEY_KINDS, held_back, is_important, is_key, may_hold, progression  # noqa: some are for users of this module

ROOT = Path(__file__).resolve().parents[2]
SPOILER_OUT = ROOT / "output" / "fill-spoiler.txt"
JSON_OUT = ROOT / "output" / "fill.json"
SEED_FILE = ROOT / "output" / "seed.txt"     # randomize.py's last seed
ATTEMPTS = 20
# Fill options. Key items may go to any check (key_items_anywhere), only to the places where the game already hands out key items
# (both off), or only to the important ones of those (key_items_important).
OPTIONS = {"key_items_anywhere": False, "key_items_important": True}


class FillError(Exception):
    """No placement found (after every attempt)."""


def collect(table, assumed, placement):
    """(regions, items + events) reachable holding `assumed`, picking up every item of every
    reachable location on the way (placed items, and the vanilla items of locked locations)."""
    have, regions = set(), ()
    for item in assumed:
        logic.gain(table, have, item)
    left = [l for l in table["locations"] if not l["shuffled"] or l["name"] in placement]
    while True:
        regions, have = logic.sweep(table, have, regions)
        new, later = [], []
        for l in left:
            (new if l["region"] in regions and logic.passes(l["rule"], have) else later).append(l)
        if not new:
            return regions, have
        left = later
        for l in new:
            item = placement[l["name"]] if l["shuffled"] else l["item"]
            if item:
                logic.gain(table, have, item)


def fill_once(table, rng, opts):
    """One try: {location name: item} for every shuffled location, or FillError."""
    spots = [l for l in table["locations"] if l["shuffled"]]
    pool = list(table["pool"])
    if len(pool) != len(spots):
        raise FillError(f"{len(pool)} items for {len(spots)} checks")
    rng.shuffle(spots)
    rng.shuffle(pool)
    prog_names = progression(table)
    prog = [i for i in pool if i in prog_names]
    filler = [i for i in pool if i not in prog_names]
    prog.sort(key=lambda i: held_back(i, opts))   # pop() takes these first
    placement = {}
    while prog:
        item = prog.pop()
        regions, have = collect(table, prog, placement)
        spot = next((l for l in spots if l["name"] not in placement and l["region"] in regions
                     and logic.passes(l["rule"], have) and may_hold(l, item, opts)), None)
        if spot is None:
            raise FillError(f"no reachable check left for {item}")
        placement[spot["name"]] = item
    for l in spots:
        if l["name"] not in placement:
            item = filler.pop()
            if item is None and l["kind"] not in logic.RANDOM_SPOTS:   # only a dig spot has a normal
                item = logic.random_filler(rng)                        # find to fall back on
            placement[l["name"]] = item
    return placement


def placed(table, placement):
    """A copy of the table whose locations hold the placed items."""
    locations = [dict(l, item=placement[l["name"]]) if l["name"] in placement else l
                 for l in table["locations"]]
    return dict(table, locations=locations, vanilla_start=[])   # a placed seed starts with nothing


def playthrough(table, placement):
    """(spheres, problems): logic.spheres on the placed table; problems lists a goal not reached
    or a location never reached (accessibility "full")."""
    order, beaten = logic.spheres(placed(table, placement))
    problems = [] if beaten else ["goal not reached"]
    found = {l["name"] for s in order for l in s}
    problems += [f"never reached: {names.location(l['name'])}" for l in table["locations"] if l["name"] not in found]
    return order, problems


def fill(table, seed, options=None, attempts=ATTEMPTS):
    """{"placement", "spheres", "attempt", "options"}: the first attempt that fills and plays
    through. Attempt 0 uses the stream "SEED-fill", later ones "SEED-fill-N". FillError if none."""
    opts = dict(OPTIONS, **(options or {}))
    if set(opts) - set(OPTIONS):
        raise ValueError(f"unknown fill options: {sorted(set(opts) - set(OPTIONS))}")
    why = []
    for attempt in range(attempts):
        rng = random.Random(f"{seed}-fill" + (f"-{attempt}" if attempt else ""))
        try:
            placement = fill_once(table, rng, opts)
        except FillError as e:
            why.append(f"attempt {attempt}: {e}")
            continue
        order, problems = playthrough(table, placement)
        if problems:
            why.append(f"attempt {attempt}: {problems[0]}")
            continue
        return {"placement": placement, "spheres": order, "attempt": attempt, "options": opts}
    if opts["key_items_important"]:
        keys, spots = sum(held_back(i, opts) for i in table["pool"]), sum(l["shuffled"] and is_important(l) for l in table["locations"])
        why.insert(0, f"\"Key items in important places\" is on: {keys} key items have only {spots} places. Turn on "
                      "Stone Markers as checks, turn off locked doors, or use another seed.")
    raise FillError(f"seed {seed}: no beatable placement in {attempts} attempts:\n  " + "\n  ".join(why))


def spoiler(table, result, seed):
    """The spoiler log as text lines."""
    prog = progression(table)
    p = result["placement"]
    item = lambda l: p.get(l["name"], l["item"])
    lines = [f"Spectrobes: Origins randomizer item fill, seed {seed}"
             + (f" (attempt {result['attempt']})" if result["attempt"] else ""),
             "A plan only: run on its own, every kind is filled; the build fills only patched kinds (placed_items.py).",
             "Logic options: " + ", ".join(f"{k}={v}" for k, v in table["options"].items()),
             "Fill options: " + ", ".join(f"{k}={v}" for k, v in result["options"].items()), "",
             "== Playthrough: the progression items found in each sphere"]
    for n, sphere in enumerate(result["spheres"], 1):
        keys = [l for l in sphere if item(l) in prog]
        lines.append(f"Sphere {n} ({len(sphere)} locations, {len(keys)} progression)")
        lines += [f"  {names.location(l['name'])}: {item(l)}" for l in keys]
    lines += ["", "== Every location (by region; * = locked, vanilla)"]
    for l in sorted(table["locations"], key=lambda l: (l["region"], l["name"])):
        lines.append(f"  {'*' if not l['shuffled'] else ' '} {names.location(l['name'])}: {item(l)}")
    return lines


def to_json(table, result, seed):
    """Placements by name and stable ID (ids.py): what a later patch step or apworld reads."""
    from randomizer import ids
    item_id, loc_id = ids.item_name_to_id(), ids.location_name_to_id()
    p = result["placement"]
    theirs = lambda i: {"owner": i.owner, "owner_game": i.game, "their_item": i.item} if hasattr(i, "owner") else {}
    return {"seed": seed, "attempt": result["attempt"], "logic_options": table["options"],
            "fill_options": result["options"],
            "table": table,         # the whole logic table: what the window's Tracker tab works with
            "locations": [{"location": l["name"], "location_id": loc_id.get(l["name"]),
                           "item": p.get(l["name"], l["item"]),
                           "item_id": item_id.get(p.get(l["name"], l["item"])),
                           "locked": not l["shuffled"], **theirs(p.get(l["name"]))} for l in table["locations"]]}


def main():
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__.split("\nDetails")[0])
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int)
    where = ap.add_mutually_exclusive_group()
    where.add_argument("--key-items-at-gifts", action="store_true")
    where.add_argument("--key-items-anywhere", action="store_true")
    ap.add_argument("--on", nargs="*", default=[], choices=[k for k, v in logic.OPTIONS.items() if isinstance(v, bool)])
    ap.add_argument("--off", nargs="*", default=[], choices=[k for k, v in logic.OPTIONS.items() if isinstance(v, bool)])
    ap.add_argument("--spots-per-area", type=int, default=logic.ALL_SPOTS)
    ap.add_argument("--warp-shuffle", default="off", choices=logic.warp_shuffle.MODES)
    a = ap.parse_args()
    seed = a.seed
    if seed is None:
        if not SEED_FILE.exists():
            sys.exit("No seed: give --seed N, or build once with randomize.py.")
        seed = int(SEED_FILE.read_text())
    from live.sparkles import randomized_db
    options = {**{k: True for k in a.on}, **{k: False for k in a.off},
               "dig_spots_per_area": a.spots_per_area, "warp_shuffle": a.warp_shuffle}
    table = logic.build(randomized_db(seed), options, seed)
    try:
        result = fill(table, seed, {"key_items_anywhere": a.key_items_anywhere,
                                     "key_items_important": not (a.key_items_at_gifts or a.key_items_anywhere)})
    except FillError as e:
        sys.exit(str(e))
    SPOILER_OUT.parent.mkdir(parents=True, exist_ok=True)
    SPOILER_OUT.write_text("\n".join(spoiler(table, result, seed)) + "\n", encoding="utf-8")
    JSON_OUT.write_text(json.dumps(to_json(table, result, seed), indent=1), encoding="utf-8")
    shuffled = sum(l["shuffled"] for l in table["locations"])
    print(f"Seed {seed}: {shuffled} checks filled" + (f" (attempt {result['attempt']})" if result["attempt"] else "")
          + f", beatable in {len(result['spheres'])} spheres.")
    print(f"Wrote {SPOILER_OUT.relative_to(ROOT)} and {JSON_OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
