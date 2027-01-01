"""HOME menu: Reset does nothing, because a real restart would lose the randomizer.

What it does:
  Reset in the HOME menu starts the game's program from the disc again. Dolphin doesn't put our changes to that program
  back, while the changed files stay: a half randomized game, with no warning. So "Yes" under Reset does
  what "No" does: back to the HOME menu. Wii Menu and closing the menu stay as they are.

How to run (from the project folder):
  python tools/randomizer/home_menu.py     prints the patched addresses and bytes

Notes:
  In every build, no option. The question still says "Reset the software?": its text is in the disc's HBM folder, which
  players don't unpack. That HOME works at all with the start screens skipped is in skip_boot.py.

Details:
  Nintendo's menu library keeps the picked button at +0xB8 (1 Wii Menu, 2 Reset) and handles the click on "Yes" separately for
  each. "No" puts -1 there, and the library then goes back to its first page. Reset's "Yes" ends with setting a mark (+0x460)
  that only its restart uses; those two instructions now put -1 at +0xB8. Stopping the restart later, in the game's own
  code (0x802BF428), leaves the screen black: the library has faded out by then. docs/game/menus.md, "HOME menu".
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
from randomizer.gamedata import MEMORY_PATCHES, dol_read

RESET_YES = 0x8048A83C                          # li r0,1; stb r0,0x460(r29): the end of what "Yes" under Reset does
CHANGES = {RESET_YES: ("38000001", "3800ffff"),                     # li r0,-1
           RESET_YES + 4: ("981d0460", "901d00b8")}                 # stw r0,0xB8(r29): no button picked


def patches():
    """{RAM address: bytes}. Stops if main.dol isn't as expected."""
    for at, (old, _) in CHANGES.items():
        if dol_read(at, 4).hex() != old:
            raise SystemExit(f"main.dol at {at:08X}: expected {old}, found {dol_read(at, 4).hex()}")
    return {at: bytes.fromhex(new) for at, (_, new) in CHANGES.items()}


def safe_reset(log):
    """Add the patch to this build."""
    MEMORY_PATCHES.update(patches())
    log.append("Reset in the HOME menu does nothing: to start again, close the game and open it again")


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    for at, data in sorted(patches().items()):
        print(f"{at:08X}: {data.hex()}")


if __name__ == "__main__":
    main()
