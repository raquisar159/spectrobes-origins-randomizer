"""Seed mark: an Archipelago build, and every save started in it, says which seed and player it is for.

What it does:
  Part of every build from an Archipelago seed (randomize.py --ap-seed), and of no other. The client
  must never send checks from the wrong game or save, so:
  - the build carries a mark in RAM (game_ram.AP_BUILD): multiworld, player number, seed mark
  - starting a new game writes the seed mark into the save (game_ram.AP_SAVE), where it stays
  A save from any other game has another mark or none, and the client refuses it.

How to run (from the project folder):
  python tools/randomizer/seed_mark.py      prints the patched addresses and bytes (with an example mark)

Notes:
  What the marks are made of: live/ap_game.py. Doc: docs/archipelago/archipelago-world.md, "The client".

Details
  A new game clears the Wi-Fi ranking block, which holds our dig-spot flags, twice: in RAM (SakeRank_ClearAll)
  and in the new save file (Save_BuildFile). Both go through SakeRank_Clear(block), which nothing else
  calls. Its last word, "b memset", goes to our code instead: clear as before, then write the mark
  into the cleared block. So the mark is there before the first save, in RAM and in the file.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import struct

from live import ap_game
from live.game_ram import AP_BUILD, AP_BUILD_SIZE, AP_SAVE, FLAGS
from randomizer.asm import MFLR, MTLR, Asm, addi, load, lwz, stw, stwu
from randomizer.gamedata import HEAP_BLOCK_PATCH, HEAP_BLOCK_USERS, MEMORY_PATCHES, dol_read

CLEAR_END, MEMSET = 0x803BD648, 0x8000443C      # SakeRank_Clear's last word: b memset(block, 0, 0x26F8)
MARK_IN_BLOCK = AP_SAVE + 4 - FLAGS             # where the mark goes, from the block's start
BLR = 0x4E800020


def _b(here, target):
    a = Asm(here)
    a.br("b", target)
    return a.bytes()


def patches(mark):
    """{RAM address: bytes} for the build mark `mark` (ap_game.build_mark). Stops if main.dol isn't as expected."""
    assert len(mark) == AP_BUILD_SIZE
    if dol_read(CLEAR_END, 4) != _b(CLEAR_END, MEMSET):
        raise SystemExit(f"main.dol at {CLEAR_END:08X}: expected {_b(CLEAR_END, MEMSET).hex()}, "
                         f"found {dol_read(CLEAR_END, 4).hex()}")
    a = Asm(AP_BUILD + AP_BUILD_SIZE)
    a(stwu(1, -16, 1), MFLR, stw(0, 20, 1), stw(3, 8, 1))       # r3 = the block
    a.br("bl", MEMSET)
    a(lwz(3, 8, 1), load(5, AP_BUILD + AP_BUILD_SIZE - 8))      # the seed mark: the build mark's last 8 bytes
    a(addi(4, 3, MARK_IN_BLOCK))
    a(lwz(0, 0, 5), stw(0, 0, 4), lwz(0, 4, 5), stw(0, 4, 4))
    a(lwz(0, 20, 1), MTLR, addi(1, 1, 16), BLR)
    code = mark + a.bytes()
    assert len(code) <= HEAP_BLOCK_USERS[AP_BUILD][0], "claim too small"
    return {**HEAP_BLOCK_PATCH, AP_BUILD: code, CLEAR_END: _b(CLEAR_END, AP_BUILD + AP_BUILD_SIZE)}


def mark_build(ap, log):
    """ap: the seed (ap_seed.read()). Adds the patch and one spoiler line."""
    MEMORY_PATCHES.update(patches(ap["mark"]))
    log.append(f"this build and saves started in it are marked {ap['mark'][-8:].hex()} for the Archipelago client")


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    for at, data in sorted(patches(ap_game.build_mark("EXAMPLE", 1, {})).items()):
        print(f"{at:08X}: {data.hex(' ', 4)}")


if __name__ == "__main__":
    main()
