"""Minerals stack: a Spectrobe in the Incubator room eats a small pile of minerals in one go.

What it does:
  A library for randomize.py, always in the patch, no randomness. When a Spectrobe has eaten a
  mineral off the floor, it also eats up to MORE others of the same kind that lie within REACH of it, if it is
  allowed to: at level 100 it stops, as in the plain game, and what is left stays on the floor.
  Evolve Minerals never stack. The room still holds 30 minerals (the game's own rule, docs/randomizer/evolution.md).

How to run (from the project folder):
  python tools/randomizer/mineral_stack.py         prints the patched addresses and bytes

Details
  The room keeps its minerals in a list object; "a Spectrobe eats this one" is the first method in its table of
  methods. We put our own function there. It notes the minerals to eat before the first bite, because the game
  destroys a mineral that is eaten, and then calls the game's own function for each: experience, bonuses, the
  numbers that rise up, the level-up and the count in the mission all go as they would one by one.
  Ids are 64 bits, so each takes two registers or words. Addresses: docs/game/game-code.md.
"""
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
from randomizer.asm import MFLR, MTLR, Asm, add, addi, cmpwi, li, lis, lwz, mr, slwi, stw, stwu, vcall
from randomizer.gamedata import CODE_CAVES, MEMORY_PATCHES, dol_read

EAT_SLOT, EAT = 0x8063BAB4, 0x8011F368           # the method's place in the table, and the game's function
AT_INDEX, MAY_EAT, FLAT_DISTANCE = 0x80120600, 0x801207C4, 0x8007EB04       # the last: squared, without the height
CAVE = 0x8044EDE0                                # claimed in gamedata.CODE_CAVES
MORE, REACH = 4, 40                              # so five at a time; minerals dropped at a run land about 35 apart
EVOLVE = 12                                      # the kind that never stacks
FIND, KIND, PLACE = 0x1C, 0x0C, 0x2C             # methods: the list's "find this id"; a mineral's kind and position
LIST, COUNT = 4, 8                               # in the list object: its ids, and how many
IDS, SQUARE, SAVED, FRAME = 0x08, 0x30, 0x38, 0x70      # on the stack: ids to eat, a number, r18-r31, all of it


def patches():
    """{RAM address: bytes}: our function, and its address in the table of methods."""
    square = int.from_bytes(struct.pack(">f", REACH ** 2), "big")
    assert not square & 0xFFFF, "REACH: its square must fit in one lis"
    stmw, lmw = (lambda r, d, a, op=op: (op << 26) | (r << 21) | (a << 16) | d for op in (47, 46))
    cmpw = lambda ra, rb: (31 << 26) | (ra << 16) | (rb << 11)
    a = Asm(CAVE)
    a(stwu(1, -FRAME, 1), MFLR, stw(0, FRAME + 4, 1), stmw(18, SAVED, 1))
    a(mr(31, 3), mr(30, 7), mr(29, 8))                                   # the list, the Spectrobe's id
    a(stw(5, IDS, 1), stw(6, IDS + 4, 1), addi(28, 1, IDS), mr(27, 28), li(21, 0))   # r28 = the last id noted, r27 = the one to eat
    a(vcall(FIND), cmpwi(3, 0))
    a.br("beq", "eat")
    a(mr(26, 3), vcall(KIND), mr(25, 3), cmpwi(3, EVOLVE))               # r26 = the mineral, r25 = its kind
    a.br("beq", "eat")
    a(mr(3, 26), vcall(PLACE), mr(24, 3), lwz(23, COUNT, 31))            # r24 = its position, r23 = index
    a.at("look")
    a(addi(23, 23, -1), cmpwi(23, 0))
    a.br("blt", "eat")
    a(mr(3, 31), mr(4, 23))
    a.br("bl", AT_INDEX)
    a(cmpwi(3, 0))
    a.br("beq", "look")
    a(cmpw(3, 26))                                                       # the bitten one itself
    a.br("beq", "look")
    a(mr(22, 3), vcall(KIND), cmpw(3, 25))
    a.br("bne", "look")
    a(mr(3, 22), vcall(PLACE), mr(4, 24))
    a.br("bl", FLAT_DISTANCE)
    a((52 << 26) | (1 << 21) | (1 << 16) | SQUARE, lwz(3, SQUARE, 1), lis(4, square >> 16), cmpw(3, 4))
    a.br("bgt", "look")                          # stfs: positive floats compare like whole numbers
    a(lwz(4, LIST, 31), slwi(3, 23, 3), add(4, 4, 3), lwz(5, 0, 4), lwz(6, 4, 4))
    a(stwu(5, 8, 28), stw(6, 4, 28), addi(3, 1, IDS + 8 * MORE), cmpw(28, 3))
    a.br("blt", "look")
    a.at("eat")
    a(mr(3, 31), lwz(5, 0, 27), lwz(6, 4, 27), mr(7, 30), mr(8, 29))
    a.br("bl", EAT)
    a(cmpwi(3, 0))                                                       # not eaten
    a.br("beq", "done")
    a(li(21, 1), cmpw(27, 28))                                           # the answer: at least one was eaten
    a.br("beq", "done")
    a(addi(27, 27, 8), mr(3, 31), lwz(5, 0, 27), lwz(6, 4, 27), mr(7, 30), mr(8, 29))
    a.br("bl", MAY_EAT)
    a(cmpwi(3, 0))
    a.br("bne", "eat")
    a.at("done")
    a(mr(3, 21), lmw(18, SAVED, 1), lwz(0, FRAME + 4, 1), MTLR, addi(1, 1, FRAME), 0x4E800020)
    code = a.bytes()
    assert len(code) <= CODE_CAVES[CAVE][0], "cave too small"
    return {CAVE: code, EAT_SLOT: CAVE.to_bytes(4, "big")}


def stack_minerals(log):
    """Add it to this build; one spoiler line."""
    if dol_read(EAT_SLOT, 4) != EAT.to_bytes(4, "big"):
        raise SystemExit("mineral_stack.py: the game's table of mineral methods isn't where it was")
    MEMORY_PATCHES.update(patches())
    log.append(f"Incubator room: a Spectrobe that eats a mineral eats up to {MORE} more of the same kind lying beside it "
               "(not Evolve Minerals)")


if __name__ == "__main__":
    for at, data in patches().items():
        print(f"0x{at:08X} ({len(data)} bytes): {data.hex().upper()}")
