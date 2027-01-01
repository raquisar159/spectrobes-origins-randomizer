"""Item box pictures for the fossils and the Riding Spectrobe, which have none on the disc, drawn from the game's 3D models.

What it does:
  The "Obtained" box shows item_pic/<the ItemTable row's name>.tpl, and only six fossils have that file. For the other
  22 this draws one in the same style: the stone, a thin dark outline, a white glow, the pictures' blue background.
  The patch can only replace files, so each picture takes the place of a Lost Memo's (all 30 are the same file).
  The Riding Spectrobe (riding_item.py) gets its picture and its name here too.

How to use:
  a library: randomize.py's build() calls install(db, log) for every build, last.
  To look at them: python tools/randomizer/fossil_pictures.py OUT.png   (22 fossils, then the Riding Spectrobe; 8 in a row)

Notes:
  Fossils without a model (S015, S029-S033; never a placed item) and the two mineral pods show the plain rock.
  Nothing of the game's art is in the project: the background is worked out from the player's own files, as the most
  common colour of each spot over many item pictures.
"""
import functools
import math
import struct
import sys
import zlib
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer import item_models, marker_scenes as ms, progress, riding_item
from randomizer.gamedata import GAME, OUT_FILES
from randomizer.item_models import FOSSIL_TURN
from randomizer.label_picture import tpl_c8

FOLDER = "LAYOUT/common/info_win/item_pic"
WITH_PICTURE = 1, 8, 12, 17, 21, 25                             # the fossils that have a picture on the disc
DRAWN = [s for s in range(29) if s not in (*WITH_PICTURE, *item_models.NO_STONE)]
MEMOS = [f"MEMO_{n:03}" for n in range(len(DRAWN))]             # 000-021; the tracker's passes and ap_item.py use 023-029
RIDING_MEMO = "MEMO_022"                                        # the Riding Spectrobe's
SPARE, ROCK = "MEMO_028", "STONE_UNKNOWN"                       # what those Lost Memos show now; the plain rock
SIZE, FINE = 128, 2                                             # pixels; drawn this many times larger, then shrunk
FILL, BRIGHT = 112, 1.2                                         # the stone's longer side in pixels; how light it is
OUTLINE = 70, 45, 20


