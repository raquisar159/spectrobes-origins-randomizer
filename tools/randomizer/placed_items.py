"""Placed items: the build runs the item fill and makes each check give the item placed there.

What it does:
  A library for randomize.py's build(): place_items(db, opts, log) builds the logic table from the
  seed's own tables (logic.py), runs the fill (fill.py) and patches the game so that each check
  of a kind that has a patch (PATCHED) gives its placed item. Kinds without a patch yet are
  filled as "off" (their vanilla items, locked), so the seed is still beatable as the game plays.
  The build writes the placements to output/randomizer/fill.json and the fill's spoiler (sphere
  by sphere, then every location) into its spoiler log.
  - Stone Markers (monuments): GetItemInfo (when the marker opens) gives the placed item and
    shows its item box instead of the weapon; changedMonument shows the marker used once its done
    flag (key 56-88, doneflags.py) is set, so it can't be opened again for a second item.
  - Lost Memo dig spots: placed_memo_spots.py (first dig gives the item; key 1-20).
  - Mineral deposits: placed_deposits.py.
  - Script gifts (NPC talks, story gifts) and the Expansion Cube digs: placed_gifts.py.
    Their talk lines name the placed item or no item: gift_lines.py.
  - Random fossil and mineral dig spots: the first dig gives the placed item (spot_checks.py).
  - Log book checks: the first awakening of a kind of child Spectrobe (placed_logbook.py).

How to run (from the project folder):
  a library: randomize.py calls place_items when a check option is on; not run on its own.
  python tools/randomizer/placed_items.py --seed N   prints what each patched check would give

Notes:
  An item name can stand for several game rows (4 Expansion Cubes, 5 Shards): each placement of
  that name takes the give commands of one vanilla check of that name, in table order, so every
  row is still given once. Items no check gives (card-code rewards, dig items) are looked up by
  name in ItemTable. A progressive item (logic.PROGRESSIVE) gives the first row of its group not
  owned yet, with that row's item box (next_row_cmd). The lowest tier (logic.is_lowest) and traps get no item box, nor does
  another player's item of that kind (ap_seed.TheirItem); but at a gift or a Stone Marker everything has one
  (logic.always_card). Doc: docs/randomizer/logic.md, *Checks give their placed items*.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import re

from randomizer import (ap_item, ap_seed, area_locks, dig_models, fill, gift_lines, item_doors, logic, marker_lines, marker_scenes, placed_deposits,
                        placed_logbook, progress, placed_memo_spots, owner_boxes, spot_checks, story_exits, zone_blockers)
from randomizer.ap_seed import TheirItem
from randomizer.doneflags import MONUMENT_KEYS, _script
from randomizer.gamedata import OUT_FILES
from randomizer.livekeys import cosmokey_branch
from randomizer.testing import DEPOSIT_TEST
from research.items import gives_in_block, item_names
from research.script_ops import COMMANDS, CONDITIONS

# check kinds (logic.OPTIONS) whose patch exists; one without would be in UNPATCHED and stay vanilla
PATCHED = {"monuments", "deposits", "memo_spots", "gifts", "fossil_spots", "mineral_spots", "logbook_checks"}
UNPATCHED = set()
USED = 181                              # monument gimmick state: opened (talk only)
CLEANED_BOXES = range(146, 152)         # rows a cleaned fossil's box shows: "S001 Zenpod" there is not the fossil (110)
KIND_OPTION = {"monument": "monuments", "deposit": "deposits", "memo spot": "memo_spots", "gift": "gifts", "log book": "logbook_checks",
               **spot_checks.KINDS}


def _op(table, name):
    return next(op for op, (n, _, _) in table.items() if n == name)


def row_names(db):
    """{ItemTable row: its name in the logic table}."""
    names = {row: logic.ITEM_NAMES.get(n, n) for row, n in item_names(db).items()}
    names.update(story_exits.SHARDS)    # the five "Shard" rows, named by planet as in the logic
    names.update({row: n for n, (row, _) in zone_blockers.KEYS.items()})   # rows the game leaves unnamed
    names.update({row: n for n, (row, _) in area_locks.PASSES.items()})   # cut condiment rows
    names[logic.BATTLE_ROW], names[logic.SEARCH_ROW] = logic.BATTLE_SLOT, logic.SEARCH_SLOT
    names[ap_item.ROW] = ap_item.NAME      # another one: an item of another player's game
    return names


class Recipes:
    """How to give each item name: [(command, args)] plus the item row its box shows."""

    def __init__(self, db, table):
        self.names = row_names(db)
        self.progressive = table.get("progressive", {})
        self.queue = {}         # item name -> vanilla recipes still to hand out, table order
        for l in table["locations"]:
            if l["shuffled"] and logic.split_count(l["item"] or "")[1] not in self.progressive:
                self.queue.setdefault(l["item"], []).append(self.vanilla(l))
        self.by_name = {}
        for row, n in self.names.items():
            if row not in CLEANED_BOXES:
                self.by_name.setdefault(n, []).append(row)

    def give_name(self, cmd, args):
        """The table's name for what one give command gives."""
        return self.names.get(args[0], f"item {args[0]}") + (" (cleaned fossil)" if cmd == "addCleanStone" else "")

    def by_row(self, name):
        """Recipe from ItemTable alone: "N x Name" = addItem N times. Error if the name is unclear."""
        count, _, base = re.match(r"(?:(\d+) x )?((.*))$", name).groups()
        if base.endswith(" (cleaned fossil)"):
            raise ValueError(f"{name}: a cleaned fossil needs a vanilla gift to copy")
        rows = self.by_name.get(base, [])
        if len(rows) > 1:       # two rows are called Evolve Mineral: the one a dig spot can hold (the other is a story item)
            rows = [r for r in rows if r in placed_deposits.BURIABLE] or rows
        if len(rows) != 1:
            raise ValueError(f"{name}: {len(rows)} ItemTable rows have this name, none given by a check")
        return [("addItem", [rows[0]])] * int(count or 1), rows[0]

    def vanilla(self, loc):
        """The give commands of a location in the unmodified game (None: use the item's name)."""
        if loc["kind"] not in ("gift", "monument"):
            return None         # dig spots: the dig table's item, by name
        script, _, event = loc["source"].partition(": ")
        if row := next((c[5] for c in logic.CUBES if (c[4], c[1]) == (script, event)), None):
            return [("addItem", [row])], row
        if (script, event) == logic.TUTORIAL_FOSSIL:
            return None         # the seed's fossil, by name
        _, s = _script(script)
        found = []      # (cond, block, gives); two events can share a name (wii_doukutu_group_talk)
        for ev, cx, bx in s.events:
            gives = [(cmd, list(args)) for cmd, args, conds, _ in gives_in_block(s, bx, [])
                     if not conds]                  # top level only (not inside an if)
            if s.names.get(ev) == event and gives:
                found.append((cx, bx, gives))
        if not found:
            return None     # another patch adds the give (coordinates.py: the chief's routes); by name
        # only the gives of this location's item: one event can give several (getKruxMemo gives
        # Lost Memos 1-4 and the disk); two events of one name are one gift in items.py
        # ("2 x Expansion Cube" = rows 156 and 158 from two talkPartner02 events)
        base = re.sub(r"^\d+ x ", "", loc["item"])
        gives = [g for f in found for g in f[2] if self.give_name(*g) == base]
        if not gives:
            raise ValueError(f"{loc['name']}: {script} {event} gives no {base}")
        cx, bx = found[0][:2]
        shown = [s.cmds[c][1][0] for c in s.blocks[bx] if s.cmds[c][0] == _op(COMMANDS, "startItemDialog")]
        # a cleaned fossil's box is shown first; its event runs on "... and itemDialogClosed(d)"
        top = [cx] + (s.conds[cx][1] if s.conds[cx][0] == _op(CONDITIONS, "and") else [])
        closed = [s.conds[c][1][0] for c in top if s.conds[c][0] == _op(CONDITIONS, "itemDialogClosed")]
        rows = {args[0] for _, args in gives}
        return gives, ([r for r in shown if r in rows] or closed or [gives[0][1][0]])[0]

    def take(self, name, always=False):
        """The recipe for one placement of `name`, as recipe(); the lowest tier without a box (dialog None), unless
        always (logic.always_card: a gift or a Stone Marker). A TheirItem knows by itself (show_card)."""
        gives, dialog = self.recipe(name)
        return gives, None if logic.is_lowest(name) and not always else dialog

    def recipe(self, name):
        """The recipe for one placement of `name`: a vanilla one of that name if any is left. A
        progressive item: ("progressive", rows) per copy, which gives_cmds turns into "the next
        row not yet owned", each with its own item box (dialog None: no box after it). Another
        player's item (ap_seed.TheirItem): the Archipelago Item, with its owner's box or None."""
        if isinstance(name, TheirItem):
            return [("addItem", [ap_item.ROW])], name.dialog
        count, base = logic.split_count(name)
        if base in self.progressive:
            rows = self.progressive[base]["rows"]
            if len(set(rows)) == 1:                     # copies of one row (Battle Team Slot): a plain item
                return [("addItem", [rows[0]])] * count, rows[0]
            return [("progressive", list(rows))] * count, None
        for i, r in enumerate(self.queue.get(name, [])):
            if r is not None:
                return self.queue[name].pop(i)
        if self.queue.get(name):
            self.queue[name].pop(0)
        return self.by_row(name)


