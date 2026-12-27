"""Track story progress while playing: what items and story flags change between two moments.

What it does:
  Saves snapshots of the game's progress and shows what changed between two. What is read
  (see docs/randomizer/fossils.md, "Dig records in the save"):
  - inventory: one 12-byte record per ItemTable row from row 2 at 0x812A2010 (u32 count first);
    shown with the item's English name.
  - story flags: the Wi-Fi ranking block at 0x806B3E50 (0x26F8 bytes, saved at gmdt00.bin +0x8848),
    shown as changed bits (byte offset, bit).
  - the rest of the save block (0x812A153C, 0x8820 bytes = gmdt00.bin +0): changed bytes, for
    anything that isn't an inventory count (e.g. key items kept elsewhere).
  Used to find which items and flags open story gates (docs/game/story-progress.md).

How to run (from the project folder, Dolphin running the game):
  python tools/live/track.py snap NAME     save a snapshot of the inventory, story flags and save block
                                      to output/track/N_NAME.json (+ .bin); N = the next free number
                                      (highest snapshot number + 1), so snapshots stay in time order.
                                      A NAME that already starts with a number ("130_boss") is kept.
  python tools/live/track.py diff A B      what changed from snapshot A to snapshot B
  python tools/live/track.py diff A        ... from snapshot A to the game right now
  A and B may be a full name or just its number ("diff 124 127") when only one snapshot has it.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import json
import re

from live.dolphin_mem import Dolphin
from live.game_ram import FLAGS, FLAGS_SIZE, INVENTORY as INV, INV_FIRST_ROW, INV_RECORD as REC, SAVE, SAVE_SIZE, read_save
from randomizer.fossils import item_labels
from randomizer.gamedata import PROJECT, LxmfDatabase

OUT = PROJECT / "output" / "track"
ROWS = 178


def numbered(name):
    """name with the next free number in front ("before_boss" -> "128_before_boss"), unless it
    already starts with a number or with "_" (diff's temporary "_now")."""
    if re.match(r"\d+_|_", name):
        return name
    nums = [int(m.group(1)) for p in OUT.glob("*.json") if (m := re.match(r"(\d+)_", p.stem))]
    return f"{max(nums, default=-1) + 1:02d}_{name}"


def resolve(name):
    """A snapshot's full name from its full name or just its number."""
    if (OUT / f"{name}.json").exists() or not name.isdigit():
        return name
    hits = sorted(p.stem for p in OUT.glob(f"{name}_*.json")
                  if re.match(r"(\d+)_", p.stem).group(1) == name)
    if len(hits) != 1:
        raise SystemExit(f"snapshot number {name} matches {hits or 'nothing'}: give the full name")
    return hits[0]


def snap(name):
    """Save the inventory, story flags and save block now to output/track/<name>.json and .bin."""
    d = Dolphin()
    labels = item_labels(LxmfDatabase())
    inv = read_save(d, INV, (ROWS - INV_FIRST_ROW) * REC)
    counts = {}
    for r in range(INV_FIRST_ROW, ROWS):
        o = (r - INV_FIRST_ROW) * REC
        c = int.from_bytes(inv[o:o + 4], "big")
        if c:
            counts[r] = c
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.bin").write_bytes(d.read(FLAGS, FLAGS_SIZE) + read_save(d, SAVE, SAVE_SIZE))
    (OUT / f"{name}.json").write_text(json.dumps(
        {"items": {str(r): [c, labels.get(r, "")] for r, c in counts.items()}}, indent=1),
        encoding="utf-8")
    return counts


def load(name):
    """(item counts by row, flags + save bytes) of a saved snapshot."""
    j = json.loads((OUT / f"{name}.json").read_text(encoding="utf-8"))
    return {int(r): v for r, v in j["items"].items()}, (OUT / f"{name}.bin").read_bytes()


def diff(a, b=None):
    """Print what changed from snapshot a to b (or to the game right now)."""
    a = resolve(a)
    b = resolve(b) if b is not None else None
    ia, ba = load(a)
    if b is None:
        b = "_now"
        snap(b)
    ib, bb = load(b)
    print(f"== items ({a} -> {b})")
    for r in sorted(set(ia) | set(ib)):
        ca, cb = ia.get(r, [0, ""])[0], ib.get(r, [0, ""])[0]
        if ca != cb:
            print(f"  row {r:3} {(ib.get(r) or ia.get(r))[1]:30} {ca} -> {cb}")
    print("== story flags (byte offset from 0x806B3E50: bits set / cleared)")
    for i in range(FLAGS_SIZE):
        x, y = ba[i], bb[i]
        if x != y:
            on = [k for k in range(8) if y >> k & 1 and not x >> k & 1]
            off = [k for k in range(8) if x >> k & 1 and not y >> k & 1]
            print(f"  +0x{i:04X} ({FLAGS + i:08X})  {x:02x} -> {y:02x}  set {on} cleared {off}")
    print("== other save-block bytes (not inventory counts)")
    inv_lo, inv_hi = INV - SAVE, INV - SAVE + (ROWS - INV_FIRST_ROW) * REC
    groups = []
    for i in range(SAVE_SIZE):
        if ba[FLAGS_SIZE + i] != bb[FLAGS_SIZE + i] and not (inv_lo <= i < inv_hi):
            if groups and i - groups[-1][1] <= 4:
                groups[-1][1] = i
            else:
                groups.append([i, i])
    for s, e in groups[:80]:
        print(f"  save +0x{s:04X} ({SAVE + s:08X})  {ba[FLAGS_SIZE + s:FLAGS_SIZE + e + 1].hex(' ')}"
              f"  ->  {bb[FLAGS_SIZE + s:FLAGS_SIZE + e + 1].hex(' ')}")


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):   # --help prints the header at the top of this file
        print(__doc__)
        sys.exit()
    cmd, *args = sys.argv[1:] or ["help"]
    if cmd == "snap" and len(args) == 1:
        name = numbered(args[0])
        print(f"saved {len(snap(name))} owned item rows to {OUT / name}.json")
    elif cmd == "diff" and args:
        diff(*args[:2])
    else:
        raise SystemExit(__doc__)
