"""Fossil randomizer feature: which Spectrobe fossils the random dig spots give (see docs/randomizer/fossils.md).

What it does:
  Feature `fossil_shuffle` of randomize.py. Every KASEKI_xx spot in a stage's .STG points at a
  TreasureTable row, and that row points at a weighted list in TreasureContentsTable (item,
  weight). Rows 61-72 are the random fossil pools (two per planet). KASEKI_M_xx spots use fixed
  one-fossil rows (12-38). Both get the same species swap, and so does the tutorial block Radese
  gives (a script, see TUTORIAL_SCRIPT). No other script gives a fossil.
  Not changed: E3_* stages.

How to run (from the project folder):
  python tools/randomizer/fossils.py      prints the current pools
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import functools
import struct

from randomizer.gamedata import GAME, OUT_FILES, LxmfDatabase
from randomizer.seed_plan import fossil_swap
from research.script_ops import COMMANDS, Script

POOL_ROWS = range(61, 73)          # TreasureTable rows of the random fossil pools
# Fossils that may be handed out. Every one needs EXCAVATE/S0xxA_*.FOS dig layouts; S015 has none.
# To add more (e.g. code-only Spectrobes), append their ItemTable names here.
FOSSIL_POOL = [f"STONE_S{n:03d}" for n in range(29) if n != 15]
# Option (randomize.py --no-fossil-shuffle turns it off): when False, every dig spot gives the game's own fossils.
SHUFFLE = True
# The tutorial fossil: after the first dig, Radese takes the quest item (TOOL_FIRST_BLOCK, item 172)
# and gives a Torgapod block. Her script holds the commands removeItem(172) then addItem(112)
# (opcodes 0x38 and 0x37, docs/game/scripts.md), stored as 4 big-endian words.
OPCODE = {name: op for op, (name, _args, _sure) in COMMANDS.items()}
TUTORIAL_SCRIPT = "SCRIPT/wii_sontyou_group_talk"
TUTORIAL_GIVE = struct.pack(">4I", OPCODE["removeItem"], 172, OPCODE["addItem"], 112)


@functools.cache
def fixed_rows():
    """TreasureTable rows used by KASEKI_M_xx spots (fixed one-fossil spots), from every STAGE_*.STG
    except the unused E3_* demo stages. Section 2 = object names, section 3 = their treasure rows."""
    rows = set()
    for stg in (GAME / "STAGE" / "List" / "Informations").glob("STAGE_*.STG"):
        if stg.name.startswith("STAGE_E3_"):
            continue
        d = stg.read_bytes()
        (c2, o2), (c3, o3) = (struct.unpack(">II", d[i:i + 8]) for i in (16, 24))
        if not c2 or not c3:
            continue
        size = (o3 - o2) // c2
        names = {struct.unpack(">I", d[o2 + e * size:o2 + e * size + 4])[0]:
                 d[o2 + e * size + 24:o2 + (e + 1) * size].split(b"\0")[0] for e in range(c2)}
        for e in range(c3):
            oid, _, row = struct.unpack(">3I", d[o3 + e * 28:o3 + e * 28 + 12])
            if names.get(oid, b"").startswith(b"KASEKI_M_"):
                rows.add(row)
    return tuple(sorted(rows))


def item_ids(db):
    """ItemTable name -> row (first row wins for repeated names)."""
    return _ids(bytes(db.table("ItemTable")))


def _ids(t):
    ids = {}
    for i in range(struct.unpack(">I", t[4:8])[0]):
        name = bytes(t[0x20 + i * 72 + 8:0x20 + i * 72 + 40]).split(b"\0")[0].decode()
        ids.setdefault(name, i)
    return ids


def item_labels(db):
    """ItemTable row -> "S004 Zazapod" style label. The English name is StringEngTable entry
    (ItemTable u32 at +0) - 1: checked against the six "<Spectrobe> Fossil" items (146-151)."""
    return dict(_labels(bytes(db.table("ItemTable")), db.db_dir))


@functools.lru_cache(maxsize=8)     # asked for once per area; by the table's bytes, so a changed table is read anew
def _labels(t, G):
    idx, txt = (G / "StringEngTableIndex.bin").read_bytes(), (G / "StringEngTable.bin").read_bytes()
    labels = {}
    for name, row in _ids(t).items():
        sid = struct.unpack(">I", t[0x20 + row * 72:0x24 + row * 72])[0] - 1
        off = struct.unpack(">I", idx[0x20 + sid * 4:0x24 + sid * 4])[0]
        eng = txt[0x20 + off:txt.index(b"\0", 0x20 + off)].decode("latin1")
        labels[row] = (name[6:] if name.startswith("STONE_") else name) + (f" {eng}" if eng else "")
    return labels


def pool_entries(db, rows=POOL_ROWS):
    """For each TreasureTable row: list of (TreasureContents offset, item id, weight)."""
    tt, tc = db.table("TreasureTable"), db.table("TreasureContentsTable")
    pools = {}
    for row in rows:
        start, count = struct.unpack(">IH", tt[0x20 + row * 12 + 4:0x20 + row * 12 + 10])
        pools[row] = []
        for c in range(start, start + count):
            o = 0x20 + c * 16
            weight, item = struct.unpack(">II", tc[o + 8:o + 16])
            pools[row].append((o, item, weight))
    return pools


def fossil_shuffle(db, rng, log, pool=None):
    """Give each fossil species in the random pools another species' place, everywhere at once."""
    ids = item_ids(db)
    names = item_labels(db)
    id_names = {v: k for k, v in ids.items()}
    allowed = {ids[n] for n in (pool or FOSSIL_POOL)}
    pools = pool_entries(db)
    remap = fossil_swap(rng, allowed, {item for entries in pools.values() for _, item, _ in entries if item in allowed})
    if not SHUFFLE:         # drawn all the same: the rest of the seed doesn't change
        remap = {}
        log.append("Off: every dig spot gives the game's own fossils")
    tc = db.table("TreasureContentsTable")
    fixed = pool_entries(db, fixed_rows())
    for entries in list(pools.values()) + list(fixed.values()):
        for o, item, _ in entries:
            if item in remap:
                tc[o + 12:o + 16] = struct.pack(">I", remap[item])
                # Fixed rows also hold the species + 1 as a u16 at +0 (S007 -> 8); kept in step with
                # the item (whether the game reads it is not proven).
                if struct.unpack(">H", tc[o:o + 2])[0]:
                    tc[o:o + 2] = struct.pack(">H", int(id_names[remap[item]][7:10]) + 1)
    tutorial_fossil(remap, names, log)
    for old, new in remap.items():
        if old != new:
            log.append(f"{names[old]} spots now give {names[new]}")
    for row, entries in pools.items():
        log.append(f"  pool {row}: " + ", ".join(
            f"{names[remap.get(i, i)]} {w}" for _, i, w in entries))
    log.append("  fixed spots: " + ", ".join(
        f"row {row} {names[remap.get(i, i)]}" for row, entries in fixed.items() for _, i, _ in entries))


