"""Team slots that open with items: battle slots 3 to 6, and two more search slots than the game has.

What it does:
  A library for randomize.py: the build option battle_slots (off by default). A new item, "Battle Team Slot"
  (ItemTable row 54, a cut condiment), comes four times. With none, only battle slots 1 and 2 are open; the
  first copy opens slot 3, the fourth slot 6. A shut slot shows a block, and A on it does nothing.
  A slot that holds a Spectrobe is never shut (an older save). The game's three search team slots always stay open.
  The build option search_slots (on by default): the item "Search Team Slot" (row 58, two copies). Each gives one more search
  slot. The search team's bar is then as long as the battle team's, in the Lab and in the pause menu: slots 1 to 5, and the
  riding Spectrobe in the sixth frame (team_bar.py).

How to run (from the project folder; needs the game unpacked):
  python tools/randomizer/randomize.py --battle-slots     a build with the lock
  python tools/randomizer/randomize.py --search-slots     a build with the extra search slots
  python tools/randomizer/team_slots.py                   prints the patched addresses and bytes

Notes:
  docs/randomizer/team-slots-lock.md: where the copies go and what needs them. docs/randomizer/team-slots.md: the search slots. The King Gate wants five Spectrobes in the team at once, so the story needs three copies.

Details
  The game has a lock for these slots, switched off: two functions, one for the Lab's team screen and one for the pause
  menu's, ask "is this pair of slots open?" and the answer is always yes. Both run each time their screen is drawn anew,
  so an item that arrives counts at once. They are rewritten in place, no other room is used: all nine marks "shut" of the screen
  are cleared, then each of battle slots 3-6 whose number is above 2 + the count of row 54 and whose filled-slot pane is
  hidden gets the block picture, its other panes hidden, and its mark. The screens' own code looks at the marks when A is pressed.
  The picture is the riding Spectrobe's cover; no other slot of these screens uses the one it replaces.
  The game's own code took the pause menu's picture from the Lab's place (+0x5358): a wrong portrait.
  With search_slots the lists of both screens stand elsewhere and are longer (team_bar.py); the same function then also shuts
  frames 10 and 11. In the Lab the twelfth, the riding Spectrobe's, is always marked shut, so it can be seen but not moved or set free.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import hashlib
import struct
from dataclasses import dataclass, replace

from randomizer.area_locks import make_key_items
from randomizer import team_bar
from randomizer.asm import MFLR, MTLR, Asm, add, addi, cmpwi, li, load, lwz, mr, slwi, stw, stwu
from randomizer.gamedata import MEMORY_PATCHES, OUT_FILES, dol_read
from randomizer.item_counts import own_counts
from randomizer.logic_table import BATTLE_ROW as ROW, BATTLE_SLOT as NAME, SEARCH_ROW, SEARCH_SLOT as SEARCH_NAME

MENU_PICTURE = 2                                # the ToolTable link a key item needs; row 154's, so it changes nothing
START, SLOTS = 2, 6                             # battle slots open from the start / in all
PANE_SET_VISIBLE = 0x800FD848
ITEM_COUNT = 0x801C4698                         # (buffer, row): writes how many of that item the player has at buffer + 8
PANE_FLAGS = 0xBB                               # a pane's flag byte (bit 0 = shown)


@dataclass(frozen=True)
class Screen:
    name: str
    start: int              # the function that is rewritten, and its end
    end: int
    was: str                # sha256 (first 16 digits) of the game's own code there
    panes: tuple            # offsets of its lists of panes per slot; the first is the one of a filled slot
    window: int             # offset of the window that holds the pictures
    block: int              # in that window: the number of a shut slot's picture
    file_name: int          # the two instructions of its loading that put that picture's file name in r4
    name_code: str          # what they are in the game: block_close.tpl, a dark cross
    cover: int              # the address of the name of the cover the riding Spectrobe's slot has before 4.17 (block_cover.tpl)
    set_picture: int        # the function that puts a picture on a slot's pane
    marks: int              # offset of its shut marks, one byte per frame: battle 0-5, search from 6


SCREENS = (Screen(team_bar.LAB, 0x802A2048, 0x802A2218, "f4f403f1e242e8ab", (0x14F0, 0x1514, 0x15CC), 0x1634, 0x5358,
                  0x80265C4C, "389e84ac38840005", 0x805FCF91, 0x80266138, 0x17C4),
           Screen(team_bar.PAUSE, 0x803AB000, 0x803AB200, "7a4b1d7ce6898121", (0x164C, 0x1674, 0x1730, 0x1754), 0x17B8, 0x5378,
                  0x803A94DC, "3884ce183884010b", 0x805FCF75, 0x803A96B0, 0x1948))
# The pause menu's window numbers that picture -1, which is also the number of an empty slot, and those are looked up first: they have
# no picture, so the layout's own dark cross would stay. It gets a number of its own.
NUMBER_AT, NUMBER = 0x803A91B8, -2              # the instruction that puts it in r3

RIDING_ROW = 159                                # the item "Riding Spectrobe"
SEARCH_SHUT, RIDING = 9, 11                     # with the long search bar: the first of the two extra frames / the riding Spectrobe's
SECOND_FIGHTER, SECOND_FIGHTER_WAS = 0x80136234, "252278b13fb01966"
SECOND_FIGHTER_CODE = bytes.fromhex(            # the second fighter's record number: -1 for any number outside 0-5, else as before
    "9421FFE07C0802A69001002480A4000038050006900100082805000638"
    "60FFFF4080002C806DE5B881830000818C005C7D8903A64E8004213881000881830000818C00287D8903A64E800421800100247C0803A6382100204E800020")
BLR = 0x4E800020


def stb(rs, d, ra):
    return 38 << 26 | rs << 21 | ra << 16 | d


def lbz(rd, d, ra):
    return 34 << 26 | rd << 21 | ra << 16 | d


def andi(ra, rs, bits):
    return 28 << 26 | rs << 21 | ra << 16 | bits


def cmpw(ra, rb):
    return 31 << 26 | ra << 16 | rb << 11


def count(a, row, buffer=8):
    """Code that puts how many of an item the player has in r0, with the game's own function (12 bytes at r1 + buffer)."""
    a(addi(3, 1, buffer), li(4, row))
    a.br("bl", ITEM_COUNT)
    a(lwz(0, buffer + 8, 1))


