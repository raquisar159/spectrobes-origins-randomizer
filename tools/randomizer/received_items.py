"""Received items: the game gives an item the Archipelago client hands it, and counts it, in one go.

What it does:
  Part of every build from an Archipelago seed (randomize.py --ap-seed), and of no other. Items found
  in other players' games and starting items are not in the patch: the client brings them. It never writes
  into the inventory itself. It leaves a letter in RAM (game_ram.LETTER), and code in the game gives what the letter
  says with the game's own functions and raises the save's counter of received items by one.
  Library, for the client (facts.json): gives(db) = what each item name gives; boxes(db) = which have an item box.

How to run (from the project folder):
  python tools/randomizer/received_items.py          prints what each item gives
  python tools/randomizer/received_items.py --code   prints the patched addresses and bytes

Notes:
  Why a letter: item and counter change in the same instant, in the same save data. So dying with
  Retry, loading an older save or a crash takes back both or none, and the client simply gives
  whatever comes after the counter. Doc: docs/archipelago/archipelago-world.md, "The client".

Details
  Letter (game_ram.LETTER): u32 state, u32 the counter it was written for, u32 number of gives, 12 bytes scratch, then
  the gives, 8 words each: kind, then
    ADD: item row                 what the script command addItem does
    CLEAN: fossil row, number     what addCleanStone does (a cleaned fossil goes into the storage)
    NEXT: up to 5 rows, 0         the first of these rows not owned yet; nothing if all are
  The client fills in everything and writes the state WAITING last. The code runs before a script's queue is worked
  off (each script, each frame; the call itemboxes.py uses too, so mark this build after it). It sets the state:
    DONE: given and counted. FULL: no free place for a cleaned fossil, nothing given.
    REFUSED: the save isn't this build's, its counter isn't the letter's, or the spot is dug already; nothing given.
  At the letter's end (ap_game.MEND_AT): the address of a word of dig flags and one bit of it, both 0 in an ordinary letter.
  With a bit, the letter gives back the player's own find from a spot that an older save has undug (ap_game.Mender): the bit
  is set and the counter stays, since that counts only what came from the server. After them the word CAN_MEND, by
  which the client knows a build that can do this from an older one.
  ADD and CLEAN enter the game's AddItemQueue_Apply and AddCleanStoneQueue_Apply right after they took their
  request off the queue, with the stack as they had set it up themselves. So item limits,
  storage boxes for Expansion Cubes and everything else is the game's own.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import re
import struct

from live.ap_game import ADD, CAN_MEND, CLEAN, DONE, FULL, GIVE_SIZE, GIVES_AT, MEND_AT, NEXT, REFUSED, WAITING
from live.game_ram import AP_BUILD, AP_BUILD_SIZE, AP_SAVE, LETTER, LETTER_SIZE
from randomizer.asm import MFLR, MTLR, Asm, addi, cmpwi, li, load, lwz, mr, stw, stwu, vcall
from randomizer.gamedata import HEAP_BLOCK_PATCH, HEAP_BLOCK_USERS, MEMORY_PATCHES, dol_read

HOOK, RUN_QUEUE = 0x801403E0, 0x8014AA74        # the only call of Script_RunQueue (Script_Frame_RunQueue)
# the game's two functions: their first instructions, which our code does itself, and where it enters them
ADD_ITEM = (0x8014A084, "9421ffe0 7c0802a6 90010024 bfc10018 7c9e2378 480091f9")            # r3 = row, r30 = wait record
ADD_CLEAN = (0x8014A3CC, "9421ffc0 7c0802a6 90010044 bfa10034 7c9d2378 48009ad9")           # r3, r4 = the two numbers, r29
ITEM_HAVE = 0x801C47B8                          # (row): not 0 if you have one
GAME_GET, CLEANED = 0x801313F8, 0x44            # the game data; its method: the list of cleaned fossils
SIZE, IN_USE, FIRST, PLACE = 0x18, 0x1C, 8, 12  # the list's method "how many places"; a place's "is it used"; where they are
BLR = 0x4E800020


def cmpw(a, b):
    return 31 << 26 | a << 16 | b << 11


def stmw(s, off, a):
    return 47 << 26 | s << 21 | a << 16 | off


def and_(a, s, b):
    return 31 << 26 | s << 21 | a << 16 | b << 11 | 28 << 1


def or_(a, s, b):
    return 31 << 26 | s << 21 | a << 16 | b << 11 | 444 << 1


def lmw(d, off, a):
    return 46 << 26 | d << 21 | a << 16 | off


def routine(goes_on):
    """The code; it ends in a jump to goes_on (what the hooked call called before)."""
    a = Asm(LETTER + LETTER_SIZE)
    a(stwu(1, -80, 1), MFLR, stw(0, 84, 1), stmw(25, 40, 1))
    a([stw(r, 8 + 4 * i, 1) for i, r in enumerate(range(3, 9))])
    a(load(31, LETTER), lwz(0, 0, 31), cmpwi(0, WAITING))
    a.br("bne", "end")
    a(li(30, REFUSED), load(5, AP_SAVE), load(6, AP_BUILD + AP_BUILD_SIZE - 8))
    for save, build in ((4, 0), (8, 4)):            # this build's save?
        a(lwz(0, save, 5), lwz(7, build, 6), cmpw(0, 7))
        a.br("bne", "state")
    a(lwz(0, 0, 5), lwz(7, 4, 31), cmpw(0, 7))      # the counter as the client saw it?
    a.br("bne", "state")
    a(lwz(4, MEND_AT + 4, 31), cmpwi(4, 0))         # a spot to mark as dug?
    a.br("beq", "gives")
    a(lwz(5, MEND_AT, 31), lwz(0, 0, 5), and_(0, 0, 4), cmpwi(0, 0))
    a.br("bne", "state")                           # it is dug already
    a.at("gives")
    a(lwz(29, 8, 31), addi(28, 31, GIVES_AT))       # r29 = gives left, r28 = this give

    a.at("give")
    a(cmpwi(29, 0))
    a.br("beq", "count")
    a(lwz(0, 0, 28), cmpwi(0, NEXT))
    a.br("beq", "next")
    a(cmpwi(0, CLEAN))
    a.br("beq", "clean")
    a(lwz(3, 4, 28))
    a.br("bl", "add_item")
    a.at("given")
    a(addi(28, 28, GIVE_SIZE), addi(29, 29, -1))
    a.br("b", "give")

    a.at("next")
    a(addi(27, 28, 4))
    a.at("row")
    a(lwz(3, 0, 27), cmpwi(3, 0))
    a.br("beq", "given")
    a.br("bl", ITEM_HAVE)
    a(cmpwi(3, 0), lwz(3, 0, 27), addi(27, 27, 4))
    a.br("bne", "row")
    a.br("bl", "add_item")
    a.br("b", "given")

    a.at("clean")                                   # first: is a place free? (r27 = list, r26 = place, r25 = places left)
    a.br("bl", GAME_GET)
    a(vcall(CLEANED), mr(27, 3), vcall(SIZE), mr(25, 3), addi(26, 27, FIRST), li(30, FULL))
    a.at("place")
    a(cmpwi(25, 0))
    a.br("beq", "state")                            # (a cleaned fossil comes alone, so nothing was given yet)
    a(mr(3, 26), vcall(IN_USE), cmpwi(3, 0), addi(26, 26, PLACE), addi(25, 25, -1))
    a.br("bne", "place")
    a(lwz(3, 4, 28), lwz(4, 8, 28))
    a.br("bl", "add_clean")
    a.br("b", "given")

    a.at("count")
    a(li(30, DONE), lwz(4, MEND_AT + 4, 31), cmpwi(4, 0))
    a.br("beq", "received")
    a(lwz(5, MEND_AT, 31), lwz(0, 0, 5), or_(0, 0, 4), stw(0, 0, 5), li(0, 0), stw(0, MEND_AT + 4, 31))
    a.br("b", "state")
    a.at("received")
    a(load(5, AP_SAVE), lwz(3, 0, 5), addi(3, 3, 1), stw(3, 0, 5))
    a.at("state")
    a(stw(30, 0, 31))
    a.at("end")
    a([lwz(r, 8 + 4 * i, 1) for i, r in enumerate(range(3, 9))])
    a(lmw(25, 40, 1), lwz(0, 84, 1), MTLR, addi(1, 1, 80))
    a.br("b", goes_on)

    a.at("add_item")                                # as ADD_ITEM begins
    a(stwu(1, -32, 1), MFLR, stw(0, 36, 1), stmw(30, 24, 1), addi(30, 31, 12))
    a.br("b", ADD_ITEM[0] + 24)
    a.at("add_clean")                               # as ADD_CLEAN begins
    a(stwu(1, -64, 1), MFLR, stw(0, 68, 1), stmw(29, 52, 1), addi(29, 31, 12))
    a.br("b", ADD_CLEAN[0] + 24)
    return a


def _bl(target):
    a = Asm(HOOK)
    a.br("bl", target)
    return a.bytes()


def _target(word):
    """Where the bl `word` at HOOK goes."""
    off = int.from_bytes(word, "big") & 0x3FFFFFC
    return HOOK + off - (off >> 25 << 26)


def patches(before=None):
    """{RAM address: bytes}. before: the build's patches so far (another one may use the hook). Stops if main.dol isn't
    as expected."""
    for at, words in (ADD_ITEM, ADD_CLEAN, (HOOK, _bl(RUN_QUEUE).hex())):
        old = bytes.fromhex(words)
        if dol_read(at, len(old)) != old:
            raise SystemExit(f"main.dol at {at:08X}: expected {old.hex()}, found {dol_read(at, len(old)).hex()}")
    code = bytes(MEND_AT + 8) + struct.pack(">I", CAN_MEND) + bytes(LETTER_SIZE - MEND_AT - 12) + routine(_target((before or {}).get(HOOK, _bl(RUN_QUEUE)))).bytes()
    assert len(code) <= HEAP_BLOCK_USERS[LETTER][0], f"claim too small for {len(code)} bytes"
    return {**HEAP_BLOCK_PATCH, LETTER: code, HOOK: _bl(LETTER + LETTER_SIZE)}


def receive_items(log):
    """Add the patch to this build. Run after itemboxes.py's (placed gifts)."""
    MEMORY_PATCHES.update(patches(MEMORY_PATCHES))
    log.append("the Archipelago client can hand this build items from other players, and starting items")


