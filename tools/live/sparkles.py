"""Sparkle lookup: every dig spot (sparkle) in an area, where it is and what it can give.

What it does:
  Lists an area's dig spots with their position, TreasureTable row and what they give. Random
  spots share a weighted pool: each pool is printed once ("pool row 74: ..."), then every spot
  with its row. Fixed spots (memo fossils, property deposits) show their item on their own line.
  For every item source in the game, not just dig spots, use tools/research/items.py.

How to run (from the project folder):
  python tools/live/sparkles.py WII_TYAKURIKU             one area (stage name, without STAGE_ / .STG)
  python tools/live/sparkles.py WII_TYAKURIKU --seed 3    ... with that seed's randomized contents
  python tools/live/sparkles.py --all [--seed N]          every area
  python tools/live/sparkles.py --near [--seed N]         Dolphin running: the area loaded now and the
                                                     spots closest to Rallen, nearest first
  Add --kind KASEKI (or MIN, DIGG, TY) to show one kind of spot only.
  Add --minerals with --seed when the build had mineral_shuffle on.
  Add --slot N to mark property mineral deposits (MIN_K) as dug or not in that save slot;
  --near marks them from the running game.

Notes:
  Not known from the data: which entry a random spot will hold (the game rolls it when the
  area loads, read from code: docs/randomizer/fossils.md, What a sparkle looks like).
  Digs aren't remembered: spots reset whenever the area loads (tested on a Lost Memo spot,
  docs/randomizer/fossils.md), so there is no "already dug" to show.

Details (where the data comes from; not printed by --help):
  A stage's .STG section 2 names its objects (KASEKI_01, KASEKI_M_01, MIN_01, DIGG_01, TY_01;
  the Great Desert's mineral spots MIN001, without "_")
  with the property needed to dig (4th number), section 3 gives each a TreasureTable row, the
  TreasureTable row points at a weighted list in TreasureContentsTable, and the stage's .HIT file
  holds each point's position. See docs/randomizer/fossils.md. With --seed the randomizer's features run first
  (same order and random numbers as randomize.py), so contents match that seed's spoiler log.
  Spot positions never change with a seed.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import functools
import math
import os
import random
import re
import struct

from randomizer.gamedata import GAME, LxmfDatabase, game_file, game_hit, stage_hit_path, stage_list
from randomizer.fossils import item_labels
from live import game_ram
from live.game_ram import relative

KINDS = ("KASEKI", "MIN", "DIGG", "TY")         # KASEKI_M_01 and MIN_K_01 count as KASEKI and MIN
# The other names in the areas' dig lists (docs/randomizer/fossils.md, *Every kind of dig spot*). None is a sparkle that is missing here.
OTHER_KINDS = {"DOOR_ELEMENT": "a property barrier before a Stone Marker", "SW_POS": "a switch in a ruin or cave",
               "DIGW": "a story dig for a flying child", "KOIKOI": "a story dig in the Great Desert",
               "SOUND": "switched off by its empty row: no sparkle and no dig", "VR_CUBE": "an Expansion Cube, a check of its own (logic_table.CUBES)"}
PROPERTY = {0: "", 1: "Fire", 2: "Water", 3: "Plant", 4: "Sky", 5: "Earth"}   # ElementTable order


def kind_of(name):
    """A dig spot's kind, or None for a name nobody has sorted. The Great Desert's mineral spots have no "_" (MIN001)."""
    found = re.fullmatch(r"(KASEKI|MIN|DIGG|TY)(_M|_K)?_?\d+", name) or re.fullmatch(rf"({'|'.join(OTHER_KINDS)})_\d+[AB]?", name)
    return found and found[1]


def stage_objects(stg_rel, kinds=KINDS):
    """[(name, property, TreasureTable row, active)] from a STAGE_*.STG's sections 2 and 3. kinds: None = every name."""
    d = game_file(stg_rel)
    (c2, o2), (c3, o3) = (struct.unpack(">II", d[i:i + 8]) for i in (16, 24))
    if not c2 or not c3:
        return []
    size = (o3 - o2) // c2
    objs = {}
    for e in range(c2):
        rec = d[o2 + e * size:o2 + (e + 1) * size]
        oid, _, _, prop = struct.unpack(">4I", rec[:16])
        objs[oid] = (rec[24:].split(b"\0")[0].decode("ascii", "replace"), prop)
    out = []
    for e in range(c3):
        # +4 names the object (the dig-list builder 0x801634FC looks that up); +0 is the same id
        # everywhere but in KOG_SIREN_B, where it is one object behind
        # +0x14 = active, the only one of the last two words the game reads (0x801635B8)
        _, oid, row, _, _, active, _ = struct.unpack(">7I", d[o3 + e * 28:o3 + (e + 1) * 28])
        name, prop = objs.get(oid, ("?", 0))
        if kinds is None or kind_of(name) in kinds:
            out.append((name, prop, row, active != 0))
    return out