def code(s, battle=True, search=False):
    """The new function that shuts slots on one screen: (r3 = the screen object). search: its bar is the long one."""
    riding = search and s.name == team_bar.LAB
    a = Asm(s.start)
    a(stwu(1, -48, 1), MFLR, stw(0, 52, 1), 0xBF810020, mr(31, 3))      # stmw r28,32(r1)
    a(li(0, 0), stw(0, s.marks, 31), stw(0, s.marks + 4, 31))           # no slot is shut
    a(stw(0, s.marks + 8, 31) if search else stb(0, s.marks + 8, 31))
    if battle:
        count(a, ROW)
        a(mr(29, 0), addi(29, 29, START), li(28, SLOTS))
        a.br("b", "slot")
    if search:
        a.at("search")
        count(a, SEARCH_ROW)
        a(mr(29, 0), addi(29, 29, SEARCH_SHUT), li(28, RIDING))
    a.at("slot")                                # r29: the first shut slot, counted from 0; r28: where to stop
    a(cmpw(29, 28))
    a.br("bge", "group")
    a(slwi(0, 29, 2), add(30, 31, 0))
    a(lwz(4, s.panes[0], 30), lbz(0, PANE_FLAGS, 4), andi(0, 0, 1))
    a.br("bne", "next")                         # someone is in it: it stays open
    if riding:                                  # r0: does the player have him (asked for his frame only)
        a(li(0, 0), cmpwi(29, RIDING))
        a.br("bne", "asked")
        count(a, RIDING_ROW)
        a.at("asked")
    a(lwz(3, s.window, 31), lwz(4, s.panes[0], 30), li(6, 0), lwz(5, s.block, 3))
    if riding:                                  # then his own picture instead of the cover
        a(cmpwi(0, 0))
        a.br("beq", "picture")
        a(li(5, team_bar.RIDING_PICTURE))
        a.at("picture")
    a.br("bl", s.set_picture)
    for i, panes in enumerate(s.panes):         # the block shows in the filled slot's pane, the others go
        a(lwz(3, panes, 30), li(4, int(i == 0)))
        a.br("bl", PANE_SET_VISIBLE)
    a(add(4, 31, 29), li(0, 1), stb(0, s.marks, 4))
    a.at("next")
    a(addi(29, 29, 1))
    a.br("b", "slot")
    a.at("group")
    if battle and search:
        a(cmpwi(28, SLOTS))
        a.br("beq", "search")
    if riding:                                  # the riding Spectrobe's frame: always marked, only a picture
        a(li(0, 1), stb(0, s.marks + RIDING, 31), cmpwi(28, RIDING), li(29, RIDING), li(28, RIDING + 1))
        a.br("beq", "slot")
    a(lwz(0, 52, 1), 0xBB810020, MTLR, addi(1, 1, 48), BLR)             # lmw r28,32(r1)
    return a.bytes()


