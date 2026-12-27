"""Placed gifts: each script gift (NPC talk, story gift) gives the item the fill placed there.

What it does:
  A library for placed_items.place_items: patch_gifts(db, table, placement, recipes, log) edits the
  story scripts in OUT_FILES (run after coordinates.py, missables.py and the fossil shuffle).
  One event can hold several checks (Krux's five Lost Memos): it gives every placed item, then
  opens one item box per different item, one after another (itemboxes.py: the game alone would
  show only the last).
  Most stories wait for "the box of item X was closed"; that wait becomes "the last box closed".
  Every item has its box, the lowest tier too (logic.always_card; not at the two Cube digs). Only a trap has none: with
  nothing else in the gift, the story goes on at once (given_quietly).
  - Gifts the game shows first and gives after the box (cleaned fossils, coordinates): given
    together with their boxes; the event after the box keeps only its story step.
  - Tutorial gifts (KEEP: the chief's fossil, the Blue, Orange and Evolve Mineral): the script's own item is
    needed right after, so it is still given (without the Orange one the evolving lesson can trap him); the placed item comes on top, its box first.
  - The first Cosmobile (KEEP too: no Cosmo menu without it) has no box in the game: the placed
    item's box opens after it, and the story step (then a tutorial) waits for that box.
  - Riding Spectrobe has no box in the game: it gets one, and the story step waits for it.
  - The tavern's Rice Balls and Neal's Doldogo minerals can be had again: only the first time gives
    the placed item, then the game's own (keys 21 and 89).
  - Expansion Cubes 1 and 2: at the box that announces them; the ship gives nothing any more.
    Cubes 3 and 4: the dig holds a Rock Block, which the script takes back (an empty spot can't be
    dug), and gives the placed item by script, with its own done flag (keys 22 and 23); the talk on the ship that installs the Cube never starts.

How to run (from the project folder):
  python tools/randomizer/placed_gifts.py --seed N   prints what each gift would give with seed N

Notes:
  A progressive item's row is only known in play, so its boxes are chosen there and the wait
  names every row it can have ended on (last_closed). Doc: docs/randomizer/logic.md, *Script gifts*.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import re
import struct

from randomizer import logic
from randomizer.doneflags import GIFT_KEYS, _script, stg_objects
from randomizer.gamedata import OUT_FILES, stage_list
from randomizer.ap_seed import TheirItem
from randomizer.itemboxes import boxes_in_a_row
from research.script_ops import COMMANDS, CONDITIONS


def _ops(table, *names):
    return {op for op, (n, _, _) in table.items() if n in names}


GIVE = _ops(COMMANDS, "addItem", "addCleanStone")
STEP = _ops(COMMANDS, "advanceStep")
BOX, IF = (next(iter(_ops(COMMANDS, n))) for n in ("startItemDialog", "if"))
AND, OR, NOT, CLOSED, TALK_ENDED = (next(iter(_ops(CONDITIONS, n)))
                                    for n in ("and", "or", "not", "itemDialogClosed", "talkEnded"))

KEEP = {logic.TUTORIAL_FOSSIL, ("wii_mura_group_talk", "getMineral"), ("wii_sontyou_group_talk", "getMineral"),
        ("wii_ship_group_talk", "talkPartner08"),
        logic.COSMOBILE}
NO_BOX = {("men_sabaku_group_talk", "endrideSpeTips"): (0, 4, 17, 2),   # their story step: the wait needs one
          logic.COSMOBILE: (0, 1, 1, 6)}
TAVERN = ("wii_sakaba_okami", "getOnigry")         # missables.patch_tavern: key 21's branch is the check
REPEATS = {("dol_tyakuriku_neal", "talkedLetsGo")}  # vanilla again after the first time (GIFT_KEYS)
ROCK_BLOCK = 172        # what the two dig spots hold; the story's own one is gone by then (1.3.5)
CUBE_DIGS = {"bah_kazan_b": ("STAGE_BAH_KAZAN_B", "bah_kazan_b_group_talk", 157, 326),   # stage, talk script,
             "wii_sando": ("STAGE_WII_SANDO", "wii_sando_group_talk", 158, 327)}  # row, TreasureContentsTable row
CUBE_SHIP = (("wii_ship_group_talk", 155), ("wii_ship_group_talk", 156),     # gives to take out: Cubes 1, 2,
             ("bah_ship_group_talk", 157), ("wii_ship_group_talk", 158))     # and 3, 4 (their talks can't start now)


# ---- what one event gives ----

class Gift:
    """The placed items of one event: their gives, their boxes, and the test "last box closed"."""

    def __init__(self, recipes):
        """recipes: [(gives, dialog)] from placed_items.Recipes.take."""
        self.fixed, self.boxes, self.groups = [], [], {}    # groups: {rows of a progressive item: copies}
        for gives, dialog in recipes:
            for cmd, args in gives:
                if cmd == "progressive":
                    self.groups[tuple(args)] = self.groups.get(tuple(args), 0) + 1
                else:
                    self.fixed.append((cmd, list(args)))
            if dialog is not None and dialog not in self.boxes:
                self.boxes.append(dialog)

    @property
    def quiet(self):
        """No box opens for any of it."""
        return not self.boxes and not self.groups

    def commands(self, s, last=None):
        """Command indexes: give everything, then the boxes (progressive ones first, so the last
        is a known row if any is). last: a row whose box the script opens itself afterwards."""
        out = [s.add_cmd(cmd, *args) for cmd, args in self.fixed]
        out += [next_rows_cmd(s, rows, n) for rows, n in self.groups.items()]
        return out + [s.add_cmd("startItemDialog", r) for r in self.boxes if r != last]

    def last_closed(self, s):
        """Condition index: the last of commands()'s boxes was closed. Not for a quiet gift."""
        if self.boxes:
            return s.add_cond("itemDialogClosed", self.boxes[-1])
        rows, n = list(self.groups.items())[-1]
        out = s.add_cond("itemDialogClosed", rows[-1])      # the last row of all: nothing after it
        for i in range(len(rows) - 2, n - 2, -1):           # row i was the last one given
            here = s.add_cond("and", s.add_cond("itemDialogClosed", rows[i]),
                              s.add_cond("itemCount==", rows[i + 1], 0))
            out = s.add_cond("or", here, out)
        return out


