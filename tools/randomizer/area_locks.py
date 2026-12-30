"""Area locks: two Wiitera areas stay shut until you own a pass, using the game's own blockers.

What it does:
  Build option area_locks (off by default; see Notes for what it needs). Two new key items, in two item rows
  the game never gives (ItemTable 55-56, cut condiments): the Bridge Pass and the Cave Pass.
  Without its pass:
      B  Haven Village -> Dawn Bridge (WII_MURA exit 2)            Bridge Pass
         the gate stays shut; Jeena names the pass in front of it (zone 1, moved there).
         With it, while the story still keeps the gate shut (before 1.4.13), she says so
      D  Valley of Mist -> Master's Cave (WII_HUZITYAKU exit 1)    Cave Pass
         the door and exit stay shut after the story opens them; Jeena says "We need the Cave Pass ..."
  A pass that arrives mid-visit opens its door at once. The story needs both (the bridge
  at 1.5, Master's Cave at 1.8), so the logic puts them before those steps (item_doors.py).

How to run (from the project folder; needs the game unpacked):
  python tools/randomizer/randomize.py --area-locks     a build with the two locks
  python tools/randomizer/area_locks.py                 prints each lock and what it patches

Notes:
  Which doors, and why: docs/randomizer/progress-blockers.md.
  Needs gifts as checks: without them too few checks before the bridge (none to a few) can hold the Bridge Pass.
  Needs deposits or random dig spots too, as room for the passes. item_doors.settle turns it off otherwise.
  The doors look shut.
  Key items show in no in-game list (docs/game/menus.md); +68 (ToolTable picture) is set anyway. That
  link belongs to rows 153-154, so item_counts.py makes the game count a pass under its own row.

Details (how it works; not printed by --help):
  B adds events to wii_mura_group_talk (the script of every Haven Village version), copied
  from its own DoNotEnterHasi: when playerEntered(zone), no pass and the
  game's own blocker isn't on -> movePlayer(stand point), bindTalkAuto(1, talk), repeatEvent().
  The game's own push-back never closes the exit, so neither does this: no pass = pushed back.
  Neither fires while Jeena is asleep (1.3.6, 1.4.0: need_message.awake); the shut gate stops Rallen then.
  Its door (DOORS): in wii_mura's initialize every "door open" command is wrapped in "if you own the
  pass" with the shut state in the else; a live event opens it when the pass arrives. It can fire
  only once the never-firing alHeld event is off, which initialize's first line does only without
  the pass, so the opening isn't replayed when the village loads with the pass held. It names
  the same events in several places: the game links one entry per event only, so script_ops shares
  them (otherwise the opening replays, then never plays;
  docs/game/scripts.md, "One entry per event"). The story opens the bridge door itself (talk 108,
  1.4.13; talk 292, 8.1.1) and moves on when it reaches 19: alShutB shuts it again then, without the
  pass, so the story isn't held up. The shut gate is a wall (HASI_DOOR_01, about (403, 406) to
  (482, 354)) that stops Rallen before zone 1 (EV_02, past it), so EV_02 is
  moved in front of the gate (BRIDGE_FRONT, both village .HIT files); its other user, the game's
  DoNotEnterHasi (8.6.3, gate open), then pushes back at the gate instead of just past it. Village gimmick 0 = Wii03_BridgeDoor (17 shut,
  18 opening, 19 open).
  "Can't go yet": the game itself shuts the gate in 1.2-1.4 and has no line there, so alWaitB says the shared
  story line (need_message.STORY_TALK) on zone 1 while the pass is held.
  D is a story_exits.Gate: initialize's setGimmickState(0, 19) becomes 17 without the pass and
  closes exit 1; talkPartner02's openExit(1) (wii_huzityaku_group_talk, 1.7.11) becomes
  setGimmickState(0, 17), which shuts the door the story's own opensesame (1.7.10) opened; the live
  event opens door and exit. The line is said on zone 1 (EV_02), in front of the door, where the
  story's opensesame fires: the shut exit's wall stopped Rallen before the exit's own sign box.
  The two lines are talks no script uses (672, 769), rewritten (who uses which
  spare talk: docs/game/scripts.md, Spare partner talks).
"""
import struct
import sys
from dataclasses import replace
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer import item_doors, need_message, story_exits
from randomizer.gamedata import GAME, OUT_FILES, HitFile
from randomizer.item_counts import own_counts
from research.script_ops import Script