def freeze_fix():
    """{RAM address: bytes}: a child in place 5 is no longer taken for a second fighter (docs/randomizer/team-slots.md, Why place 5 froze)."""
    for at, was in ((0x8013601C, "2c030006"), (0x801360A4, "2c030006"), (SECOND_FIGHTER, SECOND_FIGHTER_WAS)):
        found = dol_read(at, len(was) // 2).hex() if len(was) == 8 else hashlib.sha256(dol_read(at, len(SECOND_FIGHTER_CODE))).hexdigest()[:16]
        if found != was:
            raise SystemExit(f"main.dol at {at:08X}: not the code expected ({found})")
    unsigned = bytes.fromhex("28030006")        # cmplwi r3,6: number -1, "no second fighter", is now too big as well
    return {0x8013601C: unsigned, 0x801360A4: unsigned, SECOND_FIGHTER: SECOND_FIGHTER_CODE}


def patches(battle=True, search=False):
    """{RAM address: bytes} of both screens, for the options that are on. Stops if main.dol isn't as expected."""
    found = dol_read(NUMBER_AT, 4)
    if found != struct.pack(">I", li(3, -1)):
        raise SystemExit(f"main.dol at {NUMBER_AT:08X}: not the code expected ({found.hex()})")
    out = {NUMBER_AT: struct.pack(">I", li(3, NUMBER))}
    if search:
        wide, places = team_bar.code()
        out |= wide | freeze_fix()
    for s in SCREENS:
        found = hashlib.sha256(dol_read(s.start, s.end - s.start)).hexdigest()[:16]
        if found != s.was:
            raise SystemExit(f"main.dol at {s.start:08X} ({s.name}): not the code expected ({found})")
        new = replace(s, panes=places[s.name].panes, marks=places[s.name].marks) if search else s
        out[s.start] = code(new, battle, search)
        assert len(out[s.start]) <= s.end - s.start, f"{s.name}: too long"
        found = dol_read(s.file_name, 8).hex()
        if found != s.name_code:
            raise SystemExit(f"main.dol at {s.file_name:08X} ({s.name}): not the code expected ({found})")
        out[s.file_name] = struct.pack(">2I", *load(4, s.cover))
    return out


def battle_slots(db, rng, log):
    """The build feature (randomize.py, option battle_slots); no randomness."""
    make_key_items(db, log, {NAME: (ROW, MENU_PICTURE)})
    own_counts()
    MEMORY_PATCHES.update(patches())
    log.append(f"battle team slots {START + 1} to {SLOTS} are shut; each {NAME} opens the next one")


def search_slots(db, rng, log):
    """The build feature (randomize.py, option search_slots); no randomness. Runs after battle_slots, whose lock it keeps."""
    battle = SCREENS[0].start in MEMORY_PATCHES
    make_key_items(db, log, {SEARCH_NAME: (SEARCH_ROW, MENU_PICTURE)})
    own_counts()
    MEMORY_PATCHES.update(patches(battle, True))
    OUT_FILES.update(team_bar.layouts())
    log.append(f"each {SEARCH_NAME} opens one more search team slot; the search team's bar has six frames, the riding Spectrobe's last")


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    for at, data in sorted(patches(search=True).items()):
        print(f"{at:08X}: {data.hex()}")


if __name__ == "__main__":
    main()
