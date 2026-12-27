"""3D models of the two team slot items, for Stone Markers and dig spots: the crystals of slot_picture.py, made solid.

What it does:
  A library of the Battle Team Slot (violet, silver, claw marks) and the Search Team Slot (teal, gunmetal, a paw print).
  Every size, colour and symbol comes from the approved drawing in slot_picture.py: a change there changes the models too.
  - shape(row): (mesh, texture) for an opened Stone Marker (marker_scenes.py)
  - dug_up(row): a model file (.brres) for a dig spot (dig_models.py), made from one of the player's own weapon files

How to run (from the project folder):
  python tools/randomizer/slot_models.py --png FILE    a picture of both from five sides, drawn on the computer

Notes:
  3D models for the slot items only (the passes show the rainbow cube); thin caps that look plated on, no
  lights, no outline, smooth; the crystal slightly see-through and no streak of light on the band (the drawings keep theirs).
  The claws and the paw stay with their own item.
  Never commit what dug_up makes: it holds parts of the game's own file.
  Docs: docs/randomizer/marker-scenes.md; docs/randomizer/fossils.md, *What a dug-up item looks like*.

Details
  Axes: x right, y up along the crystal, z towards the viewer. The crystal has six sides: across its middle the corners are
  (+-WIDE, 0) and (+-FACE, +-DEEP), so seen from the front it has the drawing's outline and front face. Only the depth is new.
  The back is the front turned half around: it has a slot too, and its symbol isn't mirrored.
  See-through: the solid metal is drawn first, then the inside of the crystal, then its outside. Each half of the crystal bulges
  outwards everywhere, so within one layer nothing covers anything else. The caps and the band are closed blocks.
  The texture is the drawing itself, straightened, in six pieces with a margin around each: the crystal's upper and lower half,
  the slot (larger), the caps and the band. RGBA8: with the 4 bits a colour that RGB5A3 has for see-through spots it would look grainy.
  At a dig spot: the same mesh and texture, upright, in the place of a blaster's (BASE). Its material is see-through by its texture,
  hides what is behind it and fades with the item already, so only the mesh, the picture and the sizes change. The file's second
  model (the blaster's other half) stays in the file and isn't drawn.
"""
import functools
import math
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer import marker_scenes as ms, slot_picture as sp, tracker
from randomizer.gamedata import GAME

LOOKS = {row: (colour, {tracker.SLOT: sp.SILVER, tracker.SEARCH: sp.GUNMETAL}[letter])
         for _, row, letter, colour, *_ in tracker.PASSES if letter in (tracker.SLOT, tracker.SEARCH)}
DEEP = 14.0                                     # half its thickness
TURN = 10, -22, -math.degrees(sp.TILT)          # degrees: as the other items, and leaning as in the drawing
ROUND = 32                                      # corners of the slot's circle
FLOOR, EDGE, TOP = 0.4, 0.9, 1.5                # how far the slot's floor, its rim's edges and the rim's top stand off the band
SOLID = 0.74                                    # how solid the crystal is (1 = not see-through)
WIDTH, HEIGHT = 128, 112                        # the texture: with 128 rows the biggest scene (S005) would pass marker_scenes.MOST
HALF = 56                                       # above this row the crystal, below it the rest
END = sp.LONG + sp.PLATE                        # the tip of a cap
BASE = "WEAPON/WEP_BG_S002_R.brres"              # the file dug_up starts from
TALL = 11.0                                     # its height at a dig spot, as a Kyptos
NEAR, FAR = 10.0, 35.0                          # between these heights the crystal is plain: fewer pixels
# The pieces: (middle column, first row with its margin, pixels per unit across, [(height in the drawing, row)])
PIECES = {
    "upper": (32, 0, 1.48, [(-sp.CAP, 2), (-FAR, 24), (-NEAR, 41), (-sp.BAND, 54)]),
    "lower": (96, 0, 1.48, [(sp.BAND, 2), (NEAR, 15), (FAR, 32), (sp.CAP, 54)]),
    "top": (96, 56, 2.2, [(-END, 57), (-sp.CAP, 76)]),
    "bottom": (96, 77, 2.2, [(sp.CAP, 78), (END, 97)]),
    "band": (96, 98, 1.95, [(-sp.BAND, 99), (sp.BAND, 111)])}
