"""Placed deposits: each of the 100 property mineral deposits gives the item the fill placed there.

What it does:
  A library for placed_items.py. The deposits are the MIN_K_* dig spots, 10 in each of 10 areas;
  each can be dug once, by a Child with the right property. What a deposit gives decides how:
  - A mineral, fossil, Rice Ball or Kyptos is buried there: the spot (STAGE_*.STG) points at the
    TreasureTable row that always holds it, so it digs up like any other, with no item box.
  - Anything else (weapon, key item, Lost Memo, Shard, cleaned fossil): the spot holds a Rock
    Block, which shows no pickup notice, and its script event (get_mm01-10) takes that back, gives
    the placed item and shows its item box, if it has one (not a Lost Memo or a trap: Recipes.take).
  Either way the event still sets the done flag (key 158-257), as in the unmodified game.
  Two progressive items due at the same moment take turns (one_at_a_time).

How to run (from the project folder):
  a library: placed_items.py calls it when the "deposits" option is on; not run on its own.
  python tools/randomizer/placed_items.py --seed N   prints what each deposit would give

Notes:
  Once only: the game's own initialize takes a deposit away (disableTreasure) when its key is set.
  A deposit dug in an old save, before this patch, therefore gives nothing.
  Why a Rock Block and not an empty row: a spot with empty contents gets no sparkle and isn't a
  normal dig (its sparkle is invisible). A player who
  carries the story's own Rock Block loses it (only one fits), which is harmless: docs/randomizer/logic.md.
  The mineral rows (42, 43, 45) stay as they are: an ordinary dig spot uses row 45 too.
  Doc: docs/randomizer/logic.md, *Checks give their placed items*.
"""
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer import dig_models
from randomizer.doneflags import _script, stg_objects
from randomizer.gamedata import GAME, OUT_FILES
from randomizer.need_message import STG_DIR
from research.script_ops import COMMANDS, CONDITIONS

PREFIX = "MIN_K_"
ROCK_ROW, ROCK_BLOCK = 7, 172   # TreasureTable row that always holds a Rock Block; its ItemTable row
MINERAL_ROWS = {42, 43, 45}     # what the deposits hold in the unmodified game
SPOT = 28                   # bytes per STG section 3 entry: id, id, row, row, row, 1, 1
FOSSILS = range(109, 143)       # ItemTable rows of the fossils (uncleaned)
BURIABLE = {*range(50, 67), *range(97, 109), *FOSSILS}   # + Rice Balls to Kyptos, minerals
SINGLE_ROWS = range(10, 61)     # TreasureTable rows that hold one fixed item each
SPARE_ROWS = (10, 11, 15, 18, 22, 25, 27, 31, 35)        # fossil rows no dig spot of the game uses


def _call(table, entry):
    """(name, args) of a script command or condition."""
    op, args = entry
    return table[op][0], list(args)


def deposit_events(s, objects, rel):
    """{deposit name: event index} of the get_mm events, after checking that each one still is
    "when treasureDug(n): enableKey(key)" and that initialize disables treasure n once key is set."""
    initialize = next(bx for ev, _, bx in s.events if s.names.get(ev) == "initialize")
    disabled = {}               # treasure n -> the key that takes it away on load
    for c in s.blocks[initialize]:
        name, args = _call(COMMANDS, s.cmds[c])
        if name == "if" and args[1] >= 0:
            cond, inner = _call(CONDITIONS, s.conds[args[0]]), s.blocks[args[1]]
            for name2, args2 in (_call(COMMANDS, s.cmds[i]) for i in inner):
                if cond[0] == "keyEnabled" and name2 == "disableTreasure":
                    disabled[args2[0]] = cond[1][0]
    found = {}
    for i, (ev, cx, bx) in enumerate(s.events):
        if not s.names.get(ev, "").startswith("get_mm"):
            continue
        cond, args = _call(CONDITIONS, s.conds[cx])
        block = [_call(COMMANDS, s.cmds[c]) for c in s.blocks[bx]]
        n = args[0] if cond == "treasureDug" else -1
        if not 0 <= n < len(objects) or not objects[n].startswith(PREFIX) or objects[n] in found \
                or n not in disabled or block != [("enableKey", [disabled[n]])]:
            raise SystemExit(f"{rel}: {s.names[ev]} is not the deposit event expected ({cond}{args}: {block})")
        found[objects[n]] = i
    return found


