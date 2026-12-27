"""Archipelago item: the model, picture and name of an item that belongs to another player's game.

What it does:
  In an Archipelago multiworld a check can hold an item for someone else's game. This makes one item
  for all of those, "Archipelago Item": a ring of six coloured balls (Archipelago's logo made 3D).
    model(base)      the ring as a .brres file, built from the player's own MINERAL_BLUE.brres
    picture()        its picture for the "Obtained" box (.tpl)
    install(db, log) puts both in the build, and names the item
  placed_items.py calls install when a check holds an Archipelago Item. Until there is Archipelago support, only
  the test option --place puts one anywhere: --place "LOCATION=Archipelago Item".

How to run (from the project folder):
  python tools/randomizer/ap_item.py             builds the model and the picture, reads both back, prints what's in them
  python tools/randomizer/ap_item.py --png FILE  also writes the picture as a .png (3x size)

Notes:
  Logo: (c) 2022 Krista Corkos and Christopher Wilson, CC BY-NC 4.0
  (free to adapt with credit, not for commercial use); see CREDITS.md.
  Doc: docs/randomizer/fossils.md, *Archipelago Item*; the model format: docs/game/formats.md, *Models (.brres)*.
  No new files: the patch only replaces files, and a longer file list would reach into our heap block
  (docs/game/code-patches.md). So both take the place of a file the game doesn't need.

Details
  The item: ItemTable row 57, a cut condiment the game never gives, made a key item as the area-lock
  passes are (area_locks.make_key_items); item_counts.py makes the game count it under its own row.
  The picture: a box shows item_pic/<the row's name>.tpl. All 30 Lost Memo pictures are the same file, so
  the last memo's row now uses the one before, and MEMO_029.tpl is ours.
  The model: MODEL_FILE is a developer's backup that nothing names. The base file's material, bones and names stay as
  they are. Changed in place: the two textures (same size and format), the six colours, one shader
  constant, the ambient light and the sizes. The points, normals and drawing commands are longer than the old
  ones, so they go at the end of the file and only the offsets to them change: nothing else moves.
  Colour on screen = 2 x ball colour x texture 0. Texture 0 is looked up by which way the surface
  faces the camera, so SHADE paints light and shadow on the balls, whatever the area's light.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import functools
import math
import struct
from collections import Counter

from randomizer.area_locks import DRUG_LINK, TOOL_LINK
from randomizer.gamedata import GAME, OUT_FILES
from randomizer.item_counts import own_counts
from randomizer.label_picture import png, tpl_c8, tpl_read

NAME = "Archipelago Item"
ROW, MENU_PICTURE = 57, 2                       # ItemTable row; ToolTable row of its Key Items menu picture
BASE = "ITEM/MINERAL_BLUE.brres"
MODEL_FILE = "CHARA/MDL/C000/C000_old.brres"
DIG_MODEL = "../CHARA/MDL/C000/C000_old", 1.0      # for dig_models.py: its name from DATA/ITEM/, scale
PICTURES = "LAYOUT/common/info_win/item_pic"
OUR_PICTURE, LAST_MEMO, ITS_PICTURE = "MEMO_029", "MEMO_029", "MEMO_028"
STRINGS = "DB/StringEngTable.bin", "DB/StringEngTableIndex.bin"
ITEM_SIZE, ITEM_NAME_AT, ITEM_NAME_LEN = 72, 8, 32

# The logo's colours, a little stronger, clockwise from the top: red, green, pink, orange, blue, yellow
COLOURS = [(222, 101, 119), (101, 212, 101), (212, 134, 200), (232, 149, 98), (107, 119, 210), (254, 238, 119)]
RING, BALL = 2.75, 1.32                         # radius of the ring and of a ball (8.1 units high in all)
AROUND, DOWN = 12, 8                            # how finely a ball is cut
SCALE = 1 << 12                                 # points are stored as 16-bit numbers, 1.0 = 4096

# Offsets in BASE. Everything is checked against the file before use (_check_base).
BASE_SIZE, MDL = 15360, 0xC0
INFO, ROOT_BONE, POS_BONE = MDL + 0x4C, 0x344, 0x414
MATERIAL, SHADER_COLOUR, SHAPE = 0x4E4, 0xB8F, 0xD00
POINTS, NORMALS, PAINT, TEX_SHADE, TEX_BLACK = 0xFE0, 0x10A0, 0x1160, 0x1A80, 0x1240
AMBIENT = MATERIAL + 0x3F4 + 20
SETUP = SHAPE + 0x18 + 0x68                     # the shape's setup commands
OLD_SHADER, NEW_SHADER = "61c008a8af", "61c018f8af"     # colour = 2 x texture x ball colour


def ball_centres():
    turn = [math.pi / 2 - i * math.pi / 3 for i in range(6)]
    return [(RING * math.cos(a), RING * math.sin(a), 0.0) for a in turn]


def ball():
    """(directions from the centre, strips of their numbers) of one ball: two fans and the bands between."""
    dirs = [(0.0, 1.0, 0.0), (0.0, -1.0, 0.0)]
    for j in range(1, DOWN):
        for i in range(AROUND):
            a, b = math.pi * j / DOWN, 2 * math.pi * i / AROUND
            dirs.append((math.sin(a) * math.cos(b), math.cos(a), math.sin(a) * math.sin(b)))
    at = lambda j, i: 2 + (j - 1) * AROUND + i % AROUND
    ends = range(AROUND + 1)
    parts = [(0xA0, [0] + [at(1, i) for i in ends]), (0xA0, [1] + [at(DOWN - 1, -i) for i in ends])]
    parts += [(0x98, [n for i in ends for n in (at(j, i), at(j + 1, i))]) for j in range(1, DOWN - 1)]
    return dirs, parts


def shade(x, y):
    """Light on a surface facing (x right, y up) of the screen, 0-1; 0.5 leaves the colour as it is."""
    z = math.sqrt(max(0.0, 1 - x * x - y * y))
    d = max(0.0, 0.75 * y + 0.65 * z)
    return min(1.0, 0.27 + 0.24 * d + 0.45 * d ** 24)


def _shade_texture():
    """64x64 RGB5A3 pixels, 4x4 blocks: shade() over the circle of directions."""
    out = bytearray()
    for by in range(0, 64, 4):
        for bx in range(0, 64, 4):
            for y in range(by, by + 4):
                for x in range(bx, bx + 4):
                    v = round(31 * shade((x - 31.5) / 32, (31.5 - y) / 32))
                    out += struct.pack(">H", 0x8000 | v << 10 | v << 5 | v)
    return bytes(out)


def _check_base(d):
    at = lambda o, n: d[o:o + n].hex()
    facts = [len(d) == BASE_SIZE, d[:4] == b"bres", d[MDL:MDL + 4] == b"MDL0", at(SHADER_COLOUR, 5) == OLD_SHADER,
             at(SHAPE + 12, 8) == "0000540000000002", at(SETUP + 10, 12) == "085000005400086000000002",
             at(AMBIENT, 4) == "eded89ff", d[TEX_SHADE:TEX_SHADE + 4] == d[TEX_BLACK:TEX_BLACK + 4] == b"TEX0"]
    if not all(facts):
        raise SystemExit(f"{BASE} is not the file ap_item.py knows (checks: {facts})")


def _put(d, old, new, start, end):
    """Replace the one place between start and end that holds these bytes (hex)."""
    old, new = bytes.fromhex(old), bytes.fromhex(new)
    if d.count(old, start, end) != 1:
        raise SystemExit(f"{BASE}: {old.hex()} found {d.count(old, start, end)} times")
    at = d.find(old, start, end)
    d[at:at + len(new)] = new


def model(base):
    """The ring of balls as .brres bytes; base = the bytes of the player's own BASE."""
    _check_base(base)
    d = bytearray(base)
    dirs, parts = ball()
    points = [tuple(c[k] + BALL * n[k] for k in range(3)) for c in ball_centres() for n in dirs]
    low, high = ([f(p[k] for p in points) for k in range(3)] for f in (min, max))

    def append(data):
        d.extend(bytes(-len(d) % 32))
        at = len(d)
        d.extend(data + bytes(-len(data) % 32))
        return at

    at = append(b"".join(struct.pack(">3h", *(round(v * SCALE) for v in p)) for p in points))
    struct.pack_into(">I", d, POINTS + 8, at - POINTS)
    struct.pack_into(">BBH6f", d, POINTS + 0x1C, 12, 6, len(points), *low, *high)
    at = append(b"".join(struct.pack(">3h", *(round(v * 0x4000) for v in n)) for n in dirs))
    struct.pack_into(">I", d, NORMALS + 8, at - NORMALS)
    struct.pack_into(">BBH", d, NORMALS + 0x1C, 14, 6, len(dirs))
    for i, colour in enumerate(COLOURS):
        d[PAINT + 0x20 + 4 * i:PAINT + 0x24 + 4 * i] = bytes(colour + (255,))
    struct.pack_into(">H", d, PAINT + 0x1E, len(COLOURS))

    # drawing: per corner the numbers of its point (16 bits), normal, colour and texture point
    draw, corners, faces = bytearray(), 0, 0
    for b in range(6):
        for kind, strip in parts:
            draw += struct.pack(">BH", kind, len(strip))
            draw += b"".join(struct.pack(">HBBB", b * len(dirs) + n, n, b, 0) for n in strip)
            corners, faces = corners + len(strip), faces + len(strip) - 2
    size = len(draw) + -len(draw) % 32
    at = append(draw)
    struct.pack_into(">III", d, SHAPE + 0x24, size, size, at - (SHAPE + 0x24))
    struct.pack_into(">I", d, SHAPE + 12, 0x5600)               # points numbered with 16 bits, not 8
    _put(d, "085000005400", "085000005600", SETUP, SETUP + 0xE0)
    _put(d, "08705eb76cd7", "08705eb76cc7", SETUP, SETUP + 0xE0)   # points: 12 bits after the point, not 13
    struct.pack_into(">II", d, SHAPE + 0x40, corners, faces)
    struct.pack_into(">II", d, INFO + 0x10, corners, faces)

    struct.pack_into(">6f", d, INFO + 0x28, *low, *high)        # sizes: the model, its bone
    struct.pack_into(">6f", d, ROOT_BONE + 0x44, *low, *high)
    for o, v in ((0x3C, low[1]), (0x70 + 28, low[1]), (0xA0 + 28, -low[1])):    # "pos": the lowest point
        struct.pack_into(">f", d, POS_BONE + o, v)

    d[AMBIENT:AMBIENT + 4] = b"\xff" * 4
    d[SHADER_COLOUR:SHADER_COLOUR + 5] = bytes.fromhex(NEW_SHADER)
    d[TEX_SHADE + 0x40:TEX_SHADE + 0x40 + 0x2000] = _shade_texture()
    d[TEX_BLACK + 0x40:TEX_BLACK + 0x40 + 0x800] = bytes(0x800)     # the glitter texture: none
    struct.pack_into(">I", d, 8, len(d))
    return bytes(d)


