"""Mineral randomizer feature: which minerals the plain mineral dig spots (MIN_xx) give (docs/randomizer/fossils.md).

What it does:
  Feature `mineral_shuffle` of randomize.py (option mineral_shuffle, on by default). Every MIN_xx
  spot points at one of TreasureTable rows 73-83, graded pools of minerals, Rice Balls and Kyptos
  (73 = early planets, 83 = late). Each pool gets its own random pick of the 7 colour minerals
  (Blue ... Purple), as many different ones as it had, and all of a pool's colours are equally
  likely. How often a spot holds a colour mineral at all stays as it was.

How to run (from the project folder):
  python tools/randomizer/minerals.py      prints the unmodified pools of rows 73-83

Notes:
  Pool 73 (Wiitera's first areas) always holds Blue Minerals: Kotetsu's Cosmo Glove costs 50.
  Not changed: Evolve, Life, Attack and Guard Minerals (Evolve Minerals are needed to evolve),
  Rice Balls, Kyptos, mineral deposits (MIN_K_xx, rows 42/43/45), the one MIN spot on row 45 and
  Neal's Purple Mineral gifts (scripts). Run with its own random stream, after the other features,
  so turning it on changes nothing else in a seed.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import struct

from randomizer.gamedata import LxmfDatabase
from randomizer.fossils import item_ids, item_labels, pool_entries

MINERAL_ROWS = range(73, 84)       # TreasureTable rows used by the MIN_xx spots
NEEDED, NEEDED_ROW = "MINERAL_BLUE", 73   # 50 Blue Minerals buy the Cosmo Glove, a check on Wiitera
# The colour minerals that are shuffled (ItemTable names). Evolve/Life/Attack/Guard stay.
MINERAL_POOL = [f"MINERAL_{c}" for c in ("BLUE", "GREEN", "YELLOW", "ORANGE", "PINK", "RED", "PURPLE")]


def mineral_shuffle(db, rng, log):
    """Give each MIN_xx pool its own random colour minerals, all of them equally likely.
    {TreasureTable row: the colours it holds now (ItemTable rows), in the pool's order}."""
    ids = item_ids(db)
    names = item_labels(db)
    colours = [ids[n] for n in MINERAL_POOL]
    blue = ids[NEEDED]
    tc = db.table("TreasureContentsTable")
    picked = {}
    for row, entries in pool_entries(db, MINERAL_ROWS).items():
        slots = [(o, w) for o, item, w in entries if item in colours]
        new = rng.sample(colours, len(slots))
        if row == NEEDED_ROW and blue not in new:
            new[rng.randrange(len(new))] = blue
        # the pool's total weight must stay (TreasureTable holds it too), so a rest goes to the first slots
        share, rest = divmod(sum(w for _, w in slots), len(slots))
        for n, ((o, _), item) in enumerate(zip(slots, new)):
            tc[o + 8:o + 16] = struct.pack(">II", share + (n < rest), item)
        picked[row] = new
    for row, entries in pool_entries(db, MINERAL_ROWS).items():
        log.append(f"  pool {row}: " + ", ".join(
            f"{names[i]} {w}" for _, i, w in entries if names.get(i, "NULL") != "NULL"))
    return picked


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):   # --help prints the header at the top of this file
        print(__doc__)
        sys.exit()
    db = LxmfDatabase()
    names = item_labels(db)
    for row, entries in pool_entries(db, MINERAL_ROWS).items():
        print(f"pool {row}: " + ", ".join(f"{names.get(i, i)} {w}" for _, i, w in entries))