SLOT_AT, SLOT_SCALE = (32, 84), 26 / sp.SOCKET  # the slot's middle, pixels per unit


# ---- the texture ----

def _outline(v):
    """Half the drawing's width at this height."""
    far = abs(v)
    if far <= sp.BAND:
        return sp.WIDE - sp.CUT + sp.RAISED
    return sp._width(far) + sp.PLATE - max(0.0, far - sp.LONG) if far >= sp.CAP else sp._width(far)


def _line(points, value):
    """Where a value is on a line through [(value, result)]."""
    (a, p), (b, q) = next((pair for pair in zip(points, points[1:]) if value <= pair[1][0]), points[-2:])
    return p + (q - p) * (value - a) / (b - a)


def _on_crystal(piece, u, v):
    column, _, scale, rows = PIECES[piece]
    return (column + u * scale) / WIDTH, _line(rows, v) / HEIGHT


def _on_slot(u, v):
    return (SLOT_AT[0] + u * SLOT_SCALE) / WIDTH, (SLOT_AT[1] + v * SLOT_SCALE) / HEIGHT


def _drawn(u, v, colour, look, slot):
    """The drawing's colour at a point of the straight crystal; beside it, the nearest one."""
    if slot:
        r = math.hypot(u, v)
        near = min(1.0, (sp.SOCKET - 0.05) / r) if r else 1.0
        u, v = u * near, v * near
    else:
        most = max(0.0, _outline(v) - 0.05)
        u = min(max(u, -most), most)
    x, y = u * math.cos(sp.TILT) - v * math.sin(sp.TILT), u * math.sin(sp.TILT) + v * math.cos(sp.TILT)
    return sp.crystal(x, y, colour, look, slot) or look.metal


def _picture(colour, look):
    """The texture's rows of (red, green, blue, how solid: 0-255), nine samples a pixel."""
    places, rows = [(i + 0.5) / 3 for i in range(3)], []
    for y in range(HEIGHT):
        rows.append([])
        for x in range(WIDTH):
            slot, seen = y >= HALF and x < WIDTH / 2, []
            name = ("lower" if x >= WIDTH / 2 else "upper") if y < HALF else \
                max(("top", "bottom", "band"), key=lambda n: (PIECES[n][1] <= y, PIECES[n][1]))
            column, _, scale, heights = PIECES[name]
            back = [(row, v) for v, row in heights]
            for dy in places:
                v = min(max(_line(back, y + dy), heights[0][0] + 0.01), heights[-1][0] - 0.01)
                for dx in places:
                    seen.append(_drawn((x + dx - SLOT_AT[0]) / SLOT_SCALE, (y + dy - SLOT_AT[1]) / SLOT_SCALE, colour, look, True)
                                if slot else _drawn((x + dx - column) / scale, v, colour, look, False))
            solid = 255 * SOLID if y < HALF else 255
            rows[-1].append((*(min(255.0, sum(c[k] for c in seen) / 9) for k in range(3)), solid))
    return rows


def _rgba8(rows):
    """Rows of (red, green, blue, how solid) as an RGBA8 texture: per 4x4 pixels first how solid and red, then green and blue."""
    out = bytearray()
    for by in range(0, len(rows), 4):
        for bx in range(0, len(rows[0]), 4):
            block = [tuple(map(round, c)) for row in rows[by:by + 4] for c in row[bx:bx + 4]]
            out += bytes(v for r, _, _, a in block for v in (a, r)) + bytes(v for _, g, b, _ in block for v in (g, b))
    return ms.RGBA8, len(rows[0]), len(rows), bytes(out)


# ---- the shape ----

