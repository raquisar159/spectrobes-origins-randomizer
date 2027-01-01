"""Dig-spot flags: lets scripts use keys 288-2847, saved in a dead part of the save (one per dig spot).

What it does:
  Part of every randomizer build (randomize.py runs dig_flag_keys; no randomness). The game's
  script commands enableKey, disableKey and keyEnabled only reach keys 0-287 (flag set 3). This
  adds a small machine-code patch so that keys 288-2847 work too: they are stored in the unused
  Wi-Fi ranking record 28 (game_ram.DIG_FLAGS, 0x140 bytes), which the game already saves and
  loads. Flag n of that area is key 288 + n (dig_key(n)); keys below 288 work as before.
  Dying and choosing Retry puts these flags back with the rest of the save, so an item dug up since
  entering the area can be dug up again.

How to run (from the project folder):
  python tools/randomizer/randomize.py     (always runs it)
  python tools/randomizer/digflags.py      prints the patched addresses and bytes

Notes:
  spot_checks.py uses the keys. Why this storage is free: docs/archipelago/archipelago.md, "Storage for dig-spot flags".

Details
  The game has 9 flag bit sets; scripts use set 3 for keys. Set 4 exists but never gets storage
  (Profile_Create skips it) and no code uses it. Three routines go in a code cave:
  - setup: runs in place of Profile_Create's last BitSet_Init call; gives set 4 its storage, then
    does that call. Set 4's storage starts 36 bytes (288 bits) before the flags, so bit n of set 4 is
    simply key n and nothing has to subtract 288. Those 36 bytes are never touched: a key
    below 288 always goes to set 3.
  - pick: in enableKey / disableKey, the set number for the key: 3, or 4 from key 288 up.
  - pick_ptr: the same for keyEnabled, which passes the address of the number instead.
  Hooked there and not in GameData_SetFlag or SaveSide_FlagSet, because other flag sets go through
  those two: here only the three key commands change.
  Retry: the game copies the save data to a backup on every area change (Profile_Backup) and copies
  it back on Retry (Profile_Restore). The flags lie outside that data, so Retry would take a dug-up item
  back but leave its spot "dug": the item would be lost. Both functions end in a
  jump to memcpy; it now goes to our code (backup, restore), which does that copy and then
  copies the flags to or from FLAGS_COPY in the heap block.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import struct

from live.game_ram import DIG_FLAGS, DIG_FLAGS_SIZE
from randomizer.asm import MFLR, MTLR, Asm, addi, cmplwi, li, load, lwz, stw, stwu
from randomizer.gamedata import CODE_CAVES, HEAP_BLOCK_PATCH, HEAP_BLOCK_USERS, MEMORY_PATCHES, dol_read

FIRST_KEY = 288                                  # set 3 holds keys 0-287 (36 bytes)
END_KEY = FIRST_KEY + 8 * DIG_FLAGS_SIZE         # 2848: one past the last key
CAVE = 0x803DBDA0                                # claimed in gamedata.CODE_CAVES
BITSET_INIT = 0x80130C88                         # (set, storage, &size)
SETUP_CALL = 0x8012FB34                          # Profile_Create's last bl BitSet_Init (r30 = the profile)
SET4 = 0xF0                                      # profile + this = flag set 4: vtable, storage, size in bits
SET_NUMBER = (0x8018D640, 0x8018D6B4)            # enableKey, disableKey: li r4,3 / lwz r5,4(r31)
KEY_ENABLED = 0x8018D738                         # keyEnabled: addi r4,r13,-0x7020 (&3)
MEMCPY = 0x80004338                              # (to, from, size)
BACKUP_COPY, RESTORE_COPY = 0x801312D8, 0x801312F0   # the last word of Profile_Backup / _Restore: b memcpy
FLAGS_COPY = 0x81759600                          # the flags' backup; claimed in gamedata.HEAP_BLOCK_USERS
BLR, BLTLR = 0x4E800020, 0x4D800020
KEY_TO_R5 = lwz(5, 4, 31)                        # the command object (r31) holds its key at +4


def dig_key(n):
    """The key number of dig-spot flag n."""
    if not 0 <= n < 8 * DIG_FLAGS_SIZE:
        raise ValueError(f"dig-spot flag {n}: only 0-{8 * DIG_FLAGS_SIZE - 1} exist")
    return FIRST_KEY + n


def _bl(here, target, kind="bl"):
    a = Asm(here)
    a.br(kind, target)
    return a.bytes()


def patches():
    """{RAM address: bytes}: the cave, its hooks and the flags' backup. Stops if main.dol isn't as expected."""
    a = Asm(CAVE)
    a.at("setup")                                # r3-r5 = BitSet_Init's arguments, kept
    a(load(6, DIG_FLAGS - FIRST_KEY // 8), stw(6, SET4 + 4, 30))
    a(li(0, END_KEY), stw(0, SET4 + 8, 30))
    a.br("b", BITSET_INIT)                       # returns to Profile_Create
    a.at("pick")                                 # r5 = the key -> r4 = its set number
    a(cmplwi(5, FIRST_KEY), li(4, 3), BLTLR, li(4, 4), BLR)
    a.at("pick_ptr")                             # -> r4 = address of the set number (r3, r12 kept)
    a(KEY_TO_R5, addi(4, 13, -0x7020), cmplwi(5, FIRST_KEY), BLTLR)
    four = CAVE + 4 * (len(a.prog) + 3)          # the number 4, right after this routine
    a(load(4, four), BLR, 4)
    for name, to, source in (("backup", FLAGS_COPY, DIG_FLAGS), ("restore", DIG_FLAGS, FLAGS_COPY)):
        a.at(name)                               # r3-r5 = the game's own copy, done first
        a(stwu(1, -16, 1), MFLR, stw(0, 20, 1))
        a.br("bl", MEMCPY)
        a(load(3, to), load(4, source), li(5, DIG_FLAGS_SIZE))
        a(lwz(0, 20, 1), MTLR, addi(1, 1, 16))
        a.br("b", MEMCPY)                        # returns to the caller of Profile_Backup / _Restore
    code = a.bytes()
    assert len(code) <= CODE_CAVES[CAVE][0], "cave too small"
    assert DIG_FLAGS_SIZE <= HEAP_BLOCK_USERS[FLAGS_COPY][0], "no room for the flags' backup"

    expect = {SETUP_CALL: _bl(SETUP_CALL, BITSET_INIT),
              **{at: _bl(at, MEMCPY, "b") for at in (BACKUP_COPY, RESTORE_COPY)},
              KEY_ENABLED: struct.pack(">I", addi(4, 13, -0x7020)),
              **{at: struct.pack(">2I", li(4, 3), KEY_TO_R5) for at in SET_NUMBER}}
    for at, old in expect.items():
        if dol_read(at, len(old)) != old:
            raise SystemExit(f"main.dol at {at:08X}: expected {old.hex()}, found {dol_read(at, len(old)).hex()}")
    where = {name: CAVE + off for name, off in a.labels.items()}
    out = {CAVE: code, SETUP_CALL: _bl(SETUP_CALL, where["setup"]),
           BACKUP_COPY: _bl(BACKUP_COPY, where["backup"], "b"),
           RESTORE_COPY: _bl(RESTORE_COPY, where["restore"], "b"),
           FLAGS_COPY: bytes(DIG_FLAGS_SIZE), **HEAP_BLOCK_PATCH,
           KEY_ENABLED: _bl(KEY_ENABLED, where["pick_ptr"])}
    for at in SET_NUMBER:                        # key first, then its set number
        out[at] = struct.pack(">I", KEY_TO_R5) + _bl(at + 4, where["pick"])
    return out


def dig_flag_keys(log):
    """Always on (randomize.py build): add the patch; one spoiler line."""
    MEMORY_PATCHES.update(patches())
    log.append(f"script keys {FIRST_KEY}-{END_KEY - 1} work (dig-spot flags 0-{END_KEY - FIRST_KEY - 1})")


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    for at, data in sorted(patches().items()):
        print(f"{at:08X}: {data.hex(' ', 4)}")


if __name__ == "__main__":
    main()