def background(files):
    """The blue background with its frame: per spot the colour most pictures share."""
    pictures = [ms._pixels((GAME / FOLDER / f"{name}.tpl").read_bytes()) for name in files]
    rows = []
    for y in range(SIZE):
        row = []
        for spot in zip(*(p[y] for p in pictures)):
            kinds = Counter((r // 24, g // 24, b // 24) for r, g, b in spot)
            kind = kinds.most_common(1)[0][0]
            same = [c for c in spot if (c[0] // 24, c[1] // 24, c[2] // 24) == kind]
            row.append(tuple(sum(c) / len(same) for c in zip(*same)))
        rows.append(row)
    for y in range(24, SIZE - 24):          # the middle, where every item covers it: take out what is left of them
        for x in range(24, SIZE - 24):
            near = [rows[j][i] for j in range(y - 8, y + 9, 2) for i in range(x - 8, x + 9, 2)]
            near = [c for c in near if c[2] >= c[0]] or [(255, 255, 255)]                   # the background is never reddish
            usual = [sorted(c)[len(near) // 2] for c in zip(*near)]
            if rows[y][x][2] < rows[y][x][0] or max(abs(a - b) for a, b in zip(rows[y][x], usual)) > 40:
                rows[y][x] = tuple(usual)
    return rows


def stone(s):
    """The fossil alone: SIZE*FINE rows of (red, green, blue) or None."""
    model = ms.Model((GAME / f"EXCAVATE/S{s:03}A_STONE.brres").read_bytes())
    return drawing(model, [(part.texture, item_models._posed(model, part)) for part in model.shapes], FOSSIL_TURN, BRIGHT)


def drawing(model, parts, turn, bright):
    """A model alone, as stone(). parts: [(texture name, triangles)], corners as (point, normal, colour, texture point);
    turn: (tilt, around) in degrees; bright: how light it is."""
    turn, big = [ms._matrix((1, 1, 1), t, (0, 0, 0)) for t in ((0, turn[1], 0), (turn[0], 0, 0))], SIZE * FINE
    turn = ms._times(turn[1], turn[0])                                  # around first, then towards the viewer
    corners, textures = [], {}
    for name, triangles in parts:
        if name not in textures:
            textures[name] = _quarter(model, name)
        for t in triangles:
            corners.append((textures[name], [(ms._apply(turn, c[0]), ms._apply(turn, c[1], False), c[3]) for c in t]))
    low, high = ([f(c[0][k] for _, t in corners for c in t) for k in (0, 1)] for f in (min, max))
    scale = FILL * FINE / max(h - v for v, h in zip(low, high))
    mid = [(v + h) / 2 for v, h in zip(low, high)]
    out, depth = [[None] * big for _ in range(big)], [[-1e9] * big for _ in range(big)]
    for texture, t in corners:
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = [(big / 2 + (p[0] - mid[0]) * scale, big / 2 - (p[1] - mid[1]) * scale, p[2])
                                                    for p, _, _ in t]
        area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if abs(area) < 1e-6:
            continue
        light = [bright * (0.62 + 0.5 * max(0, ms._dot(n, item_models.LIGHT))) for _, n, _ in t]
        (au, av), (bu, bv), (cu, cv) = [uv for _, _, uv in t]
        tall, wide, across = len(texture), len(texture[0]), range(max(0, math.ceil(min(ax, bx, cx))), min(big - 1, math.floor(max(ax, bx, cx))) + 1)
        for y in range(max(0, math.ceil(min(ay, by, cy))), min(big - 1, math.floor(max(ay, by, cy))) + 1):
            line, deep, down_v, down_w = out[y], depth[y], (y - ay) * (cx - ax), (bx - ax) * (y - ay)
            for x in across:
                v = ((x - ax) * (cy - ay) - down_v) / area
                if v < 0:
                    continue
                w = (down_w - (by - ay) * (x - ax)) / area
                u = 1 - v - w
                if w < 0 or u < 0:
                    continue
                z = u * az + v * bz + w * cz
                if z > deep[x]:
                    deep[x] = z
                    shade = u * light[0] + v * light[1] + w * light[2]
                    red, green, blue = texture[int((u * av + v * bv + w * cv) * tall) % tall][int((u * au + v * bu + w * cu) * wide) % wide]
                    line[x] = [red * shade, green * shade, blue * shade]
    return out


def _quarter(model, name):
    """A CMPR texture at a quarter of its size, rows of (red, green, blue): each 4x4 block's average, straight from its data."""
    form, width, height, data = ms._texture(model, name)
    if form != ms.CMPR:
        raise ValueError(f"texture {name}: format {form}")
    rows = [[None] * (width // 4) for _ in range(height // 4)]
    order = ((y + dy, x + dx) for y in range(0, height // 4, 2) for x in range(0, width // 4, 2) for dy, dx in ((0, 0), (0, 1), (1, 0), (1, 1)))
    for (y, x), (a, b, bits) in zip(order, struct.iter_unpack(">HHI", data[:width * height // 2])):
        low, high = bits & 0x55555555, bits >> 1 & 0x55555555           # each pixel's number, 0-3, in two halves
        both, one, two = (low & high).bit_count(), (low & ~high).bit_count(), (high & ~low).bit_count()
        none = 16 - both - one - two
        # numbers 0 and 1 are the block's two colours; 2 and 3 are a third and two thirds between, or the middle and nothing
        p, q = (none + (2 * two + both) / 3, one + (two + 2 * both) / 3) if a > b else (none + two / 2, one + two / 2)
        full = p + q or 1
        rows[y][x] = [(p * (a >> s & m) + q * (b >> s & m)) / full * 255 / m for s, m in ((11, 31), (5, 63), (0, 31))]
    return rows


def picture(drawn, back):
    """The finished picture of a drawing(): SIZE rows of (red, green, blue)."""
    rows = []
    cover = [[0] * SIZE for _ in range(SIZE)]
    colours = [[None] * SIZE for _ in range(SIZE)]
    for y in range(SIZE):
        for x in range(SIZE):
            here = [p for row in drawn[y * FINE:(y + 1) * FINE] for p in row[x * FINE:(x + 1) * FINE] if p]
            if here:
                cover[y][x] = len(here) / FINE ** 2
                colours[y][x] = [sum(c) / len(here) for c in zip(*here)]
    line = _spread(cover, 1.6, lambda far: min(1, max(0, 1.9 - far)))
    glow = _spread(cover, 9, lambda far: max(0, 1 - far / 9) ** 1.3)
    for y in range(SIZE):
        row = []
        for x in range(SIZE):
            c = [k + (255 - k) * 0.9 * glow[y][x] for k in back[y][x]]
            if 1 < x < SIZE - 2 and 1 < y < SIZE - 2:
                c = [k + (o - k) * 0.85 * line[y][x] for k, o in zip(c, OUTLINE)]
                if cover[y][x]:
                    c = [k + (o - k) * cover[y][x] for k, o in zip(c, colours[y][x])]
            else:
                c = back[y][x]                                          # the frame
            row.append(tuple(min(255, max(0, round(k))) for k in c))
        rows.append(row)
    return rows


def _spread(cover, reach, strength):
    """Per pixel strength(distance to the nearest covered pixel), 0 beyond reach."""
    n = math.ceil(reach)
    steps = [(strength(math.hypot(dx, dy)), dx, dy) for dx in range(-n, n + 1) for dy in range(-n, n + 1) if math.hypot(dx, dy) <= reach]
    edge = [(x, y) for y in range(SIZE) for x in range(SIZE) if cover[y][x] >= 0.5]
    solid = set(edge)
    edge = [(x, y) for x, y in edge if not {(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)} <= solid]
    side = SIZE + 2 * n                                                 # with a border, so no step leaves the list
    out = [0.0] * side * side
    for x, y in solid:
        out[(y + n) * side + x + n] = 1.0
    steps = [(value, dy * side + dx) for value, dx, dy in steps if value > 0]
    for x, y in edge:
        here = (y + n) * side + x + n
        for value, step in steps:
            if value > out[here + step]:
                out[here + step] = value
    return [out[(y + n) * side + n:(y + n) * side + n + SIZE] for y in range(SIZE)]


def _tpl(rows):
    """Rows of (red, green, blue) as a .tpl of 256 colours: the box of colours that spreads most is split until there are 256."""
    pack = lambda c: 0x8000 | round(c[0] * 31 / 255) << 10 | round(c[1] * 31 / 255) << 5 | round(c[2] * 31 / 255)
    uses = Counter(c for row in rows for c in row)
    spread = lambda box: max((max(v) - min(v), k) for k, v in enumerate(zip(*box)))
    boxes = [(spread(list(uses)), list(uses))]
    while len(boxes) < 256:
        boxes.sort(key=lambda b: b[0][0] * len(b[1]) ** 0.5)
        (wide, k), box = boxes.pop()
        if not wide:
            break
        box.sort(key=lambda c: c[k])
        half = len(box) // 2
        boxes += [(spread(part), part) for part in (box[:half], box[half:])]
    colour = {}
    for _, box in boxes:
        count = sum(uses[c] for c in box)
        colour |= dict.fromkeys(box, pack([sum(c[k] * uses[c] for c in box) / count for k in range(3)]))
    return tpl_c8(SIZE, SIZE, [[colour[c] for c in row] for row in rows])


@functools.cache
def _background():
    return background([name for name in ms.PICTURES] + [f"TOOL_{name}" for name in ("GEO", "CARDINPUT")])


@functools.cache
def pictures():
    """{fossil number: its .tpl} for DRAWN."""
    return {s: _tpl(picture(stone(s), _background())) for s in progress.part(0.4, 1, DRAWN)}


@functools.cache
def riding_picture():
    """The Riding Spectrobe's .tpl."""
    return _tpl(picture(drawing(*riding_item.parts(), riding_item.TURN, riding_item.BRIGHT), _background()))


def install(db, log):
    """Give every fossil without a picture a drawn one, or the plain rock, and the Riding Spectrobe its picture and name. Call it last: other features look items up by
    the names changed here."""
    table = db.table("ItemTable")
    at = lambda row: 0x20 + row * 72 + 8                                # a row's internal name, 32 letters
    name = lambda row: bytes(table[at(row):at(row) + 32]).split(b"\0")[0].decode("latin1")

    def rename(row, new):
        table[at(row):at(row) + 32] = new.encode().ljust(32, b"\0")
    for row in range((len(table) - 0x20) // 72):
        if name(row) in (*MEMOS, RIDING_MEMO):
            rename(row, SPARE)
    for row in range(109, 145):                                         # S000-S033, then the two mineral pods
        s = row - 109
        if not name(row).startswith("STONE_"):
            raise SystemExit(f"ItemTable row {row}: expected a fossil, found {name(row)}")
        if s not in WITH_PICTURE:
            rename(row, MEMOS[DRAWN.index(s)] if s in DRAWN else ROCK)
    if name(riding_item.ROW) != riding_item.RAW_NAME:
        raise SystemExit(f"ItemTable row {riding_item.ROW}: expected {riding_item.RAW_NAME}, found {name(riding_item.ROW)}")
    rename(riding_item.ROW, RIDING_MEMO)
    riding_item.set_name(table)
    OUT_FILES[f"{FOLDER}/{RIDING_MEMO}.tpl"] = riding_picture()
    log.append(f"item boxes: {riding_item.NAME} got its name and a picture ({RIDING_MEMO}.tpl)")
    for memo, tpl in zip(MEMOS, pictures().values()):
        OUT_FILES[f"{FOLDER}/{memo}.tpl"] = tpl
    log.append(f"item boxes: {len(DRAWN)} fossils got a picture of their own (in Lost Memo files, which are all the same)")


def main():
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        raise SystemExit(__doc__)
    drawn = [ms._pixels(tpl) for tpl in (*pictures().values(), riding_picture())]
    drawn += [[[(0, 0, 0)] * SIZE] * SIZE] * (-len(drawn) % 8)
    rows = [b"\0" + bytes(v for p in drawn[n:n + 8] for c in p[y] for v in c) for n in range(0, len(drawn), 8) for y in range(SIZE)]
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    Path(sys.argv[1]).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 8 * SIZE, len(rows), 8, 2, 0, 0, 0))
                                  + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b""))


if __name__ == "__main__":
    main()