def given_quietly(s, cx):
    """Condition index: the event with condition cx has run, from the next frame on; what a story waits for if no box opens.
    An event switches off as it starts, and scripts ask for that with eventEnabled (the Stone Markers do). But that goes by
    name, and gift events can share one. So a new event with a name of its own starts along with the gift's."""
    s.add_event(f"quietGift{len(s.events)}", cx, [])
    me, _, block = s.events[-1]
    s.blocks[block].append(s.add_cmd("disableEvent", me))       # it is off by then; but no original event is empty
    return s.add_cond("not", s.add_cond("eventEnabled", me))


def next_rows_cmd(s, rows, n):
    """One command: give the first n of `rows` not owned yet and open their boxes. (Rows are always
    owned from the first on.) All owned: open the last one's box, since the story waits for it."""
    s.blocks.append([s.add_cmd("startItemDialog", rows[-1])])
    other = len(s.blocks) - 1
    for i in reversed(range(len(rows))):
        now = rows[i:i + n]
        s.blocks.append([s.add_cmd("addItem", r) for r in now] + [s.add_cmd("startItemDialog", r) for r in now])
        cmd = s.add_cmd("if", s.add_cond("itemCount==", rows[i], 0), len(s.blocks) - 1, other)
        s.blocks.append([cmd])
        other = len(s.blocks) - 1
    s.blocks.pop()              # the outermost if is returned, not left as a block of its own
    return cmd


# ---- reading and changing events ----

def closed_rows(s, cx):
    """The items whose closed box condition cx asks for."""
    op, args = s.conds[cx]
    if op == CLOSED:
        return [args[0]]
    return [r for a in args for r in closed_rows(s, a)] if op in (AND, OR, NOT) else []


