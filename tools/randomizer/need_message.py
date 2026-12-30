"""Need-item message: your partner says what is missing (item or story) when you walk up to a shut way.

What it does:
  A small library for features that hold a way shut until you own an item (story_exits.py; meant
  for zone blockers too). Four pieces, all changes to the game's own files:
    - add_zone: a new event zone in an area's stage list (STAGE_*.STG), on a box the area already has;
    - put_box: or reshape the box of an event zone no script uses, to stand in front of a door;
    - set_line: the words of one partner talk that nothing in the game uses (SPARE_TALKS);
    - add_event: a script event "when the player walks into the zone, <condition>, the item isn't
      owned and there's no fight, the partner says the line", and one that arms it again;
    - add_line: the same without the item, for a way the story still holds shut (STORY_TEXT).
  It is said once per approach: again only after the player has left both the sign box and the
  exit's own box. (With the sign box alone, sliding along the wall at KOG_KUREBASU crossed its side
  edge and the line came back after 3 seconds.)

How to run (from the project folder):
  (library) used by tools/randomizer/story_exits.py, option story_exit_items

Notes:
  Why a new zone and not the script condition atExit: atExit is always false at a shut exit, because
  closeExit clears the flag it reads (docs/game/scripts.md, Shut exits and event zones).
  Each exit has a second box just in front of it, AREA_nn_NAME (it shows the exit's name sign), but
  a door or roots (the GM_WALL_nn shapes in the .HIT) can stop the player before it: then put_box.
  Why the re-arm event waits for talkedTo (the partner's last talk is over): without it the line
  was armed again about a second into the talk, with the player still in the box, and was said again
  on closing the bubble (why playerIn reads false during a talk isn't known).
  Why awake(): at 1.3.6 and 1.4.0 Haven Village puts Jeena to sleep (sleepActor(1)). A line of hers at the bridge
  gate would then never come up, and Rallen could never move again. So nothing is said then.
  The line says "We need ...": it is right whether the player is Rallen or Jeena.
"""
import math
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer.gamedata import GAME, OUT_FILES, HitFile

PARTNER = 1                                    # bindTalkAuto's h: the partner who walks with you
# TalkTable rows no script uses: partner talks of one line, all taken by story_exits.py. Which talks are
# taken and which are still free: docs/game/scripts.md, Spare partner talks
SPARE_TALKS = (869, 870, 1221, 1222, 1276)
STORY_TALK = 1323                              # one more unused one-line partner talk, shared by every shut way
STORY_TEXT = "We can't go this way yet.\nLet's carry on with our\nmission first."
SPEAKER = bytes((1, 2, 0, 0))                  # who speaks and which face: Jeena, as in talk 1318
STG_DIR = "STAGE/List/Informations"
ZONES, EXITS = 9, 1                            # STG section numbers
ZONE_SIZE, EXIT_SIZE = 40, 80                  # zone: u32 id, u32 number, char[32] box name
FIRST_ID = 2000                                # ids of our zones: above every id in the game's files


def stage_file(stage):
    """(path in the game folder, bytes) of an area's stage list, with earlier patches."""
    rel = f"{STG_DIR}/STAGE_{stage}.STG"
    return rel, OUT_FILES.get(rel) or (GAME / rel).read_bytes()


def exit_boxes(stg, exit_n):
    """(the box just in front of exit n, the exit's own box): ("AREA_05_NAME", "AREA_05")."""
    count, off = struct.unpack(">II", stg[8 * EXITS:8 * EXITS + 8])
    for i in range(count):
        rec = stg[off + i * EXIT_SIZE:off + (i + 1) * EXIT_SIZE]
        if struct.unpack(">I", rec[4:8])[0] == exit_n:
            box = rec[16:48].split(b"\0")[0].decode("ascii")
            return f"{box}_NAME", box
    raise SystemExit(f"stage list has no exit {exit_n}")


def add_zone(stg, box):
    """The stage list with one more event zone on the named box: (new bytes, the zone's number).
    The zones are the file's last section, so the new record goes at the end."""
    count, off = struct.unpack(">II", stg[8 * ZONES:8 * ZONES + 8])
    if off + count * ZONE_SIZE != len(stg):
        raise SystemExit("stage list: the event zones aren't the last section")
    numbers = [struct.unpack(">I", stg[off + i * ZONE_SIZE + 4:off + i * ZONE_SIZE + 8])[0] for i in range(count)]
    number = max(numbers, default=-1) + 1
    record = struct.pack(">II", FIRST_ID + number, number) + box.encode("ascii").ljust(32, b"\0")
    head = stg[:8 * ZONES] + struct.pack(">I", count + 1) + stg[8 * ZONES + 4:]
    return head + record, number


def _normal(f):
    """Unit normal of a box face (16 floats, corners as in HitFile), by its corner order."""
    a, b, c = (f[0], f[1], f[2]), (f[4], f[5], f[6]), (f[8], f[9], f[10])
    u, v = [b[i] - a[i] for i in range(3)], [c[i] - b[i] for i in range(3)]
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    size = math.sqrt(sum(x * x for x in n))
    return [x / size for x in n]


