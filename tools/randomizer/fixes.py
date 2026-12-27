"""Fixes for bugs in the unmodified game, always in the randomizer patch (randomize.py runs them).

What it does:
  game_fixes: patches game files so known softlocks can't happen. No randomness: every seed gets
  the same fixes, and the spoiler log lists them.
  - bah_kazan_b jam: a Dark Crystal in Bahamuth's volcano area BAH_KAZAN_B outside its two side
    rooms (zones 6 and 8) forks btl_bah_kazan_b, a script that isn't on the disc. The game then
    waits for it forever: no more Dark Crystals there, and the next area change hangs on NOW
    LOADING. The fix renames that fork to btl_bah_kazan_a, the field fight of the area next door
    (4 Pyrowag, base level 48; the room fights here are level 47 and 50).

How to use:
  a library: randomize.py's build() calls game_fixes(log) for every build; not run on its own.

Notes:
  The edit is the same size (one letter of a name in the script's names list), so nothing else
  in the file moves; a new SCRIPT/btl_bah_kazan_b file would need a Riivolution create="true".
  With --area-enemies, btl_bah_kazan_a's new families then show up in both areas.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
from randomizer.gamedata import GAME, OUT_FILES

KAZAN_SCRIPT = "SCRIPT/bah_kazan_b"
# names-list entry: event id 14, length 15, the missing script's name; the fork uses id 14
KAZAN_MISSING = (14).to_bytes(4, "big") + (15).to_bytes(4, "big") + b"btl_bah_kazan_b"
KAZAN_TARGET = "btl_bah_kazan_a"   # same length, exists on the disc


def fix_kazan_fork(log):
    """Point bah_kazan_b's Dark Crystal fork (outside zones 6 and 8) at btl_bah_kazan_a."""
    data = bytearray(OUT_FILES.get(KAZAN_SCRIPT) or (GAME / KAZAN_SCRIPT).read_bytes())
    if data.count(KAZAN_MISSING) != 1 or not (GAME / "SCRIPT" / KAZAN_TARGET).exists():
        raise SystemExit(f"{KAZAN_SCRIPT}: expected one name entry 14 btl_bah_kazan_b and an existing {KAZAN_TARGET}")
    at = data.find(KAZAN_MISSING) + 8
    data[at:at + 15] = KAZAN_TARGET.encode()
    OUT_FILES[KAZAN_SCRIPT] = bytes(data)
    log.append(f"{KAZAN_SCRIPT}: Dark Crystal fork btl_bah_kazan_b (not on the disc, jams the area) -> {KAZAN_TARGET}")


def game_fixes(log):
    """Run every fix; each adds one spoiler line."""
    fix_kazan_fork(log)