def _facing(points, places, out, normals=None):
    """A triangle whose front looks towards `out`: (point, normal, texture point) corners, clockwise."""
    a, b, c = points
    normal = ms._unit(ms._cross([x - y for x, y in zip(c, a)], [x - y for x, y in zip(b, a)]))
    order = (0, 1, 2) if ms._dot(normal, out) > 0 else (0, 2, 1)
    normal = normal if order[1] == 1 else tuple(-x for x in normal)
    return tuple((points[i], normals[i] if normals else normal, places[i]) for i in order)


def _quad(a, b, c, d, out):
    """Two triangles for four (point, texture point) corners in a row around it."""
    return [_facing([p for p, _ in t], [uv for _, uv in t], out) for t in ((a, b, c), (a, c, d))]


def _ring(piece, v, side, front, deep, at=None):
    """The front half of a section: its four corners from left to right. at: the height in the drawing, if another."""
    at = v if at is None else at
    wide = _outline(at) or 0.0
    edge = min(wide, sp.FACE if abs(at) <= sp.TIP else sp.FACE * max(0.0, sp.LONG - abs(at)) / (sp.LONG - sp.TIP))
    return [((x, -v, z), _on_crystal(piece, u, at)) for x, z, u in
            ((-side, 0, -wide), (-front, deep, -edge), (front, deep, edge), (side, 0, wide))]


def _between(one, two):
    """The faces between two sections (one of them may be a point)."""
    out = []
    for i in range(3):
        a, b, c, d = one[i], one[i + 1], two[i + 1], two[i]
        middle = [sum(p[k] for p, _ in (a, b, c, d)) for k in range(3)]
        out += _quad(a, b, c, d, (middle[0], 0, middle[2]))
    return [t for t in out if len({p for p, *_ in t}) == 3]


def _end(ring, up):
    """The flat face at an end of a piece of metal, in the colour of the metal's edge; half of it, as the rings."""
    return [t for t in _quad(*ring, (0, up, 0)) if len({p for p, *_ in t}) == 3]


def _slot():
    """The slot on the front: a round rim, its floor with the symbol."""
    base = DEEP + sp.RAISED
    inner = sp.SOCKET - sp.RIM
    # (radius, height, radius in the drawing), from the outside in
    circles = [(sp.SOCKET, DEEP - 0.1, sp.SOCKET - 0.2), (sp.SOCKET, base + EDGE, sp.SOCKET - 0.2),
               (inner + sp.RIM / 2, base + TOP, inner + sp.RIM / 2), (inner, base + EDGE, inner + 0.1), (inner, base + FLOOR, inner - 0.1)]
    ways = [(math.cos(a), math.sin(a)) for a in (2 * math.pi * i / ROUND for i in range(ROUND))]
    corner = lambda circle, way: ((circle[0] * way[0], circle[0] * way[1], circle[1]), _on_slot(circle[2] * way[0], -circle[2] * way[1]))
    mesh = []
    for a, b in zip(ways, ways[1:] + ways[:1]):
        for n, (one, two) in enumerate(zip(circles, circles[1:])):
            side = 1 if n < 2 else -1                                   # the inner half looks inwards
            out = ((a[0] + b[0]) * side, (a[1] + b[1]) * side, 0.5)
            mesh += _quad(corner(one, a), corner(one, b), corner(two, b), corner(two, a), out)
        (p, uv), (q, uw) = corner(circles[-1], a), corner(circles[-1], b)
        mesh.append(_facing([p, q, (0, 0, p[2])], [uv, uw, _on_slot(0, 0)], (0, 0, 1)))
    return mesh