def one_at_a_time(s, group):
    """Make the events of `group` (event indexes: checks that give the same progressive item) take
    turns. addItem only joins a queue, which the game works off after it has run every event of the
    frame, or later while an item box is open; so two deposits dug together would both see the first
    row missing, and one item would be lost. Each event gets two waits:
      - for every other one: eventEnabled(other) or keyEnabled(its key), so not while the other's item
        is on its way (an event switches itself off as it starts);
      - for every one before it in the script: not (that one's own condition) or keyEnabled(its key), so
        of those ready in the same frame only the first starts. The first wait can't do that: the game
        works out all conditions of a frame before it runs any event (or an item is lost).
    Its enableKey moves to the end of its block (same queue), so the key means "the item has arrived"."""
    group = sorted(group)
    keys = {}
    for i in group:
        block = s.blocks[s.events[i][2]]
        at = next(j for j, c in enumerate(block) if COMMANDS[s.cmds[c][0]][0] == "enableKey")
        block.append(block.pop(at))                     # the done flag last
        keys[i] = s.cmds[block[-1]][1][0]
    own = {i: s.events[i][1] for i in group}            # their conditions before any wait
    for i in group:
        ev, cond, block = s.events[i]
        for other in group:
            if other == i:
                continue
            given = s.add_cond("keyEnabled", keys[other])
            free = s.add_cond("eventEnabled", s.events[other][0])
            if other < i:
                free = s.add_cond("and", free, s.add_cond("not", own[other]))
            cond = s.add_cond("and", cond, s.add_cond("or", free, given))
        s.events[i] = (ev, cond, block)


def take_turns(waiting):
    """one_at_a_time for {(script name, rows of a progressive item): event indexes}, across every
    kind of dig check in the area; an Expansion Cube dig (placed_gifts.py) that gives one of these
    rows joins in. Run it once, after all of them are in the scripts."""
    for (script, rows), group in waiting.items():
        rel, s = _script(script)
        first = ("itemCount==", [rows[0], 0])           # what next_row(s)_cmd asks first
        group = group + [i for i, (ev, _, bx) in enumerate(s.events) if s.names.get(ev) == "placedCubeDug"
                         and any(name == "if" and _call(CONDITIONS, s.conds[args[0]]) == first
                                 for name, args in (_call(COMMANDS, s.cmds[c]) for c in s.blocks[bx]))]
        if len(group) > 1:
            one_at_a_time(s, group)
            OUT_FILES[rel] = s.to_bytes()


class DigRows:
    """Finds the TreasureTable row that always holds an item, in this seed's own tables."""

    def __init__(self, db):
        self.tt, self.tc = db.table("TreasureTable"), db.table("TreasureContentsTable")
        self.used = set()       # rows a deposit points at: not to be changed any more
        self.kept = []          # (script, event index, buried item or None) of every dig check, for retry_keep.py

    def holds(self, row):
        """(the item a one-item row holds, or None; where its contents entry is)"""
        start, count = struct.unpack_from(">IH", self.tt, 0x20 + row * 12 + 4)
        at = 0x20 + start * 16
        return (struct.unpack_from(">I", self.tc, at + 12)[0] if count == 1 else None), at

    def row(self, item):
        """The row to bury this ItemTable row with, or None: the script has to give it."""
        if item not in BURIABLE:
            return None
        held = {r: self.holds(r)[0] for r in SINGLE_ROWS}
        # a spare row last: it may be needed for a species that no row holds
        found = min((r for r, i in held.items() if i == item), key=lambda r: r in SPARE_ROWS, default=None)
        if found is None and item in FOSSILS:
            # the fossil shuffle left this species in no fixed row: put it in a row no spot uses,
            # if what that row holds is in another row too (so nothing gets lost)
            found = next((r for r in SPARE_ROWS if r not in self.used
                          and list(held.values()).count(held[r]) > 1), None)
            if found is not None:
                at = self.holds(found)[1]
                struct.pack_into(">H", self.tc, at, item - FOSSILS[0] + 1)      # species + 1, as fossils.py
                struct.pack_into(">I", self.tc, at + 12, item)
        if found is not None:
            self.used.add(found)
        return found

    def bury(self, gives, box):
        """How a dig spot gives what Recipes.take returned: (the row it holds, the commands and the
        box row left for its script event). Buried: the dig gives one; "2 x Item" leaves the rest."""
        cmd, args = gives[0]
        same = cmd == "addItem" and all(g == gives[0] for g in gives)
        row = self.row(args[0]) if same else None
        return (ROCK_ROW, gives, box) if row is None else (row, gives[1:], None)


