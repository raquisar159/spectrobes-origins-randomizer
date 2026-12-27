"""Zone blockers: four side doors stay shut, once their planet's story is over, until you own a pass.

What it does:
  Build option zone_blockers (off by default, see Notes). Two new key items, in the two item rows the game
  never uses (ItemTable 153-154): the Doldogo Pass and the Village Pass. After a planet's story
  chapter, walking into one of these exits without its pass pushes Rallen back and Jeena says
  which pass is missing:
      Glow Moss Cave (Doldogo swamp, DOL_NUMA exit 1)       Doldogo Pass  after chapter 2
      Doldogo chief's house (DOL_TYAKURIKU exit 2)          Doldogo Pass  after chapter 2
      Wiitera tavern (village, WII_MURA exit 4)             Village Pass  after chapter 1
      Kamtoga's house (Kogoeria landing, KOG_TYAKURIKU 2)   Village Pass  after chapter 3
  The story never meets a shut door: each one only shuts after the story is done there.
  A pass that arrives mid-visit opens its doors at once.

How to run (from the project folder; needs the game unpacked):
  python tools/randomizer/randomize.py --zone-blockers   build with the four doors
  python tools/randomizer/zone_blockers.py           prints each blocker: exit, zone, stand point

Notes:
  Four doors, two per pass:
  docs/randomizer/progress-blockers.md, section 2. Only rows 153-154 are free: the save holds exactly 178
  inventory entries, so no row can be added. Logic (item_doors.apply_logic): the two passes
  join the item pool in place of two filler minerals; every location and fossil pool behind a
  door needs its pass; story steps behind it don't (the story is there before the door shuts).
  Off by default. Mineral deposits can give the passes (placed_deposits.py);
  with deposits off, only gifts and Stone Markers are left: they hold no spare minerals, so there is
  no filler to swap for a pass, and item_doors.settle switches the option off.

Details (how it works; not printed by --help):
  The game's own NPC blockers (docs/game/key-items.md, NPC blockers) are an event
  `when playerEntered(zone) and ...` -> movePlayer(entrance) + bindTalkAuto(1 Jeena, talk).
  A zone is a row of the stage's .STG section 9 naming a .HIT box; section 9 is always the last
  section, so a new zone is one 40-byte record (u32 id, u32 index, name[32]) appended at the end.
  The new zone names the exit's own trigger box (AREA_xx). movePlayer(n) puts Rallen on entrance
  n's PL point: we use the entrance you arrive at when you come back out of that door, which
  stands just in front of it, facing away. Three events go into the area's main script:
      zbLock: when (chapter(0) > c and not itemCount>(pass, 0))  closeExit(n)
      zbPush: when (playerEntered(zone) and that)  movePlayer(entrance); bindTalkAuto(1, talk); repeatEvent()
      zbOpen: when (chapter(0) > c and itemCount>(pass, 0))  openExit(n)
  The closed exit keeps the area from loading; the zone gives the push and the line. The talks are
  four of two lines that no script uses (1262, 1265, 1271, 1272), cut to one line said by Jeena
  (need_message.set_line; story_exits.py has the spare one-line talks: docs/game/scripts.md, Spare
  partner talks). The two rows' empty names (strings 471-472) are filled in, in
  DB/StringEngTable.bin. Key items have
  no description text in the US game (their strings are empty), so none is written.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import struct

from randomizer import need_message
from randomizer.gamedata import GAME, OUT_FILES
from randomizer.item_doors import BLOCKS, KEYS     # which doors and passes; their logic is there too
from randomizer.testing import set_string
from research.script_ops import Script

JEENA = 1                 # talk partner number of Jeena (bindTalkAuto(1, ...) in every area)
TALK_LINES = 2            # how many lines each of these talks has in the game
STRINGS = "DB/StringEngTable.bin", "DB/StringEngTableIndex.bin"


def talk_text(place, key):
    """Jeena's line, 4 short lines at most (the game's talk boxes wrap at about 28 letters)."""
    return f"Hold it, hyper-boy! We can't\ngo into {place}\nwithout the {key}."


# ---- reading the stage files ----

def stg_sections(raw):
    """[(count, offset)] of a STAGE_*.STG's sections (the header runs to section 0's offset)."""
    first = struct.unpack(">I", raw[4:8])[0]
    return [struct.unpack(">II", raw[i:i + 8]) for i in range(0, first, 8)]


def stg_path(stage):
    return f"STAGE/List/Informations/STAGE_{stage}.STG"


def exit_and_entrance(stage, n):
    """(trigger box name, entrance index to push Rallen to) for exit n of a stage: the entrance
    this stage gives to the door's other side, i.e. where you arrive coming back out of it."""
    from research.exits import all_stages
    stages = all_stages()
    number = {s.name: k for k, s in stages.items()}
    st = stages[number[stage]]
    area, _ent, trig, _name = st.exits[n]
    back = [ent for a, ent, _t, _x in stages[area].exits if a == number[stage]]
    if len(back) != 1:
        raise SystemExit(f"{stage} exit {n}: expected one way back, found {back}")
    return trig, back[0]


