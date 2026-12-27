"""Doors that need an item, the part without the game: which doors, which items, and their logic (library).

What it does:
  Shard gates (option story_exit_items): SHARD_GATES, gate_rule() and milestone_needs() say which story
  exits and story steps need a planet's Shard. Side doors (option zone_blockers): BLOCKS, KEYS and
  apply_logic() put the two passes into the item pool and their rules on everything behind the doors.
  Locked areas (option area_locks): AREA_PASSES, AREA_DOORS, area_rule(), area_needs() and apply_areas() do the
  same for the Dawn Bridge and Master's Cave, which the story crosses.
  settle() switches a door option (or key_items_important, or one of NEW_ITEMS) off where it can't work, and says why. The build's part (scripts, zones,
  Jeena's lines) is in story_exits.py, zone_blockers.py and area_locks.py, which describe the options themselves.

How to use:
  from randomizer import item_doors
  item_doors.settle(options)      (options with what can't work switched off, {option: why})

Notes:
  apworld.py copies this file into the Archipelago world, so it may only import Python's own modules at
  the top, and must also run on Archipelago's Python (3.11 or newer). Doc: docs/archipelago/archipelago-locked-doors.md.
"""

# ---- what fits together ----

# Options that add items which need room in the pool: {option: how many}, in the order they get it (the
# slots before the card-code items). Each item takes an empty slot, a common mineral or a Lost Memo (logic_table.room).
# Any one kind of ROOMY has room for all of them; without those only the log book checks are empty slots, one each.
NEW_ITEMS = {"battle_slots": 4, "search_slots": 2, "card_code_items": 14}
ROOMY = ("gifts", "deposits", "fossil_spots", "mineral_spots")


def logbook_needed(name, opts):
    """How many log book checks an option of NEW_ITEMS needs when every kind of ROOMY is off: its own items and those of
    the options before it that are on and have room themselves (opts["logbook_checks"], a number)."""
    taken = 0
    for n, count in NEW_ITEMS.items():
        if n == name:
            return taken + count
        if opts.get(n) and taken + count <= opts.get("logbook_checks", 0):
            taken += count


def settle(opts):
    """(the options with the door options that can't work switched off, {option: why}). opts: at least the kinds of checks.
    Of the two key item options key_items_important wins, and the other goes off without a word. Where it can't work, key
    items can be at any check: with both off, too few places would be left for them."""
    from . import warp_layout           # ".": the same folder, also inside the Archipelago world
    out, moved = warp_layout.settle(opts)
    why = {name: warp_layout.why_off(name) for name in moved}

    def drop(name, reason):
        if out.get(name):
            out[name], why[name] = False, reason
    if not out["gifts"]:                # the Shards stay at their own gifts, behind their own gates
        drop("story_exit_items", "it needs gifts as checks: without them each Shard stays behind its own gate")
    if not out["deposits"]:             # a pass takes the place of a single mineral, which only the deposits have to spare
        drop("zone_blockers", "it needs deposits as checks: only they have minerals to spare for the passes")
    room = any(out[k] for k in ("deposits", "fossil_spots", "mineral_spots"))       # for the two passes
    if not (out["gifts"] and room):     # without gifts too few checks before the bridge (none to a few) can hold the Bridge Pass
        drop("area_locks", "it needs gifts as checks, and deposits or random dig spots")
    if not out["gifts"] and out.get("key_items_important"):     # every Stone Marker needs the Cosmokey, so only a gift can hold what comes before it
        out["key_items_anywhere"] = True
        drop("key_items_important", "it needs gifts as checks: a Stone Marker opens only with the Cosmokey, so the first key items need a gift. Key items can be at any check instead")
    if not any(out[k] for k in ROOMY):
        for name, count in NEW_ITEMS.items():
            if out.get("logbook_checks", 0) < (needed := logbook_needed(name, out)):
                drop(name, f"there is no room for its {count} items: turn on gifts, deposits or random dig spots as checks, "
                           f"or at least {needed} log book checks")
    if out.get("key_items_important"):
        out["key_items_anywhere"] = False
    return out, why


# ---- story_exit_items: five story exits need a Shard ----

SHARDS = {162: "Doldogo Shard", 163: "Kogoeria Shard", 164: "Menahat Shard",
          165: "Slayso Shard", 166: "Bahmud Shard"}
# (area, exit number, the story step that opens it (logic_table.GATES), ItemTable row of the Shard)
SHARD_GATES = [("DOL_TAIZYU", 2, "2.3.0", 162), ("DOL_TAIZYU", 4, "2.5.4", 163), ("KOG_KUREBASU", 1, "3.3.3", 164),
               ("KOG_ISEKIMAE", 1, "3.8.0", 165), ("BAH_KAZAN_A", 1, "6.1.3", 166)]


def gate_rule(stage, exit_n):
    """The extra item an exit needs, or None."""
    return next((SHARDS[item] for area, n, _step, item in SHARD_GATES if (area, n) == (stage, exit_n)), None)


