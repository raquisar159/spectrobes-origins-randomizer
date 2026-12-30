"""Warp shuffle: the load zones between areas lead to other areas, with every seed still beatable.

What it does:
  Build option warp_shuffle: "off" (default), "within_planet" (doors trade areas on their own planet)
  or "across_planets" (an area can also lie behind a door of another planet).
  36 doors on the way from each landing area into its planet (DOORS) trade the areas behind them.
  Each area is entered at its usual front entrance, and its way back leads to the door you came
  through. Then:
    - layout() draws the doors for a seed: many random trades from the unchanged game, keeping only
      those where every story scene (SCENES) can still be reached when the story needs it;
    - the areas' stage lists get the new destinations (both directions);
    - doors that the story opens one after another (EARLY) are open from the start, so other
      areas fit behind them; the other story doors stay as in the game;
    - an area's own story step travels with it (ENTER): the door that leads there stays shut until
      the step at which the game first lets you in, and your partner says so (need_message.py), as at
      three walls (WALLS, ICE_CAVE) and, with early entry, three puzzles (PUZZLES). So no area is ever entered earlier than in the unchanged game;
    - unless early_entry_one_chapter or early_entry_no_limit is on: then only a door's own step counts
      (and two areas', KEEP_STEP), so many more doors change. What would break the story on an early visit is
      held back (INNER, GUARDS), and logic counts some checks later (READY).

How to run (from the project folder):
  python tools/randomizer/randomize.py --warp-shuffle within_planet     a build with it
  python tools/randomizer/warp_shuffle.py [SEED] [one_chapter|no_limit]  prints a seed's doors, both modes
  python tools/randomizer/warp_shuffle.py --measure                     how much changes, over 20 seeds

Notes:
  Not together with story_exit_items, zone_blockers or area_locks (their doors and lines are tied to
  the usual areas): settle() turns those off. Own random numbers: nothing else in a seed changes.
  The doors, their story steps, layout() and the logic: warp_layout.py, shared with the Archipelago
  world. Doc: docs/randomizer/warp-shuffle.md (also: what isn't shuffled and why).

Details:
  "Ice Cavern, upper level" (UPPER) is KOG_DOUKUTU entered from KOG_KUREBASU after step 3.3.3: its lower
  level, entered from the snowfield, has no way up to exit 3. Both are one region in the logic.
  Desert ruin doors: opening one = its gimmick n to 181 and the lift cover 16+n to 6, as men_sabaku
  does. Never in the section of that door's own puzzle (OWN_PUZZLE): 181 there means "solved" and
  moves the story on (gmk_men_sabaku, IsekiAGimmickEnd).
  The game's own talks that turn the player back at a door rest while it leads elsewhere (TURN_BACK), and an
  early look at the Awakening Pool doesn't skip Mt. Awakening (POOL_IF).
  A step that the story takes when you walk through a door (TRIGGERS, atExit in the scripts) still
  comes from that door, wherever it leads; so nothing behind it may wait for a later step.
"""
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer import names, need_message
from randomizer.gamedata import OUT_FILES
from randomizer.warp_layout import (BY_ITEM, CONFLICTS, DOORS, EARLY_OPTIONS, ENTER, INNER, MODES, OPENS, OWN_PUZZLE,
                                    PUZZLE, SCENE_STEPS, TRIGGERS, UPPER, VANILLA, _source, changed, early_entry, first_steps,
                                    layout, own_step, problems, settle, shut_until, step, step_text, why_off)

MESSAGE_NAME = "warpNotYet"     # our events' names in the scripts
ROOTS_NAME = "warpRoots"
SHUT_NAME = "warpShut"
LIVE_NAME = "warpOpen"
WALL_NAME = "warpWall"