@functools.cache
def solid():
    """The whole model's triangles, corners as (point, normal, texture point): (the metal, the crystal's outside)."""
    left = lambda far: min(1.0, (sp.LONG - far) / (sp.LONG - sp.TIP))   # how much of a section is left where it runs to a point
    thick, narrow = sp.PLATE / 2, sp.WIDE - sp.CUT                      # half as thick as drawn: a cap's corners stand out more here
    band = [_ring("band", v, narrow + sp.RAISED, sp.FACE + sp.RAISED / 2, DEEP + sp.RAISED) for v in (-sp.BAND, sp.BAND)]
    metal, crystal = _between(*band) + _end(band[0], 1) + _end(band[1], -1), []
    for up, cap, half in ((1, "top", "upper"), (-1, "bottom", "lower")):
        rings = [_ring(half, -up * far, side * left(far), sp.FACE * left(far), DEEP * left(far)) for far, side in
                 ((sp.BAND, narrow), (sp.CUT_FROM, sp.WIDE), *((far, sp.WIDE) for far in (NEAR, FAR, sp.TIP, sp.CAP)))]
        for one, two in zip(rings, rings[1:]):
            crystal += _between(one, two)
        size = left(sp.CAP)
        plate = _ring(cap, -up * sp.CAP, sp.WIDE * size + thick, sp.FACE * size + thick / 2, DEEP * size + thick)
        metal += _between(plate, _ring(cap, -up * END, 0, 0, 0)) + _end(plate, -up)
    turned = lambda v: (-v[0], v[1], -v[2])
    whole = lambda mesh: mesh + [tuple((turned(p), turned(n), uv) for p, n, uv in t) for t in mesh]
    return whole(metal + _slot()), whole(crystal)


def _layers():
    """The model in the order it is drawn: the metal, the inside of the crystal, its outside."""
    metal, outside = solid()
    return metal, [tuple((p, tuple(-v for v in n), uv) for p, n, uv in reversed(t)) for t in outside], outside


def _seen(turn):
    """The model in view space, turned this way."""
    layers = _layers()
    return ms.SeeThrough(ms._posed(sum(layers, []), turn, ms.HALF), [len(part) for part in layers], hides=True)


@functools.cache
def shape(row):
    """(mesh in view space, texture) of a slot item's ItemTable row."""
    return _seen(TURN), _rgba8(_picture(*LOOKS[row]))


# ---- the file for a dig spot ----

class _Layered(list):
    """A mesh whose layers have to be drawn in this order (marker_scenes.put looks at .layers)."""

    def __init__(self, layers):
        super().__init__(sum(layers, []))
        self.layers = [len(part) for part in layers]


class _Weapon(ms.Model):
    """BASE, as marker_scenes.put wants a scene: its one drawn shape holds the new item, in the model's own space."""
    depth = 1

    def __init__(self, data):
        super().__init__(data)
        self.weapon, self.main = self.shapes, self.shapes[0]
        material = self.main.material
        setup = material + ms._u32(data, material + 0x3C)
        if len(self.shapes) != 1 or not all(data.find(bytes.fromhex(c), setup, setup + 0x20) >= 0 for c in
                                            ("61F33F0000", "6140000017", "61410034A1")):    # draws all, hides, blends
            raise SystemExit(f"{BASE} isn't the file slot_models.py knows")

    def view(self, shape):
        return self.world()[shape.bone[2]]


def dug_up(row):
    """The .brres of a slot item for a dig spot: upright around (0, 0, 0), TALL high."""
    base, size = _Weapon((GAME / BASE).read_bytes()), TALL / (2 * END)
    mesh = _Layered([[tuple((tuple(v * size for v in p), n, uv) for p, n, uv in t) for t in part] for part in _layers()])
    out = bytearray(ms.put(base, mesh, shape(row)[1]))
    points = [c[0] for t in mesh for c in t]
    struct.pack_into(">6f", out, base.at + 0x4C + 0x28, *(f(p[k] for p in points) for f in (min, max) for k in range(3)))
    return bytes(out)


# ---- a look at them ----

VIEWS = [TURN, (0, 0, 0), (0, -60, 0), (35, 30, 0), (10, 158, TURN[2])]      # as in the scene, straight, from the side, from above, the back


