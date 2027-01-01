"""Owner boxes: the item box of another player's item says whose item it is.

What it does:
  A library for placed_items.py, used only in builds of an Archipelago seed (ap_seed.py). The game can
  only show a name from its item list in the "Obtained: ..." box, so every Archipelago Item would
  read the same. This adds one text per item ("Jeena's" / "Torga Lance") to the game's text file and
  a small machine-code patch that shows it.

How to run (from the project folder):
  python tools/randomizer/owner_boxes.py      prints the patched addresses and bytes

Notes:
  Doc: docs/randomizer/fossils.md, *Archipelago Item*; where new code may go: docs/game/code-patches.md.
  A build without items of other players has none of this.

Details
  A script opens a box with startItemDialog(row). The row is a 32-bit number all the way (script queue,
  mode scratchpad, itemDialogClosed), and the game's rows end below 256. So the number of an owner box is
      57 (the Archipelago Item's row) + where its text starts in the text file * 256
  and the box's set-up gets two hooks:
  - ROW_CALL, where the box screen hands the row to its set-up: keep the upper part, pass on the row.
    The scratchpad keeps the whole number, so a script waits for its box with that same number.
  - NAME_CALL, where the set-up asks for the item's name: with an upper part, our text instead.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer.ap_item import ROW, STRINGS
from randomizer.asm import Asm, add, cmpwi, load, lwz, stw
from randomizer.gamedata import GAME, HEAP_BLOCK_PATCH, HEAP_BLOCK_USERS, MEMORY_PATCHES, OUT_FILES, dol_read

CAVE = 0x8175B780                               # claimed in gamedata.HEAP_BLOCK_USERS
ROW_CALL, SET_UP = 0x803ACDC4, 0x802D3510       # ItemBox mode: ItemBox_SetItem(window, row, 0)
NAME_CALL, STRING_GET = 0x802D3540, 0x8012F3F4  # in ItemBox_SetItem: String_Get(&the item's string id)
TEXTS = 0x806A78CC                              # pointer to the text file's strings
BLR = 0x4E800020


def rlwinm(ra, rs, sh, mb, me):
    return 21 << 26 | rs << 21 | ra << 16 | sh << 11 | mb << 6 | me << 1


def patches():
    """{RAM address: bytes}: the two hooks and their code. Stops if main.dol isn't as expected."""
    a = Asm(CAVE + 4)                           # after the kept number
    a.at("row")                                 # r3 window, r4 number, r5 0
    a(load(12, CAVE), rlwinm(0, 4, 24, 8, 31), stw(0, 0, 12), rlwinm(4, 4, 0, 24, 31))
    a.br("b", SET_UP)
    a.at("name")                                # r3 -> the string id; returns the text
    a(load(12, CAVE), lwz(12, 0, 12), cmpwi(12, 0))
    a.br("beq", "usual")
    a(load(3, TEXTS), lwz(3, 0, 3), add(3, 3, 12), BLR)
    a.at("usual")
    a.br("b", STRING_GET)
    code = bytes(4) + a.bytes()
    assert len(code) <= HEAP_BLOCK_USERS[CAVE][0], f"claim too small for {len(code)} bytes"
    out = {**HEAP_BLOCK_PATCH, CAVE: code}
    for at, target, label in ((ROW_CALL, SET_UP, "row"), (NAME_CALL, STRING_GET, "name")):
        old, new = Asm(at), Asm(at)
        old.br("bl", target)
        new.br("bl", CAVE + 4 + a.labels[label])
        if dol_read(at, 4) != old.bytes():
            raise SystemExit(f"main.dol at {at:08X}: expected {old.bytes().hex()}, found {dol_read(at, 4).hex()}")
        out[at] = new.bytes()
    return out


def box_text(text_file, dialog):
    """The text an owner box shows, read from the built text file the way the game does."""
    at = 0x20 + (dialog >> 8)
    return text_file[at:text_file.index(b"\0", at)].decode("ascii")


def add_owner_boxes(items):
    """Give each ap_seed.TheirItem that has a box its own number, and add texts and patch to the build."""
    from randomizer.testing import append_strings
    items = [i for i in items if i.dialog is not None]
    if not items:
        return
    texts = list(dict.fromkeys(i.box_text() for i in items))
    text_file, starts = append_strings(OUT_FILES.get(STRINGS[0]) or (GAME / STRINGS[0]).read_bytes(), texts)
    OUT_FILES[STRINGS[0]] = text_file
    OUT_FILES.setdefault(STRINGS[1], (GAME / STRINGS[1]).read_bytes())     # the two always go together
    start = dict(zip(texts, starts))
    for i in items:
        i.dialog = ROW | start[i.box_text()] << 8
    MEMORY_PATCHES.update(patches())


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    for at, data in sorted(patches().items()):
        print(f"{at:08X}: {len(data)} bytes: {data.hex(' ', 4)}")


if __name__ == "__main__":
    main()