# Doors the story opens in the game, open from the start here: what opening them takes besides
# openExit(n), as (gimmick, state) (the same states their area's script sets).
EARLY = {
    ("DOL_TAIZYU", 1): (),
    ("DOL_TAIZYU", 2): ((2, 36), (6, 36)),
    ("DOL_TAIZYU", 3): ((2, 36), (6, 36), (3, 36), (7, 36)),    # exit 2's roots stand on the way too
    ("DOL_TAIZYU", 4): ((0, 36), (5, 36), (4, 36), (8, 36)),
    ("KOG_TYAKURIKU", 1): ((0, 36),),
    ("KOG_ISEKIMAE", 1): ((0, 19),),
    ("BAH_TYAKURIKU", 1): ((0, 19),),
    ("BAH_KAZAN_A", 1): (),
    **{("MEN_SABAKU", n): ((n, 181), (16 + n, 6)) for n in range(1, 7)},
}
# the game shuts this one again for sections 3.4 and 3.5, when the story may now need what is behind it
RECLOSED = ("KOG_TYAKURIKU", 1)
# Tree of Life: the roots at these doors stop the player before the exit's sign box, so the line is also
# said in front of them while they are shut: (.HIT file, event zone no script uses, its box, the roots'
# middle, facing, half width, depth), as in need_message.put_box; story_exits.py has the same two.
ROOTS_LINE = {
    ("DOL_TAIZYU", 2): ("02Doldogo/STG2_03_TAIJYU.HIT", 2, "EV_03", (415, 5, -18), 300, 28, 28),   # GM_WALL_01
    ("DOL_TAIZYU", 4): ("02Doldogo/STG2_03_TAIJYU.HIT", 3, "EV_04", (44, 0, -87), 0, 45, 45),      # GM_WALL_03
}
# Inferno Heights: the story opens the door itself (6.0.6), but the area now behind it may have to wait
# longer; an open door would lead into a black dead end. So it is shut again until
# then: (gimmick, shut, opening, open), the first step after the scene that opens it, and the exit's sign
# box, reshaped to reach in front of the shut door (GM_WALL_01): put_box's file, box, floor, facing, half
# width and depth.
SHUT_AGAIN = {
    ("BAH_TYAKURIKU", 1): ((0, 17, 18, 19), "6.1.0",
                           ("06Barmudo/STG6_01_TYAKURIKU6.HIT", "AREA_02_NAME", (1925, 207, -308), 0, 40, 45)),
}
# Walls inside an area that the story takes away later, where nothing tells a player who comes sooner: the partner says
# the same line there. area: (said until this step, the game's own event zone in front of the wall). It stops where the
# story's own scenes at that spot begin, which is before the way opens: they tell the player what to do.
WALLS = {
    "DOL_NUMA": ("2.4.1", 0),       # Thunder Crag: the gap, until a stone falls into it (2.4.5); talk 679 in zone 0 at 2.4.2
    "KOG_SIREN_B": ("3.6.3", 0),    # Aurora Pass: the rock, until it is dug away (3.6.5); scene 139 in zone 0 at 3.6.3
}
# Glacier Valley: the ice cave, the one door in FIXED (never shuffled, so patch_door never sees it), shut by the game itself
# until this step. An unseen wall stops the player before the exit's sign box, so that is reshaped as in story_exits.py.
ICE_CAVE = ("KOG_KUREBASU", 1), "3.3.3", ("03Kogoeria/STG3_05_KUREBASU.HIT", "AREA_02_NAME", (569, 160, -138), 247, 28, 40)
# Tree of Life: two story talks start only in a box by exit 2's roots, on the way to the next area in the
# unchanged game. With the shuffle that area's door can be elsewhere, so they start anywhere in the area:
# {event: story step} of this script.
TALKS_ANYWHERE = "SCRIPT/dol_taizyu_group_talk", {"putTalk03": "2.3.0", "putTalk04": "2.4.0"}

# Doors where the game's own "don't go in there" talk turns the player back while the story is elsewhere. With another area
# behind the door the story can need just that way (Glacier Valley behind Kamtoga's house door at 3.3.0: stuck
# for good), so the talk's event then never runs: door -> (script, event). The desert's keeps him from its camp gate in 4.16.
TURN_BACK = {
    ("KOG_TYAKURIKU", 2): ("kog_tyakuriku_group_talk", "DoNotEnterKamtogaHouse"),
    ("MEN_SABAKU", 7): ("men_sabaku_group_talk", "DoNotEnterCamp"),
}
# Awakening Pool: each load in section 7.2 ends that section, so a player who came by another door skipped all of Mt. Awakening.
# Mt. Awakening's last talk ends it too, so the pool's own "if" now waits for a step that talk has passed.
POOL_IF = "wii_kyokugen", ("section==", 0, 7, 2), ("story>=", 7, 2, 6)

