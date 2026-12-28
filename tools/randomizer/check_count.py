"""How many checks a set of options gives, fast enough to show while the player clicks.

What it does:
  text(options) says it as the settings window shows it: "222 checks", or, when options have weights,
  "About 205 checks (180 to 222, the seed decides)". The numbers come from the logic table, made once from the
  facts packed with the Archipelago world (the .exe holds them too), so the game files aren't read.

How to run:
  a library for window.py, nothing to run

Notes:
  Only the options in KEYS change the number; the others decide what is where. A new kind of check must
  be added here too, or count() differs from the real table.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import functools
import json
import re
from collections import Counter

from randomizer import logic_table, options
from randomizer.check_tracker import FACTS

FIXED = ("monuments", "deposits", "memo_spots", "gifts")
SPOTS = {"fossil_spots": "fossil spot", "mineral_spots": "mineral spot"}
KEYS = (*FIXED, "coordinate_items", *SPOTS, "dig_spots_per_area", "logbook_checks")
ROLLS = 400     # seeds tried for the average of weighted options


@functools.cache
def numbers():
    """What count() adds up: {option: its checks}, the gifts that are planets' coordinates, the log book's species,
    and [(fossil spots, mineral spots)] of every area."""
    facts = json.loads(FACTS.read_text(encoding="utf-8"))["logic"]

    def kinds(**more):
        table = logic_table.build_table(facts, dict({k: True for k in (*FIXED, *SPOTS)}, dig_spots_per_area=10**6,
                                                    logbook_checks=10**6, **more), 0)
        checks = [l for l in table["locations"] if l["shuffled"]]
        return Counter(l["kind"] for l in checks), Counter((l["region"], l["kind"]) for l in checks)
    every, places = kinds(coordinate_items=True)
    fixed = {o: every[kind] for kind, o in logic_table.KIND_OPTION.items() if o in FIXED}
    areas = [tuple(places[region, kind] for kind in SPOTS.values()) for region in sorted({r for r, _ in places})]
    return fixed, every["gift"] - kinds(coordinate_items=False)[0]["gift"], every["log book"], [a for a in areas if any(a)]


def count(opts):
    """The number of checks with one value for each option in KEYS."""
    fixed, coordinates, species, areas = numbers()
    total = sum(n for name, n in fixed.items() if opts[name])
    if opts["gifts"] and not opts["coordinate_items"]:
        total -= coordinates
    most = opts["dig_spots_per_area"] if opts["dig_spots_per_area"] < logic_table.ALL_SPOTS else 10**6     # the Great Desert has 160
    total += sum(min(most, fossils * bool(opts["fossil_spots"]) + minerals * bool(opts["mineral_spots"]))
                 for fossils, minerals in areas)
    return total + min(opts["logbook_checks"], species)


def ends(name, spec):
    """(lowest, highest) value a weighted option can get."""
    o, found = options.BY_NAME[name], []
    for value, weight in spec.pairs:
        if weight and options.random_word(name, value):
            found += [False, True] if o.kind == "bool" else [int(n) for n in re.findall(r"\d+", value)] or [o.low, o.high]
        elif weight:
            found.append(value)
    return min(found), max(found)


def text(opts):
    """The line for the window. opts: a value or options.Weighted for each option in KEYS."""
    opts = {name: opts[name] for name in KEYS}
    both = {name: ends(name, v) if isinstance(v, options.Weighted) else (v, v) for name, v in opts.items()}
    low, high = (count({name: pair[i] for name, pair in both.items()}) for i in (0, 1))     # more is never fewer checks
    if low == high:
        return f"{low} check{'' if low == 1 else 's'}"
    average = sum(count(options.roll(opts, seed)[0]) for seed in range(ROLLS)) / ROLLS
    return f"About {average:.0f} checks ({low} to {high}, the seed decides)"