def next_row_cmd(s, rows, count=1):
    """One command: give the first `count` of `rows` not owned yet, each with its item box. Nothing
    if all are:
        if itemCount==(rows[0], 0): addItem(rows[0]); startItemDialog(rows[0])
        else: if itemCount==(rows[1], 0): ...
    The k-th one found is always rows[k-1], so the game's checks of a single row (the ship's
    route events, coordinates.py) keep working. Several copies are one command, not one each: an if
    is decided at once but addItem only joins a queue, so a second if would pick the same row."""
    other = -1
    for i in reversed(range(len(rows))):
        row = rows[i]
        s.blocks.append([s.add_cmd(cmd, r) for r in rows[i:i + count] for cmd in ("addItem", "startItemDialog")])
        then = len(s.blocks) - 1
        cmd = s.add_cmd("if", s.add_cond("itemCount==", row, 0), then, other)
        s.blocks.append([cmd])
        other = len(s.blocks) - 1
    s.blocks.pop()              # the outermost if is returned, not left as a block of its own
    return cmd


def gives_cmds(s, gives, dialog):
    """The commands of a recipe: each (command, args), or its ("progressive", rows) entries as one
    next_row_cmd; then the item box of `dialog` (None: no box, or the progressive command shows its own)."""
    if gives and gives[0][0] == "progressive":
        return [next_row_cmd(s, gives[0][1], len(gives))]       # one per copy, all of the same rows
    out = [s.add_cmd(cmd, *args) for cmd, args in gives]
    return out + ([s.add_cmd("startItemDialog", dialog)] if dialog is not None else [])