# ItemTable names with no English name of their own
NICE = {"MINERAL_LOW": "mineral fossil block", "MINERAL_HIGH": "big mineral fossil block",
        "TOO_TEKIYOSERU": "Dark Crystal (starts a Krawl fight)"}


def friendly(label):
    """"S004 Zazapod" stays; "MINERAL_BLUE Blue Mineral" -> "Blue Mineral"."""
    code, _, eng = label.partition(" ")
    if code in NICE:
        return NICE[code]
    return label if re.fullmatch(r"S\d{3}", code) or not eng else eng


def contents(db, row, labels):
    """[(label, chance %)] for a TreasureTable row; one entry = a fixed spot."""
    tt, tc = db.table("TreasureTable"), db.table("TreasureContentsTable")
    start, count, total = struct.unpack(">IHH", tt[0x20 + row * 12 + 4:0x20 + row * 12 + 12])
    out = []
    for c in range(start, start + count):
        weight, item = struct.unpack(">II", tc[0x20 + c * 16 + 8:0x20 + c * 16 + 16])
        label = "nothing" if item == 0 else friendly(labels.get(item, f"item {item}"))
        out.append((label, 100 * weight / total if total else 0))
    return out


@functools.cache        # spots() asks for every stage; reading the list again each time took 17 s per logic table
def stages():
    """{stage name: (STG path, HIT path or None)}, skipping the old E3_* demo stages."""
    found = {}
    for stg, txt in stage_list():
        name = re.sub(r"^.*/STAGE_|\.STG$", "", stg)
        if not name.startswith("E3_") and (GAME / stg).exists():
            found.setdefault(name, (stg, stage_hit_path(txt)))
    return found


# Property mineral deposits (MIN_K_xx) are one-time per save. The save keeps one bit per deposit at
# save +0x1C8 (RAM 0x812A1704), LSB-first within each byte. Deposit n, counting every stage's MIN_K
# spots in StageList order (WII_SOUGEN's are 0-9), is bit n + 6. See docs/randomizer/fossils.md.
DEPOSIT_SAVE, DEPOSIT_FIRST_BIT = game_ram.DEPOSITS - game_ram.SAVE, 6
SAVE_DIR = Path(os.environ.get("APPDATA", "")) / "Dolphin Emulator" / "Wii" / "title" / "00010000" / "52585845" / "data"


def deposit_bits():
    """{(stage, MIN_K name): bit index from the deposit record's first byte}."""
    bits, n = {}, 0
    for stage, (stg, _) in stages().items():
        for name, *_ in stage_objects(stg):
            if name.startswith("MIN_K_"):
                bits[(stage, name)] = n + DEPOSIT_FIRST_BIT
                n += 1
    return bits