# ---- early entry only ----
# Puzzles that don't react before their step: the same line, in a zone like those of WALLS. It stops where the puzzle starts.
PUZZLES = {
    "DOL_ISEKI": ("2.6.0", 8),      # Green Ruins B1: the first child tunnel, held back by GUARDS; without early entry it works sooner
    "BAH_KAZAN_B": ("6.2.0", 2),    # Fire Ruins B1: the shut door with the green switch; the story speaks there from 6.2.0
    "BAH_KAZAN_D": ("6.4.0", 4),    # Fire Ruins B3: the shut door; the story speaks there from 6.4.0
}
# doors without an own step in the way (no wall, no closeExit) while the story is before their chapter: the game never
# lets the player in there so early
OPEN_BEFORE = {("MEN_MURA", 1), ("MEN_SABAKU", 7), ("BAH_KAZAN_C", 1)}
# Events that move the story on without looking where it stands, so an early visit would skip story or leave a puzzle
# solved that a later step waits for: script -> [(event, the condition it must have, story line 0 at which it counts)].
GUARDS = {
    # Great Desert: the Shard Pedestal's room opening (4.15.12), the Krawl vortex vanishing (8.9.4)
    "men_sabaku_group_talk": [("talkedKakeraRoomOpen", ("gimmickChangedTo", 7, 180), ("section==", 4, 15))],
    "men_sabaku": [("vanishAnotherWorld", ("gimmickChangedTo", 27, 182), ("section==", 8, 9))],
    # the ruins' rooftop switches: each ends its ruin's section
    **{f"gmk_men_iseki_{x}_top": [("run_switch", ("playerInteracting", 0), ("section==", 4, n)),
                                  ("runSwitchEnd", ("gimmickChangedTo", 0, 9), ("section==", 4, n))]
       for x, n in zip("abcdef", (3, 5, 7, 9, 11, 13))},
    # Green Ruins B1: the first step of its puzzle (story line 2), which steps 2.6.7-2.6.10 watch
    "gmk_dol_iseki": [("go_ChildWay01", ("story==", 2, 0, 0, 0), ("story>=", 2, 6, 0))],
}
# Ice Ruins B2: the same for its puzzle (story line 4), whose first step is an "if" inside an event
GUARDED_IF = "gmk_kog_iseki_b", ("story==", 4, 0, 0, 0), ("story>=", 3, 10, 0)
# Desert Ruins 4: the four stair blocks that the colour wheels move. At each load the game raises them (state 9) and the event lowers two,
# but no longer once the room is solved (its story line 8 at 1.0.0). After an early visit all four would then be down when the story leads
# here, and one turn of each wheel, the usual solution, only builds half the stairs. So both also happen in the solved room:
# (script, line 8 when solved, {(block, raised)}, the event, line 8 from which it now runs).
STAIRS = ("gmk_men_iseki_d", ("story>=", 8, 1, 0, 0), {(block, 9) for block in (13, 14, 15, 16)},
          "move_4_int", ("story>=", 8, 0, 1, 0))
# ---- load zones ----

def exit_changes(warps):
    """{(area, exit n): (new area number, its entrance index)}, both directions, for every door that
    leads somewhere else than in the game. Read from the unchanged game's stage lists."""
    from research import exits
    stages = {s.name: s for s in exits.all_stages().values()}
    numbers = {s.name: n for n, s in exits.all_stages().items()}
    front, back, returns = {}, {}, {}
    for (parent, n), child in VANILLA.items():
        number, entrance = stages[parent].exits[n][:2]
        if number != numbers[child]:
            raise ValueError(f"{parent} exit {n} doesn't lead to {child} in this game")
        front[child] = (number, entrance)
        back[child] = [i for i, e in enumerate(stages[child].exits) if e[0] == numbers[parent]]
        returns[(parent, n)] = {stages[child].exits[i][:2] for i in back[child]}
        if len(returns[(parent, n)]) != 1:
            raise ValueError(f"{child}: expected one way back to {parent}")
    out = {}
    for door, child in warps.items():
        if child != VANILLA[door]:
            out[door] = front[child]
            for i in back[child]:
                out[(child, i)] = next(iter(returns[door]))
    return out


