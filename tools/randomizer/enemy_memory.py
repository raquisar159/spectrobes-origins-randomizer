"""Enemy memory: a fight with many kinds of enemies no longer writes over the game's own code.

What it does:
  A library, always on (fixes.py's game_fixes). The game reserves 1 MB for each kind of ordinary enemy in a
  fight, and only 3 or 4 such places fit. When one more kind is asked for, it gets no memory, but the game never checks that and
  loads the files over its own program: a crash, or strange behaviour later. With this patch
  - an enemy reserves the size of its own files (0.15 to 0.95 MB), so more kinds fit;
  - if there is still no room, it waits and asks again every frame, until a beaten kind has left.

How to run (from the project folder):
  a library: fixes.py calls install().
  python tools/randomizer/enemy_memory.py     prints the patched addresses and bytes

Notes:
  Seen in the Great Desert with the enemy mix on. No randomness: a seed stays the same with it.
  Doc: docs/game/enemy-data.md, "Memory for enemies in a fight".

Details
  A character's three files (model, _KEY, _EFF) share one block, described by a record: +4 its address, +8 its
  size, +0x38 taken from the top of the pool, +0x3a which pool. Three places change:
  - SIZE_AT: the enemy branch passes the size already added up (r24, as other characters do), not 0x100000.
  - FREE_AT: "is this record free?" looks at the size, not the address. A waiting record has a size but no
    address yet, and must not be given to another character. The game clears both when it lets go of a record.
  - LOAD_AT: just before a file is opened. Without an address our code asks for memory again, now also
    in the pool that the game itself falls back on for some characters (LAY_MARIONE). Still none: skip this
    file; its state stays 0 (not loaded), so the game comes back to it next frame.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import struct

from randomizer.asm import Asm, cmpwi, lwz
from randomizer.gamedata import CODE_CAVES, MEMORY_PATCHES, dol_read

CAVE = 0x8044EF80                               # claimed in gamedata.CODE_CAVES
SIZE_AT, SIZE_WAS, SIZE_NOW = 0x80286080, 0x3C800010, 0x7F04C378    # lis r4,0x10 -> mr r4,r24
FREE_AT, FREE_WAS, FREE_NOW = 0x80286458, 0x80050004, 0x80050008    # lwz r0,4(r5) -> lwz r0,8(r5)
LOAD_AT, LOAD_WAS = 0x8028707C, 0x819F0000      # lwz r12,0(r31): the first step of opening the file
SKIP = 0x80287120                               # past the opening: this file's other states
RESERVE = 0x8028647C                            # (r3 record, r4 size, r5 from the top, r6 pool: 0 MOTION, 1 STAGE, 2 MOTION or LAY_MARIONE)
RECORD = 0x2F4                                  # a file's (r30) record


def patches():
    """{RAM address: bytes}: our code and the three changed instructions. Stops if main.dol isn't as expected."""
    lbz = lambda rd, d, ra: 34 << 26 | rd << 21 | ra << 16 | d
    subfic = lambda rd, ra, v: 8 << 26 | rd << 21 | ra << 16 | v
    for at, was in ((SIZE_AT, SIZE_WAS), (FREE_AT, FREE_WAS), (LOAD_AT, LOAD_WAS)):
        if dol_read(at, 4) != struct.pack(">I", was):
            raise SystemExit(f"main.dol at {at:08X}: expected {was:08X}, found {dol_read(at, 4).hex()}")
    a = Asm(CAVE)
    a(lwz(3, RECORD, 30), lwz(0, 4, 3), cmpwi(0, 0)); a.br("bne", "open")
    a(lwz(4, 8, 3), lbz(5, 0x38, 3), lbz(6, 0x3A, 3), subfic(6, 6, 2))      # STAGE stays STAGE (1), else 2
    a.br("bl", RESERVE)
    a(lwz(3, RECORD, 30), lwz(0, 4, 3), cmpwi(0, 0)); a.br("bne", "open")
    a.br("b", SKIP)
    a.at("open")
    a(LOAD_WAS)
    a.br("b", LOAD_AT + 4)
    code = a.bytes()
    assert len(code) <= CODE_CAVES[CAVE][0], "cave too small"
    hook = Asm(LOAD_AT)
    hook.br("b", CAVE)
    return {CAVE: code, SIZE_AT: struct.pack(">I", SIZE_NOW), FREE_AT: struct.pack(">I", FREE_NOW), LOAD_AT: hook.bytes()}


def install(log):
    """Add the patch to this build, with its spoiler line."""
    MEMORY_PATCHES.update(patches())
    log.append("main.dol: an enemy reserves the size of its own files, and waits when there is no room (the game wrote over its own code)")


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    for at, data in sorted(patches().items()):
        print(f"{at:08X}: {len(data)} bytes: {data.hex(' ', 4)}")


if __name__ == "__main__":
    main()
