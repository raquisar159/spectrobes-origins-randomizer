"""3D models of our own, for items the game has no model for: so far the Lost Memos' floppy disk.

What it does:
  A library for dig_models.py. It turns a flat picture into a thin plate with that picture on both sides, as a
  model file (.brres) the game can load. It is made while building, from the player's own copy of the game.
  - memo_disk(): the Lost Memo as a floppy disk, from the picture the item box shows, with rounded corners and
    a real hole in its middle.
  - picture_plate(texels, width, height, depth, corner, hole): the general part, for any 64x64 picture.
  - cosmo_shield(): the game's Cosmo Shield with its disc not hidden (the only weapon model hidden in its file).

How to run (from the project folder):
  a library: dig_models.py uses it during a build. Not run on its own.

Notes:
  Never commit what it makes: it holds parts of the game's own files.
  Another model: write a function like memo_disk, give it an unused file of the disc in FILES, and add its item
  rows to MADE in dig_models.py. New files would move the disc's file table (docs/game/code-patches.md).

Details
  Writing a whole .brres isn't needed: the first model of a shield (WEP_SH_S018_R, part BUKI_00) has one material,
  one picture and one mesh, so its lists of points, directions, picture positions and triangles are overwritten with
  the shorter ones of a plate, and the bounding boxes with the plate's. Every size and place in the file stays.
  Its picture is 128x128 in CMPR (4 bits a pixel), the same 8192 bytes as 64x64 in RGB565 (16 bits a pixel), so a
  picture needs no compressing. The shield's second model stays in the file and isn't drawn.
  The plate's outline and its hole have the same number of points (ROUND), so strips of triangles join them.
  The memo picture shows the disk tilted, so it is straightened out with its four corners (DISK).
"""
import math
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer.gamedata import GAME
from randomizer.label_picture import tpl_read

SIZE = 64                                       # pixels per side of a model's picture
RGB565 = 4                                      # the texture format's number
MODEL, TEXTURE = 0x100, 0x4540                  # in the shield's file: its first model and its picture
POINTS, DIRECTIONS, CORNERS, MESH = 0x1040, 0x1360, 0x1760, 0xAE0       # the model's parts, from MODEL
COUNTS = 0x5C, 0xB20                            # where it says how many corners and faces it has
BOX = bytes.fromhex("c0263993c02aec963f91a3774039d263402ab7024087b19c")  # its bounding box, in three places
DISK = (17.6, 20.4), (91.4, 25.0), (113.4, 97.6), (34.4, 111.8)     # the disk's corners in the memo picture: top
                                                                    # left, top right, bottom right, bottom left
HOLE = 31.25 / 64, 23.25 / 64, 9.1 / 64         # the white circle in the straightened picture: its middle and a radius
                                                # that ends in the dark ring around it, so that no white is left
ROUND = 6                                       # points for each rounded corner; the hole has four times as many
COSMO_DISC = 0x12E0, 0x20C                      # in the Cosmo Shield's file: its second model, that model's bone


def outline(width, height, corner, hole):
    """The plate's edge as [(x, y, x direction, y direction)], clockwise from the top left, and the same for its hole
    (middle and radius as parts of the picture). Point i of one lies beside point i of the other."""
    edge, inner = [], []
    for side, (sx, sy) in enumerate(((-1, 1), (1, 1), (1, -1), (-1, -1))):
        for i in range(ROUND):
            turn = math.radians(180 - 90 * side - 90 * i / (ROUND - 1))
            dx, dy = math.cos(turn), math.sin(turn)
            edge.append((sx * (width / 2 - corner) + corner * dx, sy * (height / 2 - corner) + corner * dy, dx, dy))
            turn = math.radians(180 - 90 * side - 90 * (i + 0.5) / ROUND)
            dx, dy = math.cos(turn), math.sin(turn)
            x, y = (hole[0] + hole[2] * dx - 0.5) * width, (0.5 - hole[1] + hole[2] * dy) * height
            inner.append((x, y, -dx, -dy))              # its wall faces the middle
    return edge, inner


