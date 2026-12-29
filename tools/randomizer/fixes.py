"""Fixes for bugs in the unmodified game, always in the randomizer patch (randomize.py runs them).

What it does:
  game_fixes: patches the game so known softlocks can't happen, one bridge can be seen and three
  minerals don't change. No randomness: every seed gets the same fixes, and the spoiler log lists them.
  - bah_kazan_b jam: a Dark Crystal in Bahamuth's volcano area BAH_KAZAN_B outside its two side
    rooms (zones 6 and 8) forks btl_bah_kazan_b, a script that isn't on the disc. The game then
    waits for it forever: no more Dark Crystals there, and the next area change hangs on NOW
    LOADING. The fix renames that fork to btl_bah_kazan_a, the field fight of the area next door
    (4 Pyrowag, base level 48; the room fights here are level 47 and 50).
  - High Meadow's Light Bridge (DOL_TAKADAI): the swamp's water was drawn over it, so over dirty
    water it couldn't be seen. Two words in its list file draw it after the water.
  - Minerals left on the Incubator room's floor: on leaving, Life came back as Attack, Attack as
    Guard and Guard as Life. Now each goes back into the bag as what it was.
  - too many kinds of enemies in one fight: enemy_memory.py (the game wrote over its own code).

How to use:
  a library: randomize.py's build() calls game_fixes(log) for every build; not run on its own.

Notes:
  The jam's edit is the same size (one letter of a name in the script's names list), so nothing else
  in the file moves; a new SCRIPT/btl_bah_kazan_b file would need a Riivolution create="true".
  With --area-enemies, btl_bah_kazan_a's new families then show up in both areas.
  The bridge: docs/game/key-items.md, "Light Bridges". The other three can be seen and stay as they are.
  The minerals: docs/randomizer/evolution.md, "Minerals left on the floor". The room's kinds 8, 9 and 10 are the
  bag's 10, 8 and 9. Dropping, picking up and eating translate that; the clean-up on leaving forgot to.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
from randomizer import enemy_memory
from randomizer.asm import Asm, mr
from randomizer.gamedata import CODE_CAVES, GAME, MEMORY_PATCHES, OUT_FILES, dol_read

KAZAN_SCRIPT = "SCRIPT/bah_kazan_b"
# names-list entry: event id 14, length 15, the missing script's name; the fork uses id 14
KAZAN_MISSING = (14).to_bytes(4, "big") + (15).to_bytes(4, "big") + b"btl_bah_kazan_b"
KAZAN_TARGET = "btl_bah_kazan_a"   # same length, exists on the disc

BRIDGE_LIST = "STAGE/Gimmick/List/02Doldogo/Dol08_Ride01.txt"
BRIDGE_SCENE = b'SCENE\t\t"02Doldogo/STG2_08_R_BRIDGE.brres"'
# transparent: the late drawing group the water is in; p7: the highest place, so by the numbers last in it (docs/game/formats.md, "Stage gimmick lists")
BRIDGE_WORDS = b' "transparent" "p7"'

RETURN_CALL = 0x80120D44           # in Room_ReturnMinerals: "mr r31,r3", r3 = the mineral's kind, r31 = what goes into the bag
KIND_TO_BAG = 0x80120F14           # the game's own translation: r4 = kind -> r3 = bag number; changes only r0, r3, r5 and ctr
RETURN_CAVE = 0x8044EFE0           # claimed in gamedata.CODE_CAVES


def fix_kazan_fork(log):
    """Point bah_kazan_b's Dark Crystal fork (outside zones 6 and 8) at btl_bah_kazan_a."""
    data = bytearray(OUT_FILES.get(KAZAN_SCRIPT) or (GAME / KAZAN_SCRIPT).read_bytes())
    if data.count(KAZAN_MISSING) != 1 or not (GAME / "SCRIPT" / KAZAN_TARGET).exists():
        raise SystemExit(f"{KAZAN_SCRIPT}: expected one name entry 14 btl_bah_kazan_b and an existing {KAZAN_TARGET}")
    at = data.find(KAZAN_MISSING) + 8
    data[at:at + 15] = KAZAN_TARGET.encode()
    OUT_FILES[KAZAN_SCRIPT] = bytes(data)
    log.append(f"{KAZAN_SCRIPT}: Dark Crystal fork btl_bah_kazan_b (not on the disc, jams the area) -> {KAZAN_TARGET}")


def fix_meadow_bridge(log):
    """Draw High Meadow's Light Bridge after the swamp's water instead of under it."""
    data = OUT_FILES.get(BRIDGE_LIST) or (GAME / BRIDGE_LIST).read_bytes()
    if data.count(BRIDGE_SCENE + b"\r\n") != 1:
        raise SystemExit(f"{BRIDGE_LIST}: expected one line {BRIDGE_SCENE.decode()} without words after it")
    OUT_FILES[BRIDGE_LIST] = data.replace(BRIDGE_SCENE, BRIDGE_SCENE + BRIDGE_WORDS)
    log.append(f"{BRIDGE_LIST}: the Light Bridge is drawn after the water, which hid it")


def return_patches():
    """{RAM address: bytes}: the clean-up on leaving the Incubator room asks for the bag number first."""
    call = Asm(RETURN_CALL)
    call.br("bl", RETURN_CAVE)
    a = Asm(RETURN_CAVE)
    a(0x7FE802A6, mr(4, 3))        # mflr r31: the way back waits in r31, which gets its real value at the end
    a.br("bl", KIND_TO_BAG)
    a(0x7FE803A6, mr(31, 3), 0x4E800020)     # mtlr r31; r31 = the bag number; blr
    assert len(a.bytes()) <= CODE_CAVES[RETURN_CAVE][0], "cave too small"
    return {RETURN_CALL: call.bytes(), RETURN_CAVE: a.bytes()}


def fix_mineral_return(log):
    """Minerals left on the Incubator room's floor go back into the bag as what they were."""
    if dol_read(RETURN_CALL, 4) != mr(31, 3).to_bytes(4, "big"):
        raise SystemExit("fixes.py: the game's code that puts the Incubator room's minerals back isn't where it was")
    MEMORY_PATCHES.update(return_patches())
    log.append("Incubator room: Life, Attack and Guard Minerals left on the floor come back as themselves, "
               "not as one another")


def game_fixes(log):
    """Run every fix; each adds one spoiler line."""
    fix_kazan_fork(log)
    fix_meadow_bridge(log)
    fix_mineral_return(log)
    enemy_memory.install(log)
