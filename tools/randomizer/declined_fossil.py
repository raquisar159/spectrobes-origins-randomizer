"""Declined fossils: a placed cleaned fossil you turn down stays at its spot instead of being lost.

What it does:
  Part of every randomizer build that places items (no option, no randomness). With all 40 places for
  cleaned fossils taken, the game asks whether you want to make room. Its answer comes after the script
  has already marked the spot as done and asked for the "Obtained" box. With this, both wait for the answer:
  - you make room and get the fossil: the spot is done and the box shows, as before;
  - you turn it down: no box, and the spot is not done. It has its fossil again when you come back.
  For dig spots, mineral deposits, Lost Memo spots, the Cube spots and Stone Markers. Gifts from
  people, story gifts and log book rewards are left alone: scenes wait for their box to close.

How to run (from the project folder):
  python tools/randomizer/randomize.py          (runs it: through retry_keep.keep_items)
  python tools/randomizer/declined_fossil.py    prints the patched addresses and bytes

Notes:
  Doc: docs/archipelago/archipelago.md, "Turning a cleaned fossil down". Works together with retry_keep.py.

Details
  The script event of such a place (retry_keep.keep_event) queues
      addCleanStone, swap, addCleanStone, enableKey(done), swap, enableKey(done), startItemDialog
  and the game works all of it off while its question is still to come. STEP follows it:
      0 nothing open   1 the question opened   2 in between the two swaps   3 after them
      4 the done flag came and is kept in FLAG   5 the box came too and is kept in ROW
  A gift has no swaps, so it never gets past 1 and its flags and box go on as in the game.
  From 1, the two swaps exchange nothing, they only set retry_keep's STATE: the live list is full, so the give
  for the backup finds no place either, and the backup gets neither the fossil nor the flag. After
  Retry the place gives it again.
  The hooks: AddCleanStoneQueue_Apply's screen call, FlagQueue_Apply (before retry_keep's own code),
  Script_DoItemBox (before itemboxes.py's, if the build has it) and the last step of the question's screen.
  There the screen's fossil row (+0x38) is 0 if the fossil was stored, else it was turned down.
  The place's script stops the player first, and only the closing "Obtained" box lets him go again. So without
  a box, PLAY_RELEASE has to be asked for (else Rallen is stuck until he leaves the area).
  A second question while one is open is not followed: its place works as in the game.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer.asm import MFLR, MTLR, Asm, addi, cmplwi, cmpwi, li, load, lwz, mr, stw, stwu, vcall
from randomizer.gamedata import HEAP_BLOCK_PATCH, HEAP_BLOCK_USERS, dol_read
from randomizer.itemboxes import BOX_EVENT, HAVE_SERVER, HAVE_SERVER_CALL, HOLD_EVENT, MODE_SERVER, SCRATCHPAD, SET_ROW, cmpw

CAVE = 0x81760120                               # claimed in gamedata.HEAP_BLOCK_USERS
STEP, SCREEN, FLAG, ROW = 0, 4, 8, 16           # variables at CAVE +: FLAG = the flag's set and number
VARIABLES = 20
NEW_SCREEN, GAME_GET = 0x800FD960, 0x801313F8   # LayoutCtl_CreateScreen, Game_Get
SCREEN_END, SCREEN_END_OLD = 0x803CFDAC, stwu(1, -16, 1)    # the last step of screen 0x4B, and its first word
PENDING = 0x38                                  # screen +: the fossil still to be stored, 0 = none
PLAY_RELEASE = 0x803D2350                       # asks the game to let the player act again (0x803D233C stops him)
FLAG_DONE = 0x8014A554                          # FlagQueue_Apply's end: "this request is finished"
SETS, FLAG_SET, SWITCH_ON = 20, 20, 24          # virtual calls: game data -> flag sets -> one set -> set bit n
BLR = 0x4E800020


def branch(kind, here, target):
    a = Asm(here)
    a.br(kind, target)
    return a.bytes()


def target(here, word):
    """Where the branch `word` at `here` goes."""
    off = int.from_bytes(word, "big") & 0x3FFFFFC
    return here + off - (off >> 25 << 26)


def routines(swap_key, state, swap, full, box):
    """The new code; labels full, flag, box, end. swap_key, state: retry_keep's; swap, full: its two routines;
    box: what Script_DoItemBox called before."""
    a = Asm(CAVE + VARIABLES)

    a.at("full")                                # no free place; r3, r4 = the screen's arguments
    a(load(5, state), lwz(0, 0, 5), cmpwi(0, 0))
    a.br("bne", "full_swapped")                 # between two swaps: retry_keep's way, no second question
    a(stwu(1, -16, 1), MFLR, stw(0, 20, 1))
    a.br("bl", NEW_SCREEN)
    a(load(5, CAVE), lwz(0, STEP, 5), cmpwi(0, 0))
    a.br("bne", "full_end")                     # one is open already
    a(cmpwi(3, 0))
    a.br("beq", "full_end")
    a(stw(3, SCREEN, 5), li(0, 1), stw(0, STEP, 5))
    a.at("full_end")
    a(lwz(0, 20, 1), MTLR, addi(1, 1, 16), BLR)
    a.at("full_swapped")
    a.br("b", full)

    a.at("flag")                                # a flag change (set, number, on) is at r1+16
    a(load(5, CAVE), lwz(6, STEP, 5), cmpwi(6, 0))
    a.br("beq", "retry_keep")
    a(lwz(4, 20, 1), cmplwi(4, swap_key))
    a.br("bne", "other_flag")
    a(load(7, state), cmpwi(6, 1))
    a.br("beq", "first_swap")
    a(cmpwi(6, 2))
    a.br("bne", "retry_keep")
    a(li(6, 3), li(0, 0))
    a.br("b", "swapped")
    a.at("first_swap")
    a(li(6, 2), li(0, 1))
    a.at("swapped")
    a(stw(6, STEP, 5), stw(0, 0, 7))
    a.br("b", FLAG_DONE)
    a.at("other_flag")
    a(cmpwi(6, 3))
    a.br("bne", "retry_keep")
    a(lwz(0, 16, 1), stw(0, FLAG, 5), stw(4, FLAG + 4, 5), li(6, 4), stw(6, STEP, 5))
    a.br("b", FLAG_DONE)

    a.at("retry_keep")                          # (a conditional branch doesn't reach that far)
    a.br("b", swap)

    a.at("box")                                 # r31 = the row; returns 0 = don't open it now
    a(load(5, CAVE), lwz(0, STEP, 5), cmpwi(0, 4))
    a.br("bne", "box_before")
    a(stw(31, ROW, 5), li(0, 5), stw(0, STEP, 5), li(3, 0), BLR)
    a.at("box_before")
    a.br("b", box)

    a.at("end")                                 # the question's last step; r3 = the screen
    a(stwu(1, -48, 1), MFLR, stw(0, 52, 1), stw(3, 40, 1), stw(30, 36, 1), stw(31, 32, 1))
    a(load(30, CAVE), lwz(31, STEP, 30), lwz(0, SCREEN, 30), cmpwi(31, 0))
    a.br("beq", "end_end")
    a(cmpw(0, 3))
    a.br("bne", "end_end")
    a(li(0, 0), stw(0, STEP, 30), stw(0, SCREEN, 30), cmpwi(31, 4))
    a.br("blt", "end_end")                      # a gift: its box comes by itself
    a(lwz(0, PENDING, 3), cmpwi(0, 0))
    a.br("beq", "stored")
    a.br("bl", PLAY_RELEASE)                    # turned down: flag and box are forgotten, Rallen can walk again
    a.br("b", "end_end")
    a.at("stored")
    a(lwz(0, FLAG, 30), stw(0, 16, 1), lwz(0, FLAG + 4, 30), stw(0, 20, 1))
    a.br("bl", GAME_GET)
    a(vcall(SETS), addi(4, 1, 16), vcall(FLAG_SET), addi(4, 1, 20), vcall(SWITCH_ON))
    a(cmpwi(31, 5))
    a.br("bne", "end_end")
    a(lwz(31, ROW, 30))
    a.br("bl", box)                             # itemboxes.py: 0 = it waits on its list
    a(cmpwi(3, 0), lwz(3, SCRATCHPAD, 13))
    a.br("beq", "end_end")
    a(cmpwi(3, 0))
    a.br("beq", "end_end")
    a(mr(4, 31), vcall(SET_ROW), lwz(3, MODE_SERVER, 13), li(4, BOX_EVENT), vcall(HOLD_EVENT))
    a.at("end_end")
    a(lwz(3, 40, 1), lwz(30, 36, 1), lwz(31, 32, 1), lwz(0, 52, 1), MTLR, addi(1, 1, 48), SCREEN_END_OLD)
    a.br("b", SCREEN_END + 4)
    return a


def patches(retry, swap_key, state, flag_hook, full_hook, before=None):
    """{RAM address: bytes}: retry_keep's patches with this one's in front. before: the build's patches so far
    (itemboxes.py may use the box hook). Stops if main.dol isn't as expected."""
    old_box = branch("bl", HAVE_SERVER_CALL, HAVE_SERVER)
    for at, old in ((HAVE_SERVER_CALL, old_box), (SCREEN_END, SCREEN_END_OLD.to_bytes(4, "big"))):
        if dol_read(at, 4) != old:
            raise SystemExit(f"main.dol at {at:08X}: expected {old.hex()}, found {dol_read(at, 4).hex()}")
    box = target(HAVE_SERVER_CALL, (before or {}).get(HAVE_SERVER_CALL, old_box))
    a = routines(swap_key, state, target(flag_hook, retry[flag_hook]), target(full_hook, retry[full_hook]), box)
    code = bytes(VARIABLES) + a.bytes()
    assert len(code) <= HEAP_BLOCK_USERS[CAVE][0], f"claim too small for {len(code)} bytes"
    at = lambda label: a.base + a.labels[label]
    return {**HEAP_BLOCK_PATCH, **retry, CAVE: code, flag_hook: branch("bl", flag_hook, at("flag")),
            full_hook: branch("bl", full_hook, at("full")), HAVE_SERVER_CALL: branch("bl", HAVE_SERVER_CALL, at("box")),
            SCREEN_END: branch("b", SCREEN_END, at("end"))}


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    from randomizer import retry_keep
    for at, data in sorted(retry_keep.all_patches().items()):
        print(f"{at:08X}: {len(data)} bytes: {data.hex(' ', 4)}")


if __name__ == "__main__":
    main()
