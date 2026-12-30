"""Story exits that also need an item: five story gates stay shut until you own a Shard.

What it does:
  Build option story_exit_items (off by default; needs gifts as checks, since each Shard's
  own source lies behind a gate). For each gate below, an exit the story
  opens (docs/game/key-items.md, Story-step area gates) now needs the story step AND a Shard:
    - every command in the area's scripts that opens the door (openExit, the door's gimmick
      states) is wrapped in "if itemCount>(Shard, 0)", with the closed state in the else;
    - initialize ends with "if you own the Shard (and it opened the exit): switch off the live event, else closeExit(n)";
    - a new live event "when you own the Shard, the story step is reached and initialize has
      run" opens the exit and the door, so a Shard that arrives mid-visit works at once;
    - a second new event: walk up to the exit when only the Shard is missing, and your partner
      says "We need the ... Shard to go this way." (need_message.py);
    - at three gates (Gate.early) a third one: walk up before the story step is reached, with or
      without the Shard, and your partner says to carry on with the mission first.
  The five Shards (ItemTable 162-166) are renamed in game to "Doldogo Shard" and so on
  (StringEngTable), the names the logic uses. Logic: gate_rule() and
  milestone_needs() in item_doors.py (docs/randomizer/logic.md).

How to run (from the project folder):
  python tools/randomizer/randomize.py --story-exit-items     a build with the gates
  python tools/randomizer/story_exits.py                      prints each gate and what it patches

Notes:
  Which gates and Shards: docs/randomizer/progress-blockers.md.
  No early line at KOG_ISEKIMAE and BAH_KAZAN_A: the player can't reach the shut exit before the
  scene and fight that open it, and the line could talk over that scene (docs/randomizer/progress-blockers.md).

Details:
  Door gimmicks: Tree of Life exit 2 = gimmicks 2, 6; exit 4 = 4, 8 (and 0, 5, set with it);
  KOG_KUREBASU door = gimmick 1, a boulder (35 shut, 36 open). The original game never shows it: its
  model is off in both states and the script always sets 36, so show_boulder() turns it on. Gimmick 0
  there is a fossil and gimmick 2 the crevasse cover, which follows the story only;
  BAH_KAZAN_A: the talk at 6.1.4 opens the exit as well, in its own script (Gate.also);
  KOG_ISEKIMAE door = gimmick 0 (17 shut, 18 opening, 19 open), also opened mid-visit by battleEnd (3.7.1). The story goes on
  from 3.7.2 to 3.8.0 only once the door has opened (battleEndTalk), and initialize keeps it shut before 3.8; so the live event
  opens it from 3.7.2 on, also for a player who comes back with the Shard (Gate.loaded). Without this, beating the boss there without the Shard would be a dead end.
"""
import struct
import sys
from dataclasses import dataclass
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer import need_message
from randomizer.gamedata import GAME, OUT_FILES
from randomizer.item_doors import SHARD_GATES, SHARDS     # which exits and Shards; their logic is there too
from research.script_ops import COMMANDS, Script

PLANET_OF_PREFIX = {"DOL": "Doldogo", "KOG": "Kogoeria", "MEN": "Menahat", "SLA": "Slayso", "BAH": "Bahmud"}
EVENT_NAME = "liveShardExit"     # our new event's name in the script's names list
MESSAGE_NAME = "needShardExit"   # the event that says which Shard is missing
STORY_NAME = "needStoryExit"     # the event that says the story isn't far enough


@dataclass(frozen=True)
class Gate:
    stage: str          # area (STAGE name) and its exit n; these first four come from item_doors.SHARD_GATES
    exit: int
    step: str           # logic.GATES story step of the exit
    item: int           # ItemTable row of the Shard
    script: str         # the area script (SCRIPT/<script>)
    opened: tuple       # story condition of the open exit: (condition name, args); "not" in front = negated
    wrap: dict          # opening command (name, args) -> closed command to run instead, or None
    live: tuple         # commands the live event runs: ((name, args), ...)
    also: tuple = ()    # other scripts of the area that open the exit too: same wrap, no live event
    by_story: bool = False  # the closed command also runs while the story step isn't reached
    early: bool = False # the player can walk up before the story step: the partner says so
    front: tuple = None # where the message is said if a door stops the player before the exit's sign box:
                        # (.HIT file, event zone number, its box, door's middle, facing, half width, depth);
                        # zone number None: the exit's own sign box, reshaped, with a new zone on it
    loaded: tuple = None    # when initialize itself opens the exit, if that is later than `opened`
    door: tuple = ()        # with `loaded`: the door's gimmick and its states "opening" and "open"; the live event leaves those alone


