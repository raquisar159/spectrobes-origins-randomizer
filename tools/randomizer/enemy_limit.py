"""Limit on enemy levels: no enemy is more than so many levels above your team (option enemy_level_limit).

What it does:
  A library for randomize.py. When an enemy or boss appears, its level is lowered to your team's highest level plus the
  limit, if it would be above that. It never raises a level. The team is Rallen, Jeena and the battle team (not the
  child Spectrobes).

How to run (from the project folder):
  python tools/randomizer/enemy_limit.py 5       prints the patched addresses and bytes for 5 levels

Details
  Every enemy's level goes through the game's function "set this level" (SET_LEVEL), called in two places: when the
  enemy is made, and when a script changes its level. Both calls go to our code first, which looks up the highest level
  of the team through the game's own objects, lowers the wanted level if needed and goes on to the game's function.
  An enemy that is already there keeps its level when the team levels up. Addresses: docs/game/game-code.md.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
from randomizer.asm import BCTRL, MFLR, MTCTR12, MTLR, Asm, addi, cmplw, cmpwi, li, lmw, lwz, lwzx, mr, stmw, stw, stwu, vcall
from randomizer.gamedata import HEAP_BLOCK_PATCH, HEAP_BLOCK_USERS, MEMORY_PATCHES, dol_read

SET_LEVEL, GAME_GET = 0x80200378, 0x801313F8
CALLS = 0x800D2D8C, 0x8026B2C0                   # r3 = the enemy's record, r4 = where its level stands
CODE = 0x8175EE00                                # claimed in gamedata.HEAP_BLOCK_USERS
HUMANS, TEAM = 0x64, 0x70                        # methods of the game object: Rallen and Jeena; the team's lists
COUNT, HUMAN_AT, SPECTROBE_AT, LIST_AT, RECORD = 0x14, 0x0C, 0x10, 0x10, 0x0C      # methods of those
GROWN = 1                                        # the team's second list: adult and evolved Spectrobes
LEVEL, FRAME = 0x7C, 0x40                        # in a record; our place on the stack


def patches(limit):
    """{RAM address: bytes}: our function, and the two calls to it."""
    a = Asm(CODE)
    a(stwu(1, -FRAME, 1), MFLR, stw(0, FRAME + 4, 1), stmw(25, 0x10, 1))
    a(mr(31, 3), mr(30, 4), li(29, 0))                                   # r29 = the team's highest level
    a.br("bl", GAME_GET)
    a(cmpwi(3, 0))
    a.br("beq", "done")
    a(mr(25, 3), vcall(HUMANS), li(26, HUMAN_AT))
    a.br("bl", "highest")
    a(li(0, GROWN), stw(0, 8, 1), mr(3, 25), vcall(TEAM), addi(4, 1, 8), vcall(LIST_AT), li(26, SPECTROBE_AT))
    a.br("bl", "highest")
    a(cmpwi(29, 0), addi(29, 29, limit), lwz(0, 0, 30))
    a.br("beq", "done")                                                  # no team yet
    a(cmplw(0, 29))
    a.br("ble", "done")
    a(stw(29, 0, 30))
    a.at("done")
    a(mr(3, 31), mr(4, 30), lmw(25, 0x10, 1), lwz(0, FRAME + 4, 1), MTLR, addi(1, 1, FRAME))
    a.br("b", SET_LEVEL)
    a.at("highest")                      # r3 = a list, r26 = its method "number n": r29 = the highest level in it, if higher
    a(MFLR, stw(0, 0xC, 1), cmpwi(3, 0), mr(27, 3), li(28, 0))
    a.br("beq", "end")
    a.at("next")
    a(mr(3, 27), vcall(COUNT), cmplw(28, 3))
    a.br("bge", "end")
    a(stw(28, 8, 1), addi(28, 28, 1), mr(3, 27), addi(4, 1, 8))
    a(lwz(12, 0, 3), lwzx(12, 12, 26), MTCTR12, BCTRL)                   # as vcall, with the method from r26
    a(cmpwi(3, 0))
    a.br("beq", "next")                                                  # an empty place
    a(vcall(RECORD), cmpwi(3, 0))
    a.br("beq", "next")
    a(lwz(0, LEVEL, 3), cmplw(0, 29))
    a.br("ble", "next")
    a(mr(29, 0))
    a.br("b", "next")
    a.at("end")
    a(lwz(0, 0xC, 1), MTLR, 0x4E800020)
    out = {CODE: a.bytes(), **HEAP_BLOCK_PATCH}
    assert len(out[CODE]) <= HEAP_BLOCK_USERS[CODE][0], "no room"
    for at in CALLS:
        call = Asm(at)
        call.br("bl", CODE)
        out[at] = call.bytes()
    return out


def enemy_level_limit(limit, log):
    """Add it to this build; one spoiler line."""
    for at in CALLS:
        call = Asm(at)
        call.br("bl", SET_LEVEL)
        if dol_read(at, 4) != call.bytes():
            raise SystemExit("enemy_limit.py: the game's code for an enemy's level isn't where it was")
    MEMORY_PATCHES.update(patches(limit))
    log.append(f"No enemy or boss is more than {limit} levels above the highest level of Rallen, Jeena and the battle team")


if __name__ == "__main__":
    for at, data in patches(int(sys.argv[1]) if sys.argv[1:] else 5).items():
        print(f"0x{at:08X} ({len(data)} bytes): {data.hex().upper()}")
