"""Dig-spot checks: the first dig at each random fossil or mineral spot gives its placed item.

What it does:
  A library for placed_items.py. For each random dig spot that is a check in this seed:
  - until its flag is set, the normal find is held back and the sparkle is always there. A placed
    mineral, fossil, Rice Ball or Kyptos is buried in its place and digs up as usual, no item box.
    For anything else (weapon, key item, Shard ...) the spot looks like a rock block and the dig
    itself adds nothing;
  - the area's script sees the dig, sets the spot's flag (saved with the game) and gives an item
    that isn't buried, with its item box;
  - from the next visit to the area on, the spot is a normal random dig spot again.
  A spot the fill left empty keeps its normal find on the first dig too; only its flag is set.

How to run (from the project folder):
  a library: randomize.py --fossil-spots / --mineral-spots use it through placed_items.py.
  python tools/randomizer/spot_checks.py           prints the patched addresses and bytes
  python tools/randomizer/spot_checks.py AREA      an area's spots: flag, key, dig index, pool row

Notes:
  A spot's flag number is its place among all dig-spot locations in ids.json, which only ever
  grows at the end, so flags (and saves) never move, whichever spots a seed uses.
  Doc: docs/randomizer/fossils.md, "First digs as checks".

Details
  STG: each area file lists its spots (section 3, 28 bytes: +4 object id, +8 TreasureTable row).
  A held spot's row becomes ((flag + 1) << 16) | (held row << 8) | row; the held row always holds
  one item: the buried one (placed_deposits.DigRows), or a Rock Block (row 7, item 172), the only
  find that shows a sparkle but no pickup notice. Only the hooked "roll" below uses this word.
  The spot's "active" word (+0x14) becomes a mark: "a random spot holds a placed item here", and which
  model it shows (dig_models.mark). dig_models.py keeps it in the stage's own list, as the file is
  freed after the load.
  Hook "roll" (in the area's dig-list builder, where row a is rolled): no mark -> the game's own
  roll. Marked: the game's roll with the held row, or with the spot's own row once the flag is set.
  Hook "add" (where a pickup is added to the inventory): item 172 from a marked spot is not
  added, so no script sees a Rock Block (two story scripts look for it). The one real Rock Block
  spot has no mark and works as before.
  The dig index n of treasureDug(n) is the section-3 index: the builder adds every entry in order.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import struct

from live.ap_game import is_spot, spot_flags
from live.game_ram import DIG_FLAGS, LOGBOOK_FLAG
from randomizer import dig_models, ids
from randomizer.asm import MFLR, MTLR, Asm, add, addi, cmpwi, li, lis, load, lwz, stw, stwu
from randomizer.digflags import BLR, dig_key
from randomizer.doneflags import _script, script_stages
from randomizer.gamedata import CODE_CAVES, GAME, MEMORY_PATCHES, OUT_FILES, dol_read, stage_list
from randomizer.placed_deposits import ROCK_BLOCK, ROCK_ROW

KINDS = {"fossil spot": "fossil_spots", "mineral spot": "mineral_spots"}   # location kind -> option
CAVE = 0x804DCC18                                # claimed in gamedata.CODE_CAVES
ROLL_CALL, ROLL = 0x80163630, 0x80164B68         # the builder's roll of row a: (stage, row, *out) -> found
ADD_CALL, ADD_ITEM = 0x800BB19C, 0x801E872C      # a pickup's "add item r3"; r31 = dig index
STAGE_SERVER = 0x80036C60                        # -> StageServer; +0x120 = the stage object
HELD_ROW, HELD_ITEM = ROCK_ROW, ROCK_BLOCK       # what a held spot holds if its item isn't buried
SPOT = 28                                        # bytes per STG section-3 entry
EVENT_NAME = "firstDig"


# ---- flags ----

def flag_numbers():
    """{location name: flag n} for every random dig spot that ever got an ID."""
    out = spot_flags(ids.location_name_to_id())
    assert len(out) <= LOGBOOK_FLAG, "more dig spots than flags"     # after them: the log book checks', then Archipelago's own data
    return out


# ---- machine code ----

def _branch(kind, here, target):
    a = Asm(here)
    a.br(kind, target)
    return a.bytes()


def patches():
    """{RAM address: bytes}: the cave and the two hooks. Stops if main.dol isn't as expected."""
    x = lambda rd, ra, rb, xo, rc=0: (31 << 26) | (rd << 21) | (ra << 16) | (rb << 11) | (xo << 1) | rc
    rlwinm = lambda ra, rs, sh, mb, me: (21 << 26) | (rs << 21) | (ra << 16) | (sh << 11) | (mb << 6) | (me << 1)
    cmpw = lambda ra, rb: x(0, ra, rb, 0)
    lbzx = lambda rd, ra, rb: x(rd, ra, rb, 87)
    srw = lambda ra, rs, rb: x(rs, ra, rb, 536)
    mulli = lambda rd, ra, v: (7 << 26) | (rd << 21) | (ra << 16) | v

    a = Asm(CAVE)
    a.at("roll")                                 # r3 stage, r4 row, r5 where the content row goes (the game's roll fills it)
    a(lis(0, 1), cmpw(4, 0)); a.br("blt", "game_roll")            # no mark
    a(rlwinm(6, 4, 16, 16, 31), addi(6, 6, -1))                   # r6 = flag n
    a(load(7, DIG_FLAGS), rlwinm(8, 6, 29, 3, 31), lbzx(7, 7, 8))
    a(rlwinm(8, 6, 0, 29, 31), srw(7, 7, 8), rlwinm(7, 7, 0, 31, 31), cmpwi(7, 0))
    a.br("bne", "dug")
    a(rlwinm(4, 4, 24, 24, 31)); a.br("b", "game_roll")           # r4 = the held row
    a.at("dug")
    a(rlwinm(4, 4, 0, 24, 31))                                    # r4 = the spot's own row
    a.at("game_roll")
    a.br("b", ROLL)
    a.at("add")                                  # r3 item, r31 dig index
    a(cmpwi(3, HELD_ITEM)); a.br("bne", "game_add")
    a(stwu(1, -16, 1), MFLR, stw(0, 20, 1)); a.br("bl", STAGE_SERVER)
    a(lwz(5, 0x120, 3), lwz(6, 0x5C, 5), mulli(0, 31, 0x18), add(6, 6, 0))    # its entry in the stage's list
    a(dig_models.lbz(5, dig_models.RANDOM_AT, 6))
    a(lwz(0, 20, 1), MTLR, addi(1, 1, 16), li(3, HELD_ITEM))
    a(cmpwi(5, 0)); a.br("beq", "game_add")                       # the real Rock Block, a deposit, a memo spot
    a(li(3, 0), BLR)
    a.at("game_add")
    a.br("b", ADD_ITEM)
    code = a.bytes()
    assert len(code) <= CODE_CAVES[CAVE][0], "cave too small"

    out = {CAVE: code}
    for at, old, label in ((ROLL_CALL, ROLL, "roll"), (ADD_CALL, ADD_ITEM, "add")):
        if dol_read(at, 4) != _branch("bl", at, old):
            raise SystemExit(f"main.dol at {at:08X}: expected a call of {old:08X}, found {dol_read(at, 4).hex()}")
        out[at] = _branch("bl", at, CAVE + a.labels[label])
    return out