def add_zone(raw, box):
    """(STG bytes with one more section-9 zone naming .HIT box `box`, the new zone's index)."""
    secs = stg_sections(raw)
    count, off = secs[9]
    if len(secs) != 10 or off + count * 40 != len(raw):
        raise SystemExit("section 9 is not the last part of the file")
    ids = [struct.unpack(">I", raw[off + i * 40:off + i * 40 + 4])[0] for i in range(count)]
    rec = struct.pack(">II", max(ids, default=0) + 1, count) + box.encode().ljust(32, b"\0")
    out = bytearray(raw) + rec
    struct.pack_into(">I", out, 9 * 8, count + 1)
    return bytes(out), count


# ---- the patch ----

def plan():
    """One dict per block: everything the build needs, read from the game files."""
    out = []
    for place, stages, n, script, key, chapter, talk in BLOCKS:
        found = {exit_and_entrance(s, n) for s in stages}
        if len(found) != 1:
            raise SystemExit(f"{place}: the stage versions differ: {found}")
        box, entrance = found.pop()
        zones = set()
        for s in stages:
            zones.add(stg_sections((GAME / stg_path(s)).read_bytes())[9][0])
        if len(zones) != 1:
            raise SystemExit(f"{place}: the stage versions have different zone counts: {zones}")
        out.append({"place": place, "stages": stages, "exit": n, "script": script, "key": key,
                    "item": KEYS[key][0], "chapter": chapter, "talk": talk, "box": box,
                    "entrance": entrance, "zone": zones.pop()})
    return out


def add_events(s, b):
    """The three events of one block into script s."""
    blocked = s.add_cond("and", s.add_cond("chapter>", 0, b["chapter"]),
                         s.add_cond("not", s.add_cond("itemCount>", b["item"], 0)))
    s.add_event("zbLock", blocked, [s.add_cmd("closeExit", b["exit"])])
    s.add_event("zbPush", s.add_cond("and", s.add_cond("playerEntered", b["zone"]), blocked),
                [s.add_cmd("movePlayer", b["entrance"]), s.add_cmd("bindTalkAuto", JEENA, b["talk"]),
                 s.add_cmd("repeatEvent")])
    s.add_event("zbOpen", s.add_cond("and", s.add_cond("chapter>", 0, b["chapter"]),
                                     s.add_cond("itemCount>", b["item"], 0)),
                [s.add_cmd("openExit", b["exit"])])


def zone_blockers(db, rng, log):
    """Build feature (no randomness): zones, events, the two passes' names and Jeena's lines."""
    text, index = (OUT_FILES.get(f) or (GAME / f).read_bytes() for f in STRINGS)
    for key, (_row, string_id) in KEYS.items():
        text, index = set_string(text, index, string_id, key)
    OUT_FILES[STRINGS[0]], OUT_FILES[STRINGS[1]] = text, index
    for b in plan():
        for stage in b["stages"]:
            rel = stg_path(stage)
            raw, zone = add_zone(OUT_FILES.get(rel) or (GAME / rel).read_bytes(), b["box"])
            if zone != b["zone"]:
                raise SystemExit(f"{stage}: zone {zone}, expected {b['zone']} (another feature added one?)")
            OUT_FILES[rel] = raw
        rel = f"SCRIPT/{b['script']}"
        s = Script(OUT_FILES.get(rel) or (GAME / rel).read_bytes())
        add_events(s, b)
        OUT_FILES[rel] = s.to_bytes()
        need_message.set_line(db, b["talk"], talk_text(b["place"], b["key"]), TALK_LINES)
        log.append(f"{b['stages'][0]} exit {b['exit']} ({b['place']}): shut after chapter "
                   f"{b['chapter']} until the {b['key']}; zone {b['zone']} = {b['box']}, "
                   f"push to entrance {b['entrance']}, talk {b['talk']}")


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    for b in plan():
        print(f"{b['place']}: {', '.join(b['stages'])} exit {b['exit']} ({b['box']}), new zone {b['zone']}, "
              f"push to entrance {b['entrance']}; {b['key']} (item {b['item']}), "
              f"after chapter {b['chapter']}, talk {b['talk']}")


if __name__ == "__main__":
    main()
