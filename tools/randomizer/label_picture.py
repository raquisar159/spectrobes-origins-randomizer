"""Menu label pictures: new words for the pause menu, in the lettering of the game's own labels.

What it does:
  Library and preview tool. The pause menu's option labels are pictures (menu_fnt00-05.tpl in
  LAYOUT/cosmo_menu/top_menu/us.arc), not text. This builds a new label, "Key Items" for the
  7th row (menu_option.py), from letters cut out of those pictures and a K drawn in their style.
    tpl_read(data)            a C8 .tpl (RGB5A3 palette) as (width, height, rows of 16-bit colours)
    tpl_c8(width, height, rows)   the .tpl bytes for such a picture (laid out like the game's)
    label(files, pieces)      a 256x32 picture from LETTERS pieces, centred like the game's labels
    draw(shape)               a letter given as corner points, with the labels' fill and outline
    key_items(files)          the "Key Items" label (.tpl bytes); files = us.arc's {path: bytes}

How to run (from the project folder):
  python tools/randomizer/label_picture.py --png FILE   writes a preview: the 6 game labels and
                                                        the new one under them (3x size)

Notes:
  Letters the six labels have can be cut out: L i n e U p E q u m t M s o x c a v d I C l k
  D S y g (LETTERS); any other is drawn from corner points (K_SHAPE). English (us.arc) only.
  Format: docs/game/formats.md ("Texture (.tpl)"); the menu side: docs/game/menus.md ("Key Items label").

Details (how it works; not printed by --help):
  The labels' letters are slanted (0.2 px right per row up) and touch each other through their
  outline. Each is cut between two slanted lines at the thinnest join (column x at row 15, the middle
  of the letters); a cut can be moved for some rows (the y's tail runs under the S). All labels' letters stand on
  the same line, but the change from light to dark is at row 13, 14 or 15: a piece from a label with a lower one is
  recoloured (_recolour), not moved.
  Shadows are left out and one is made for the whole word (_shadow): cut ones show
  as stripes. Its place and softness are the best fit to the game's own. Where two pieces' pixels meet, the more opaque one wins.
  draw() works out each pixel from SUB x SUB points: inside the shape = fill (lighter above row SPLIT),
  up to 1 px outside it = outline (white at the top, grey at the bottom), else empty. The numbers are
  read off the I of "Items"; I_SHAPE is that letter, so a test can compare draw() with the game's.
  Colours are 16-bit RGB5A3 values; the palette is their sorted list (at most 256), padded with FFFF to
  a multiple of 16 as the game's are.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import functools
import struct
import zlib

W, H = 256, 32          # every label picture
SLANT, MID = 0.2, 15    # cut lines: x moves SLANT px right per row up from row MID
ROOM = 5                # empty columns left of a letter in its piece: the y's tail sticks out 3
SPACES = {" ": 7,       # as between "Excavated" and "Items"
          "thin": 2}    # before a y: its tail starts right under the letter before it, and they would run into each other
LABEL = "US/timg/menu_fnt0{}.tpl"

# letter (or run of letters): (label number, left cut, right cut, rows its dark half starts below SPLIT, {row: (left, right)
# where the cut is a plain column instead}), cut columns at row MID
LETTERS = {
    "e": (3, 183, 199, 0, {10: (185, 200), 11: (185, 199.8)}),       # Excavated It[e]ms, without two pixels of the t at its corner
    "y": (5, 38, 51, 2,              # S[y]stem Settings
          {**{y: (38, 54) for y in range(12)}, 12: (38, 53), 13: (38, 53), 14: (38, 52),
           **{y: (38, 51) for y in range(15, 23)}, **{y: (35, 51) for y in range(23, H)}}),
    "Items": (3, 164, 240, 0, {}),   # Excavated [Items]
}
# Drawn letters: corner points (x, y) of the fill, upright (draw() slants them); y as in the picture.
TOP, FOOT, STEM, SPLIT = 6.2, 24.0, 4.6, 13      # a capital's top and foot, stem width, first dark row
I_SHAPE = [(0, TOP), (STEM, TOP), (STEM, FOOT), (0, FOOT)]
K_SHAPE = [(0, TOP), (STEM, TOP), (STEM, 12.4), (9.6, TOP), (15.4, TOP), (8.9, 14.4), (15.8, FOOT), (10.0, FOOT),
           (5.7, 17.7), (STEM, 18.9), (STEM, FOOT), (0, FOOT)]
SUB = 6                                          # points per pixel, each way
KEY_ITEMS = ["K", "e", "thin", "y", " ", "Items"]


def tpl_read(data, palette=2):
    """(width, height, rows of RGB5A3 values) of a one-picture .tpl in format C8 (9) with an RGB5A3
    palette, the format of the menu labels. palette=1: with an RGB565 one (the item pictures)."""
    img, pal = struct.unpack(">II", data[0xC:0x14])
    h, w, fmt, at = struct.unpack(">HHII", data[img:img + 12])
    count, _, _, pfmt, pat = struct.unpack(">HBBII", data[pal:pal + 12])
    assert fmt == 9 and pfmt == palette, f"not C8 with palette format {palette} (format {fmt}, palette {pfmt})"
    colours = struct.unpack(f">{count}H", data[pat:pat + 2 * count])
    rows = [[0] * w for _ in range(h)]
    for by in range(0, h, 4):                       # 8x4 blocks, left to right, then down
        for bx in range(0, w, 8):
            for y in range(4):
                rows[by + y][bx:bx + 8] = [colours[i] for i in data[at:at + 8]]
                at += 8
    return w, h, rows


def tpl_c8(w, h, rows):
    """The .tpl bytes of a picture (rows of RGB5A3 values; w a multiple of 8, h of 4), C8 with
    its sorted colours as the palette, padded with FFFF to a multiple of 16. Laid out like the
    game's labels (which it rebuilds byte for byte): palette header at 0x14, palette at 0x20,
    picture header after it, pixels 0x40 after that."""
    colours = sorted({v for r in rows for v in r})
    assert len(colours) <= 256, f"{len(colours)} colours: C8 holds 256"
    index = {v: i for i, v in enumerate(colours)}
    colours += [0xFFFF] * (-len(colours) % 16)          # the game pads its palettes like this
    palette = struct.pack(f">{len(colours)}H", *colours)
    img = 0x20 + len(palette)
    head = struct.pack(">III", 0x0020AF30, 1, 0xC) + struct.pack(">II", img, 0x14)
    head += struct.pack(">HBBII", len(colours), 0, 0, 2, 0x20)
    pixels = bytearray()
    for by in range(0, h, 4):
        for bx in range(0, w, 8):
            for y in range(4):
                pixels += bytes(index[v] for v in rows[by + y][bx:bx + 8])
    image = struct.pack(">HHII", h, w, 9, img + 0x40) + struct.pack(">IIII", 0, 0, 1, 1)
    image += struct.pack(">fBBBB", 0.0, 0, 0, 0, 0)
    return head + palette + image.ljust(0x40, b"\0") + bytes(pixels)


def alpha(v):
    """0-255 opacity of an RGB5A3 value."""
    return 255 if v & 0x8000 else ((v >> 12) & 7) * 255 // 7


def _grey(v, a=255):
    """The RGB5A3 value of grey v (0-255) with opacity a (0-255)."""
    if a > 240:
        return 0x8000 | (round(v * 31 / 255) * 0x421)
    return (round(a * 7 / 255) << 12) | (round(v * 15 / 255) * 0x111)


def _is_shadow(v):
    """A see-through black pixel."""
    return not v & 0x8000 and not v & 0xFFF


def _outline(y):
    """The outline's grey on this row."""
    return max(0x84, min(0xEE, 0xEE - 0x11 * (y - 10)))


