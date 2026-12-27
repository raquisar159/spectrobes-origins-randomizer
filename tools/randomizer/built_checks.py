"""Built checks: reads the files of a finished build back and lists what every check in them gives.

What it does:
  A library for ap_check.py --build and the tests. It builds an Archipelago seed's patch into a folder of its own,
  then reads the patched scripts, stage files, tables and texts as the game would, without using the
  build's log or spoiler, and compares that with the seed's build file: every check must give exactly the
  item Archipelago placed there, another player's item must show its owner's name, and every
  shuffled door must lead to the area behind it in the file. The exits that need a Shard or a pass must be
  exactly those the seed's options ask for.

How to run:
  a library; python tools/randomizer/ap_check.py --build uses it.

Notes:
  Read as at the start of a game: nothing owned, no flag set, so a progressive item gives its first row.
  Several gifts of one talk (an old man's Lost Memos) are compared together. Two talks that share an event name (the
  Slayso and Bahmud Coordinates) are compared one by one.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import contextlib
import io
import struct
import unittest.mock
from collections import Counter

from randomizer import (ap_item, ap_seed, area_locks, doneflags, item_doors, logic, memo_sparkle, need_message, owner_boxes, placed_deposits, placed_gifts,
                        placed_items, placed_logbook, placed_memo_spots, randomize, spot_checks, story_exits)
from randomizer.gamedata import GAME, OUT_FILES, LxmfDatabase
from research import exits
from research.items import item_names
from research.script_ops import COMMANDS, CONDITIONS, Script


def gives(s, block):
    """(Counter of (command, args) given, rows of the boxes opened) of one script block, for a new game."""
    given, boxes = Counter(), []

    def true(c):
        name, args = CONDITIONS[s.conds[c][0]][0], s.conds[c][1]
        return {"and": lambda: true(args[0]) and true(args[1]), "or": lambda: true(args[0]) or true(args[1]),
                "not": lambda: not true(args[0]), "itemCount==": lambda: args[1] == 0,
                "keyEnabled": lambda: False}[name]()

    def run(b):
        for c in s.blocks[b]:
            name, args = COMMANDS[s.cmds[c][0]][0], s.cmds[c][1]
            if name == "if":
                try:
                    branches = [args[1] if true(args[0]) else args[2]]
                except KeyError:                    # another test, e.g. the story step: it must not decide about items
                    branches = args[1:3]
                    if any(b != -1 and any(gives(s, b)) for b in branches):
                        raise ValueError("an item depends on a test this reader doesn't know") from None
                for b2 in branches:
                    if b2 != -1:
                        run(b2)
            elif name in ("addItem", "addCleanStone"):
                given[name, args[0]] += 1
            elif name == "startItemDialog":
                boxes.append(args[0])
    run(block)
    return given, boxes


def item_exits(s):
    """({(exit, item row)} opened only while you own the item, {(exit, item row)} shut while you don't) in one script,
    for the Shards and the passes. A push-back (movePlayer) without the item counts as shut too, with exit -1."""
    rows = {*item_doors.SHARDS, *(row for row, _ in (*item_doors.KEYS.values(), *item_doors.AREA_PASSES.values()))}

    def needs(c, owned=True):               # {(row, owned or not)} this condition asks for
        name, args = CONDITIONS[s.conds[c][0]][0], s.conds[c][1]
        if name in ("and", "or"):
            return needs(args[0], owned) | needs(args[1], owned)
        if name == "not":
            return needs(args[0], not owned)
        return {(args[0], owned)} if name == "itemCount>" and args[0] in rows and args[1] == 0 else set()

    found = {"openExit": set(), "closeExit": set()}

    def walk(block, asked):
        for c in s.blocks[block]:
            name, args = COMMANDS[s.cmds[c][0]][0], s.cmds[c][1]
            if name == "if":
                for b, own in ((args[1], True), (args[2], False)):
                    if b != -1:
                        walk(b, asked | needs(args[0], own))
            elif name in found:
                found[name].update((args[0], row) for row, owned in asked if owned == (name == "openExit"))
            elif name == "movePlayer":
                found["closeExit"].update((-1, row) for row, owned in asked if not owned)
    for _, cond, block in s.events:
        walk(block, needs(cond) if cond != -1 else set())
    return found["openExit"], found["closeExit"]


def spot_row(stg, n):
    """The TreasureTable row dig spot n of a stage file's bytes holds."""
    at, = struct.unpack_from(">I", stg, 28)
    return struct.unpack_from(">I", stg, at + 28 * n + 8)[0]


class Build:
    """One finished build: its files, its tables, and what each check gives."""

    def __init__(self, seed_file, folder):
        opts, actions = randomize.parse_args(["--ap-seed", str(seed_file)])
        self.ap, self.folder, seen = actions["ap_seed"], Path(folder), {}
        real_place, real_gifts = randomize.place_items, placed_gifts.patch_gifts

        def place(db, *args, **kw):         # the files as they are right after the items were placed
            out = real_place(db, *args, **kw)
            seen.update(files=dict(OUT_FILES), db=db)
            return out

        def gifts(*args):
            seen["before"] = dict(OUT_FILES)
            seen["gifts"] = real_gifts(*args)
            return seen["gifts"]

        with unittest.mock.patch.object(randomize, "OUT", self.folder / "randomizer"), \
                unittest.mock.patch.object(randomize, "SEED_FILE", self.folder / "seed.txt"), \
                unittest.mock.patch.object(randomize, "write_mod_descriptor", lambda *a: None), \
                unittest.mock.patch.object(randomize, "place_items", place), \
                unittest.mock.patch.object(placed_gifts, "patch_gifts", gifts), \
                contextlib.redirect_stdout(io.StringIO()) as self.printed:
            randomize.run(opts, ap=self.ap)
        self.files, self.before, self.gifts = seen["files"], seen.get("before", {}), seen.get("gifts", {})
        self.rows = placed_deposits.DigRows(seen["db"])
        self.final = dict(OUT_FILES)        # what the build wrote in the end
        self.names = {row: logic.ITEM_NAMES.get(n, n) for row, n in item_names(LxmfDatabase()).items()}
        self.names.update({**item_doors.SHARDS, ap_item.ROW: ap_item.NAME,
                           logic.BATTLE_ROW: logic.BATTLE_SLOT, logic.SEARCH_ROW: logic.SEARCH_SLOT})
        self.names.update({row: name for name, (row, _) in (*item_doors.KEYS.items(), *item_doors.AREA_PASSES.items())})
        OUT_FILES.clear()                   # the readers below look for the game's own files there

    def script(self, name, files=None):
        rel = f"SCRIPT/{name}"
        return Script((self.files if files is None else files).get(rel) or (GAME / rel).read_bytes())

    def named(self, given):
        """{item name: how many} of a Counter of (command, row)."""
        out = Counter()
        for (cmd, row), n in given.items():
            out[self.names[row] + (" (cleaned fossil)" if cmd == "addCleanStone" else "")] += n
        return out

    def dug(self, s, event, row):
        """What digging a spot gives: the item buried in it, and what its event adds."""
        given, boxes = gives(s, s.events[event][2]) if event is not None else (Counter(), [])
        item = self.rows.holds(row)[0]
        if item != placed_deposits.ROCK_BLOCK:
            given["addItem", item] += 1
        return self.named(given), boxes

    def event(self, s, name, always=True):
        found = [i for i, (ev, _, _) in enumerate(s.events) if s.names.get(ev) == name]
        if not found and not always:
            return None
        if len(found) != 1:
            raise ValueError(f"{len(found)} events {name}")
        return found[0]

    def checks(self, table):
        """[(location names, {item name: how many}, box numbers)] of every shuffled check."""
        wanted = [l for l in table["locations"] if l["shuffled"]]
        spots = {loc: (script, *spot) for script, here in spot_checks.area_spots().items() for loc, spot in here.items()}
        memo = {f"{stage} memo spot": (script, n) for script, (stage, n) in doneflags.memo_spots().items()}
        gift_places, out = {}, []
        for l in wanted:
            name, script = l["name"], l["source"].partition(":")[0]
            if l["kind"] == "monument":
                s = self.script(script)
                given, boxes = gives(s, s.events[self.event(s, "GetItemInfo")][2])
                out.append(([name], self.named(given), boxes))
            elif l["kind"] == "gift":
                gift_places.setdefault((script, l["source"].partition(": ")[2]), []).append(name)
            elif l["kind"] == "log book":
                s = self.script(placed_logbook.SCRIPT)
                given, boxes = gives(s, s.events[self.event(s, placed_logbook.event_name(script.split()[-1]))][2])
                out.append(([name], self.named(given), boxes))
            elif l["kind"] == "deposit":
                stage, spot = l["source"].partition(",")[0].split()
                rel = f"{placed_deposits.STG_DIR}/STAGE_{stage}.STG"
                objects = doneflags.stg_objects(rel)
                event = placed_deposits.deposit_events(self.script(stage.lower(), {}), objects, stage)[spot]
                stg = self.files.get(rel) or (GAME / rel).read_bytes()
                out.append(([name], *self.dug(self.script(stage.lower()), event, spot_row(stg, objects.index(spot)))))
            elif l["kind"] == "memo spot":
                script, n = memo[name]
                s = self.script(script)
                event = self.event(s, placed_memo_spots.EVENT_NAME, always=False)   # none: the dig gives it all
                for stg in placed_memo_spots.spot_stages(script):
                    out.append(([name], *self.dug(s, event, spot_row(self.files[stg], n))))
            else:
                script, n, places = spots[name]
                s = self.script(script)
                for stg, _, _ in places:
                    held = spot_row(self.files[stg], n) >> 8 & 0xFF      # its lower byte: what later digs give
                    out.append(([name], *self.dug(s, self.event(s, f"{spot_checks.EVENT_NAME}{n}"), held)))
        found, talks = {}, Counter((script, event) for script, _, _, event in self.gifts)
        for script, show, _, event in self.gifts:
            s = self.script(script)
            given, boxes = gives(s, s.events[show][2])
            if (script, event) in placed_gifts.KEEP:        # the script's own item, on top of the placed one
                old = self.script(script, self.before)
                own, own_boxes = gives(old, old.events[show][2])
                given = given - own     # the placed item can share the box of the script's own
                boxes = [b for b in boxes if b not in own_boxes or any(row == b for _, row in given)]
            if talks[script, event] > 1:            # each talk by itself, told apart by the item it gives in the unpatched script
                old = self.script(script, self.before)
                own = [self.names[row] for row in gives(old, old.events[show][2])[1]]
                names = [n for n in gift_places[script, event] if any(f" {item} (" in n for item in own)]
                out.append((names, self.named(given), boxes))
            else:
                found[script, event] = self.named(given), boxes
        for script in {script for script, _ in gift_places} & set(placed_gifts.CUBE_DIGS):
            s = self.script(script)
            given, boxes = gives(s, s.events[self.event(s, "placedCubeDug")][2])
            found[script, next(e for sc, e in gift_places if sc == script)] = self.named(given), boxes
        return out + [(gift_places[at], *found.get(at, (Counter(), []))) for at in gift_places if talks[at] < 2]

    def wanted(self, table, places):
        """({item name: how many}, texts of owner boxes, may a box open, must one) of what Archipelago placed at these checks."""
        placement = {c["location"]: c["placed"] for c in self.ap["checks"]}
        items, texts, copies, may, must = Counter(), set(), Counter(), False, False
        card = self.card(table, places)
        for item in (placement[p] for p in places):
            count, base = logic.split_count(item)
            if isinstance(item, ap_seed.TheirItem):
                if item.dialog is not None:
                    texts.add(item.box_text())
                    may = must = True
            elif card or not logic.is_lowest(item):
                may = True          # a fossil or food in a dig spot has none
                must |= card or base in table["progressive"] or not any(row in placed_deposits.BURIABLE for row, n in self.names.items() if n == base)
            if base in table["progressive"]:
                copies[base] += count
            else:
                items[base] += count
        for base, count in copies.items():
            items.update(self.names[row] for row in table["progressive"][base]["rows"][:count])
        return items, texts, may, must

    @staticmethod
    def card(table, places):
        """Whether every item at these checks has a box."""
        return any(logic.always_card(l) for l in table["locations"] if l["name"] in places)

    def problems(self):
        """Every check or door that is not what the seed's file says, as text lines (none = all right)."""
        logic_opts, _ = placed_items.fill_options(self.ap["options"])
        table = logic.build(None, logic_opts, self.ap["seed"], self.ap["doors"], closed_cave=self.ap.get("closed_cave", False))
        out, seen = [], set()
        texts = self.final.get(ap_item.STRINGS[0])
        for places, items, boxes in self.checks(table):
            seen.update(places)
            want, owners, may, must = self.wanted(table, places)
            shown = {owner_boxes.box_text(texts, b) for b in boxes if b > 0xFF}
            if boxes and not may or must and not boxes \
                    or not self.card(table, places) and any(logic.is_lowest(self.names[b]) for b in boxes if b <= 0xFF):
                out.append(f"{', '.join(places)}: item boxes {boxes} for {dict(want)}")
            if +items != +want or shown != owners:
                out.append(f"{', '.join(places)}: gives {dict(items)} {sorted(shown)}, not {dict(want)} {sorted(owners)}")
        if seen != {c["location"] for c in self.ap["checks"]}:
            out.append("not every check of the file is in the build")
        stages = exits.all_stages()
        for (area, n), behind in (self.ap["doors"] or {}).items():
            rel, raw = need_message.stage_file(area)
            raw = self.final.get(rel, raw)
            at, = struct.unpack_from(">I", raw, 8 * need_message.EXITS + 4)
            to = stages[struct.unpack_from(">I", raw, at + n * need_message.EXIT_SIZE + 8)[0]].name
            if to != behind:
                out.append(f"door {area} {n} leads to {to}, not {behind}")
        return out + self.lock_problems() + self.sparkle_problems(table)

    def sparkle_problems(self, table):
        """Every deposit and random dig spot that doesn't sparkle as its item's tier in the seed file says."""
        look = {None: 1}
        if self.ap["options"]["sparkle_hint"]:
            red = placed_memo_spots.mark_word(memo_sparkle.EFFECT)
            look = {"needed": red, "trap": red, "useful": placed_memo_spots.mark_word(memo_sparkle.USEFUL)}
        kinds = {l["name"] for l in table["locations"] if l["kind"] in ("deposit", *spot_checks.KINDS)}
        want = {c["location"]: look.get(c["tier"], 1) for c in self.ap["checks"] if c["location"] in kinds and c["tier"]}
        out = []
        for rel in (f for f in self.final if f.endswith(".STG")):
            data, region = self.final[rel], logic.region_of(Path(rel).stem.removeprefix("STAGE_"))
            (count, o2), (_, o3) = (struct.unpack_from(">II", data, i) for i in (16, 24))
            words = {data[at:at + 4]: struct.unpack_from(">I", data, at + 16)[0] for at in range(o2, o2 + 56 * count, 56)}
            for n, name, _, _ in spot_checks.stg_spots(data):
                word = words[data[o3 + 28 * n + 4:o3 + 28 * n + 8]]
                for loc in {f"{region} deposit {name}", f"{region} {name}"} & set(want):
                    if word != want[loc]:
                        out.append(f"{loc} in {rel} has the sparkle word {word:X}, not {want[loc]:X}")
        return out

    def lock_problems(self):
        """Every exit whose need for a Shard or a pass is not what the seed's options say."""
        wanted = set()
        if self.ap["options"]["story_exit_items"]:
            wanted |= {(g.script, g.exit, g.item) for g in story_exits.GATES}
        if self.ap["options"]["zone_blockers"]:
            wanted |= {(script, n, item_doors.KEYS[key][0]) for _, _, n, script, key, _, _ in item_doors.BLOCKS}
            pushes = {(script, item_doors.KEYS[key][0]) for _, _, _, script, key, _, _ in item_doors.BLOCKS}
        else:
            pushes = set()
        if self.ap["options"]["area_locks"]:
            wanted.add((area_locks.CAVE.script, area_locks.CAVE.exit, area_locks.CAVE.item))
            pushes.add((area_locks.VILLAGE_SCRIPT, item_doors.AREA_PASSES["Bridge Pass"][0]))     # its exit is never closed
        out = []
        areas = {g.script for g in story_exits.GATES} | {b[3] for b in item_doors.BLOCKS} | {area_locks.CAVE.script, area_locks.VILLAGE_SCRIPT}
        for script in sorted(areas):
            opened, shut = item_exits(self.script(script, self.final))
            back = {row for n, row in shut if n == -1}
            shut = {(n, row) for n, row in shut if n != -1}
            if back != {row for s, row in pushes if s == script}:
                out.append(f"{script} pushes back without items {sorted(back)}, not what the seed's options ask for")
            for what, have in (("opens with", opened), ("is shut without", shut)):
                for n, row in have ^ {(n, row) for s, n, row in wanted if s == script}:
                    out.append(f"{script} exit {n} {what} item {row}, which is not in the seed's options"
                               if (n, row) in have else f"{script} exit {n}: nothing {what} item {row}, the seed's options ask for it")
        return out


if __name__ == "__main__":
    print(__doc__)