def swap_closed(s, cx, new):
    """A copy of condition cx with itemDialogClosed replaced by condition new."""
    op, args = s.conds[cx]
    if op == CLOSED:
        return new
    if op not in (AND, OR, NOT):
        return cx
    return s.add_cond(CONDITIONS[op][0], *(swap_closed(s, a, new) for a in args))


def own_rows(s, bx, ops):
    return [s.cmds[c][1][0] for c in s.blocks[bx] if s.cmds[c][0] in ops]


def other_parts(s, cx):
    """The conditions beside itemDialogClosed (the story step), to tell equal rows apart."""
    op, args = s.conds[cx]
    parts = args if op == AND else [cx]
    return [(s.conds[c][0], tuple(s.conds[c][1])) for c in parts if s.conds[c][0] != CLOSED]


def find_events(s, event, label, names):
    """(index of the event that opens the box or gives, index of the one waiting for it or None)
    for the gift `label` ("Shard", "Lost Memo 2") of the event named `event`."""
    base = logic.split_count(label)[1]
    def named(cmd):
        op, args = s.cmds[cmd]
        return (op in GIVE or op == BOX) and logic.ITEM_NAMES.get(names[args[0]], names[args[0]]) \
            + (" (cleaned fossil)" if op != BOX and op not in _ops(COMMANDS, "addItem") else "") == base
    hits = [i for i, (ev, _, bx) in enumerate(s.events)
            if s.names.get(ev) == event and any(named(c) for c in s.blocks[bx])]
    if len(hits) != 1:
        raise SystemExit(f"{event} {label}: {len(hits)} events give it, expected one")
    at = hits[0]
    if waits := closed_rows(s, s.events[at][1]):            # shown first, given after the box
        show = [i for i, (_, cx, bx) in enumerate(s.events)
                if set(waits) & set(own_rows(s, bx, {BOX})) and other_parts(s, s.events[at][1]) == other_parts(s, cx)]
        if len(show) != 1:
            raise SystemExit(f"{event} {label}: {len(show)} events open the box it waits for")
        return show[0], at
    shown = set(own_rows(s, s.events[at][2], {BOX}))
    waiting = [i for i, (_, cx, _) in enumerate(s.events) if shown & set(closed_rows(s, cx))]
    if len(waiting) > 1:                                    # same item at two story steps
        waiting = [i for i in waiting if other_parts(s, s.events[i][1]) == other_parts(s, s.events[at][1])]
    if len(waiting) > 1:
        raise SystemExit(f"{event} {label}: {len(waiting)} events wait for its box")
    return at, (waiting or [None])[0]


def replace_gives(s, bx, new, drop=GIVE | {BOX}):
    """Block bx with its item commands taken out and the commands `new` in the first one's place."""
    old = s.blocks[bx]
    first = next((i for i, c in enumerate(old) if s.cmds[c][0] in drop), len(old))
    s.blocks[bx] = old[:first] + new + [c for c in old[first:] if s.cmds[c][0] not in drop]


# ---- the patches ----