PASSES = item_doors.AREA_PASSES
VILLAGE = item_doors.AREA_DOORS[0][1]
VILLAGE_SCRIPT = "wii_mura_group_talk"
DRUG_LINK, TOOL_LINK = 48, 68            # ItemTable fields: DrugTable row (cleared), ToolTable row


def _story(name, a, b, c):
    return (name, (0, a, b, c))


# Push-back locks: (lock, pass, stages, exits, zone, stand point, talk, story step the story first
# needs the way, the game's own blocker on the same zone: conditions that are on together, any of them)
PUSHES = [
    ("B", "Bridge Pass", VILLAGE, (2,), 1, 3, 672, "1.5.0",
     ((_story("story==", 8, 6, 3),),)),                                  # DoNotEnterHasi
]

# The gate lock: story_exits' pattern; the opening command is only in the talk script
CAVE = story_exits.Gate("WII_HUZITYAKU", 1, "1.8.0", PASSES["Cave Pass"][0], "wii_huzityaku",
                        ("not", "section<", (0, 1, 8)),
                        {("setGimmickState", (0, 19)): ("setGimmickState", (0, 17))},
                        (("setGimmickState", (0, 18)), ("openExit", (1,))),
                        also=("wii_huzityaku_group_talk",))
CAVE_TALK_WRAP = {("openExit", (1,)): ("setGimmickState", (0, 17))}   # talkPartner02, 1.7.11
CAVE_ZONE = 1                            # EV_02, in front of the door (opensesame's zone)
CAVE_TALK = 769

GATE_OPENS = 1, 4, 13                    # the story step at which the game first opens the bridge gate (talk 108)

# Village doors: (lock, pass, gimmick, open state, shut state, live opening commands, sections
# where initialize leaves the door shut anyway, so the live event waits, re-shut: the story opens
# this door itself (bridge: talk 108 at 1.4.13, talk 292 at 8.1.1), so it is shut again once open)
VILLAGE_MAIN = "wii_mura"
DOORS = [
    ("B", "Bridge Pass", 0, 19, 17, (("setGimmickState", (0, 18)),),
     ((0, 1, 2), (0, 1, 3), (0, 1, 4), (0, 8, 0), (0, 8, 1), (0, 7, 10), (14, 0, 5)), True),
]
# Zone 1 (EV_02) in front of the bridge gate. EV_02 is turned like the gate, its near side on the
# gate's line and 53 deep past it; it becomes FRONT deep in front of the gate and reaches PAST past it.
# Stand point 3 (where the push-back puts Rallen) is 32 in front, so it stays outside.
BRIDGE_FRONT = (("01Wiitera/STG1_03_MURA.HIT", "01Wiitera/STG1_15_MURAKOWARE.HIT"),   # MURAEND: the first
                "EV_02", (403, 406), (0.55, 0.835), 22, 5)   # point on the gate line, way past it, FRONT, PAST


# ---- the patch ----

def _cond(s, spec):
    name, args = spec
    return s.add_cond(name, *args)


def add_push(s, lock):
    """The push-back event of one lock into the parsed village script s."""
    _lock, name, _stages, _exits, zone, stand, talk, _at, theirs = lock
    on = None
    for group in theirs:                      # the game's own blocker: any group, all of a group
        g = None
        for spec in group:
            c = _cond(s, spec)
            g = c if g is None else s.add_cond("and", g, c)
        on = g if on is None else s.add_cond("or", on, g)
    lacks = s.add_cond("not", s.add_cond("itemCount>", PASSES[name][0], 0))
    cond = s.add_cond("and", s.add_cond("playerEntered", zone),
                      s.add_cond("and", s.add_cond("and", lacks, s.add_cond("not", on)), need_message.awake(s)))
    s.add_event(f"alPush{_lock}", cond, [s.add_cmd("movePlayer", stand),
                                          s.add_cmd("bindTalkAuto", need_message.PARTNER, talk),
                                          s.add_cmd("repeatEvent")])


