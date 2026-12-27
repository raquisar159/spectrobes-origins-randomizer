"""Item boxes in a row: several "You got ..." boxes opened by one script event show one after another.

What it does:
  In the game, an item box that opens while another is still open takes its place, so of five boxes only
  the last is seen. No original script opens two at once (they end up together because a gift that
  gave Lost Memos can now give five different items). This adds a small machine-code patch: a
  box that can't open yet goes on a waiting list, and opens once the one before it was closed.
  Used by placed_gifts.patch_gifts. A script that opens one box at a time runs as before.

How to run (from the project folder):
  python tools/randomizer/itemboxes.py      prints the patched addresses and bytes

Notes:
  Doc: docs/randomizer/logic.md, *Script gifts*; where new code may go: docs/game/code-patches.md.
  The script itself must never wait for a box: an area's loading screen lasts until its script has
  nothing left to do, and a box only opens after it (waiting would freeze the game there).

Details
  Two hooks:
  - box: in Script_DoItemBox, right after it took a box's item row off the script's queue. If a box is
    in the way, or others are waiting already, the row goes on our list and the handler ends as
    if there were no box screen. Otherwise it opens the box itself, as before.
  - frame: around Script_RunQueue (every script, every frame). Once no box is in the way it opens
    the first one on the list, with the same two calls as Script_DoItemBox.
  "In the way" (busy), read from the mode server: event 0x21 (open the item box) is still held, mode 0x22 (the
  item box) is in its list of new, active or suspended modes, or finished this very frame. That last
  one leaves the frame in which itemDialogClosed is true to the scripts that wait for it.
  The list is LIST_SIZE item rows, one byte each, 0 = free. Full: the box opens at once, as in the game.
  wide: the rows are 32-bit numbers instead, for builds with owner boxes (owner_boxes.py).
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer.asm import Asm, addi, cmpwi, li, load, lwz, mr, stw, vcall
from randomizer.gamedata import HEAP_BLOCK_PATCH, HEAP_BLOCK_USERS, MEMORY_PATCHES, dol_read

CAVE = 0x81761500                   # claimed in gamedata.HEAP_BLOCK_USERS
LIST_SIZE = 12                      # waiting boxes; the most one event has is 5
BOX_EVENT, BOX_MODE = 0x21, 0x22
HAVE_SERVER_CALL, HAVE_SERVER = 0x8014A274, 0x802BB704  # Script_DoItemBox: is there a mode server?
RUN_CALL, RUN_REQUESTS = 0x801403E0, 0x8014AA74         # the only call of Script_RunQueue
MODE_SERVER, SCRATCHPAD = -0x12A0, -0xBB0               # r13 +
HELD_EVENTS, FINISHED = 0x60, 0x38                      # mode server: arrays (pointer, count)
MODE_LISTS = (0x18, 0x24, 0x30)     # mode server: new, active, suspended modes (linked; mode id at +8)
SET_ROW, HOLD_EVENT = 0x28, 0x28    # virtual calls: scratchpad's box item; server's held event
MFLR0, MTLR0, BLR = 0x7C0802A6, 0x7C0803A6, 0x4E800020


def lbz(d, off, a):
    return 34 << 26 | d << 21 | a << 16 | off & 0xFFFF


def stb(s, off, a):
    return 38 << 26 | s << 21 | a << 16 | off & 0xFFFF


def cmpw(a, b):
    return 31 << 26 | a << 16 | b << 11


def _branch(kind, here, target):
    a = Asm(here)
    a.br(kind, target)
    return a.bytes()


def routines(wide=False):
    """The new code; labels box, frame, list. wide: the list holds 32-bit numbers."""
    step, get, put = (4, lwz, stw) if wide else (1, lbz, stb)
    list_at = CAVE                               # the list comes first, so its address is known
    a = Asm(CAVE + LIST_SIZE * step)

    a.at("busy")                                 # -> r3 = 1 if a box is in the way (uses r0, r5-r7)
    a(lwz(5, MODE_SERVER, 13), li(3, 1))
    for n, (at, what) in enumerate(((HELD_EVENTS, BOX_EVENT), (FINISHED, BOX_MODE))):
        a(lwz(6, at, 5), lwz(7, at + 4, 5))
        a.at(f"array{n}")
        a(cmpwi(7, 0))
        a.br("beq", f"array{n}_end")
        a(lwz(0, 0, 6), cmpwi(0, what), addi(6, 6, 4), addi(7, 7, -1))
        a.br("bne", f"array{n}")
        a(BLR)
        a.at(f"array{n}_end")
    a(addi(6, 5, MODE_LISTS[0]))
    a.at("modes")                                # r6 = a list's head, r7 = its entry
    a(mr(7, 6))
    a.at("mode")
    a(lwz(7, 0, 7), cmpw(7, 6))
    a.br("beq", "modes_next")
    a(lwz(0, 8, 7), cmpwi(0, BOX_MODE))
    a.br("bne", "mode")
    a(BLR)
    a.at("modes_next")
    a(addi(6, 6, MODE_LISTS[1] - MODE_LISTS[0]), addi(0, 5, MODE_LISTS[-1] + 12), cmpw(6, 0))
    a.br("bne", "modes")
    a(li(3, 0), BLR)

    a.at("box")                                  # r31 = the row; returns 0 = don't open it now
    a(0x9421FFF0, MFLR0, stw(0, 20, 1))          # stwu r1,-16(r1)
    a.br("bl", HAVE_SERVER)
    a(cmpwi(3, 0))
    a.br("beq", "box_end")
    a(load(8, list_at), get(0, 0, 8), cmpwi(0, 0))
    a.br("bne", "add")                           # others wait already: behind them
    a.br("bl", "busy")
    a(cmpwi(3, 0), li(3, 1))
    a.br("beq", "box_end")                       # nothing in the way: the game opens it
    a.at("add")
    a(addi(9, 8, (LIST_SIZE - 1) * step), li(3, 1))
    a.at("find")
    a(get(0, 0, 8), cmpwi(0, 0))
    a.br("beq", "free")
    a(addi(8, 8, step), cmpw(8, 9))
    a.br("bne", "find")                          # (the last entry stays 0: the end of the list)
    a.br("b", "box_end")
    a.at("free")
    a(put(31, 0, 8), li(3, 0))
    a.at("box_end")
    a(lwz(0, 20, 1), MTLR0, addi(1, 1, 16), BLR)

    a.at("frame")
    a(0x9421FFF0, MFLR0, stw(0, 20, 1))
    a.br("bl", RUN_REQUESTS)
    a(load(8, list_at), get(4, 0, 8), cmpwi(4, 0))
    a.br("beq", "box_end")
    a.br("bl", "busy")
    a(cmpwi(3, 0), lwz(3, SCRATCHPAD, 13))
    a.br("bne", "box_end")
    a(cmpwi(3, 0))
    a.br("beq", "box_end")
    a.at("shift")                                # the others move up
    a(get(0, step, 8), put(0, 0, 8), addi(8, 8, step), cmpwi(0, 0))
    a.br("bne", "shift")
    a(vcall(SET_ROW), lwz(3, MODE_SERVER, 13), li(4, BOX_EVENT), vcall(HOLD_EVENT))
    a.br("b", "box_end")
    return a


def patches(wide=False):
    """{RAM address: bytes}: the new code, its place in the heap block, the two hooks. Stops if main.dol isn't as expected."""
    a, size = routines(wide), LIST_SIZE * (4 if wide else 1)
    code = bytes(size) + a.bytes()
    assert len(code) <= HEAP_BLOCK_USERS[CAVE][0], f"claim too small for {len(code)} bytes"
    out = {**HEAP_BLOCK_PATCH, CAVE: code}
    for at, target, label in ((HAVE_SERVER_CALL, HAVE_SERVER, "box"), (RUN_CALL, RUN_REQUESTS, "frame")):
        old = _branch("bl", at, target)
        if dol_read(at, 4) != old:
            raise SystemExit(f"main.dol at {at:08X}: expected {old.hex()}, found {dol_read(at, 4).hex()}")
        out[at] = _branch("bl", at, CAVE + size + a.labels[label])
    return out


def boxes_in_a_row(wide=False):
    """Add the patch to this build."""
    MEMORY_PATCHES.update(patches(wide))


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    for at, data in sorted(patches().items()):
        print(f"{at:08X}: {len(data)} bytes: {data.hex(' ', 4)}")


if __name__ == "__main__":
    main()
