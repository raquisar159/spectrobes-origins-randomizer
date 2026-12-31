"""Faster levelling: battles give more experience (option xp_rate, in percent).

What it does:
  A library for randomize.py. Rallen, Jeena and the Spectrobes get this many percent of a fight's experience, and the
  number on the screen shows the higher amount. Minerals and Kyptos's training give what they always give.

How to run (from the project folder):
  python tools/randomizer/xp_rate.py 200         prints the patched addresses and bytes for 200 percent

Details
  BattleXP (docs/game/game-code.md) adds up the experience of the enemies beaten in the last half second, then shows the sum
  and gives it to everyone. We multiply the sum in the instruction that reads it, so all of them get the same.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
from randomizer.asm import Asm, divwu, li, lwz, mulli
from randomizer.gamedata import CODE_CAVES, MEMORY_PATCHES, dol_read

HOOK, READ_SUM = 0x80277138, lwz(24, 4, 30)      # the game's instruction: r24 = the sum
CAVE = 0x8044EF18                                # claimed in gamedata.CODE_CAVES


def patches(percent):
    """{RAM address: bytes}: our few instructions, and the call to them."""
    a = Asm(CAVE)
    a(READ_SUM, mulli(24, 24, percent), li(0, 100), divwu(24, 24, 0), 0x4E800020)
    hook = Asm(HOOK)
    hook.br("bl", CAVE)
    assert len(a.bytes()) <= CODE_CAVES[CAVE][0], "cave too small"
    return {CAVE: a.bytes(), HOOK: hook.bytes()}


def xp_rate(percent, log):
    """Add it to this build; one spoiler line."""
    if dol_read(HOOK, 4) != READ_SUM.to_bytes(4, "big"):
        raise SystemExit("xp_rate.py: the game's code for a fight's experience isn't where it was")
    MEMORY_PATCHES.update(patches(percent))
    log.append(f"Fights give {percent}% of the usual experience")


if __name__ == "__main__":
    for at, data in patches(int(sys.argv[1]) if sys.argv[1:] else 200).items():
        print(f"0x{at:08X} ({len(data)} bytes): {data.hex().upper()}")