def patch_event(s, script, event, show, wait, gift):
    """One gift event and the event that waits for its box (None: nothing waits)."""
    name, cx, bx = s.events[show]
    if (script, event) in NO_BOX:           # all but the story step now, that once the last box is closed
        drop = STEP if (script, event) in KEEP else STEP | GIVE
        step = [c for c in s.blocks[bx] if s.cmds[c][0] in STEP]
        if gift.quiet:                      # nothing to wait for: the step stays here, last
            s.blocks[bx] = [c for c in s.blocks[bx] if s.cmds[c][0] not in drop] + gift.commands(s) + step
            return
        s.blocks[bx] = [c for c in s.blocks[bx] if s.cmds[c][0] not in drop] + gift.commands(s)
        s.add_event("placedGiftClosed", s.add_cond("and", s.add_cond("story==", *NO_BOX[script, event]),
                                                   gift.last_closed(s)), step)
        return
    if (script, event) in KEEP:
        row, = own_rows(s, bx, {BOX})       # the script's own box stays, last: the wait is unchanged
        s.blocks[bx] = gift.commands(s, last=row) + s.blocks[bx]
        return
    if (script, event) == TAVERN:           # block: [if (not key 21): the check, else vanilla]
        op, args = s.cmds[s.blocks[bx][0]]
        if op != IF or len(s.blocks[bx]) != 1:
            raise SystemExit(f"{script}: run missables.py first")
        replace_gives(s, args[1], gift.commands(s))
        return
    if (script, event) in REPEATS:
        key = GIFT_KEYS[script]
        s.blocks.append(list(s.blocks[bx]))
        vanilla, row = len(s.blocks) - 1, own_rows(s, bx, {BOX})[0]
        replace_gives(s, bx, gift.commands(s) + [s.add_cmd("enableKey", key)])
        s.blocks.append([s.add_cmd("if", s.add_cond("keyEnabled", key), vanilla, bx)])
        s.events[show] = (name, cx, len(s.blocks) - 1)
        if gift.quiet:                      # the first time only: later the game's own gift has its box
            closed = given_quietly(s, s.add_cond("and", cx, s.add_cond("not", s.add_cond("keyEnabled", key))))
        else:
            closed = gift.last_closed(s)
        closed = s.add_cond("or", closed, s.add_cond("itemDialogClosed", row))
    else:
        replace_gives(s, bx, gift.commands(s))
        if wait is None:
            return
        closed = given_quietly(s, cx) if gift.quiet else gift.last_closed(s)
    wname, wcx, wbx = s.events[wait]
    new = swap_closed(s, wcx, closed)
    if new == closed and s.conds[cx][0] == TALK_ENDED:
        # nothing but the box (a talk gift): another box of the same item in this area must not
        # start the talk after it, so ask for this gift's talk too, and not for the next one again
        new = s.add_cond("and", new, s.add_cond("talkHeard", s.conds[cx][1][1]))
        for c in s.blocks[wbx]:
            if COMMANDS[s.cmds[c][0]][0] == "bindTalkAuto":
                new = s.add_cond("and", new, s.add_cond("not", s.add_cond("talkHeard", s.cmds[c][1][1])))
    s.events[wait] = (wname, new, wbx)
    s.blocks[wbx] = [c for c in s.blocks[wbx] if s.cmds[c][0] not in GIVE]


def patch_cube_dig(db, script, gift):
    """A fixed Cube dig: give the placed item when it is dug, once (GIFT_KEYS). The spot then holds a
    Rock Block, taken back at once: a spot with item 0 or a weapon in it can't be dug (0x800BAE74)."""
    stage, talk, row, contents = CUBE_DIGS[script]
    key = GIFT_KEYS[script]
    stg = next(rel for rel, _ in stage_list() if Path(rel).stem == stage)
    n = stg_objects(stg).index("VR_CUBE_01")
    table = db.table("TreasureContentsTable")
    at = 0x20 + contents * 16 + 12
    if struct.unpack(">I", table[at:at + 4])[0] != row:
        raise SystemExit(f"TreasureContentsTable row {contents}: not item {row}")
    table[at:at + 4] = struct.pack(">I", ROCK_BLOCK)
    rel, s = _script(script)
    treasure = s.add_cond("treasureDug", n)
    off = [(i, c) for b in s.blocks for i, c in enumerate(b)
           if s.cmds[c][0] == IF and [s.cmds[x][0] for x in s.blocks[s.cmds[c][1][1]]] == list(_ops(COMMANDS, "disableTreasure"))
           and s.cmds[s.blocks[s.cmds[c][1][1]][0]][1] == [n]]
    if len(off) != 1:
        raise SystemExit(f"{script}: {len(off)} places switch off the Cube's dig spot, expected one")
    cmd = off[0][1]
    dug = s.add_cond("keyEnabled", key)
    s.cmds[cmd] = (IF, [dug] + list(s.cmds[cmd][1][1:]))      # was: key 144/145 or Cube owned
    s.add_event("placedCubeDug", s.add_cond("and", treasure, s.add_cond("not", dug)),
                gift.commands(s) + [s.add_cmd("enableKey", key)])
    s.add_event("takeRockBlock", s.add_cond("itemCountRose", ROCK_BLOCK), [s.add_cmd("removeItem", ROCK_BLOCK)])
    OUT_FILES[rel] = s.to_bytes()
    # the area's talk script takes any Cube that arrives here away for the ship: not any more
    rel, s = _script(talk)
    rose = [i for i, (_, cx, _) in enumerate(s.events)
            if CONDITIONS[s.conds[cx][0]][0] == "itemCountRose" and s.conds[cx][1] == [row]]
    if len(rose) != 1:
        raise SystemExit(f"{talk}: {len(rose)} events wait for the Cube, expected one")
    ev, _, bx = s.events[rose[0]]
    s.events[rose[0]] = (ev, s.add_cond("not", s.add_cond("true")), bx)
    OUT_FILES[rel] = s.to_bytes()


