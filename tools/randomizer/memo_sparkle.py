"""Our own dig sparkles: red in deep magenta (Lost Memo spots, needed items) and turquoise in teal (useful items).

What it does:
  A library for placed_memo_spots.py, sparkle_hint.py and testing.py. The game's effect file (EFFECT/common.breff)
  holds one small effect per sparkle colour. add_sparkles() puts copies of the red one in the
  patch under new names, in our colours (LOOKS). No effect of the game changes, so no other spot does either.

How to run (from the project folder):
  a library: the build uses it when Lost Memo spots are shuffled, with sparkle_hint, and for --sparkle-test.
  To change the colours: LOOKS below.

Notes:
  Needs the game's EFFECT/common.breff unpacked (setup.py does it). Doc: docs/randomizer/fossils.md, *What a
  sparkle looks like*.

Details:
  EFFECT and USEFUL are numbers in the game's list of effect names (0x8063B8E0, 22 pointers). Numbers 5-8
  are the names hikarugy_00_100 to _03_100, which no effect file on the disc has and no code found asks for:
  an effect with such a name makes its number work without new machine code. 7 and 8 are free.
  common.breff: "REFF" header (+8 file size, +0x14 section size), then a table (u32 its size, u16
  count, u16 0, entries of u16 name length with the zero, name, u32 offset from the table, u32
  size) and the effects in the same order. A sparkle is two effects: tansa_kira_0N only starts its
  child tansa_kira_0N_0 (named inside it), which holds the colours: RGBA at +0x158 (first: the centre)
  and +0x15C (second: the glow, the same all the time). A colour track at +0x220 moves the first one over a twinkle's life:
  the byte at +0x223 says which parts move (1 red, 2 green, 4 blue), and the values of those parts
  are at +0x250 (start) and +0x25E (frame 20). The red sparkle's track moves green and blue; we
  give it the centre's own values at both ends, so the centre keeps its colour.
  +0xF8 is how it is drawn (GXSetBlendMode: type, source, destination, op). The game's sparkles add
  their light to the picture (01 04 01 00), which turns any colour pale on grass and white on snow:
  pink and turquoise drawn like that look white and mint. Ours covers what is behind it
  (01 04 05 00, as 208 of the game's effects do), so a deep colour stays deep.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import struct

from randomizer.gamedata import GAME, OUT_FILES

FILE = "EFFECT/common.breff"
EFFECT = 5                                          # the red one
USEFUL = 6                                          # the one of useful items
MODEL = "tansa_kira_01"                             # the red sparkle
# The game seems to double these: 80 and up is full brightness, which looks washed out.
# Our sparkles: {effect number: (its name in the game's list, the child's name, centre, glow)}
LOOKS = {EFFECT: ("hikarugy_00_100", "tansa_kira_07_0", "680000", "680068"),       # red in magenta
         USEFUL: ("hikarugy_01_100", "tansa_kira_08_0", "007070", "006262")}       # turquoise in deep teal
ADDS, COVERS = bytes.fromhex("01040100"), bytes.fromhex("01040500")    # how it is drawn (Details)
BLEND, FIRST, SECOND, PARTS, START, FRAME_20 = 0xF8, 0x158, 0x15C, 0x223, 0x250, 0x25E


def table_start(data):
    """Where the effect table starts in a .breff."""
    if data[:4] != b"REFF" or struct.unpack(">I", data[8:12])[0] != len(data):
        raise SystemExit(f"{FILE} is not the expected effect file")
    root = struct.unpack(">H", data[12:14])[0] + 8
    return root + struct.unpack(">I", data[root:root + 4])[0]


def read_effects(data):
    """[(name, bytes)] of a .breff, in file order."""
    start = table_start(data)
    count, at, effects = struct.unpack(">H", data[start + 4:start + 6])[0], start + 8, []
    for _ in range(count):
        n = struct.unpack(">H", data[at:at + 2])[0]
        name = data[at + 2:at + 2 + n].rstrip(b"\0").decode("ascii")
        offset, size = struct.unpack(">II", data[at + 2 + n:at + 10 + n])
        effects.append((name, data[start + offset:start + offset + size]))
        at += 10 + n
    return effects


def write_effects(data, effects):
    """The .breff `data` with these effects instead of its own."""
    size = 8 + sum(11 + len(name) for name, _ in effects)
    size += -size % 4
    table, body = b"", b""
    for name, effect in effects:
        text = name.encode("ascii") + b"\0"
        table += struct.pack(">H", len(text)) + text + struct.pack(">II", size + len(body), len(effect))
        body += effect
    out = bytearray(data[:table_start(data)] + (struct.pack(">IHH", size, len(effects), 0) + table).ljust(size, b"\0") + body)
    out[8:12], out[0x14:0x18] = struct.pack(">I", len(out)), struct.pack(">I", len(out) - 0x18)
    return bytes(out)


def two_tone(effects, look):
    """The two effects of one of LOOKS: [(name, bytes), (child, bytes)]."""
    name, child_name, centre, glow = look
    parent, child = bytearray(effects[MODEL]), bytearray(effects[MODEL + "_0"])
    old = f"{MODEL}_0".encode()
    if parent.count(old) != 1 or len(old) != len(child_name) or child[FIRST:FIRST + 7] != bytes.fromhex("FF2600FF690000") \
            or child[PARTS] != 6 or child[START:START + 2] != bytes.fromhex("2600") \
            or child[BLEND:BLEND + 4] != ADDS:
        raise SystemExit(f"{FILE}: {MODEL} is not the expected sparkle")
    first, second = map(bytes.fromhex, (centre, glow))
    child[BLEND:BLEND + 4] = COVERS
    child[FIRST:FIRST + 3], child[SECOND:SECOND + 3] = first, second
    child[START:START + 2] = child[FRAME_20:FRAME_20 + 2] = first[1:]
    return [(name, bytes(parent).replace(old, child_name.encode())), (child_name, bytes(child))]


def add_sparkles():
    """Put the effect file with our sparkles in the patch."""
    if not (GAME / "EFFECT" / "common.breff").exists():
        raise SystemExit(f"{FILE} is not unpacked yet: run Setup again (window, or tools/randomizer/setup.py)")
    data = (GAME / "EFFECT" / "common.breff").read_bytes()
    effects = read_effects(data)
    ours = [e for look in LOOKS.values() for e in two_tone(dict(effects), look)]
    if taken := {name for name, _ in effects} & {name for name, _ in ours}:
        raise SystemExit(f"{FILE} already has {', '.join(sorted(taken))}")
    OUT_FILES[FILE] = write_effects(data, effects + ours)


if __name__ == "__main__":
    print(__doc__.split("\nDetails")[0])