def tutorial_fossil(remap, names, log):
    """Give Radese's tutorial block the same swap as Torgapod's dig spots."""
    data = bytearray(OUT_FILES.get(TUTORIAL_SCRIPT) or (GAME / TUTORIAL_SCRIPT).read_bytes())
    # The parser checks it really is one addItem(112) command; the byte search finds where it is.
    gives = [args for op, args in Script(data).cmds if op == OPCODE["addItem"] and args == [112]]
    i = data.find(TUTORIAL_GIVE)
    if len(gives) != 1 or i < 0 or data.find(TUTORIAL_GIVE, i + 1) >= 0:
        raise SystemExit(f"{TUTORIAL_SCRIPT}: expected exactly one removeItem(172), addItem(112)")
    new = remap.get(112, 112)
    data[i + 12:i + 16] = struct.pack(">I", new)
    OUT_FILES[TUTORIAL_SCRIPT] = bytes(data)
    log.append(f"Tutorial block (from Radese): {names[new]}")


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):   # --help prints the header at the top of this file
        print(__doc__)
        sys.exit()
    db = LxmfDatabase()
    names = item_labels(db)
    for row, entries in pool_entries(db).items():
        print(f"pool {row}: " + ", ".join(f"{names[i]} {w}" for _, i, w in entries))
    for row, entries in pool_entries(db, fixed_rows()).items():
        print(f"fixed row {row}: " + ", ".join(names[i] for _, i, _ in entries))