def patch_cube_ship():
    """The Cubes are given where they are announced or dug up: the ship's talks give nothing."""
    for script, row in CUBE_SHIP:
        rel, s = _script(script)
        gives = [(b, c) for b in s.blocks for c in b if s.cmds[c][0] in GIVE and s.cmds[c][1] == [row]]
        if len(gives) != 1:
            raise SystemExit(f"{script}: {len(gives)} gives of item {row}, expected one")
        gives[0][0].remove(gives[0][1])
        OUT_FILES[rel] = s.to_bytes()


def patch_gifts(db, table, placement, recipes, log):
    """Patch every shuffled gift; one spoiler line per check. Returns the script gifts (for the tests):
    {(script, giving event's index, waiting event's index or None, event name): [recipes]}."""
    from research.items import item_names
    names = item_names(db)      # the game's names, as in the location names (the fill renames Shards)
    boxes_in_a_row(wide=any(isinstance(i, TheirItem) for i in placement.values()))
    patch_cube_ship()           # first: the fill may place a Cube at another gift of the same script
    groups = {}         # (script, giving event's index, waiting event's index, event name) -> placed items
    for l in table["locations"]:
        if l["kind"] != "gift" or not l["shuffled"]:
            continue
        script, _, event = l["source"].partition(": ")
        item = placement[l["name"]]
        if script in CUBE_DIGS:
            patch_cube_dig(db, script, Gift([recipes.take(item)]))
        else:
            _, s = _script(script)
            label = re.sub(rf"^{l['region']} | \({re.escape(event)}\)$", "", l["name"])
            if (script, event) == TAVERN:
                hits = [i for i, (ev, _, _) in enumerate(s.events) if s.names.get(ev) == event]
                show, wait = hits[0], None
            elif (script, event) == logic.TUTORIAL_FOSSIL:      # the seed's fossil: find it by its box
                wait = next(i for i, (ev, _, _) in enumerate(s.events) if s.names.get(ev) == event)
                show = next(i for i, (_, _, bx) in enumerate(s.events)
                            if set(closed_rows(s, s.events[wait][1])) & set(own_rows(s, bx, {BOX})))
            else:
                show, wait = find_events(s, event, label, names)
            groups.setdefault((script, show, wait, event), []).append(recipes.take(item, logic.always_card(l)))
        log.append(f"{l['name']}: {item}")
    # indexes stay right while patching: events are only added at the end
    for (script, show, wait, event), taken in groups.items():
        rel, s = _script(script)
        patch_event(s, script, event, show, wait, Gift(taken))
        OUT_FILES[rel] = s.to_bytes()
    return groups


def main():
    if {"-h", "--help"} & set(sys.argv[1:]) or "--seed" not in sys.argv:
        print(__doc__)
        return
    from live.sparkles import randomized_db
    from randomizer.coordinates import coordinate_items
    from randomizer.missables import missable_checks
    from randomizer.placed_items import place_items
    seed = int(sys.argv[sys.argv.index("--seed") + 1])
    db, log = randomized_db(seed), []
    coordinate_items(db, None, [])
    missable_checks([])
    place_items(db, {}, seed, log)
    print("\n".join(l for l in log if " Stone Marker" not in l.split(":")[0]))


if __name__ == "__main__":
    main()