def texels(texture):
    """Rows of (red, green, blue, how solid: 0-1) of a texture of ours."""
    _, width, height, data = texture
    rows = [[None] * width for _ in range(height)]
    spots = ((y, x) for by in range(0, height, 4) for bx in range(0, width, 4) for y in range(by, by + 4) for x in range(bx, bx + 4))
    for n, (y, x) in enumerate(spots):
        at = n // 16 * 64 + n % 16 * 2
        rows[y][x] = data[at + 1], data[at + 32], data[at + 33], data[at] / 255
    return rows


def draw(mesh, texture, size):
    """Rows of (red, green, blue): a mesh in view space as the scene's camera sees it, over stripes of sand and sky, fronts
    only, four samples a pixel."""
    rows, (_, width, height, _) = texels(texture), texture

    def texel(u, v):
        u, v = min(max(u * width - 0.5, 0), width - 1.001), min(max(v * height - 0.5, 0), height - 1.001)
        x, y = int(u), int(v)
        u, v = u - x, v - y
        a, b, c, d = rows[y][x], rows[y][x + 1], rows[y + 1][x], rows[y + 1][x + 1]
        return tuple((p * (1 - u) + q * u) * (1 - v) + (r * (1 - u) + s * u) * v for p, q, r, s in zip(a, b, c, d))
    fine = 2 * size
    tall = math.tan(math.radians(31.4 / 2)) * ms.HALF * 1.06
    depth, out = [[9.0] * fine for _ in range(fine)], [[(120, 160, 200) if (x + y) * 6 // fine % 2 else (190, 175, 140) for x in range(fine)]
                                                        for y in range(fine)]
    for t in mesh:
        at = [((p[0] / p[2] / tall + 1) * fine / 2, (1 - p[1] / p[2] / tall) * fine / 2, 1 / p[2]) for p, _, _ in t]
        (ax, ay, aw), (bx, by, bw), (cx, cy, cw) = at
        area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if area <= 1e-9:                                                # a back, or seen from its edge
            continue
        for y in range(max(0, math.ceil(min(ay, by, cy) - 0.5)), min(fine - 1, math.floor(max(ay, by, cy) - 0.5)) + 1):
            for x in range(max(0, math.ceil(min(ax, bx, cx) - 0.5)), min(fine - 1, math.floor(max(ax, bx, cx) - 0.5)) + 1):
                px, py = x + 0.5 - ax, y + 0.5 - ay
                j, k = (px * (cy - ay) - py * (cx - ax)) / area, ((bx - ax) * py - (by - ay) * px) / area
                i = 1 - j - k
                if min(i, j, k) < 0:
                    continue
                near = i * aw + j * bw + k * cw
                if 1 / near < depth[y][x]:
                    depth[y][x] = 1 / near
                    *colour, how = texel(*((i * aw * t[0][2][n] + j * bw * t[1][2][n] + k * cw * t[2][2][n]) / near for n in (0, 1)))
                    out[y][x] = tuple(how * v + (1 - how) * w for v, w in zip(colour, out[y][x]))
    return [[tuple(sum(c[n] for c in four) / 4 for n in range(3)) for four in zip(a[::2], a[1::2], b[::2], b[1::2])]
            for a, b in zip(out[::2], out[1::2])]


def main():
    if len(sys.argv) != 3 or sys.argv[1] != "--png":
        print(__doc__.split("\nDetails")[0])
        return
    from research.textures import png
    size, sheet = 300, []
    for row in LOOKS:
        _, texture = shape(row)
        views = [draw(_seen(turn), texture, size) for turn in VIEWS]
        sheet += [[c for view in views for c in view[y]] for y in range(size)]
    pixels = b"".join(bytes((*map(round, c), 255)) for line in sheet for c in line)
    Path(sys.argv[2]).write_bytes(png(size * len(VIEWS), len(sheet), pixels))
    print(f"{sys.argv[2]}: {len(_seen(TURN))} triangles each; as in the scene, straight, from the side, from above, the back")


if __name__ == "__main__":
    main()