GATES = [
    Gate(*SHARD_GATES[0], "dol_taizyu", ("not", "section<", (0, 2, 3)),
         {("setGimmickState", (2, 36)): None, ("setGimmickState", (6, 36)): None},
         (("openExit", (2,)), ("setGimmickState", (2, 36)), ("setGimmickState", (6, 36))),
         early=True,
         front=("02Doldogo/STG2_03_TAIJYU.HIT", 2, "EV_03", (415, 5, -18), 300, 28, 28)),   # GM_WALL_01
    Gate(*SHARD_GATES[1], "dol_taizyu", ("story>", (0, 2, 5, 3)),
         {("openExit", (4,)): None, ("setGimmickState", (0, 36)): None, ("setGimmickState", (5, 36)): None,
          ("setGimmickState", (4, 36)): None, ("setGimmickState", (8, 36)): None},
         (("openExit", (4,)), ("setGimmickState", (0, 36)), ("setGimmickState", (5, 36)),
          ("setGimmickState", (4, 36)), ("setGimmickState", (8, 36))),
         early=True,
         front=("02Doldogo/STG2_03_TAIJYU.HIT", 3, "EV_04", (44, 0, -87), 0, 45, 45)),      # GM_WALL_03
    Gate(*SHARD_GATES[2], "kog_kurebasu", ("not", "story<", (0, 3, 3, 3)),
         {("setGimmickState", (1, 36)): ("setGimmickState", (1, 35))},
         (("openExit", (1,)), ("setGimmickState", (1, 36))), by_story=True, early=True,
         front=("03Kogoeria/STG3_05_KUREBASU.HIT", None, "AREA_02_NAME", (569, 160, -138), 247, 28, 40)),  # GM_WALL_01
    Gate(*SHARD_GATES[3], "kog_isekimae", ("not", "story<", (0, 3, 7, 2)),
         {("openExit", (1,)): None, ("setGimmickState", (0, 19)): ("setGimmickState", (0, 17)),
          ("setGimmickState", (0, 18)): None},
         (("setGimmickState", (0, 18)), ("openExit", (1,))),
         loaded=("not", "section<", (0, 3, 8)), door=(0, 18, 19),
         front=("03Kogoeria/STG3_08_ISEKI.HIT", 0, "EV_01", (7, 168, 186), 90, 60, 35)),    # GM_WALL_01
    Gate(*SHARD_GATES[4], "bah_kazan_a", ("not", "story<", (0, 6, 1, 3)),
         {("openExit", (1,)): None},
         (("openExit", (1,)),),
         also=("bah_kazan_a_group_talk",)),     # talkedletsGoBossArea (6.1.4) runs openExit(1)
]


BOULDER = "STAGE/Gimmick/List/03Kogoeria/Kogo05_Door_01.txt"   # the ice cave door's settings file
BOULDER_HIDDEN = b'VALID_INFO\t\t0,\t\t0,\t\t0,\t\t"model"'          # state 0 (shut), part 0: model off
BOULDER_SHOWN = b'VALID_INFO\t\t0,\t\t0,\t\t1,\t\t"model"'
# Its model waits for a light this area doesn't have, so it would come out black.
# In the model's material: colour RGBA, ambient colour, then how colour and alpha are lit.
BOULDER_MODEL = "STAGE/Gimmick/Fld/03Kogoeria/STG3_05_ROCK.brres"
BOULDER_LIT = bytes.fromhex("0000003f ffffffff 000000ff 00000702 00000700")
BOULDER_TINT = bytes.fromhex("4070c0ff")                       # ice blue, like the cave around it
BOULDER_UNLIT = BOULDER_LIT[:4] + BOULDER_TINT + BOULDER_LIT[8:12] + bytes.fromhex("00000700 00000700")