def put_box(hit_rel, name, floor, facing, half_width, depth, behind=25, height=110):
    """Reshape the named box of a .HIT file (path in STAGE/Hit) to stand in front of a door.
    floor: (x, y, z) of the door's middle at ground level; facing: the way from the door to the
    player, in degrees (0 = +z, 90 = +x); depth: how far it reaches towards the player."""
    rel = f"STAGE/Hit/{hit_rel}"
    hit = HitFile(GAME / rel)
    hit.data = bytearray(OUT_FILES.get(rel) or hit.data)      # the enemy shuffle edits these files too
    corners = hit.box(name)
    middle = [(min(c[i] for c in corners) + max(c[i] for c in corners)) / 2 for i in range(3)]
    sin, cos = math.sin(math.radians(facing)), math.cos(math.radians(facing))
    turn = lambda x, z: (x * cos + z * sin, z * cos - x * sin)
    mesh, quads = struct.unpack(">II", hit.data[hit.points[name] + 32:hit.points[name] + 40])
    for q in range(quads):
        at = mesh + q * hit.QUAD_SIZE
        f = list(struct.unpack(">16f", hit.data[at:at + hit.QUAD_SIZE]))
        outward = 1 if sum(a * b for a, b in zip(_normal(f), f[12:15])) > 0 else -1
        for ix, iy, iz in ((0, 1, 2), (4, 5, 6), (8, 9, 10), (3, 7, 11)):       # the four corners
            x, z = turn(half_width if f[ix] > middle[0] else -half_width,
                        depth if f[iz] > middle[2] else -behind)
            f[ix], f[iz] = floor[0] + x, floor[2] + z
            f[iy] = floor[1] + (height if f[iy] > middle[1] else -30)
        f[12:15] = [outward * v for v in _normal(f)]       # worked out anew: some boxes start out turned
        struct.pack_into(">16f", hit.data, at, *f)
    OUT_FILES[rel] = bytes(hit.data)


def need_text(item_name):
    return f"We need the {item_name}\nto go this way."


def set_line(db, talk, text, lines_now=1):
    """Make a partner talk no script uses say only this text (Jeena speaks). lines_now: how many
    lines it has in the game; more than one: it is cut to its first."""
    from randomizer.testing import set_string
    talks, at = db.table("TalkTable"), 0x20 + talk * 16
    first, lines = struct.unpack(">II", talks[at + 8:at + 16])
    if lines != lines_now:
        raise SystemExit(f"talk {talk} has {lines} lines, expected {lines_now}")
    talks[at + 12:at + 16] = struct.pack(">I", 1)
    contents = db.table("TalkContentsTable")
    at = 0x20 + first * 8
    contents[at:at + 4] = SPEAKER
    string_id = struct.unpack(">I", contents[at + 4:at + 8])[0]
    names = "DB/StringEngTable.bin", "DB/StringEngTableIndex.bin"
    files = [OUT_FILES.get(n) or (GAME / n).read_bytes() for n in names]
    OUT_FILES[names[0]], OUT_FILES[names[1]] = set_string(*files, string_id, text)


def awake(s):
    """Condition of script s: the partner can talk. A talk bound to a sleeping one never starts and holds Rallen for good."""
    return s.add_cond("not", s.add_cond("actorAsleep", PARTNER))


def add_event(s, name, zone, around, condition, item, talk):
    """The line that names a missing item. condition: a condition index of s that holds when the way
    would be open with the item; the rest as in add_line."""
    lacks = s.add_cond("not", s.add_cond("itemCount>", item, 0))
    add_line(s, name, zone, around, s.add_cond("and", condition, lacks), talk)


def add_line(s, name, zone, around, condition, talk):
    """Add a message event and its re-arm event to the parsed area script s. zone: where the line is
    said; around: a zone the player must also leave before it is said again (or None); condition: a
    condition index of s that holds when the line is true. Never said in a fight or while the partner sleeps."""
    both = lambda a, b: s.add_cond("and", a, b)
    calm = both(s.add_cond("not", s.add_cond("inBattle")), awake(s))
    s.add_event(name, both(s.add_cond("playerEntered", zone), both(condition, calm)),
                [s.add_cmd("bindTalkAuto", PARTNER, talk)])       # an event switches off when it fires
    said = s.events[-1][0]
    outside = lambda n: s.add_cond("not", s.add_cond("playerIn", n))
    left = outside(zone) if around is None else both(outside(zone), outside(around))
    left = both(s.add_cond("talkedTo", PARTNER), left)            # not while the partner still talks (Notes)
    s.add_event(f"{name}Again", both(s.add_cond("not", s.add_cond("eventEnabled", said)), left),
                [s.add_cmd("enableEvent", said), s.add_cmd("repeatEvent")])


if __name__ == "__main__":
    print(__doc__)