def deposits_dug(record):
    """{(stage, MIN_K name)} whose bit is set in the record bytes."""
    return {k for k, b in deposit_bits().items() if b // 8 < len(record) and record[b // 8] >> (b % 8) & 1}


def spots(db, stage, kind=None):
    """[(name, (x, y, z) or None, property, row, active, contents)] for one stage."""
    stg, hit_rel = stages()[stage]
    hit = game_hit(hit_rel) if hit_rel else None
    labels, held = item_labels(db), {}                      # held: many spots share a row
    out = []
    for name, prop, row, active in stage_objects(stg):
        if kind and not name.startswith(kind):
            continue
        pos = hit.position(name) if hit and name in hit.points else None
        if row not in held:
            held[row] = contents(db, row, labels)
        out.append((name, pos, prop, row, active, list(held[row])))
    return out


def describe(c):
    """A spot's contents as text: 'always X' or 'X 35%, Y 6%, ...'."""
    if len(c) == 1:
        return f"always {c[0][0]}"
    return ", ".join(f"{label} {pct:.0f}%" if pct >= 1 else f"{label} <1%" for label, pct in c)


def print_spots(stage, rows, origin=None, dug=None, cam=None):
    """Print one area's spots (with distance and direction when Rallen's position is given)."""
    if not rows:
        print(f"== {stage}  (no dig spots)")
        return
    print(f"== {stage}" + ("" if any(r[4] for r in rows) else "  (spots switched off: story-only version)"))
    # A random pool is printed once (many spots share one), and each spot names its row.
    pools = {}
    for _, _, _, row, _, c in rows:
        if len(c) > 1:
            pools.setdefault(row, c)
    for row, c in pools.items():
        print(f"  pool row {row:2}: {describe(c)}")
    for name, pos, prop, row, active, c in rows:
        where = "(no point in .HIT)" if pos is None else "({:7.1f}, {:6.1f}, {:7.1f})".format(*pos)
        dist = f" {math.dist(origin, pos):6.0f} away" if origin and pos else ""
        if cam is not None and origin and pos:
            dist += f", {relative(cam, origin, pos)}"
        need = f" needs {PROPERTY.get(prop, prop)}" if prop else ""
        off = "" if active else " [off]"
        if dug is not None and name.startswith("MIN_K_"):
            off += " [dug]" if (stage, name) in dug else " [not dug]"
        what = f": {describe(c)}" if len(c) == 1 else ""   # random spots: see "pool row N" above
        print(f"  {name:12} {where}{dist}  row {row:2}{need}{off}{what}")


def randomized_db(seed, minerals=False):
    """The DB tables as that seed's randomizer leaves them (unchanged without a seed).
    minerals: the build had mineral_shuffle on (its own random stream, as in randomize.build)."""
    db = LxmfDatabase()
    if seed is not None:
        from randomizer import randomize   # only for its FEATURES list; nothing is built or written
        from randomizer.gamedata import OUT_FILES
        # The features also patch script files in OUT_FILES and read them back (fossils.py reads the
        # chief's script): they start from the game's own files, and the caller's are put back after.
        # Files an earlier build left there would stop the fossil shuffle.
        kept = dict(OUT_FILES)
        OUT_FILES.clear()
        try:
            rng = random.Random(seed)
            for feature in randomize.FEATURES:
                feature(db, rng, [])
            if minerals:
                from randomizer.minerals import mineral_shuffle
                mineral_shuffle(db, random.Random(f"{seed}-minerals"), [])
        finally:
            OUT_FILES.clear()
            OUT_FILES.update(kept)
    return db


def live_stage_and_position():
    """(loaded stage names, Rallen's x/y/z, camera heading, Rallen's facing) from Dolphin."""
    d = game_ram.connect()
    named = game_ram.loaded_stages(d, set(stages()))
    return named, game_ram.position(d), game_ram.camera_heading(d), game_ram.facing(d)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\nDetails")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", nargs="*", help="stage names, e.g. WII_TYAKURIKU")
    ap.add_argument("--seed", type=int, help="show this seed's randomized contents")
    ap.add_argument("--minerals", action="store_true", help="with --seed: the build had mineral_shuffle on")
    ap.add_argument("--all", action="store_true", help="every area")
    ap.add_argument("--near", action="store_true", help="read the loaded area and Rallen's position from Dolphin")
    ap.add_argument("--kind", choices=KINDS, help="only this kind of spot")
    ap.add_argument("--slot", type=int, choices=[1, 2, 3],
                    help="mark property deposits dug in this save slot (else, with --near, the running game)")
    ap.add_argument("--count", type=int, default=8, help="with --near: how many spots to show (default 8)")
    a = ap.parse_args()
    kind = a.kind
    known = stages()
    db = randomized_db(a.seed, a.minerals)
    if a.seed is not None:
        print(f"Seed {a.seed} contents")
    dug = None
    if a.slot:
        data = (SAVE_DIR / f"GAME{a.slot - 1:02d}" / "gmdt00.bin").read_bytes()
        dug = deposits_dug(data[DEPOSIT_SAVE:DEPOSIT_SAVE + 16])
        print(f"Property deposits dug in save slot {a.slot}: {len(dug)}")

    if a.near:
        named, pos, cam, face = live_stage_and_position()
        if a.stage:
            named = set(a.stage)
        print("Rallen at ({:.1f}, {:.1f}, {:.1f}), facing {:.0f}°; camera looking {:.0f}°".format(*pos, face, cam))
        if len(named) != 1:
            sys.exit(f"Can't tell which area is loaded (RAM names: {', '.join(sorted(named)) or 'none'}). "
                     "Run again with the stage name, e.g. --near WII_TYAKURIKU")
        stage = named.pop()
        if dug is None:
            dug = deposits_dug(game_ram.read_save(game_ram.connect(), game_ram.DEPOSITS, 16))
        rows = [r for r in spots(db, stage, kind) if r[1]]
        rows.sort(key=lambda r: math.dist(pos, r[1]))
        print_spots(stage, rows[:a.count], origin=pos, dug=dug, cam=cam)
        return

    names = sorted(known) if a.all else a.stage
    if not names:
        ap.error("give a stage name, --all or --near")
    for stage in names:
        if stage not in known:
            close = [k for k in known if stage.upper() in k]
            sys.exit(f"Unknown stage {stage}." + (f" Did you mean: {', '.join(close)}" if close else ""))
        rows = spots(db, stage, kind)
        if rows:
            print_spots(stage, rows, dug=dug)


if __name__ == "__main__":
    main()