def point_spots(stage, rows, marks):
    """Point dig spots of a stage at other TreasureTable rows, {spot name: row} (same file size).
    marks {spot name: number}: the model to show there, written over the "active" 1 (dig_models.mark)."""
    rel = f"{STG_DIR}/STAGE_{stage}.STG"
    d = bytearray(OUT_FILES.get(rel) or (GAME / rel).read_bytes())
    (c2, o2), (c3, o3) = (struct.unpack_from(">II", d, i) for i in (16, 24))
    size = (o3 - o2) // c2
    ids = {}
    for e in range(c2):
        at = o2 + e * size
        name = d[at + 24:at + size].split(b"\0")[0].decode("ascii", "replace")
        if name in rows:
            ids[struct.unpack_from(">I", d, at)[0]] = name
    left = set(rows)
    for e in range(c3):
        at = o3 + e * SPOT
        spot, _, *old, active = struct.unpack_from(">6I", d, at)
        if spot in ids:
            if len(set(old)) != 1 or old[0] not in MINERAL_ROWS:
                raise SystemExit(f"{rel}: {ids[spot]} has TreasureTable rows {old}, expected a mineral row")
            struct.pack_into(">3I", d, at + 8, *[rows[ids[spot]]] * 3)
            if ids[spot] in marks:
                if active != 1:
                    raise SystemExit(f"{rel}: {ids[spot]} is not an active dig spot ({active})")
                struct.pack_into(">I", d, at + 20, marks[ids[spot]])
            left.discard(ids[spot])
    if left:
        raise SystemExit(f"{rel}: no dig entry for {sorted(left)}")
    OUT_FILES[rel] = bytes(d)


def dig_or_box(dig_rows, gives, box, gives_cmds):
    """How a dig spot gives a recipe (Recipes.take): (the TreasureTable row it holds, cmds(s): the
    commands its dug event adds to script s, a text for the log). Also used by placed_memo_spots.py."""
    from randomizer.placed_items import give_text       # here: that module imports this one
    row, rest, rest_box = dig_rows.bury(gives, box)
    if row != ROCK_ROW:
        return row, lambda s: gives_cmds(s, rest, rest_box), f"buried, dig row {row}"
    return (row, lambda s: [s.add_cmd("removeItem", ROCK_BLOCK)] + gives_cmds(s, rest, rest_box),
            give_text(gives, box))


def patch_deposits(items, take, gives_cmds, dig_rows, log):
    """items: {(stage, deposit name): placed item}; take(item) gives its (give commands, box row) and
    gives_cmds(script, commands, box row) adds them to a script (both placed_items.py). Every
    deposit of a stage must be in items. dig_rows: the build's one DigRows. Returns the events that give a
    progressive item, for take_turns."""
    waiting = {}
    for stage in dict.fromkeys(stage for stage, _ in items):
        rel, s = _script(stage.lower())
        placed = {name: item for (st, name), item in items.items() if st == stage}
        events = deposit_events(s, stg_objects(f"{STG_DIR}/STAGE_{stage}.STG"), rel)
        if set(events) != set(placed):
            raise SystemExit(f"{rel}: deposits {sorted(events)}, but the logic table has {sorted(placed)}")
        rows, marks = {}, {}        # marks: spot with a Rock Block -> the model it shows
        for name, event in sorted(events.items()):
            block = s.events[event][2]
            gives, box = take(placed[name])
            if gives[0][0] == "progressive":
                waiting.setdefault((stage.lower(), tuple(gives[0][1])), []).append(event)
            rows[name], cmds, text = dig_or_box(dig_rows, gives, box, gives_cmds)
            dig_rows.kept.append((stage.lower(), event, gives[0][1][0] if rows[name] != ROCK_ROW else None))
            if rows[name] == ROCK_ROW:
                marks[name] = dig_models.mark(gives)
            s.blocks[block] = s.blocks[block] + cmds(s)     # after the done flag
            log.append(f"{stage} {name} ({rel}): {placed[name]} ({text})")
        OUT_FILES[rel] = s.to_bytes()
        point_spots(stage, rows, marks)
    return waiting
