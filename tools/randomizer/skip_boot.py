"""Skip the start screens: the game goes straight to the title screen, without the Wii Remote warning and the logos.

What it does:
  A normal start shows five screens before the title: the Wii Remote strap warning, "Connect the Nunchuk", and the
  Genki, Bink Video and Disney logos. In every build the first one ends at once and
  hands over to "Checking Wii system memory...", which stays: it looks for the saves. After it comes the title.
  The strap warning also switches the HOME button on, so here the HOME menu is allowed from the start instead.

How to run (from the project folder):
  python tools/randomizer/skip_boot.py     prints the patched addresses and bytes

Details:
  Two instructions of the strap scene's update (SceneStrap_Update) and one of HomeMenu_Ctor change; no new code. The game's scenes are numbered
  (SceneServer_Create): 1 strap, 4 Nunchuk, 7 Genki, 8 Bink, 2 Disney, 12 memory check, 14 title; each names the next.
  The strap scene still runs for one frame, so the game's own clean-up of its picture happens as always.
  HomeMenu_Ctor sets the menu's byte "allowed" to 0 (r4); r0 holds 3 there, and any value but 0 means allowed.
  Pictures and times: docs/game/menus.md, "Start screens" and "HOME menu".
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
from randomizer.gamedata import MEMORY_PATCHES, dol_read

MEMORY_CHECK = 12                               # scene number of "Checking Wii system memory..."
STRAP_WAIT = 0x803C9B78                         # beq: stay in the strap scene until its picture has finished
STRAP_NEXT = 0x803C9BA4                         # li r4,4: the scene after it (the Nunchuk picture)
HOME_ALLOWED = 0x802BE6F8                       # stb r4,0x3F1(r30): the HOME menu starts as not allowed
CHANGES = {STRAP_WAIT: ("41820054", "60000000"),                    # nop: leave at once
           STRAP_NEXT: ("38800004", f"{0x38800000 | MEMORY_CHECK:08x}"),
           HOME_ALLOWED: ("989e03f1", "981e03f1")}                  # stb r0: 3


def patches():
    """{RAM address: bytes}. Stops if main.dol isn't as expected."""
    for at, (old, _) in CHANGES.items():
        if dol_read(at, 4).hex() != old:
            raise SystemExit(f"main.dol at {at:08X}: expected {old}, found {dol_read(at, 4).hex()}")
    return {at: bytes.fromhex(new) for at, (_, new) in CHANGES.items()}


def skip_boot_screens(log):
    """Add the patch to this build."""
    MEMORY_PATCHES.update(patches())
    log.append("the Wii Remote warning, the Nunchuk picture and the Genki, Bink and Disney logos don't show")


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    for at, data in sorted(patches().items()):
        print(f"{at:08X}: {data.hex()}")


if __name__ == "__main__":
    main()