def add_wait(s):
    """The bridge with its pass in hand, before the story opens the gate: the partner says it can't be opened yet."""
    _lock, name, _stages, _exits, zone, *_ = PUSHES[0]
    early = s.add_cond("and", s.add_cond("itemCount>", PASSES[name][0], 0), s.add_cond("story<", 0, *GATE_OPENS))
    need_message.add_line(s, "alWaitB", zone, None, early, need_message.STORY_TALK)


def shut_door(s, door):
    """One village door into the parsed wii_mura s: shut without the pass, a live event opens it."""
    lock, name, gimmick, opened, shut, live, waits, reshut = door
    g = story_exits.Gate("WII_MURA", 0, "", PASSES[name][0], VILLAGE_MAIN, None,
                         {("setGimmickState", (gimmick, opened)): ("setGimmickState", (gimmick, shut))}, ())
    have, n = story_exits.wrap_opening(s, g, VILLAGE_MAIN)
    init = story_exits._event_id(s, "initialize")
    cond = s.add_cond("and", have, s.add_cond("not", s.add_cond("eventEnabled", init)))
    if waits:
        any_wait = None
        for line, *sec in waits:
            c = s.add_cond("section==", line, *sec)
            any_wait = c if any_wait is None else s.add_cond("or", any_wait, c)
        cond = s.add_cond("and", cond, s.add_cond("not", any_wait))
    s.add_event(f"alHeld{lock}", s.add_cond("not", s.add_cond("true")), [])   # never fires: see Details
    held, _, held_block = s.events[-1]
    s.blocks[held_block].append(s.add_cmd("disableEvent", held))   # never runs; no game event is empty
    cond = s.add_cond("and", cond, s.add_cond("not", s.add_cond("eventEnabled", held)))
    s.add_event(f"alDoor{lock}", cond, [s.add_cmd(c, *a) for c, a in live])
    s.blocks.append([s.add_cmd("disableEvent", held)])     # no pass at load: the live event may fire
    init_block = next(bx for ev, _, bx in s.events if ev == init)
    s.blocks[init_block].insert(0, s.add_cmd("if", s.add_cond("not", have), len(s.blocks) - 1, -1))
    if reshut:                    # the story's own opening ends at the open state: shut it again
        s.add_event(f"alShut{lock}", s.add_cond("and", s.add_cond("gimmickChangedTo", gimmick, opened),
                                                s.add_cond("not", have)),
                    [s.add_cmd("setGimmickState", gimmick, shut), s.add_cmd("repeatEvent")])
    return n


def pull_box(hit_rel, name, on_line, past, front, beyond):
    """Move a turned zone box of a .HIT (path in STAGE/Hit) from past a door to in front of it: its
    near corners (within half its depth of the door's line) go to `front` in front of it, the far
    ones to `beyond` past it. Only moved along the door's normal `past`, so every face keeps its
    direction and its normal still points into the box (the other way round, the box was inside out
    and never entered)."""
    rel = f"STAGE/Hit/{hit_rel}"
    hit = HitFile(GAME / rel)
    hit.data = bytearray(OUT_FILES.get(rel) or hit.data)      # the enemy shuffle edits these files too
    mesh, quads = struct.unpack(">II", hit.data[hit.points[name] + 32:hit.points[name] + 40])
    depth = max((c[0] - on_line[0]) * past[0] + (c[2] - on_line[1]) * past[1] for c in hit.box(name))
    for q in range(quads):
        at = mesh + q * hit.QUAD_SIZE
        f = list(struct.unpack(">16f", hit.data[at:at + hit.QUAD_SIZE]))
        for ix, _iy, iz in ((0, 1, 2), (4, 5, 6), (8, 9, 10), (3, 7, 11)):
            d = (f[ix] - on_line[0]) * past[0] + (f[iz] - on_line[1]) * past[1]
            move = (beyond if d > depth / 2 else -front) - d
            f[ix], f[iz] = f[ix] + move * past[0], f[iz] + move * past[1]
        struct.pack_into(">16f", hit.data, at, *f)
    OUT_FILES[rel] = bytes(hit.data)