def triangles(d):
    """Read a model of this kind back the way the game does, from the offsets and commands in the file:
    [((point, normal, colour) x 3)]. Works for BASE too."""
    shape = MDL + struct.unpack_from(">I", d, MDL + 0x10 + 4 * 10)[0]
    shape += struct.unpack_from(">I", d, shape + 8 + 16 + 12)[0]
    setup = d[SETUP:SETUP + 0xE0]
    wide = setup.find(bytes.fromhex("085000005600")) >= 0
    vat = struct.unpack_from(">I", setup, setup.find(bytes.fromhex("0870")) + 2)[0]
    one = 1 << (vat >> 4 & 31)
    array = lambda o: o + struct.unpack_from(">I", d, o + 8)[0]
    count = lambda o: struct.unpack_from(">H", d, o + 0x1E)[0]
    pts = [tuple(v / one for v in struct.unpack_from(">3h", d, array(POINTS) + 6 * i)) for i in range(count(POINTS))]
    nrm = [tuple(v / 0x4000 for v in struct.unpack_from(">3h", d, array(NORMALS) + 6 * i)) for i in range(count(NORMALS))]
    col = [tuple(d[array(PAINT) + 4 * i:array(PAINT) + 4 * i + 3]) for i in range(count(PAINT))]
    size, _, off = struct.unpack_from(">III", d, shape + 0x24)
    at, end, out = shape + 0x24 + off, shape + 0x24 + off + size, []
    step = 5 if wide else 4
    while at < end:
        kind = d[at]
        if kind == 0:
            at += 1
            continue
        n = struct.unpack_from(">H", d, at + 1)[0]
        v = [struct.unpack_from(">HBB" if wide else ">BBB", d, at + 3 + step * i) for i in range(n)]
        v = [(pts[p], nrm[q], col[c]) for p, q, c in v]
        at += 3 + step * n
        if kind == 0xA0:
            out += [(v[0], v[i], v[i + 1]) for i in range(1, n - 1)]
        elif kind == 0x98:
            out += [(v[i], v[i + 1], v[i + 2]) if i % 2 == 0 else (v[i + 1], v[i], v[i + 2]) for i in range(n - 2)]
        elif kind == 0x90:
            out += [tuple(v[i:i + 3]) for i in range(0, n, 3)]
        else:
            raise ValueError(f"drawing command {kind:#x} at {at:#x}")
    return out


