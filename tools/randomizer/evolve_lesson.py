"""The evolving lesson (1.10.0) only starts when the player owns an Expansion Cube. Always on, no randomness.

What it does:
  The lesson lets nobody out of the Lab before a child has evolved, and that happens in the Incubator room, which
  stays shut without an Expansion Cube. The unchanged game gives one at 1.6.9; in a randomized seed it can be anywhere,
  so a player without one was stuck. Now the Lab opens as normal there: B leaves it and the story goes on.

How to run (from the project folder):
  python tools/randomizer/evolve_lesson.py     prints the patched addresses and bytes

Notes:
  With a Cube nothing changes at 1.10.0. With one found later the lesson still comes at the next visit to the Lab, but
  only in chapter 1: afterwards the search team may have no child left that can evolve, and he'd be stuck again.

Details:
  Two instructions of Lab_PickLesson change; no new code. It asks Lab_OwnsCube at its start (r28) for the feeding
  lesson; the evolving one looked only at the story step (r26: chapter 1 or later, part 10 or later, step 1 or later).
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
from randomizer.gamedata import MEMORY_PATCHES, dol_read

CHAPTER = 0x8020C5B0                            # blt: no lesson before chapter 1
ALLOWED = 0x8020C5CC                            # li r26,1: the story is far enough for the lesson
CHANGES = {CHAPTER: ("41800020", "40820020"),   # bne: in chapter 1 only
           ALLOWED: ("3b400001", "7f9ae378")}   # mr r26,r28: allowed if he owns a Cube


def patches():
    """{RAM address: bytes}. Stops if main.dol isn't as expected."""
    for at, (old, _) in CHANGES.items():
        if dol_read(at, 4).hex() != old:
            raise SystemExit(f"main.dol at {at:08X}: expected {old}, found {dol_read(at, 4).hex()}")
    return {at: bytes.fromhex(new) for at, (_, new) in CHANGES.items()}


def evolve_lesson_needs_cube(log):
    """Add the patch to this build."""
    MEMORY_PATCHES.update(patches())
    log.append("without an Expansion Cube the evolving lesson at 1.10.0 doesn't start, so nobody gets stuck in the Lab")


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    for at, data in sorted(patches().items()):
        print(f"{at:08X}: {data.hex()}")


if __name__ == "__main__":
    main()