# ---- area files and scripts ----

def stg_spots(data):
    """[(dig index, object name, offset of its row word, row)] of a STAGE_*.STG's section 3."""
    (c2, o2), (c3, o3) = (struct.unpack(">II", data[i:i + 8]) for i in (16, 24))
    if not c2 or not c3:
        return []
    size, names = (o3 - o2) // c2, {}
    for e in range(c2):
        rec = data[o2 + e * size:o2 + (e + 1) * size]
        names[struct.unpack(">I", rec[:4])[0]] = rec[24:].split(b"\0")[0].decode("ascii", "replace")
    out = []
    for e in range(c3):
        at = o3 + e * SPOT
        obj, row = struct.unpack(">2i", data[at + 4:at + 12])
        out.append((e, names[obj], at + 8, row))   # KeyError: no object, the indexes after it would shift
    return out


def area_spots():
    """{script: {location name: (dig index, [(STG file, offset, row), ...])}}: one file per version
    of the area. Stops if a spot has another index in another version."""
    from randomizer.logic import region_of
    rows, out = stage_list(), {}
    for script, stages in script_stages().items():
        for r in stages:
            rel = rows[r][0]
            region = region_of(Path(rel).stem.removeprefix("STAGE_"))
            if not region or not (GAME / rel).exists():
                continue
            for n, name, at, row in stg_spots(OUT_FILES.get(rel) or (GAME / rel).read_bytes()):
                loc = f"{region} {name}"
                if not is_spot(loc):
                    continue
                spot = out.setdefault(script, {}).setdefault(loc, (n, []))
                if spot[0] != n:
                    raise SystemExit(f"{script}: {loc} has dig index {spot[0]} and {n}")
                spot[1].append((rel, at, row))
    return out


