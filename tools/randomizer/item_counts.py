"""Item counts: our own key items (ItemTable rows 54-58) are counted under their own row.

What it does:
  A library. The Battle Team Slot (row 54, team_slots.py), the area-lock passes (rows 55-56, area_locks.py) and the
  Archipelago Item (row 57, ap_item.py) and the Search Team Slot (row 58, team_slots.py)
  are made key items. The game counts a key item under whichever row owns its ToolTable link, and every
  link has an owner already: links 2 and 3 belong to rows 153 and 154, the zone-blocker passes. So a
  picked-up Cave Pass or Archipelago Item was counted as a Doldogo Pass, and its own count stayed 0.
  This patch counts rows 54-58 directly in their own save entry, up to 99.
  It also fills their old places in the game's healing-item list, which would crash the game when left empty.

How to run (from the project folder):
  a library: team_slots.py, area_locks.py and ap_item.py call own_counts().
  python tools/randomizer/item_counts.py     prints the patched addresses and bytes

Notes:
  Without this the Archipelago Item's count stays 0, and the game can crash (read from 0 at 80134DD4). Doc: docs/game/formats.md, "Save inventory".

Details
  The inventory object's "add one" method (vtable 0x8063C898 +0x18) now points at our code: for rows 54-58 it
  calls the game's own InvEntry_Add on that row's record (inventory + 8 + 12 x row), any other row goes
  on to the game's method.
  The healing-item list (profile + 0xD94) has a place for each DrugTable row. Profile_Create puts row 0's record ("no
  item") in place 0, then each item's record in its own. Our rows have no DrugTable link any more, so places 5-9 stayed
  empty. The four instructions for place 0 now put row 0's record in place 0 and in those; an item that still has
  its link overwrites its place afterwards. They and the next four, which do the same for place 0 of another list, take
  their place number from two variables that are always 0 (main.dol, 0x8077CA54 and 58), so single stores do for both.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import struct

from randomizer.asm import Asm, add, addi, cmplwi, load, lwz
from randomizer.gamedata import HEAP_BLOCK_PATCH, HEAP_BLOCK_USERS, MEMORY_PATCHES, dol_read

CAVE = 0x8175A4C0                               # claimed in gamedata.HEAP_BLOCK_USERS
FIRST, LAST = 54, 58                            # our ItemTable rows (team_slots.ROW and SEARCH_ROW, area_locks.PASSES, ap_item.ROW)
MOST = 99
ADD_SLOT, ADD = 0x8063C8B0, 0x801338A8          # Inventory_vtbl +0x18: add one of item *r4 to inventory r3
ENTRY_ADD = 0x80133A58                          # InvEntry_Add(r3 record, r4 *how many, r5 *most)
HEAL_ROW_0 = 0x8012FCF8                          # Profile_Create: 4 instructions fill place 0 of the healing list, 4 that of OTHER_LIST
HEAL_ROW_0_WAS = "800D8A54 54001838 7C7E0214 93830D9C 800D8A58 54001838 7C7E0214 93830F6C"
PLACE_NUMBERS = 0x8077CA54                      # the two variables they read: both 0
HEAL_PLACES = 0xD9C                             # profile (r30) + this + 8 x DrugTable row: pointer to an item's record
OTHER_LIST = 0xF6C                              # profile + this: place 0 of the next list
NOP = 0x60000000
RECORDS, RECORD_SIZE = 8, 12                    # the inventory object's records, one per row


def mulli(rd, ra, value):
    return 7 << 26 | rd << 21 | ra << 16 | value


def heal_places():
    """The DrugTable rows our items had in the game (rows 54-60 have 5-11)."""
    return [row - 49 for row in range(FIRST, LAST + 1)]


def patches():
    """{RAM address: bytes}: our code and the method slot that points at it. Stops if main.dol isn't as expected."""
    if dol_read(ADD_SLOT, 4) != struct.pack(">I", ADD):
        raise SystemExit(f"main.dol at {ADD_SLOT:08X}: expected {ADD:08X}, found {dol_read(ADD_SLOT, 4).hex()}")
    was = bytes.fromhex(HEAL_ROW_0_WAS)
    if dol_read(HEAL_ROW_0, len(was)) != was or any(dol_read(PLACE_NUMBERS, 8)):
        raise SystemExit(f"main.dol at {HEAL_ROW_0:08X}: expected {was.hex()}, found {dol_read(HEAL_ROW_0, len(was)).hex()}")
    fill = b"".join(struct.pack(">I", 36 << 26 | 28 << 21 | 30 << 16 | at)                      # stw r28, ..(r30)
                    for at in [OTHER_LIST, *(HEAL_PLACES + 8 * n for n in [0, *heal_places()])])
    assert len(fill) <= len(was)
    fill = fill.ljust(len(was), b"\0")
    fill = b"".join(w if any(w) else struct.pack(">I", NOP) for w in struct.unpack(f"{len(fill) // 4 * '4s'}", fill))
    a = Asm(CAVE + 8)                           # after the two numbers
    a(lwz(5, 0, 4), addi(6, 5, -FIRST), cmplwi(6, LAST - FIRST))
    a.br("bgt", "game")
    a(mulli(5, 5, RECORD_SIZE), add(3, 3, 5), addi(3, 3, RECORDS), load(4, CAVE), addi(5, 4, 4))
    a.br("b", ENTRY_ADD)
    a.at("game")
    a.br("b", ADD)
    code = struct.pack(">II", 1, MOST) + a.bytes()
    assert len(code) <= HEAP_BLOCK_USERS[CAVE][0], f"claim too small for {len(code)} bytes"
    return {**HEAP_BLOCK_PATCH, CAVE: code, ADD_SLOT: struct.pack(">I", CAVE + 8),
            HEAL_ROW_0: fill}


def own_counts():
    """Add the patch to this build."""
    MEMORY_PATCHES.update(patches())


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    for at, data in sorted(patches().items()):
        print(f"{at:08X}: {len(data)} bytes: {data.hex(' ', 4)}")


if __name__ == "__main__":
    main()