def patch_cave(script, log):
    """Lock D: the gate and its door in the area's two scripts, and the line in front of the door."""
    g = CAVE
    s = script(g.script)
    story_exits.patch_gate(s, g)                         # initialize, its door state, the live event
    s.names[story_exits._event_id(s, f"{story_exits.EVENT_NAME}{g.exit}")] = "alLiveCave"
    n = sum(story_exits.wrap_opening(script(other), replace(g, wrap=CAVE_TALK_WRAP), other)[1]
            for other in g.also)
    need_message.add_event(s, "alNeedCave", CAVE_ZONE, None, story_exits._cond(s, g.opened), g.item, CAVE_TALK)
    log.append(f"D {g.stage} exit {g.exit}: needs story {g.step} and the Cave Pass; door shut without it "
               f"({', '.join(g.also)}: {n} opening command wrapped; line on zone {CAVE_ZONE})")


def make_key_items(db, log, items=PASSES):
    """Rows 55-56, or those of items ({name: (row, menu picture)}), become key items: name, no consumable effect, a Key Items menu picture."""
    from randomizer.testing import set_string
    t = db.table("ItemTable")
    names = "DB/StringEngTable.bin", "DB/StringEngTableIndex.bin"
    text, index = (OUT_FILES.get(n) or (GAME / n).read_bytes() for n in names)
    for name, (row, picture) in items.items():
        at = 0x20 + row * 72
        struct.pack_into(">I", t, at + DRUG_LINK, 0)
        struct.pack_into(">I", t, at + TOOL_LINK, picture)
        string_id = struct.unpack(">I", t[at:at + 4])[0]
        text, index = set_string(text, index, string_id, name)
        log.append(f"item {row}: {name!r} (name string {string_id}, menu picture {picture})")
    OUT_FILES[names[0]], OUT_FILES[names[1]] = text, index


def area_locks(db, rng, log):
    """The build feature (randomize.py, option area_locks); no randomness."""
    scripts = {}

    def script(name):
        rel = f"SCRIPT/{name}"
        if rel not in scripts:
            scripts[rel] = Script(OUT_FILES.get(rel) or (GAME / rel).read_bytes())
        return scripts[rel]

    make_key_items(db, log)
    own_counts()
    for lock in PUSHES:
        add_push(script(VILLAGE_SCRIPT), lock)
        need_message.set_line(db, lock[6], need_message.need_text(lock[1]))
        log.append(f"{lock[0]} {lock[2][0]} exits {', '.join(map(str, lock[3]))}: zone {lock[4]} "
                   f"pushes back to stand point {lock[5]} without the {lock[1]} (talk {lock[6]})")
    add_wait(script(VILLAGE_SCRIPT))
    need_message.set_line(db, need_message.STORY_TALK, need_message.STORY_TEXT)
    for door in DOORS:
        n = shut_door(script(VILLAGE_MAIN), door)
        log.append(f"{door[0]} gimmick {door[2]}: shut ({door[4]}) without the {door[1]}, "
                   f"{n} opening command wrapped")
    for hit in BRIDGE_FRONT[0]:
        pull_box(hit, *BRIDGE_FRONT[1:])
    log.append(f"B zone 1 ({BRIDGE_FRONT[1]}) moved in front of the gate: {', '.join(BRIDGE_FRONT[0])}")
    patch_cave(script, log)
    need_message.set_line(db, CAVE_TALK, need_message.need_text("Cave Pass"))
    for rel, s in scripts.items():
        OUT_FILES[rel] = s.to_bytes()


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    from randomizer.gamedata import LxmfDatabase
    log = []
    area_locks(LxmfDatabase(), None, log)
    print("\n".join(log))
    OUT_FILES.clear()


if __name__ == "__main__":
    main()