def patch_spots(placement, recipes, gives_cmds, dig_rows, log):
    """Make each spot of `placement` ({location name: item or None}) give its item once.
    recipes, gives_cmds: placed_items.Recipes and its command writer (passed in, as that
    module imports this one). dig_rows: the build's one placed_deposits.DigRows. Returns the events that give a progressive item, for
    placed_deposits.take_turns."""
    flags, todo, empty, waiting = flag_numbers(), dict(placement), 0, {}
    for script, spots in area_spots().items():
        here = {loc: spots[loc] for loc in spots if loc in todo}
        if not here:
            continue
        rel, s = _script(script)
        for loc, (n, files) in here.items():
            item, flag = todo.pop(loc), flags[loc]
            key = dig_key(flag)
            cmds = [s.add_cmd("enableKey", key)]
            if item is None:
                empty += 1
            else:
                gives, dialog = recipes.take(item)
                if gives[0][0] == "progressive":
                    waiting.setdefault((script, tuple(gives[0][1])), []).append(len(s.events))
                held, rest, dialog = dig_rows.bury(gives, dialog)
                dig_rows.kept.append((script, len(s.events), gives[0][1][0] if held != HELD_ROW else None))
                mark = dig_models.mark(gives, random_spot=True)
                cmds += gives_cmds(s, rest, dialog)
                for stg, at, row in files:
                    assert 0 <= row < 256 and held < 256, (loc, row, held)
                    data = bytearray(OUT_FILES.get(stg) or (GAME / stg).read_bytes())
                    struct.pack_into(">I", data, at, (flag + 1) << 16 | held << 8 | row)
                    if any(data[at + 12:at + 16]):      # 0: switched off in this version of the area; stays so
                        struct.pack_into(">I", data, at + 12, mark)
                    OUT_FILES[stg] = bytes(data)
                log.append(f"{loc} ({rel}, treasureDug({n}), key {key}): {item}"
                           + (f" (buried, dig row {held})" if held != HELD_ROW else ""))
            first = s.add_cond("not", s.add_cond("keyEnabled", key))
            s.add_event(f"{EVENT_NAME}{n}", s.add_cond("and", s.add_cond("treasureDug", n), first), cmds)
        OUT_FILES[rel] = s.to_bytes()
    if todo:
        raise SystemExit(f"dig spots in no area script: {sorted(todo)[:5]}")
    MEMORY_PATCHES.update(patches())
    if empty:
        log.append(f"{empty} more spots have no placed item: the first dig gives the normal find")
    return waiting


def main():
    args = sys.argv[1:]
    if {"-h", "--help"} & set(args):
        print(__doc__.split("\nDetails")[0])
        return
    if not args:
        for at, data in sorted(patches().items()):
            print(f"{at:08X}: {data.hex(' ', 4)}")
        return
    flags = flag_numbers()
    for script, spots in area_spots().items():
        for loc, (n, files) in spots.items():
            if loc.startswith(args[0].upper() + " ") and loc in flags:
                print(f"{loc:28} flag {flags[loc]:4}  key {dig_key(flags[loc])}  treasureDug({n})  "
                      f"row {files[0][2]}  ({script})")


if __name__ == "__main__":
    main()