def picture_plate(texels, width, height, depth, corner, hole):
    """The .brres of a plate standing upright around (0, 0, 0), texels (64 rows of 64 RGB565 values) on its front and,
    seen through from behind, on its back. corner = the radius of its corners, hole = (x, y, radius) as parts of the
    picture. Its narrow sides show the picture's edge. Sizes below 16."""
    raw = bytearray((GAME / "WEAPON/WEP_SH_S018_R.brres").read_bytes())
    if raw[MODEL:MODEL + 4] != b"MDL0" or raw[TEXTURE:TEXTURE + 4] != b"TEX0" or raw.count(BOX) != 3:
        raise SystemExit("WEAPON/WEP_SH_S018_R.brres isn't the file made_models.py knows")

    def write(at, data):
        """Fill one part's data (it starts at the part's own +8, and ends with the part)."""
        size, _, start = struct.unpack_from(">3I", raw, at)
        if len(data) > size - start:
            raise SystemExit(f"made_models: {len(data)} bytes don't fit the {size - start} there")
        raw[at + start:at + size] = data.ljust(size - start, b"\0")

    x, y, z = width / 2, height / 2, depth / 2
    edge, inner = outline(width, height, corner, hole)
    n, flat = len(edge), edge + inner           # points: the front's edge and hole, then the same of the back
    points = [(p[0], p[1], pz) for pz in (z, -z) for p in flat]
    directions = [(0, 0, 1), (0, 0, -1)] + [(p[2], p[3], 0) for p in flat]
    write(MODEL + POINTS, struct.pack(f">{6 * len(flat)}h", *(round(v * 4096) for p in points for v in p)))
    write(MODEL + DIRECTIONS, struct.pack(f">{3 * len(directions)}h", *(round(v * 16384) for d in directions for v in d)))
    write(MODEL + CORNERS, struct.pack(f">{2 * len(flat)}H", *(
        round(v * 32768) for p in flat for v in (0.5 + p[0] / width, 0.5 - p[1] / height))))

    front, back, edge_side, hole_side = 0, 2 * n, 2, 2 + n      # first point of each face, first direction of each wall
    strips = [      # pairs of (point, direction) across a strip, clockwise seen from outside
        [((front + n + i, 0), (front + i, 0)) for i in range(n)],
        [((back + i, 1), (back + n + i, 1)) for i in range(n)],
        [((front + i, edge_side + i), (back + i, edge_side + i)) for i in range(n)],
        [((back + n + i, hole_side + i), (front + n + i, hole_side + i)) for i in range(n)],
    ]
    mesh = b""
    for strip in strips:
        corners = [c for pair in strip + strip[:1] for c in pair]
        mesh += struct.pack(">BH", 0x98, len(corners)) + bytes(v for p, d in corners for v in (p, d, p % (2 * n)))
    at = MODEL + MESH + 0x24
    room, used, start = struct.unpack_from(">3I", raw, at)
    if len(mesh) > room:
        raise SystemExit(f"made_models: {len(mesh)} bytes of triangles don't fit the {room} there")
    raw[at + start:at + start + room] = mesh.ljust(room, b"\0")     # zeros: the graphics chip skips them
    for at in COUNTS:
        struct.pack_into(">2I", raw, MODEL + at, 4 * (2 * n + 2), 4 * 2 * n)

    box = struct.pack(">6f", -x, -y, -z, x, y, z)
    raw = bytearray(bytes(raw).replace(BOX, box))
    struct.pack_into(">HHI", raw, TEXTURE + 0x1C, SIZE, SIZE, RGB565)
    pixels = b"".join(struct.pack(">4H", *texels[by + row][bx:bx + 4])          # blocks of 4x4
                      for by in range(0, SIZE, 4) for bx in range(0, SIZE, 4) for row in range(4))
    start = TEXTURE + struct.unpack_from(">I", raw, TEXTURE + 0x10)[0]
    raw[start:start + len(pixels)] = pixels
    return bytes(raw)


def straighten(rows, corners):
    """64x64 RGB565 values: the four-cornered part of a picture (rows of RGB565 values), made square."""
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = corners
    dx1, dx2, dx3 = x1 - x2, x3 - x2, x0 - x1 + x2 - x3
    dy1, dy2, dy3 = y1 - y2, y3 - y2, y0 - y1 + y2 - y3
    det = dx1 * dy2 - dx2 * dy1
    g, h = (dx3 * dy2 - dx2 * dy3) / det, (dx1 * dy3 - dx3 * dy1) / det     # how much the far side is smaller

    def pixel(u, v):
        w = g * u + h * v + 1
        px = ((x1 - x0 + g * x1) * u + (x3 - x0 + h * x3) * v + x0) / w
        py = ((y1 - y0 + g * y1) * u + (y3 - y0 + h * y3) * v + y0) / w
        c = rows[int(py)][int(px)]
        return c >> 11, c >> 5 & 63, c & 31

    out = []
    for y in range(SIZE):
        out.append([])
        for x in range(SIZE):           # the average of 3x3 places in each pixel
            seen = [pixel((x + (i + 0.5) / 3) / SIZE, (y + (j + 0.5) / 3) / SIZE) for i in range(3) for j in range(3)]
            r, green, b = (round(sum(c) / 9) for c in zip(*seen))
            out[-1].append(r << 11 | green << 5 | b)
    return out


def memo_disk():
    """The Lost Memo's floppy disk, as .brres bytes. All 30 memos have the same picture."""
    _, _, rows = tpl_read((GAME / "LAYOUT/common/info_win/item_pic/MEMO_001.tpl").read_bytes(), palette=1)
    return picture_plate(straighten(rows, DISK), 8, 8, 0.5, 0.7, HOLE)


def cosmo_shield():
    """The Cosmo Shield's file with its disc shown. The other two shields' discs are marked as visible in their files;
    this one's isn't, and only the animation SH_BUKI_01_on shows it, which doesn't run at a dig spot."""
    raw = bytearray((GAME / "WEAPON/WEP_SH_COZMO_R.brres").read_bytes())
    at = sum(COSMO_DISC) + 0x14
    if raw[COSMO_DISC[0]:][:4] != b"MDL0" or raw[at:at + 4] != bytes.fromhex("0000021F"):
        raise SystemExit("WEAPON/WEP_SH_COZMO_R.brres isn't the file made_models.py knows")
    raw[at + 2] |= 1                            # 0x21F -> 0x31F, as in the other two: 0x100 = visible
    return bytes(raw)


FILES = {"WEAPON/WEP_LN_C000.brres": memo_disk}     # a file of the disc the game never loads: what we put there