def set_exit(raw, n, number, entrance):
    """A stage list (bytes) with exit record n leading to this area number and entrance."""
    count, at = struct.unpack(">II", raw[8 * need_message.EXITS:8 * need_message.EXITS + 8])
    if not 0 <= n < count:
        raise ValueError(f"stage list has no exit {n}")
    at += n * need_message.EXIT_SIZE + 8        # u32 id, u32 n, then u32 area, u32 entrance
    return raw[:at] + struct.pack(">II", number, entrance) + raw[at + 8:]


# ---- scripts: early doors, doors shut until the area's step ----

def door_patches(warps, early=None):
    """{door: the step (text) it waits for, or None = open from the start}: the doors whose area script
    needs a change. The others work as in the game."""
    entry = first_steps(warps, early=early)
    out = {}
    for door, area in warps.items():
        if area == VANILLA[door] and door != RECLOSED and not early:
            continue            # the game's own script opens it at the right step
        # the Riding Spectrobe can turn up long before its story step, so its door never counts as shut
        need, here = shut_until(door, area, early), entry[_source(door)]
        if door in BY_ITEM:
            if own_step(area, early) > here:
                out[door] = step_text(own_step(area, early))
            continue
        if door in EARLY or need > max(OPENS[door], here) or early and door in OPEN_BEFORE and need > here:
            out[door] = step_text(need) if need > here else None
    return out


def inner_patches(warps, early):
    """{exit into an area that doesn't move: the step (text) it waits for}: INNER, where the player can now come
    earlier than that."""
    entry = first_steps(warps, early=early)
    return {exit_: s for exit_, (_, s) in INNER.items() if early and entry[exit_[0]] < step(s)}


def guard_event(s, name, cond, needs):
    """The events `name` of the parsed script s that ask for cond also ask where the story (line 0) stands."""
    wanted, count = s.add_cond(*cond), 0
    asks = lambda c: s.conds[c] == s.conds[wanted] or _cond(s, c) in ("and", "or") and any(map(asks, s.conds[c][1]))
    late_enough = s.add_cond(needs[0], 0, *needs[1:])
    for i, (ev, ask, block) in enumerate(s.events):
        if s.names[ev] == name and asks(ask):
            s.events[i] = (ev, s.add_cond("and", ask, late_enough), block)
            count += 1
    return count


def guard_if(s, cond, needs):
    """Every "if cond" of the parsed script s also asks where the story (line 0) stands; returns how many."""
    wanted = s.conds[s.add_cond(*cond)]
    both, count = None, 0
    for i, (op, args) in enumerate(s.cmds):
        if op == _op("if") and s.conds[args[0]] == wanted:
            both = s.add_cond("and", args[0], s.add_cond(needs[0], 0, *needs[1:])) if both is None else both
            s.cmds[i] = (op, [both, *args[1:]])
            count += 1
    return count


def _cond(s, c):
    from research.script_ops import CONDITIONS
    return CONDITIONS[s.conds[c][0]][0]


def always_run(s, cond, wanted):
    """The setGimmickState commands `wanted` {(gimmick, state)} under "if not cond" of the parsed script s's event initialize now run
    without the "if", right after it; returns how many."""
    solved = s.conds[s.add_cond(*cond)]
    unless = lambda c: _cond(s, c) == "not" and s.conds[s.conds[c][1][0]] == solved
    start = next(block for ev, _, block in s.events if s.names[ev] == "initialize")
    for at, c in enumerate(s.blocks[start]):
        op, args = s.cmds[c]
        if op == _op("if") and unless(args[0]):
            inside = s.blocks[args[1]]
            moved = [i for i in inside if s.cmds[i][0] == _op("setGimmickState") and tuple(s.cmds[i][1]) in wanted]
            s.blocks[args[1]] = [i for i in inside if i not in moved]
            s.blocks[start][at + 1:at + 1] = moved
            return len(moved)
    return 0


def restart_stairs(s):
    """STAIRS: the blocks of the parsed script s start the same way in the solved room as before it."""
    _, solved, blocks, name, since = STAIRS
    raised, lowers = always_run(s, solved, blocks), [i for i, (ev, _, _) in enumerate(s.events) if s.names[ev] == name]
    if raised != len(blocks) or len(lowers) != 1:
        raise SystemExit(f"{STAIRS[0]}: the stair blocks aren't where expected")
    ev, _, block = s.events[lowers[0]]
    s.events[lowers[0]] = (ev, s.add_cond(*since), block)