def _recipes(db):
    """placed_items.Recipes with nothing progressive."""
    from randomizer import logic, placed_items
    from randomizer.gamedata import LxmfDatabase
    return placed_items.Recipes(db or LxmfDatabase(), logic.build(db, {k: False for k in logic.PROGRESSIVE}))


def boxes(db=None):
    """{item name: the ItemTable row its item box shows, 0 = whichever rows it gives}. Left out: items without a box.
    Asks what decides it at the player's own dig spots (logic.shows_box, placed_deposits.DigRows.bury), with the unchanged game's tables."""
    from randomizer import logic
    from randomizer.gamedata import LxmfDatabase
    from randomizer.placed_deposits import ROCK_ROW, DigRows
    recipes, dig_rows, out = _recipes(db), DigRows(LxmfDatabase()), {}      # tables of its own: DigRows may change them
    for name, what in gives(db).items():
        if not logic.shows_box(name):
            continue
        if what[0][0] == NEXT:
            out[name] = 0
            continue
        cmds = [({ADD: "addItem", CLEAN: "addCleanStone"}[kind], args) for kind, *args in what]
        if dig_rows.bury(cmds, None)[0] == ROCK_ROW:
            out[name] = recipes.take(name)[1]
    return out


def gives(db=None):
    """{item name of ids.json: [[kind, numbers...]]}, the same for every seed."""
    from live.ap_traps import TRAPS
    from randomizer import ids, logic
    recipes = _recipes(db)
    groups = {name: list(rows) for name, rows in logic.PROGRESSIVE.values()}
    # Without progressive cubes, the build uses up the four cube rows from the first on for those in the
    # player's own game; the others get the last ones, so no row (= storage size) comes twice.
    groups["Expansion Cube"] = groups["Progressive Expansion Cube"][::-1]
    groups["Shard"] = groups["Progressive Shard"]           # a retired name
    # Another: no seed places it, but a server command can still send it, and an unknown name would hold up the items after it
    retired = {"Excavation Pass": "Orange Mineral"}
    out = {}
    for name in ids.item_name_to_id():
        if name in TRAPS:           # nothing to give: the client makes them happen
            continue
        count, base = re.match(r"(?:(\d+) x )?(.*)$", name).groups()
        if base in groups:
            out[name] = [[NEXT, *groups[base]]] * int(count or 1)
        else:
            out[name] = [[{"addItem": ADD, "addCleanStone": CLEAN}[cmd], *args] for cmd, args in recipes.take(retired.get(name, name))[0]]
        assert CLEAN not in [kind for kind, *_ in out[name]] or len(out[name]) == 1, f"{name}: a cleaned fossil comes alone"
    return out


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
    elif "--code" in sys.argv:
        for at, data in sorted(patches().items()):
            print(f"{at:08X}: {data.hex(' ', 4)}")
    else:
        for name, what in gives().items():
            print(f"{name}: " + ", ".join(f"{('', 'item', 'cleaned fossil', 'next of')[k]} {' '.join(map(str, n))}" for k, *n in what))


if __name__ == "__main__":
    main()