def faces_out(triangle):
    """True if the triangle's front (clockwise corners, as the game draws) is the side its normals point to."""
    (a, n, _), (b, _, _), (c, _, _) = triangle
    u, w = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
    cross = u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]
    return sum(x * y for x, y in zip(cross, n)) < 0


@functools.cache
def picture():
    """The item box picture (.tpl bytes): the ring on dark blue, 128x128."""
    size, r, ring = 128, 21.0, 41.0
    centres = [(64 + ring * math.cos(a), 64 - ring * math.sin(a))
               for a in (math.pi / 2 - i * math.pi / 3 for i in range(6))]

    def colour(x, y):
        for (cx, cy), c in zip(centres, COLOURS):
            u, v = (x - cx) / r, (cy - y) / r
            if u * u + v * v <= 1:
                return [min(255, 2 * k * shade(u, v)) for k in c]
        glow = max(0.0, 1 - math.hypot(x - 64, y - 64) / 90)
        return [18 + 60 * glow, 26 + 90 * glow, 58 + 130 * glow]

    rows = []
    for y in range(size):
        rows.append([])
        for x in range(size):               # four samples a pixel: smooth edges
            four = [colour(x + dx, y + dy) for dx in (.25, .75) for dy in (.25, .75)]
            red, green, blue = (round(sum(c[k] for c in four) / 4 * 31 / 255) for k in range(3))
            rows[-1].append(0x8000 | red << 10 | green << 5 | blue)
    keep = [v for v, _ in Counter(v for row in rows for v in row).most_common(256)]     # the format holds 256
    parts = lambda v: (v >> 10 & 31, v >> 5 & 31, v & 31)
    near = {v: min(keep, key=lambda k: math.dist(parts(k), parts(v))) for v in {v for row in rows for v in row}}
    return tpl_c8(size, size, [[near[v] for v in row] for row in rows])