# ---- logic (logic.py calls these when the option is on) ----

def shard_name(region):
    """The logic name of the Shard given in this region ("DOL_BOSS" -> "Doldogo Shard")."""
    return f"{PLANET_OF_PREFIX[region.split('_')[0]]} Shard"


# ---- the script patch ----

def _op(name):
    return next(op for op, (n, _, _) in COMMANDS.items() if n == name)


def _cond(s, spec):
    if spec[0] == "not":
        return s.add_cond("not", _cond(s, spec[1:]))
    name, args = spec
    return s.add_cond(name, *args)


def _event_id(s, name):
    ids = [i for i, n in s.names.items() if n == name]
    if len(ids) != 1:
        raise SystemExit(f"expected one event named {name}, found {len(ids)}")
    return ids[0]


def wrap_opening(s, g, script):
    """Wrap every command of script s that opens gate g in "if you own the Shard" (else: its shut
    state); returns (the Shard condition, how many commands were wrapped)."""
    have = s.add_cond("itemCount>", g.item, 0)
    way_open = s.add_cond("and", have, _cond(s, g.opened)) if g.by_story else have
    wanted = {(_op(n), tuple(a)): alt for (n, a), alt in g.wrap.items()}
    original_blocks = len(s.blocks)
    wrapped, found = {}, set()
    for b in range(original_blocks):
        for pos, c in enumerate(s.blocks[b]):
            key = (s.cmds[c][0], tuple(s.cmds[c][1]))
            if key not in wanted:
                continue
            found.add(key)
            if c not in wrapped:
                s.blocks.append([c])
                then_block = len(s.blocks) - 1
                else_block = -1
                alt = wanted[key]
                if alt:
                    s.blocks.append([s.add_cmd(alt[0], *alt[1])])
                    else_block = len(s.blocks) - 1
                wrapped[c] = s.add_cmd("if", way_open, then_block, else_block)
            s.blocks[b][pos] = wrapped[c]
    missing = set(wanted) - found
    if missing:
        raise SystemExit(f"{script}: opening commands not found: {sorted(missing)}")
    return have, len(wrapped)


def patch_gate(s, g):
    """Apply one gate to the parsed area script s; returns how many opening commands were wrapped."""
    have, wrapped = wrap_opening(s, g, g.script)
    # the live event, then initialize's last lines (they name the event)
    init = _event_id(s, "initialize")
    ready = _cond(s, g.opened)
    for state in g.door[1:]:
        ready = s.add_cond("and", ready, s.add_cond("not", s.add_cond("gimmickState==", g.door[0], state)))
    cond = s.add_cond("and", have, s.add_cond("and", ready, s.add_cond("not", s.add_cond("eventEnabled", init))))
    s.add_event(f"{EVENT_NAME}{g.exit}", cond, [s.add_cmd(n, *a) for n, a in g.live])
    live_id = s.events[-1][0]
    s.blocks.append([s.add_cmd("disableEvent", live_id)])
    owned = len(s.blocks) - 1
    s.blocks.append([s.add_cmd("closeExit", g.exit)])
    missing_block = len(s.blocks) - 1
    init_block = next(bx for ev, _, bx in s.events if ev == init)
    done = s.add_cond("and", have, _cond(s, g.loaded)) if g.loaded else have
    s.blocks[init_block].append(s.add_cmd("if", done, owned, missing_block))
    return wrapped


def add_message(s, g, stg):
    """The partner's lines at one gate (missing Shard; story not far enough, Gate.early): their events
    in the parsed area script s and their zones (two new ones in the stage list, or a reshaped one in
    front of the door); returns the new stage list."""
    zone = around = None
    if g.front:
        hit, zone, box, floor, facing, half_width, depth = g.front
        # the exit's sign box keeps its far end (about 75 behind the door), so the name sign still shows
        need_message.put_box(hit, box, floor, facing, half_width, depth, behind=25 if zone is not None else 75)
    if zone is None:
        front, own = need_message.exit_boxes(stg, g.exit)
        stg, zone = need_message.add_zone(stg, front)
        stg, around = need_message.add_zone(stg, own)
    need_message.add_event(s, f"{MESSAGE_NAME}{g.exit}", zone, around, _cond(s, g.opened), g.item, message_talk(g))
    if g.early:
        shut = s.add_cond("not", _cond(s, g.opened))
        need_message.add_line(s, f"{STORY_NAME}{g.exit}", zone, around, shut, need_message.STORY_TALK)
    return stg


