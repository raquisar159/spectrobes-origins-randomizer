"""Keep placed items after dying and choosing Retry.

What it does:
  Part of every randomizer build that places items (no option, no randomness). Retry puts the save data
  back as it was on entering the area, from a backup. With this, an item the randomizer placed at a dig
  spot, mineral deposit, Lost Memo spot, Cube spot or Stone Marker is also given to that backup,
  together with the place's done flag: after Retry you still have it and the place stays used.
  Everything else goes back as in the game: story steps and their gifts (the scene plays again and
  gives its item again), normal finds, money.

How to run (from the project folder):
  python tools/randomizer/randomize.py       (runs it: keep_items, the last change to the scripts)
  python tools/randomizer/retry_keep.py      prints the patched addresses and bytes

Notes:
  Doc: docs/archipelago/archipelago.md, "Kept after Retry".

Details
  The script event that gives a placed item repeats its give commands between two swaps:
      addItem(x), enableKey(done), swap, addItem(x), enableKey(done), swap
  swap is enableKey(SWAP_KEY), a key number no flag has. It exchanges the live save data with the
  backup (and the dig-spot flags with theirs, digflags.FLAGS_COPY), so the game's own code gives the
  item to the backup: item limits, Expansion Cubes and cleaned fossils need no code of ours.
  These commands only join the script's queue; the game works it off in one go until a request has to wait
  (Script_RunQueue 0x8014AA74), and gives and keys never wait. So nothing else runs between the
  swaps; an item box does hold the queue up, which is why none may stand between them.
  With all 40 places for cleaned fossils taken, the game opens a screen instead of giving one. For the
  backup it must not open a second time: then the backup gets neither the fossil nor the done flag, so
  after Retry the place gives it again (STATE 2; the keys come last between the swaps for this).
  A buried item is given by the dig itself, so only the backup's copy of it is in the script.
  A progressive item: the row is picked once, from what you own now, and both get that row. If a story
  gift of the same kind went back on Retry, its scene gives the row that is missing then.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import struct

from live.game_ram import DIG_FLAGS, DIG_FLAGS_SIZE
from randomizer.asm import Asm, addi, cmplwi, li, load, lwz, stw
from randomizer import declined_fossil
from randomizer.digflags import BLR, END_KEY, FLAGS_COPY
from randomizer.doneflags import EVENT_NAME as MEMO_KEY_EVENT, _script
from randomizer.gamedata import HEAP_BLOCK_PATCH, HEAP_BLOCK_USERS, MEMORY_PATCHES, OUT_FILES, dol_read
from research.script_ops import COMMANDS

SWAP_KEY = 4095                                 # enableKey(this) = swap; past the last real key
CAVE = 0x81759740                               # claimed in gamedata.HEAP_BLOCK_USERS
SIZE_AT, PTR_AT = 0x801312E4, 0x801312E8      # in Profile_Restore: the save size and the live pointer it uses
HOOK, GAME_GET = 0x8014A4E4, 0x801313F8         # FlagQueue_Apply, the entry (set, n, on) just taken at r1+16: bl Game_Get
FULL_HOOK, NEW_SCREEN = 0x8014A45C, 0x800FD960  # AddCleanStoneQueue_Apply, no free place: bl LayoutCtl_CreateScreen
DONE = 0x8014A554                               # its end: "this request is finished", return
LIVE_PTR, BACKUP_PTR = -6724, -6720             # r13 + these: the two copies (Profile_Backup)
SAVE_SIZE = 0x87F8
GIVES = {"addItem", "addCleanStone", "enableKey"}


def _bl(here, target):
    a = Asm(here)
    a.br("bl", target)
    return a.bytes()


def patches():
    """{RAM address: bytes}: the swap and its hook. Stops if main.dol isn't as expected."""
    for at, old in ((HOOK, _bl(HOOK, GAME_GET)), (FULL_HOOK, _bl(FULL_HOOK, NEW_SCREEN)), (PTR_AT, struct.pack(">I", lwz(3, LIVE_PTR, 13))),
                    (SIZE_AT, struct.pack(">I", addi(5, 4, SAVE_SIZE)))):
        if dol_read(at, 4) != old:
            raise SystemExit(f"main.dol at {at:08X}: expected {old.hex()}, found {dol_read(at, 4).hex()}")
    assert SWAP_KEY >= END_KEY
    a = Asm(CAVE + 4)                           # the word before it is STATE: 1 = swapped, 2 = and a fossil didn't fit
    a(load(5, CAVE), lwz(6, 0, 5), lwz(4, 16 + 4, 1), cmplwi(4, SWAP_KEY))
    a.br("beq", "swap")
    a(cmplwi(6, 2))
    a.br("beq", "done")                         # no done flag for the fossil that didn't fit
    a.br("b", GAME_GET)                         # any other flag: the game's own way
    a.at("done")
    a.br("b", DONE)                             # takes its return address from the stack
    a.at("full")                                # r3, r4 = the screen's arguments
    a(load(5, CAVE), lwz(6, 0, 5), cmplwi(6, 0))
    a.br("bne", "none")
    a.br("b", NEW_SCREEN)
    a.at("none")
    a(li(6, 2), stw(6, 0, 5), li(3, 0), BLR)    # 0 = no screen made
    a.at("swap")
    a(cmplwi(6, 0), li(6, 0))
    a.br("bne", "state")
    a(li(6, 1))
    a.at("state")
    a(stw(6, 0, 5), lwz(3, LIVE_PTR, 13), lwz(4, BACKUP_PTR, 13), load(5, SAVE_SIZE // 4))
    a.br("bl", "words")
    a(load(3, DIG_FLAGS), load(4, FLAGS_COPY), load(5, DIG_FLAGS_SIZE // 4))
    a.br("bl", "words")
    a.br("b", "done")
    a.at("words")                               # exchange r5 words at r3 and r4
    a(lwz(6, 0, 3), lwz(7, 0, 4), stw(7, 0, 3), stw(6, 0, 4), addi(3, 3, 4), addi(4, 4, 4), addi(5, 5, -1), cmplwi(5, 0))
    a.br("bne", "words")
    a(BLR)
    code = bytes(4) + a.bytes()
    assert len(code) <= HEAP_BLOCK_USERS[CAVE][0], "claim too small"
    return {**HEAP_BLOCK_PATCH, CAVE: code, HOOK: _bl(HOOK, CAVE + 4), FULL_HOOK: _bl(FULL_HOOK, a.base + a.labels["full"])}


def all_patches(before=None):
    """patches() with declined_fossil.py's in front. before: the build's patches so far."""
    return declined_fossil.patches(patches(), SWAP_KEY, CAVE, HOOK, FULL_HOOK, before)


def keep_event(s, event, buried=None):
    """Event index `event` of script s gives what it gives to the backup too, and `buried`, the item the
    dig itself gave. The swaps go right after the last give of each block, before its item box. With a cleaned
    fossil the live done flag and then the box come after them: declined_fossil.py holds both until the fossil is stored."""
    seen = set()

    def keep(bx, more):
        if bx < 0 or bx in seen:
            return 0
        seen.add(bx)
        block, name = s.blocks[bx], lambda c: COMMANDS[s.cmds[c][0]][0]
        found = sum(keep(b, []) for c in block if name(c) == "if" for b in s.cmds[c][1][1:])
        gives = [i for i, c in enumerate(block) if name(c) in GIVES]
        if gives:
            swap, end = s.add_cmd("enableKey", SWAP_KEY), gives[-1] + 1
            again = sorted((block[i] for i in gives), key=lambda c: name(c) == "enableKey")     # keys last
            first, late = block[:end], []
            if any(name(c) == "addCleanStone" for c in first):
                late = [c for n in ("enableKey", "startItemDialog") for c in first if name(c) == n]
                if not late or name(late[0]) != "enableKey":
                    raise SystemExit(f"event {s.names.get(s.events[event][0])}: a cleaned fossil without its done flag")
                first = [c for c in first if c not in late]
            s.blocks[bx] = first + [swap] + more + again + [swap] + late + block[end:]
        return found + len(gives)

    more = [] if buried is None else [s.add_cmd("addItem", buried)]
    top = s.events[event][2]
    if not any(COMMANDS[s.cmds[c][0]][0] == "enableKey" for c in s.blocks[top]):
        raise SystemExit(f"event {s.names.get(s.events[event][0])} sets no done flag: its item can't be kept")
    return keep(top, more)


def keep_items(kept, log):
    """kept: [(script name, event index, the buried item's row or None)] from place_items; event None = the
    Lost Memo spot's own done-flag event (doneflags.py). Run once, after every other change to these events."""
    if not kept:
        return
    by_script = {}
    for script, event, buried in kept:
        by_script.setdefault(script, []).append((event, buried))
    for script, events in by_script.items():
        rel, s = _script(script)
        for event, buried in events:
            if event is None:
                event, = (i for i, (ev, _, _) in enumerate(s.events) if s.names.get(ev) == MEMO_KEY_EVENT)
            keep_event(s, event, buried)
        OUT_FILES[rel] = s.to_bytes()
    MEMORY_PATCHES.update(all_patches(MEMORY_PATCHES))      # after itemboxes.py's
    log.append(f"{len(kept)} places in {len(by_script)} scripts: the item and the done flag stay after dying and choosing Retry")


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    for at, data in sorted(patches().items()):
        print(f"{at:08X}: {data.hex(' ', 4)}")


if __name__ == "__main__":
    main()