def install(db, log):
    """Put the model, the picture and the name in the build."""
    from randomizer.testing import set_string
    t = db.table("ItemTable")
    names = {}
    for row in range((len(t) - 0x20) // ITEM_SIZE):
        at = 0x20 + row * ITEM_SIZE + ITEM_NAME_AT
        names[bytes(t[at:at + ITEM_NAME_LEN]).split(b"\0")[0].decode("ascii", "replace")] = at
    ours = 0x20 + ROW * ITEM_SIZE
    for at, name in ((names[LAST_MEMO], ITS_PICTURE), (ours + ITEM_NAME_AT, OUR_PICTURE)):
        t[at:at + 16] = name.encode().ljust(16, b"\0")
    struct.pack_into(">I", t, ours + DRUG_LINK, 0)
    struct.pack_into(">I", t, ours + TOOL_LINK, MENU_PICTURE)
    own_counts()
    text, index = (OUT_FILES.get(n) or (GAME / n).read_bytes() for n in STRINGS)
    OUT_FILES[STRINGS[0]], OUT_FILES[STRINGS[1]] = set_string(text, index, struct.unpack_from(">I", t, ours)[0], NAME)
    OUT_FILES[MODEL_FILE] = model((GAME / BASE).read_bytes())
    OUT_FILES[f"{PICTURES}/{OUR_PICTURE}.tpl"] = picture()
    log.append(f"{NAME}: item {ROW}, model in {MODEL_FILE}, picture in {OUR_PICTURE}.tpl")


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    data = model((GAME / BASE).read_bytes())
    found = triangles(data)
    print(f"model: {len(data)} bytes, {len(found)} triangles, {len({c for t in found for _, _, c in t})} colours, "
          f"{sum(map(faces_out, found))} facing out")
    pic = picture()
    w, h, rows = tpl_read(pic)
    print(f"picture: {len(pic)} bytes, {w}x{h}, {len({v for r in rows for v in r})} colours")
    if "--png" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--png") + 1])
        out.write_bytes(png(rows))
        print(f"wrote {out}")


if __name__ == "__main__":
    main()