def box_text(gives, dialog):
    return f"box {dialog}" if dialog else "box of the row given" if gives[0][0] == "progressive" else "no box"


def give_text(gives, dialog):
    """A recipe as text for the spoiler log."""
    return f"{', '.join(f'{c}{tuple(a)}' for c, a in gives)}; {box_text(gives, dialog)}"


def patch_monument(script, key, gives, dialog):
    """GetItemInfo gives `gives` and shows `dialog`; the marker shows used once key is set.

    Used: changedMonument (runs once, after initialize) becomes
        if keyEnabled(key): setGimmickState(g, 181)  else: <what it did>
    The game's own check, initialize's itemCount>(weapon, 0) -> 181, never sticks (an unmodified marker opens again with its weapon owned), so it is left as it
    is. Run after livekeys.live_cosmokey, which reads changedMonument's first command."""
    rel, s = _script(script)
    blocks = [bx for ev, _, bx in s.events if s.names.get(ev) == "GetItemInfo"]
    if len(blocks) != 1:
        raise SystemExit(f"{rel}: expected one GetItemInfo event, found {len(blocks)}")
    old = s.blocks[blocks[0]]
    add, show = _op(COMMANDS, "addItem"), _op(COMMANDS, "startItemDialog")
    if [s.cmds[c][0] for c in old[:2]] != [add, show]:
        raise SystemExit(f"{rel}: GetItemInfo does not start with addItem, startItemDialog")
    weapon = s.cmds[old[0]][1][0]
    new = gives_cmds(s, gives, dialog)
    s.blocks[blocks[0]] = new + old[2:]
    g, _ = cosmokey_branch(s)
    changed = [bx for ev, _, bx in s.events if s.names.get(ev) == "changedMonument"][0]
    s.blocks.append([s.add_cmd("setGimmickState", g, USED)])
    s.blocks.append(list(s.blocks[changed]))
    s.blocks[changed] = [s.add_cmd("if", s.add_cond("keyEnabled", key), len(s.blocks) - 2, len(s.blocks) - 1)]
    OUT_FILES[rel] = s.to_bytes()
    return rel, weapon