def message_talk(g):
    """The TalkTable row whose line names this gate's Shard."""
    return need_message.SPARE_TALKS[GATES.index(g)]


def show_boulder(log):
    """Draw the ice cave's boulder (KOG_KUREBASU exit 1) while it is shut, in its own colour instead
    of waiting for a light; both files keep their size."""
    for rel, old, new in ((BOULDER, BOULDER_HIDDEN, BOULDER_SHOWN), (BOULDER_MODEL, BOULDER_LIT, BOULDER_UNLIT)):
        data = OUT_FILES.get(rel) or (GAME / rel).read_bytes()
        if data.count(old) != 1:
            raise SystemExit(f"{rel}: expected the boulder's settings once, found {data.count(old)}")
        OUT_FILES[rel] = data.replace(old, new)
    log.append(f"{BOULDER}: the boulder is drawn while the door is shut")


def item_string_ids(db):
    """{ItemTable row: its name's string id} for the Shards (ItemTable u32 at +0, fossils.item_labels)."""
    t = db.table("ItemTable")
    return {row: struct.unpack(">I", t[0x20 + row * 72:0x24 + row * 72])[0] for row in SHARDS}


def rename_shards(db, log):
    from randomizer.testing import set_string
    text = OUT_FILES.get("DB/StringEngTable.bin") or (GAME / "DB" / "StringEngTable.bin").read_bytes()
    index = OUT_FILES.get("DB/StringEngTableIndex.bin") or (GAME / "DB" / "StringEngTableIndex.bin").read_bytes()
    for row, sid in item_string_ids(db).items():
        text, index = set_string(text, index, sid, SHARDS[row])
        log.append(f"item {row}: name string {sid} = {SHARDS[row]!r}")
    OUT_FILES["DB/StringEngTable.bin"], OUT_FILES["DB/StringEngTableIndex.bin"] = text, index


def story_exit_items(db, rng, log):
    """The build feature (randomize.py, option story_exit_items); no randomness."""
    scripts = {}
    need_message.set_line(db, need_message.STORY_TALK, need_message.STORY_TEXT)

    def script(name):
        rel = f"SCRIPT/{name}"
        if rel not in scripts:
            scripts[rel] = Script(OUT_FILES.get(rel) or (GAME / rel).read_bytes())
        return scripts[rel]

    for g in GATES:
        rel = f"SCRIPT/{g.script}"
        n = patch_gate(script(g.script), g)
        n += sum(wrap_opening(script(other), g, other)[1] for other in g.also)
        stg_path, stg = need_message.stage_file(g.stage)
        OUT_FILES[stg_path] = add_message(script(g.script), g, stg)
        need_message.set_line(db, message_talk(g), need_message.need_text(SHARDS[g.item]))
        log.append(f"{g.stage} exit {g.exit}: needs story {g.step} and {SHARDS[g.item]} "
                   f"({', '.join((rel, *g.also))}: {n} opening commands wrapped, live event and message added)")
    for rel, s in scripts.items():
        OUT_FILES[rel] = s.to_bytes()
    show_boulder(log)
    rename_shards(db, log)
    from randomizer.placed_items import UNPATCHED
    if "gifts" in UNPATCHED:
        log.append("TEST ONLY: gifts don't give placed items yet, so each Shard stays at its own "
                   "source behind its own gate: this seed can't be finished.")


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    for g in GATES:
        s = Script((GAME / "SCRIPT" / g.script).read_bytes())
        n = patch_gate(s, g)
        for other in g.also:
            n += wrap_opening(Script((GAME / "SCRIPT" / other).read_bytes()), g, other)[1]
        print(f"{g.stage} exit {g.exit}: story {g.step} + {SHARDS[g.item]} "
              f"(SCRIPT/{', '.join((g.script, *g.also))}: {n} commands wrapped)")


if __name__ == "__main__":
    main()