def hold_story(load):
    """Early entry: GUARDS, GUARDED_IF and STAIRS in place; returns {file: parsed script}. load(file) gives a script."""
    out = {}
    for script, events in GUARDS.items():
        s = out[f"SCRIPT/{script}"] = load(f"SCRIPT/{script}")
        for name, cond, needs in events:
            if (found := guard_event(s, name, cond, needs)) < 1:
                raise SystemExit(f"{script}: no event {name} with {cond}")
    script, cond, needs = GUARDED_IF
    s = out[f"SCRIPT/{script}"] = load(f"SCRIPT/{script}")
    if guard_if(s, cond, needs) != 1:
        raise SystemExit(f"{script}: expected one 'if {cond}'")
    s = out[f"SCRIPT/{STAIRS[0]}"] = load(f"SCRIPT/{STAIRS[0]}")
    restart_stairs(s)
    return out


def let_through(load, warps):
    """TURN_BACK (at the doors that lead elsewhere) and POOL_IF in place; returns {file: parsed script}."""
    out = {}
    for door, (script, name) in TURN_BACK.items():
        if warps[door] == VANILLA[door]:
            continue
        s = out[f"SCRIPT/{script}"] = load(f"SCRIPT/{script}")
        never = s.add_cond("story==", 0, 99, 99, 99)        # as the game's own scripts write it
        found = [i for i, (ev, _, _) in enumerate(s.events) if s.names[ev] == name]
        if len(found) != 1:
            raise SystemExit(f"{script}: {len(found)} events named {name}, expected 1")
        ev, _, block = s.events[found[0]]
        s.events[found[0]] = (ev, never, block)
    script, cond, needs = POOL_IF
    s = out[f"SCRIPT/{script}"] = load(f"SCRIPT/{script}")
    if guard_if(s, cond, needs) != 1:
        raise SystemExit(f"{script}: expected one 'if {cond}'")
    return out


def area_scripts(stage):
    """The script files of an area (its own, its talks, its gimmicks): ["SCRIPT/<name>", ...]."""
    name = stage.lower()
    from research.script_ops import script_names
    return [f"SCRIPT/{n}" for n in script_names() if n in (name, f"gmk_{name}") or n.startswith(f"{name}_")]


def wrap_open_exit(s, n, since):
    """Every openExit(n) of the parsed script s now waits for the step (text); returns how many did."""
    wanted = [c for c, (op, args) in enumerate((c[0], tuple(c[1])) for c in s.cmds)
              if op == _op("openExit") and args == (n,)]
    count = 0
    if not wanted:
        return 0
    late_enough = s.add_cond("story>=", 0, *step(since))
    for block in list(s.blocks):
        for at, c in enumerate(block):
            if c in wanted:
                s.blocks.append([c])
                block[at] = s.add_cmd("if", late_enough, len(s.blocks) - 1, -1)
                count += 1
    return count


def _op(name):
    from research.script_ops import COMMANDS
    return next(op for op, (n, _, _) in COMMANDS.items() if n == name)