def _fill(y):
    return 0x5A if y < SPLIT else 0x31


def _recolour(v, y, low):
    """Pixel v of row y from a label whose colours sit `low` rows lower, as it would be in ours. Each pixel is a mix of fill and outline."""
    old, new = _fill(y - low), _fill(y)
    grey = (v & 31) * 255 / 31 if v & 0x8000 else (v & 15) * 17
    part = min(1, max(0, (grey - old) / (_outline(y - low) - old)))
    dark = min(0, grey - old)                                   # the fill is a little darker in places
    return _grey(max(0, new + dark + part * (_outline(y) - new)), alpha(v))


def _cut(rows, left, right, low=0, columns=None):
    """(width, piece): the pixels of a label between two slanted cut lines, without shadow, recoloured if its
    dark half starts `low` rows lower; None = not part."""
    piece = [[None] * W for _ in range(H)]
    for y in range(H):
        off = SLANT * (MID - y)
        lo, hi = (columns or {}).get(y, (left + off, right + off))
        for x in range(W):
            if lo <= x < hi and not _is_shadow(rows[y][x]):
                piece[y][x - left + ROOM] = _recolour(rows[y][x], y, low) if low else rows[y][x]
    return right - left, piece


def _over(dest, piece, at):
    """Draw piece into dest shifted `at` px right; the more opaque pixel wins."""
    for y in range(H):
        for x, v in enumerate(piece[y]):
            X = x + at
            if v is not None and 0 <= X < W and (dest[y][X] is None or alpha(v) > alpha(dest[y][X])):
                dest[y][X] = v