def own_events(scripts, name):
    """[(script, index of its event called name, None)], for retry_keep.keep_items."""
    return [(script, i, None) for script in sorted(scripts) for s in [_script(script)[1]]
            for i, (ev, _, _) in enumerate(s.events) if s.names.get(ev) == name]


def fill_options(opts):
    """(logic options, fill options) for this build: kinds without a patch are off."""
    logic_opts = {k: type(v)(opts.get(k, v)) for k, v in logic.OPTIONS.items()}   # bools, one number
    logic_opts.update({k: False for k in UNPATCHED})
    keys = {k: bool(opts.get(k, v)) for k, v in fill.OPTIONS.items()}
    settled, _ = item_doors.settle({**logic_opts, **keys})      # options that can't work with the others: off
    return {k: settled[k] for k in logic_opts}, {k: settled[k] for k in keys}


def force_items(table, placement, text):
    """Test aid (option place): "LOCATION=ITEM; ..." replaces what the fill put at those checks."""
    shuffled = {l["name"] for l in table["locations"] if l["shuffled"]}
    for part in filter(None, (p.strip() for p in (text or "").split(";"))):
        loc, _, item = (x.strip() for x in part.partition("="))
        if loc not in shuffled or not item:
            raise SystemExit(f"--place {part!r}: needs LOCATION=ITEM with a shuffled check of this build")
        placement[loc] = item