def milestone_needs(ordered, step):
    """{milestone: [Shard names]}: the first story milestone after each gate's step needs its
    Shard too, since the story crosses the gate to get there (the chain carries it onward).
    ordered: the milestone steps in order; step: logic.step (text -> comparable)."""
    out = {}
    for _area, _n, at, item in SHARD_GATES:
        after = next(m for m in ordered if step(m) > step(at))
        out.setdefault(after, []).append(SHARDS[item])
    return out


# ---- zone_blockers: four side doors need a pass ----

# key item: (ItemTable row, name string id). Rows 153-154 (TOOL_COSMOBILE_EXTEND_1/2) are never
# given or checked, and already have Key Items menu slots 2 and 3 (ItemTable +68).
KEYS = {"Doldogo Pass": (153, 471), "Village Pass": (154, 472)}

# (place, stage versions, exit n, script, key item, shut after chapter, talk number)
BLOCKS = [
    ("Glow Moss Cave", ("DOL_NUMA",), 1, "dol_numa", "Doldogo Pass", 2, 1262),
    ("the chief's house", ("DOL_TYAKURIKU", "DOL_TYAKURIKU2"), 2, "dol_tyakuriku", "Doldogo Pass", 2, 1265),
    ("the tavern", ("WII_MURA", "WII_MURAKOWARE", "WII_MURAEND"), 4, "wii_mura", "Village Pass", 1, 1271),
    ("Kamtoga's house", ("KOG_TYAKURIKU",), 2, "kog_tyakuriku", "Village Pass", 3, 1272),
]


def add_passes(logic, names):
    """Put new key items into the pool, each in an empty slot, else in place of the commonest filler mineral. The
    unchanged game has none of their doors, so its playthrough starts with them."""
    from .logic_table import MAKE_ROOM
    pool = logic["pool"]
    for name in names:
        room = None if None in pool else max(MAKE_ROOM, key=pool.count)
        if room not in pool:
            raise ValueError(f"no room in the item pool for the {name} (turn some checks back on)")
        pool[pool.index(room)] = name
    logic["vanilla_start"] = [*logic.get("vanilla_start", ()), *names]


def apply_logic(logic):
    """The two passes join the pool (each in an empty slot, else in place of the commonest filler
    mineral, as the card-code items do); every location and non-story event behind a door needs
    its pass. Story steps are left alone: the story is there before the door shuts. The unchanged
    game has no doors, so its playthrough (logic.spheres) starts with both passes."""
    add_passes(logic, KEYS)
    behind = behind_regions(logic["entrances"])
    for x in logic["locations"] + [ev for ev in logic["events"] if not ev["item"].startswith("Story ")]:
        if x["region"] in behind:
            need = behind[x["region"]]
            x["rule"] = need if x["rule"] is None else ("all", x["rule"], need)


def behind_regions(entrances):
    """{region: key item} for every region you can only reach through a blocked door."""
    doors = {(stage, b[2]): b[4] for b in BLOCKS for stage in b[1]}
    blocked = {}
    for e in entrances:
        head = e["source"].split(" ")
        if len(head) > 2 and head[1] == "exit" and (head[0], int(head[2])) in doors:
            blocked[e["name"]] = doors[(head[0], int(head[2]))]
    out = {}
    for name, key in blocked.items():
        start = next(e for e in entrances if e["name"] == name)["to"]
        # flood from the start of the game with every blocked door left out (rules ignored);
        # what the door's far side reaches beyond that is behind the door
        reach, todo = set(), ["Menu"]
        while todo:
            r = todo.pop()
            if r in reach:
                continue
            reach.add(r)
            todo += [e["to"] for e in entrances if e["from"] == r and e["name"] not in blocked]
        far, todo = set(), [start]
        while todo:
            r = todo.pop()
            if r in far or r in reach:
                continue
            far.add(r)
            todo += [e["to"] for e in entrances if e["from"] == r]
        for r in far:
            out[r] = key
    return out


# ---- area_locks: the Dawn Bridge and Master's Cave need a pass ----

# key item: (ItemTable row, Key Items menu picture = ToolTable row). Rows 55-56 are cut condiments the game never gives.
EARLY_PASS = "Bridge Pass"              # only about 8 checks come before it: the Archipelago world puts it in one of them
AREA_PASSES = {"Bridge Pass": (55, 3), "Cave Pass": (56, 2)}
# (pass, stage versions, exit n, the story step where the story first needs the way)
AREA_DOORS = [("Bridge Pass", ("WII_MURA", "WII_MURAKOWARE", "WII_MURAEND"), 2, "1.5.0"),
              ("Cave Pass", ("WII_HUZITYAKU",), 1, "1.8.0")]


def area_rule(stage, exit_n):
    """The pass an exit needs, or None."""
    return next((name for name, stages, n, _step in AREA_DOORS if stage in stages and n == exit_n), None)


def area_needs(ordered, step):
    """{milestone: [pass names]}: the first story milestone after each lock's step needs its pass (as milestone_needs)."""
    out = {}
    for name, _stages, _n, at in AREA_DOORS:
        after = next(m for m in ordered if step(m) > step(at))
        out.setdefault(after, []).append(name)
    return out


def apply_areas(logic):
    """The two passes join the pool; their rules are already on the exits and the story steps."""
    add_passes(logic, AREA_PASSES)