def patch_door(s, stg, door, since):
    """One door in its area's parsed script s: initialize ends with "open it, or shut it"; an event opens
    it when its step comes while the player is in the area; another says why it is shut.
    Returns the stage list (with the message's two zones if there is one)."""
    _, n = door
    init = next(i for i, name in s.names.items() if name == "initialize")
    init_block = next(block for ev, _, block in s.events if ev == init)
    open_now = s.add_cond("story>=", 0, *step(since)) if since else None
    if door in OWN_PUZZLE:
        other_section = s.add_cond("not", s.add_cond("section==", 0, *step(OWN_PUZZLE[door])))
        open_now = other_section if open_now is None else s.add_cond("and", open_now, other_section)
    gimmicks = EARLY.get(door, ())
    opening = [s.add_cmd("openExit", n)] + [s.add_cmd("setGimmickState", g, state) for g, state in gimmicks]
    if open_now is None:
        s.blocks[init_block] += opening
        return stg
    # the live event: gimmicks only if they aren't open yet (a ruin's own puzzle has just set them)
    live = [s.add_cmd("openExit", n)]
    again, after, sign = SHUT_AGAIN.get(door, (None, None, None)) if since else (None, None, None)
    for g, state in gimmicks:
        s.blocks.append([s.add_cmd("setGimmickState", g, again[2] if again else state)])
        shut = s.add_cond("not", s.add_cond("gimmickState==", g, state))
        live.append(s.add_cmd("if", shut, len(s.blocks) - 1, -1))
    loaded = s.add_cond("not", s.add_cond("eventEnabled", init))
    s.add_event(f"{LIVE_NAME}{n}", s.add_cond("and", open_now, loaded), live)
    live_event = s.events[-1][0]
    s.blocks.append(opening + [s.add_cmd("disableEvent", live_event)])
    shutting = [s.add_cmd("setGimmickState", *again[:2])] if again else []
    s.blocks.append([s.add_cmd("closeExit", n)] + shutting)
    s.blocks[init_block].append(s.add_cmd("if", open_now, len(s.blocks) - 2, len(s.blocks) - 1))
    if again:                   # the scene that opens it ends while the player is here
        early = s.add_cond("and", s.add_cond("story>=", 0, *step(after)), s.add_cond("story<", 0, *step(since)))
        s.add_event(f"{SHUT_NAME}{n}", s.add_cond("and", early, s.add_cond("gimmickState==", again[0], again[3])),
                    shutting)
        need_message.put_box(*sign, behind=75)
    if since:
        front, own = need_message.exit_boxes(stg, n)
        stg, zone = need_message.add_zone(stg, front)
        stg, around = need_message.add_zone(stg, own)
        need_message.add_line(s, f"{MESSAGE_NAME}{n}", zone, around, s.add_cond("story<", 0, *step(since)),
                              need_message.STORY_TALK)
        if door in ROOTS_LINE:
            hit, zone, *box = ROOTS_LINE[door]
            need_message.put_box(hit, *box)
            gone = s.add_cond("gimmickState==", *gimmicks[0])
            waiting = s.add_cond("and", s.add_cond("story<", 0, *step(since)), s.add_cond("not", gone))
            need_message.add_line(s, f"{ROOTS_NAME}{n}", zone, None, waiting, need_message.STORY_TALK)
    return stg


def wall_lines(warps, early=None):
    """{area: the step (text) until which the partner says that the way is shut}: WALLS and ICE_CAVE, where the
    player can come sooner than that."""
    entry = first_steps(warps, early=early)
    until = {area: s for area, (s, _) in (WALLS | (PUZZLES if early else {})).items()} | {ICE_CAVE[0][0]: ICE_CAVE[1]}
    return {area: s for area, s in until.items() if entry[area] < step(s)}


def add_wall_line(s, stg, area, until):
    """The line of wall_lines() in the area's parsed script s; returns the stage list (the ice cave's has two more zones)."""
    if area in WALLS | PUZZLES:
        zone, around, name = (WALLS | PUZZLES)[area][1], None, WALL_NAME
    else:
        (_, n), _, sign = ICE_CAVE
        need_message.put_box(*sign, behind=75)          # the sign box keeps its far end, so the name sign still shows
        front, own = need_message.exit_boxes(stg, n)
        stg, zone = need_message.add_zone(stg, front)
        stg, around = need_message.add_zone(stg, own)
        name = f"{MESSAGE_NAME}{n}"
    need_message.add_line(s, name, zone, around, s.add_cond("story<", 0, *step(until)), need_message.STORY_TALK)
    return stg


def talk_anywhere(s, name, at_step):
    """The story talk `name` of the parsed script s starts as soon as the player is in the area at that
    step, on foot and not in a fight, where he stands (the original first moves him to the roots)."""
    from research.script_ops import COMMANDS
    ready = s.add_cond("story==", 0, *step(at_step))
    for busy in ("inBattle", "playerRiding"):
        ready = s.add_cond("and", ready, s.add_cond("not", s.add_cond(busy)))
    found = [i for i, (ev, _, _) in enumerate(s.events) if s.names[ev] == name]
    if len(found) != 1:
        raise SystemExit(f"talk_anywhere: {len(found)} events named {name}, expected 1")
    ev, _, block = s.events[found[0]]
    s.events[found[0]] = (ev, ready, block)
    s.blocks[block] = [c for c in s.blocks[block] if COMMANDS[s.cmds[c][0]][0] != "movePlayer"]