def place_items(db, opts, seed, log, kept=None, ap=None):
    """Fill and patch. Returns (the fill's spoiler lines without its title, fill.json as a dict), or ([], None)
    if no patched kind is on (then nothing changes). kept: a list that gets the events whose item stays after
    Retry (retry_keep.keep_items). ap: an Archipelago seed (ap_seed.read()), whose placement and doors are used
    instead of a fill."""
    logic_opts, fill_opts = fill_options(opts)
    if not any(logic_opts[k] for k in PATCHED):
        if ap:
            ap_seed.stop("it has no checks, so there is nothing to build")
        return [], None
    table = logic.build(db, logic_opts, seed, ap and ap["doors"])
    if ap and ap["table"] != logic.fingerprint(table):
        for n in range(len(logic.LATER_RULES)):     # made before the newest rules? Then with the same checks it can be built
            if ap["table"] == logic.fingerprint(logic.build(db, logic_opts, seed, ap["doors"], rules=n)):
                ap["spot_rules"] = logic.LATER_RULES[:n]        # its own checks; built_checks.py builds the table again
                table = logic.build(db, logic_opts, seed, ap["doors"], spot_rules=ap["spot_rules"])
                ap["table"] = logic.fingerprint(table)
                break
    try:
        result = ap_seed.result(ap, table, fill_opts) if ap else fill.fill(table, seed, fill_opts)
    except fill.FillError as e:
        raise SystemExit(f"Seed {seed} can't be finished with these options, so nothing was built. Use another seed, or turn on "
                         f"more kinds of checks (Story gifts or Lost Memo spots help most).\n{str(e).splitlines()[-1].strip()}")
    owner_boxes.add_owner_boxes([i for i in result["placement"].values() if isinstance(i, TheirItem)])
    force_items(table, result["placement"], opts.get("place"))
    recipes = Recipes(db, table)
    names = item_names(db)
    by_script = {l["source"].partition(": ")[0]: l for l in table["locations"] if l["kind"] == "monument"}
    markers = []
    for script, key in MONUMENT_KEYS.items():
        loc = by_script.get(script)
        if not loc or not loc["shuffled"]:
            continue
        item = result["placement"][loc["name"]]
        gives, dialog = recipes.take(item, logic.always_card(loc))
        rel, weapon = patch_monument(script, key, gives, dialog)
        log.append(f"{loc['name']} ({rel}): {names[weapon]} -> {item} ({give_text(gives, dialog)})")
        markers.append((weapon, gives, dialog))
    progress.stage("models")
    marker_scenes.install(db, markers, log)     # the scene above the stone shows the new item
    if markers:
        marker_lines.set_marker_lines(db, log)      # and nobody calls it a weapon

    deposits = {tuple(l["source"].partition(",")[0].split()): result["placement"][l["name"]]
                for l in table["locations"] if l["kind"] == "deposit" and l["shuffled"]}
    if deposits and opts.get("deposit_test"):
        deposits.update(DEPOSIT_TEST)
    if any(logic_opts[k] for k in PATCHED - {"monuments", "logbook_checks"}):     # all of these use Rock Blocks
        dig_models.show_cube(log)
        dig_models.install(log)                 # after show_cube: it replaces one of its instructions
    dig_rows = placed_deposits.DigRows(db)      # one for all dig spots: a spare row is used once only
    waiting = placed_deposits.patch_deposits(deposits, recipes.take, gives_cmds, dig_rows, log)
    spots = {l["name"]: result["placement"][l["name"]] for l in table["locations"]
             if l["shuffled"] and l["kind"] in spot_checks.KINDS}
    more = [spot_checks.patch_spots(spots, recipes, gives_cmds, dig_rows, log)] if spots else []
    if logic_opts["gifts"]:
        from randomizer.placed_gifts import patch_gifts     # it uses this file's Recipes
        patch_gifts(db, table, result["placement"], recipes, log)
        gift_lines.set_gift_lines(db, table, result["placement"])    # what the givers say about it
    if logic_opts["logbook_checks"]:
        more.append(placed_logbook.place_logbook(table, result["placement"], recipes.take, gives_cmds, log))
    if logic_opts["memo_spots"]:
        more.append(placed_memo_spots.place_memo_spots(table, result["placement"], recipes.take, gives_cmds,
                                                       dig_rows, opts.get("memo_spots_after", "fossil"), log))
    for group, events in (item for found in more for item in found.items()):
        waiting.setdefault(group, []).extend(events)
    placed_deposits.take_turns(waiting)         # last: all dig checks of an area are in its script now
    if kept is not None:
        kept += dig_rows.kept + own_events({s for s in MONUMENT_KEYS if (by_script.get(s) or {}).get("shuffled")},
                                           "GetItemInfo")
        if logic_opts["gifts"]:
            from randomizer.placed_gifts import CUBE_DIGS
            kept += own_events(CUBE_DIGS, "placedCubeDug")
    if opts.get("sparkle_hint"):
        from randomizer import sparkle_hint
        sparkle_hint.add_hints(table, result, log)     # after every dig spot is filled
    if any(logic.split_count(item or "")[1] == ap_item.NAME for item in result["placement"].values()):
        ap_item.install(db, log)               # last: it changes a Lost Memo's internal name, which the rest looks up
    lines = [l for l in fill.spoiler(table, result, seed)[1:] if not l.startswith("A plan only")]
    if ap and not ap_seed.alone(ap):        # the spheres stop where another player has to find something first
        lines = [l + ", as far as this game's own items reach (the rest needs the other players)"
                 if l.startswith("== Playthrough") else l for l in lines]
    return lines, fill.to_json(table, result, seed)


def main():
    if {"-h", "--help"} & set(sys.argv[1:]) or "--seed" not in sys.argv:
        print(__doc__)
        return
    from live.sparkles import randomized_db
    seed = int(sys.argv[sys.argv.index("--seed") + 1])
    OUT_FILES.clear()
    log = []
    place_items(randomized_db(seed), {}, seed, log)
    print("\n".join(log))


if __name__ == "__main__":
    main()
