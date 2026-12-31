"""Rare colours: now and then a Spectrobe evolves into its card colours (option rare_colours, in percent).

What it does:
  A library for randomize.py. 13 evolved Spectrobes have a second set of colours on the disc, which the plain game only
  gives through a card code. When an adult grows into one of them in the Lab, it gets those colours this often. Only the
  look changes. A card code gives nothing for a Spectrobe you already have in the same colours, so after a lucky one
  that one's own code says that you have it.

How to run (from the project folder):
  python tools/randomizer/rare_colours.py 100    prints the patched addresses and bytes for the unshuffled game

Details
  Evolving moves a Spectrobe's record to the next creature row. Our code runs in the branch from adult to evolved, right
  after that: if the new row is in our list (the rows that hold one of the 13 after the evolution shuffle), it takes a
  number from the Wii's clock, which nobody can foresee, and sets the record's colour word. Addresses: docs/game/game-code.md.
"""
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
from randomizer.asm import Asm, addi, cmplwi, cmpw, cmpwi, divwu, li, load, lwz, mulli, stw, subf
from randomizer.gamedata import HEAP_BLOCK_PATCH, HEAP_BLOCK_USERS, MEMORY_PATCHES, dol_read

HOOK, RELEARN = 0x80200648, 0x80200690           # the call after an adult's record moved on; r3 = r31 = the record
CODE = 0x8175EF60                                # claimed in gamedata.HEAP_BLOCK_USERS
COLOURED = [f"S{n:03d}C" for n in (0, 2, 11, 13, 14, 16, 19, 21, 23, 24, 25, 26, 27)]     # the ones with CHARA/<name>_CL files
ROW, COLOUR = 0, 4                               # in a record
MFTB_R5 = 0x7CAC42E6                             # r5 = the low half of the clock


def coloured_rows(db):
    """[(creature row, actor name)] of the evolved forms with a second set of colours, as this build has them."""
    from randomizer.evolution import _rows
    return [(r, name) for r, _, form, name in _rows(db) if form == 2 and name in COLOURED]


def patches(percent, rows):
    """{RAM address: bytes}: our function with its list of rows, and the call to it."""
    def code(table):
        a = Asm(CODE)
        a(lwz(4, ROW, 3), load(5, table - 4))
        a.at("next")
        a(addi(5, 5, 4), lwz(6, 0, 5), cmpwi(6, 0))
        a.br("beq", "done")
        a(cmpw(6, 4))
        a.br("bne", "next")
        a(MFTB_R5, li(6, 100), divwu(6, 5, 6), mulli(6, 6, 100), subf(5, 6, 5), cmplwi(5, percent))      # r5 = clock % 100
        a.br("bge", "done")
        a(li(0, 1), stw(0, COLOUR, 3))
        a.at("done")
        a.br("b", RELEARN)
        return a.bytes()
    size = len(code(CODE))
    data = code(CODE + size) + struct.pack(f">{len(rows) + 1}I", *rows, 0)
    assert len(data) <= HEAP_BLOCK_USERS[CODE][0], "no room"
    hook = Asm(HOOK)
    hook.br("bl", CODE)
    return {CODE: data, HOOK: hook.bytes(), **HEAP_BLOCK_PATCH}


def rare_colours(db, percent, log):
    """Add it to this build; one spoiler line for the chance and one per Spectrobe. After evolution_shuffle."""
    call = Asm(HOOK)
    call.br("bl", RELEARN)
    if dol_read(HOOK, 4) != call.bytes():
        raise SystemExit("rare_colours.py: the game's code for evolving isn't where it was")
    rows = coloured_rows(db)
    MEMORY_PATCHES.update(patches(percent, [r for r, _ in rows]))
    log.append(f"{percent}% of the time these evolve into their card colours: " + ", ".join(name for _, name in rows))


if __name__ == "__main__":
    from randomizer.gamedata import LxmfDatabase
    for at, data in patches(int(sys.argv[1]) if sys.argv[1:] else 10, [r for r, _ in coloured_rows(LxmfDatabase())]).items():
        print(f"0x{at:08X} ({len(data)} bytes): {data.hex().upper()}")
