"""Sparkle hint: a dig spot with a needed item sparkles red, one with a useful item turquoise.

What it does:
  A library for placed_items.py (option sparkle_hint, on by default). It colours mineral deposits (MIN_K_xx) and
  random fossil and mineral dig spots (KASEKI_xx, MIN_xx; until their first dig, then they look normal again) by
  the tier of their item (logic_table.item_tier, the tiers of our Archipelago world):
  - needed (some rule asks for it) and traps: red in magenta, as a Lost Memo spot still to do;
  - useful (weapons, gear, fossils, Rice Balls, Evolve, Life, Attack and Guard Minerals): turquoise;
  - lowest (plain minerals, Lost Memos, Kyptos) and empty checks: the normal sparkle.
  Lost Memo spots are red with or without this option, whatever they hold. Dark Crystals keep their dark sparkle.

How to run (from the project folder):
  python tools/randomizer/randomize.py --sparkle-hint     a build with it (or the tick box in the window)
  python tools/randomizer/sparkle_hint.py                 prints the patched addresses and bytes

Notes:
  A marked spot loses the colour of its property (Fire, Water ...); the right Child is still needed.
  In an Archipelago seed the seed file says each item's tier, another player's too. In a file from before it did,
  another player's item is red. Doc: docs/randomizer/fossils.md, *Sparkle hint*.

Details
  Runs after every dig spot is filled and goes by the placement, not by what the area files hold or by item boxes.
  The look is placed_memo_spots.mark_word in STG section 2; the colours are in memo_sparkle.LOOKS.
  The mark is in the file, so a random spot would keep it after its first dig. The hook "look" in
  Stage_GetTreasure (where placed_memo_spots.mark_patch puts a nop) handles that: r0 = the spot's
  section 2 word, r31 = its entry in the stage's list (+0: section 3 index), r30 = section 3. If the
  row word there has a flag number (spot_checks.py) and that flag is set, the word becomes a plain 1.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import struct

from live.ap_game import is_spot
from live.game_ram import DIG_FLAGS
from randomizer import memo_sparkle
from randomizer.asm import Asm, add, addi, cmpwi, li, load, lwz
from randomizer.dig_models import mulli
from randomizer.gamedata import HEAP_BLOCK_PATCH, HEAP_BLOCK_USERS, MEMORY_PATCHES, OUT_FILES
from randomizer.logic_table import item_tiers, region_of
from randomizer.memo_sparkle import USEFUL
from randomizer.placed_deposits import PREFIX
from randomizer.placed_memo_spots import FLAG_AT, MARK_EFFECT, OBJ, mark_patch, mark_word
from randomizer.spot_checks import SPOT, stg_spots

CAVE = 0x81761700                                # claimed in gamedata.HEAP_BLOCK_USERS
# A trap looks like a needed item, so its sparkle does not give it away
LOOK = {"needed": MARK_EFFECT, "trap": MARK_EFFECT, "useful": USEFUL}


def patches():
    """{RAM address: bytes}: the sparkle code of the Lost Memo spots, with our hook in place of its nop."""
    rlwinm = lambda ra, rs, sh, mb, me: (21 << 26) | (rs << 21) | (ra << 16) | (sh << 11) | (mb << 6) | (me << 1)
    x = lambda rd, ra, rb, xo: (31 << 26) | (rd << 21) | (ra << 16) | (rb << 11) | (xo << 1)
    a = Asm(CAVE)
    a(lwz(5, 0, 31), mulli(5, 5, SPOT), add(5, 30, 5), lwz(5, 8, 5))     # r5 = the spot's row word
    a(rlwinm(5, 5, 16, 16, 31), cmpwi(5, 0))                             # its upper half: flag number + 1
    a.br("beq", "keep")                                                  # a deposit, a Lost Memo spot, no check
    a(addi(5, 5, -1), load(6, DIG_FLAGS), rlwinm(7, 5, 29, 3, 31), x(6, 6, 7, 87))          # lbzx: the flag's byte
    a(rlwinm(7, 5, 0, 29, 31), x(6, 6, 7, 536), rlwinm(6, 6, 0, 31, 31), cmpwi(6, 0))       # srw: its bit
    a.br("beq", "keep")
    a(li(0, 1))                                                          # dug before: the normal look
    a.at("keep")
    a.br("b", FLAG_AT + 4)
    code = a.bytes()
    assert len(code) <= HEAP_BLOCK_USERS[CAVE][0], "claim too small"
    hook = Asm(FLAG_AT)
    hook.br("b", CAVE)
    return {**HEAP_BLOCK_PATCH, **mark_patch(), CAVE: code, FLAG_AT: hook.bytes()}


def looks(table, result):
    """{check name: effect number} of the checks whose dig spot gets a sparkle of its own. result: of fill.fill() or
    ap_seed.result(), whose "tiers" go before ours. Another player's item without a tier (an older seed file) is red."""
    ours, told = item_tiers(table, result["placement"], result["spheres"]), result.get("tiers", {})
    return {name: LOOK[tier] for name, item in result["placement"].items()
            if (tier := told.get(name) or getattr(item, "tier", ours[name]) or "needed") in LOOK}


def mark_spots(data, region, effects):
    """(the area file with the spots of `effects` marked, [(spot name, effect number)])"""
    data, marked = bytearray(data), []
    (count, o2), (_, o3) = (struct.unpack_from(">II", data, i) for i in (16, 24))
    at = {struct.unpack_from(">I", data, o2 + i * OBJ)[0]: o2 + i * OBJ for i in range(count)}
    for n, name, _, _ in stg_spots(data):
        effect = effects.get(f"{region} deposit {name}" if name.startswith(PREFIX) else f"{region} {name}")
        if not effect or not (name.startswith(PREFIX) or is_spot(f"{region} {name}")):
            continue
        obj = at[struct.unpack_from(">I", data, o3 + n * SPOT + 4)[0]]
        if struct.unpack_from(">I", data, obj + 16)[0] != 1:
            raise SystemExit(f"{name}: its sparkle word is not the game's 1")
        struct.pack_into(">I", data, obj + 16, mark_word(effect))
        marked.append((name, effect))
    return bytes(data), marked


def add_hints(table, result, log):
    """Mark the spots of this build; one spoiler line per area file."""
    lines, effects = [], looks(table, result)
    for rel in sorted(f for f in OUT_FILES if f.endswith(".STG")):
        stage = Path(rel).stem.removeprefix("STAGE_")
        data, marked = mark_spots(OUT_FILES[rel], region_of(stage), effects)
        if marked:
            OUT_FILES[rel] = data
            lines.append(f"sparkle hint: {stage}: " + "; ".join(
                f"{text}: {', '.join(names)}" for effect, text in ((MARK_EFFECT, "red"), (USEFUL, "turquoise"))
                if (names := [name for name, e in marked if e == effect])))
    if not lines:
        log.append("sparkle hint: no deposit or random dig spot holds a needed or useful item, so nothing changes")
        return
    log += lines
    memo_sparkle.add_sparkles()
    MEMORY_PATCHES.update(patches())        # after mark_patch() of the Lost Memo spots: our hook replaces its nop


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    for at, data in sorted(patches().items()):
        print(f"{at:08X}: {data.hex(' ', 4)}")


if __name__ == "__main__":
    main()