def draw(shape):
    """(width, piece) of a letter from its corner points, in the labels' style (Details)."""
    points = [(x + ROOM + 1 + SLANT * (MID - y), y) for x, y in shape]
    edges = list(zip(points, points[1:] + points[:1]))

    def inside(x, y):
        return sum((ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay)
                   for (ax, ay), (bx, by) in edges) % 2 == 1

    def near(x, y):
        """Within 1 px of the shape."""
        for (ax, ay), (bx, by) in edges:
            dx, dy = bx - ax, by - ay
            t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
            if (x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2 <= 1:
                return True
        return False
    width = round(max(x for x, _ in shape)) + 1
    piece = [[None] * W for _ in range(H)]
    for y in range(H):
        line, fill = _outline(y), _fill(y)
        for x in range(width + ROOM + 6):
            greys = []
            for i in range(SUB * SUB):
                px, py = x + (i % SUB + 0.5) / SUB, y + (i // SUB + 0.5) / SUB
                if inside(px, py):
                    greys.append(fill)
                elif near(px, py):
                    greys.append(line)
            a = 255 * len(greys) // (SUB * SUB)
            if a >= 20:
                piece[y][x] = _grey(sum(greys) / len(greys), a)
    return width, piece


def _shadow(rows):
    """The word with the labels' shadow under it: 2 px right and 3 down, soft, at most 2/7 opaque. A letter's see-through edge lies
    over the shadow of the one before it, as in the game's labels; an edge cut out with a shadow under it is darker already."""
    solid = [[0 if v is None else alpha(v) / 255 for v in r] for r in rows]
    soft = [(i, j, (4 - 3 * abs(i)) * (4 - 3 * abs(j)) / 36) for i in (-1, 0, 1) for j in (-1, 0, 1)]
    out = [list(r) for r in rows]
    for y in range(H):
        for x in range(W):
            v = rows[y][x]
            if v is None or alpha(v) < 255 and (v & 15) * 17 > _outline(y) - 12:
                part = sum(k * solid[y - 3 + j][x - 2 + i] for i, j, k in soft if 0 <= y - 3 + j < H and 0 <= x - 2 + i < W)
                if v is None or not alpha(v):
                    out[y][x] = round(2 * part) << 12
                else:
                    a = alpha(v) / 255
                    both = a + part * 2 / 7 * (1 - a)
                    out[y][x] = _grey((v & 15) * 17 * a / both, 255 * both)
    return out


@functools.cache
def _drawn_k():
    return draw(K_SHAPE)


def _piece(files, name):
    if name in SPACES:
        return SPACES[name], [[None] * W for _ in range(H)]
    if name == "K":
        return _drawn_k()
    n, left, right, low, columns = LETTERS[name]
    return _cut(tpl_read(files[LABEL.format(n)])[2], left, right, low, columns)


def label(files, pieces):
    """A 256x32 picture (rows of RGB5A3 values) of the pieces side by side, centred."""
    parts = [_piece(files, p) for p in pieces]
    width = sum(w for w, _ in parts)
    assert width <= W, f"too wide: {width} px"
    out = [[None] * W for _ in range(H)]
    at = (W - width) // 2 + 2 - ROOM
    for w, piece in parts:
        _over(out, piece, at)
        at += w
    return [[0 if v is None else v for v in r] for r in _shadow(out)]


def key_items(files):
    """The "Key Items" label as .tpl bytes."""
    return tpl_c8(W, H, label(files, KEY_ITEMS))


def png(rows, scale=3, bg=(40, 60, 90)):
    """PNG bytes of RGB5A3 rows drawn over a dark blue background."""
    def rgb(v):
        if v & 0x8000:
            return [((v >> s) & 31) * 255 // 31 for s in (10, 5, 0)], 1.0
        return [((v >> s) & 15) * 17 for s in (8, 4, 0)], alpha(v) / 255
    raw = bytearray()
    for r in rows:
        line = bytearray()
        for v in r:
            c, a = rgb(v)
            line += bytes(int(c[i] * a + bg[i] * (1 - a)) for i in range(3)) * scale
        raw += (b"\0" + line) * scale
    chunk = lambda t, b: struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b))
    w = len(rows[0]) * scale
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, len(rows) * scale, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw))) + chunk(b"IEND", b""))


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] != "--png":
        print(__doc__.split("\nDetails")[0])
        raise SystemExit(0)
    from randomizer.gamedata import GAME
    from randomizer.menu_option import ARC
    from research.layouts import u8_files
    files = dict(u8_files((GAME / ARC).read_bytes()))
    rows = []
    for n in range(6):
        rows += tpl_read(files[LABEL.format(n)])[2]
    rows += tpl_read(key_items(files))[2]
    Path(sys.argv[2]).write_bytes(png(rows))
    print(f"wrote {sys.argv[2]}")