def warp_shuffle(db, seed, mode, log, doors=None, early=None):
    """The build feature (randomize.py): new destinations, door scripts, the partner's line. doors:
    {door: the area behind it} to build (an Archipelago seed's) instead of the seed's own layout.
    early: the early entry (warp_layout.early_entry), None = off."""
    from research.script_ops import Script, game_script
    warps = doors or layout(seed, mode, early)
    for (stage, n), (number, entrance) in exit_changes(warps).items():
        rel, raw = need_message.stage_file(stage)
        OUT_FILES[rel] = set_exit(raw, n, number, entrance)
    scripts = {}                # {file: parsed script} of the ones changed
    load = lambda rel: (scripts.get(rel) or (Script(OUT_FILES[rel]) if OUT_FILES.get(rel) else
                                             game_script(rel.removeprefix("SCRIPT/"))))
    patches = {**door_patches(warps, early), **inner_patches(warps, early)}
    if early:
        scripts.update(hold_story(load))
    scripts.update(let_through(load, warps))
    for (stage, n), since in patches.items():   # first the game's own opening commands, then ours
        for rel in area_scripts(stage) if since else ():
            s = load(rel)
            if wrap_open_exit(s, n, since):
                scripts[rel] = s
    for door, since in patches.items():
        rel, raw = need_message.stage_file(door[0])
        script = f"SCRIPT/{door[0].lower()}"
        scripts[script] = load(script)
        OUT_FILES[rel] = patch_door(scripts[script], raw, door, since)
    walls = wall_lines(warps, early)
    for area, until in walls.items():
        rel, raw = need_message.stage_file(area)
        script = f"SCRIPT/{area.lower()}"
        scripts[script] = load(script)
        OUT_FILES[rel] = add_wall_line(scripts[script], raw, area, until)
    rel, talks = TALKS_ANYWHERE
    scripts[rel] = load(rel)
    for name, at_step in talks.items():
        talk_anywhere(scripts[rel], name, at_step)
    for rel, s in scripts.items():
        OUT_FILES[rel] = s.to_bytes()
    if any(patches.values()) or walls:
        need_message.set_line(db, need_message.STORY_TALK, need_message.STORY_TEXT)
    log += spoiler(warps, early)


# ---- spoiler ----

def spoiler(warps, early=None):
    """One line per door: where it leads, what the game has there, and how long it stays shut."""
    waits, out = door_patches(warps, early), []
    for door, area in warps.items():
        level = ", upper level" if _source(door) == UPPER else ""
        line = f"{names.area(door[0])}{level} exit {door[1]} -> {names.area(area)}"
        if area != VANILLA[door]:
            line += f"  (in the game: {names.area(VANILLA[door])})"
        since = waits.get(door)
        out.append(line + (f"  [shut until story step {since}]" if since else ""))
    return out


def main():
    args = sys.argv[1:]
    if {"-h", "--help"} & set(args):
        print(__doc__.split("\nDetails")[0])
        return
    if "--measure" in args:
        for mode, early in [(m, e) for e in (None, *EARLY_OPTIONS.values()) for m in MODES[1:]]:
            seeds = [layout(s, mode, early) for s in range(20)]
            moved = [len(changed(w)) for w in seeds]
            other = [sum(d[0][:3] != a[:3] for d, a in w.items()) for w in seeds]
            never = [f"{d[0]} {d[1]}" for d in DOORS if all(w[d] == VANILLA[d] for w in seeds)]
            print(f"{mode}{f', early entry {early}' if early else ''}: {sum(moved) / 20:.1f} of {len(DOORS)} doors change "
                  f"({min(moved)}-{max(moved)}), {sum(other) / 20:.1f} lead to another planet ({min(other)}-{max(other)})\n"
                  f"  never changed: {', '.join(never) or 'none'}")
        return
    early = next((a for a in args if a in EARLY_OPTIONS.values()), None)
    seed = next((a for a in args if a != early), "42")
    for mode in MODES[1:]:
        print(f"== seed {seed}, {mode}{f', early entry {early}' if early else ''}")
        print("\n".join(spoiler(layout(seed, mode, early), early)))


if __name__ == "__main__":
    main()
