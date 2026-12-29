"""Minerals stack: a Spectrobe in the Incubator room eats all minerals of one kind in one go.

What it does:
  A library for randomize.py, always in the patch, no randomness. When a Spectrobe has eaten a
  mineral off the floor, it also eats all others of the same kind in the room, wherever they lie, as long as it is
  allowed to: at level 100 it stops, as in the plain game, and what is left stays on the floor.
  Evolve Minerals never stack. The room holds 30 minerals (the game's own rule, docs/randomizer/evolution.md), so that is the most.

How to run (from the project folder):
  python tools/randomizer/mineral_stack.py         prints the patched addresses and bytes

Details
  The room keeps its minerals in a list object; "a Spectrobe eats this one" is the first method in its table of
  methods. We put our own function there. It notes the kind before the first bite, because the game destroys a
  mineral that is eaten, and then goes through the list from the end: eating number n only moves the ones after it,
  so nothing is skipped. Each is eaten with the game's own function: experience, bonuses, the numbers that rise up,
  the level-up and the count in the mission all go as they would one by one.
  A mineral with flag 2 is one the game's Spectrobes don't go for either (it isn't ready to be eaten): left alone.
  Ids are 64 bits, so each takes two registers or words. Addresses: docs/game/game-code.md.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
from randomizer.asm import MFLR, MTLR, Asm, add, addi, cmpwi, li, lwz, mr, slwi, stw, stwu, vcall
from randomizer.gamedata import CODE_CAVES, MEMORY_PATCHES, dol_read

EAT_SLOT, EAT = 0x8063BAB4, 0x8011F368           # the method's place in the table, and the game's function
AT_INDEX, MAY_EAT = 0x80120600, 0x801207C4
CAVE = 0x8044EDE0                                # claimed in gamedata.CODE_CAVES
EVOLVE = 12                                      # the kind that never stacks
FIND, KIND, HAS_FLAG, NOT_READY = 0x1C, 0x0C, 0x24, 2   # methods: the list's "find this id"; a mineral's kind, its flags
LIST, COUNT = 4, 8                               # in the list object: its ids, and how many
SAVED, FRAME = 0x10, 0x40                        # on the stack: r21-r31, all of it


def patches():
    """{RAM address: bytes}: our function, and its address in the table of methods."""
    stmw, lmw = (lambda r, d, a, op=op: (op << 26) | (r << 21) | (a << 16) | d for op in (47, 46))
    cmpw = lambda ra, rb: (31 << 26) | (ra << 16) | (rb << 11)
    a = Asm(CAVE)
    a(stwu(1, -FRAME, 1), MFLR, stw(0, FRAME + 4, 1), stmw(21, SAVED, 1))
    a(mr(31, 3), mr(30, 7), mr(29, 8), mr(26, 5), mr(27, 6))             # the list, the Spectrobe's id, the mineral's id
    a(li(21, 0), li(25, EVOLVE), vcall(FIND), cmpwi(3, 0))               # r21 = the answer, r25 = the kind (not found: just one)
    a.br("beq", "eat")
    a(vcall(KIND), mr(25, 3))
    a.at("eat")
    a(mr(3, 31), mr(5, 26), mr(6, 27), mr(7, 30), mr(8, 29))
    a.br("bl", EAT)
    a(cmpwi(3, 0))                                                       # not eaten
    a.br("beq", "done")
    a(cmpwi(21, 0), li(21, 1))                                           # the answer: at least one was eaten
    a.br("bne", "look")
    a(lwz(23, COUNT, 31), cmpwi(25, EVOLVE))                             # after the first bite: r23 = index, from the end
    a.br("beq", "done")
    a.at("look")
    a(addi(23, 23, -1), cmpwi(23, 0))
    a.br("blt", "done")
    a(mr(3, 31), mr(4, 23))
    a.br("bl", AT_INDEX)
    a(cmpwi(3, 0))
    a.br("beq", "look")
    a(mr(22, 3), vcall(KIND), cmpw(3, 25))
    a.br("bne", "look")
    a(mr(3, 22), li(4, NOT_READY), vcall(HAS_FLAG), cmpwi(3, 0))
    a.br("bne", "look")
    a(lwz(4, LIST, 31), slwi(3, 23, 3), add(4, 4, 3), lwz(26, 0, 4), lwz(27, 4, 4))
    a(mr(3, 31), mr(5, 26), mr(6, 27), mr(7, 30), mr(8, 29))
    a.br("bl", MAY_EAT)
    a(cmpwi(3, 0))
    a.br("bne", "eat")
    a.at("done")
    a(mr(3, 21), lmw(21, SAVED, 1), lwz(0, FRAME + 4, 1), MTLR, addi(1, 1, FRAME), 0x4E800020)
    code = a.bytes()
    assert len(code) <= CODE_CAVES[CAVE][0], "cave too small"
    return {CAVE: code, EAT_SLOT: CAVE.to_bytes(4, "big")}


def stack_minerals(log):
    """Add it to this build; one spoiler line."""
    if dol_read(EAT_SLOT, 4) != EAT.to_bytes(4, "big"):
        raise SystemExit("mineral_stack.py: the game's table of mineral methods isn't where it was")
    MEMORY_PATCHES.update(patches())
    log.append("Incubator room: a Spectrobe that eats a mineral eats all others of the same kind in the room too "
               "(not Evolve Minerals)")


if __name__ == "__main__":
    for at, data in patches().items():
        print(f"0x{at:08X} ({len(data)} bytes): {data.hex().upper()}")
