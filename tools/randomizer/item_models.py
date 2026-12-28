"""The game's own 3D models of minerals, Rice Balls, fossils and Kyptos, with their colours painted on, for the Stone Markers.

What it does:
  A library for marker_scenes.py, which shows a placed item above an opened Stone Marker:
  - minerals and Rice Balls: the model that rises from a dig spot (ITEM/*.brres);
  - fossils, cleaned or not: the stone of the cleaning game (EXCAVATE/S0xxA_STONE.brres);
  - Kyptos: the winged drum without its stand, as at a dig spot (kyptos_models.py).
  file_for(row) says which file an item has (None: it has no model); shape(file) gives (mesh, texture).

How to run (from the project folder):
  a library: not run on its own.

Notes:
  Never commit what it makes: it holds parts of the game's own files.
  The disc has no stone for S015 and S029-S033. Doc: docs/randomizer/marker-scenes.md.

Details
  A marker's scene has one material with one plain texture, but the crystals mix two textures, one of them looked up
  by which way the surface faces the camera. So their colours are worked out here for the pose they are shown in
  (_Material does what the graphics chip's colour stages do), and painted on a texture in which every triangle has a
  place of its own. Left out: the tiny wobble of the shine (2 of 64 pixels). A mineral is
  see-through: the inside of its far walls, then its front, both with their edges drawn lighter; its metal beads are solid
  (_crystal). A Rice Ball too: the inside of its glass, its red balls and the outside of its glass, drawn in that order (marker_scenes.SeeThrough).
  The stones only have plain textures, but of 512x512; they are made half as big and put together in one.
  A Kyptos uses its picture eight times around the drum. Each time gets its own copy of the picture, with the shine of
  that side painted on it (_drum).
"""
import functools
import math
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer import kyptos_models, marker_scenes as ms
from randomizer.gamedata import GAME

MINERALS = "BLUE GREEN YELLOW ORANGE PINK RED PURPLE GOLD SILVER PEARL RAINBOW EVOLUTION".split()
NO_STONE = 15, *range(29, 34)
ROWS = {97 + i: f"ITEM/MINERAL_{name}.brres" for i, name in enumerate(MINERALS)}        # ItemTable row: file
ROWS |= {173: ROWS[108]}
ROWS |= {50 + i: f"ITEM/ONIGIRI_{i + 1}.brres" for i in range(4)}
ROWS |= {109 + s: f"EXCAVATE/S{s:03}A_STONE.brres" for s in range(29) if s not in NO_STONE}
ROWS |= {143 + i: f"EXCAVATE/MINERAL_0{i}_STONE.brres" for i in range(2)}
ROWS |= {146 + i: ROWS[109 + s] for i, s in enumerate((1, 8, 12, 17, 21, 25))}          # cleaned fossils
ROWS |= {row: f"{kyptos_models.FOLDER}G001{c}/G001{c}.brres" for row, c in zip(kyptos_models.ROWS, kyptos_models.LETTERS)}
FILES = tuple(dict.fromkeys(ROWS.values()))
TURN = 10, -22, 0                               # degrees, as the cards and the cube
FOSSIL_TURN = 10, 135                           # tilt, then around: their fronts face away, and the game's pictures turn them so
FINE = 4                                        # glass is painted this many times larger, then shrunk
BEADS = "MINE_PEARL_b"                          # the first texture of a mineral's metal beads: they stay solid
GLASS = 0.45, 0.75, 1.0                         # the tint of a Rice Ball's glass
BALLS, GLASS_TURN = "pSphere", (10, -68, 0)    # a Rice Ball: its red balls' bones; the flat side to the viewer
DRUM_TURN = 10, -22, 0                          # degrees, as the others
DRUM_LIGHT = 0.55                               # how light a Kyptos is where no light falls on it (its own: 0, the area's light)
SIZE = 128                                      # the painted texture: SIZE x SIZE
LIGHT, SHINE = ms._unit((0.3, 0.6, 0.75)), 24   # a light from above right behind the camera; how small its highlight is


def file_for(row):
    return ROWS.get(row)


@functools.cache
def shape(file, small=False):
    """(mesh in view space, texture) of one of FILES; small: a texture of 32 KB at most, not 64;
    a mineral's: 56 KB."""
    if file.startswith(kyptos_models.FOLDER):
        return _drum(ms.Model(kyptos_models.model(Path(file).stem[-1])), small)
    model = _model(file)
    return _stone(model, small) if file.startswith("EXCAVATE") else _painted(model, small)


@functools.lru_cache(maxsize=8)             # the big and the small texture of an item are made one after the other
def _model(file):
    return ms.Model((GAME / file).read_bytes())


@functools.lru_cache(maxsize=32)
def _posed(model, part):
    """A shape's triangles where its bone puts them, corners as (point, normal, colour, texture point)."""
    stand = model.world()[part.bone[2]]
    out = []
    for t in part.triangles():
        plain = ms._with_normals(t)
        out.append(tuple((ms._apply(stand, p), ms._unit(ms._apply(stand, n, False)), c[2], uv)
                         for (p, n, uv), c in zip(plain, t)))
    return out


# ---- crystals and Rice Balls: painted ----

class _Material:
    """The colour stages of a shape's material (GX "TEV"), for one point of its surface."""

    def __init__(self, model, part):
        d, at = model.d, part.material
        layers = at + ms._u32(d, at + 0x30)
        self.pictures = []
        self.first = ms._name(d, layers + ms._u32(d, layers))
        for i in range(ms._u32(d, at + 0x2C)):
            o = layers + 0x34 * i
            palette = ms._name(d, o + ms._u32(d, o + 4)) if ms._u32(d, o + 4) else None
            self.pictures.append(_pixels(model, ms._name(d, o + ms._u32(d, o)), palette))
        shader = at + struct.unpack_from(">i", d, at + 0x28)[0]
        bp, _ = _commands(d, shader + 0x20, 0x1E0)
        own, xf = _commands(d, at + ms._u32(d, at + 0x3C), 0x180)
        # per texture: looked up by the surface's direction, or by its texture point
        rows = [xf[0x1040 + i] >> 7 & 31 for i in range(len(self.pictures))]
        if set(rows) - {1, 5}:
            raise ValueError("a texture is looked up in an unknown way")
        self.by_direction = [row == 1 for row in rows]
        constant = [[v / 255 for v in (own[0xE0 + 2 * i, 1] & 0xFF, own[0xE1 + 2 * i, 1] >> 12 & 0xFF,
                                       own[0xE1 + 2 * i, 1] & 0xFF, own[0xE0 + 2 * i, 1] >> 12 & 0xFF)] for i in range(4)]
        self.stages = []
        for i in range(d[shader + 0xC]):
            order = bp[0x28 + i // 2] >> 12 * (i % 2)
            which = bp[0xF6 + i // 2] >> (14 if i % 2 else 4) & 31
            if which < 8:
                k = [(8 - which) / 8] * 3
            elif 12 <= which < 16:
                k = constant[which - 12][:3]
            elif which >= 16:
                k = [constant[which % 4][(which - 16) // 4]] * 3
            else:
                k = [0] * 3
            code = bp[0xC0 + 2 * i]
            if code >> 16 & 7 or code >> 22:                            # an offset, a subtraction, another target
                raise ValueError(f"colour stage {code:#x}")
            self.stages.append((order & 7 if order >> 6 & 1 else None, order >> 7 & 7, k,
                                [code >> s & 15 for s in (12, 8, 4, 0)], (1, 2, 4, 0.5)[code >> 20 & 3]))
        self.lights = []                                                # two: soft light, highlight
        for o in (at + 0x3F0, at + 0x404):
            own_colour, around = ([v / 255 for v in d[o + s:o + s + 3]] for s in (4, 8))
            self.lights.append((ms._u32(d, o + 12) & 1, own_colour, around))

    def colour(self, normal, vertex, uv, point=None):
        """(red, green, blue) 0-255 of a point: the direction it faces (x right, y up, z to the viewer), its colour
        (0-1 each) and its texture point."""
        x, y, z = normal
        soft = max(0, ms._dot(normal, LIGHT))
        shine = max(0, ms._dot(normal, HALFWAY)) ** SHINE
        lit = []
        for (painted, own, around), light in zip(self.lights, (0.6 * soft, shine)):
            lit.append([v * min(1, a + light) for v, a in zip(vertex if painted and vertex else own, around)])
        seen = []
        for picture, direction in zip(self.pictures, self.by_direction):
            u, v = (0.5 + 0.49 * x, 0.5 - 0.49 * y) if direction else uv
            high, wide = len(picture), len(picture[0])
            seen.append(picture[int(v * high) % high][int(u * wide) % wide])
        out, values = [0, 0, 0], {12: (1, 1, 1), 13: (0.5, 0.5, 0.5), 15: (0, 0, 0)}
        for texture, light, values[14], inputs, scale in self.stages:
            values[0], values[8] = out, seen[texture] if texture is not None else (0, 0, 0)
            values[10] = lit[light] if light < 2 else (0, 0, 0)
            a, b, c, plus = [values[i] for i in inputs]
            out = [min(1, max(0, scale * (p + i * (1 - m) + j * m))) for i, j, m, p in zip(a, b, c, plus)]
        return [255 * v for v in out]


HALFWAY = ms._unit((LIGHT[0], LIGHT[1], LIGHT[2] + 1))      # between the light and the viewer


def _commands(d, at, size):
    """Setup commands of the graphics chip: ({register: value}, {XF register: value}); the constant colours (which share
    their numbers with other colours) are under (number, 1)."""
    bp, xf, end = {}, {}, at + size
    while at < end:
        if d[at] == 0x61:
            value = ms._u32(d, at + 1) & 0xFFFFFF
            bp[(d[at + 1], 1) if value >> 23 and 0xE0 <= d[at + 1] < 0xE8 else d[at + 1]] = value
            at += 5
        elif d[at] == 0x10:
            for i in range(ms._u16(d, at + 1) + 1):
                xf[ms._u16(d, at + 3) + i] = ms._u32(d, at + 5 + 4 * i)
            at += 9 + 4 * ms._u16(d, at + 1)
        elif d[at] == 0:
            at += 1
        else:
            raise ValueError(f"setup command {d[at]:#x}")
    return bp, xf


def _pixels(model, name, palette=None):
    """A texture as rows of (red, green, blue), 0-1 each."""
    d, o = model.d, model.textures[name]
    width, height, form = ms._u16(d, o + 0x1C), ms._u16(d, o + 0x1E), ms._u32(d, o + 0x20)
    at, rows = o + ms._u32(d, o + 0x10), [[None] * width for _ in range(height)]
    if form == ms.CMPR:
        return [[tuple(v / 255 for v in p[:3]) for p in row] for row in ms.cmpr_rows(width, height, d[at:at + width * height // 2])]
    if form == ms.RGB5A3:
        for n, (y, x) in enumerate(_order(width, height, 4)):
            rows[y][x] = _rgb5a3(ms._u16(d, at + 2 * n))
    elif form == 6:                                                     # RGBA8: 16 x (alpha, red), 16 x (green, blue)
        for n, (y, x) in enumerate(_order(width, height, 4)):
            p = at + n // 16 * 64 + n % 16 * 2
            rows[y][x] = d[p + 1] / 255, d[p + 32] / 255, d[p + 33] / 255
    elif form == 9 and palette:                                         # C8: numbers in a list of colours
        p = model.parts["Palettes(NW4R)"][palette]
        colours, kind = p + ms._u32(d, p + 0x10), ms._u32(d, p + 0x18)
        if kind not in (1, 2):
            raise ValueError(f"palette format {kind}")
        for n, (y, x) in enumerate(_order(width, height, 4, 8)):
            v = ms._u16(d, colours + 2 * d[at + n])
            rows[y][x] = _rgb5a3(v) if kind == 2 else ((v >> 11) / 31, (v >> 5 & 63) / 63, (v & 31) / 31)
    else:
        raise ValueError(f"texture {name}: format {form}")
    return rows


def _order(width, height, tall, wide=4):
    """The (y, x) of a texture's pixels in the order they are stored: block by block."""
    return ((y, x) for by in range(0, height, tall) for bx in range(0, width, wide)
            for y in range(by, by + tall) for x in range(bx, bx + wide))


def _rgb5a3(v):
    return tuple((v >> s & 31) / 31 for s in (10, 5, 0)) if v >> 15 else tuple((v >> s & 15) / 15 for s in (8, 4, 0))


def _glass(model):
    """(mesh, texture) of a Rice Ball: see-through glass around red balls. The texture: above, the glass as the viewer
    sees it from the front and from behind; below, a ball by the direction it faces."""
    turn, half = ms._matrix((1, 1, 1), GLASS_TURN, (0, 0, 0)), SIZE // 2
    balls = [part for part in model.shapes if part.bone[0].startswith(BALLS)]
    glass = [t for part in model.shapes if part not in balls for t in _posed(model, part)]
    seen = [[(ms._apply(turn, c[0]), ms._apply(turn, c[1], False)) for c in t] for t in glass]
    low, high = ([f(c[0][k] for t in seen for c in t) for k in (0, 1)] for f in (min, max))
    scale = (half - 5) / max(h - v for v, h in zip(low, high))
    place = lambda p: ((p[0] - low[0]) * scale + 2, (high[1] - p[1]) * scale + 2)
    fine = half * FINE                                                  # painted this much larger: smooth edges
    sides, outside = [[[None] * fine for _ in range(fine)] for _ in range(2)], []       # front and back
    for t, corners in zip(glass, seen):
        back = sum(c[1][2] for c in corners) < 0
        (ax, ay), (bx, by), (cx, cy) = at = [place(c[0]) for c in corners]
        outside.append(tuple((p, n, ((x + 0.5 + back * half) / SIZE, (y + 0.5) / SIZE)) for (p, n, *_), (x, y) in zip(t, at)))
        ax, ay, bx, by, cx, cy = ((v + 0.5) * FINE - 0.5 for v in (ax, ay, bx, by, cx, cy))
        area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if abs(area) < 1e-6:
            continue
        for y in range(max(0, math.floor(min(ay, by, cy))), min(fine - 1, math.ceil(max(ay, by, cy))) + 1):
            for x in range(max(0, math.floor(min(ax, bx, cx))), min(fine - 1, math.ceil(max(ax, bx, cx))) + 1):
                v = ((x - ax) * (cy - ay) - (y - ay) * (cx - ax)) / area
                w = ((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / area
                if min(v, w, 1 - v - w) >= -1e-6:
                    sides[back][y][x] = _glass_colour(ms._unit([(1 - v - w) * i + v * j + w * k for i, j, k in zip(*(c[1] for c in corners))]))
    sides = [[[_mean([c for row in side[y * FINE:(y + 1) * FINE] for c in row[x * FINE:(x + 1) * FINE] if c])
               for x in range(half)] for y in range(half)] for side in sides]
    rows = []
    filled = [y for y in range(half) if any(sides[0][y]) and any(sides[1][y])]
    for y in range(half):                                               # around the shape: the nearest painted pixel
        y, row = min(filled, key=lambda f: abs(f - y)), []
        for side in sides:
            row += [side[y][min((i for i in range(half) if side[y][i]), key=lambda f: abs(f - x))] for x in range(half)]
        rows.append(row)
    red, edge = _Material(model, balls[0]), half / 2 - 2                # every ball has the same material
    for y in range(half):
        row = []
        for x in range(half):
            across, up = (x + 0.5 - half / 2) / edge, (half / 2 - y - 0.5) / edge
            far = max(1, math.hypot(across, up))
            across, up = across / far, up / far
            row.append((*red.colour((across, up, math.sqrt(max(0, 1 - across * across - up * up))), None, (0, 0)), 255))
        rows.append(row + [row[-1]] * half)
    red_mesh = []
    for part in balls:
        ball = []
        for t in _posed(model, part):
            ways = [ms._apply(turn, c[1], False) for c in t]
            ball.append(tuple((c[0], c[1], ((half / 2 + edge * x) / SIZE, (half + half / 2 - edge * y) / SIZE)) for c, (x, y, _) in zip(t, ways)))
        red_mesh.append((sum(ms._apply(turn, c[0])[2] for t in ball for c in t) / len(ball), ball))
    red_mesh = [t for _, ball in sorted(red_mesh, key=lambda b: b[0]) for t in ball]    # the furthest ball first
    inside = [tuple((p, tuple(-v for v in n), uv) for p, n, uv in reversed(t)) for t in outside]
    mesh = ms._posed(inside + red_mesh + outside, GLASS_TURN, ms.HALF)
    return ms.SeeThrough(mesh, (len(inside), len(red_mesh), len(outside))), ms._rgb5a3(rows)


def _mix(weights, parts):
    """The mean of three corners' values by these weights. sum() on purpose: see marker_scenes._apply."""
    a, b, c = weights
    return [sum((a * p, b * q, c * r)) for p, q, r in zip(*parts)]


def _mean(colours):
    return tuple(sum(c) / len(colours) for c in zip(*colours)) if colours else None


def _glass_colour(normal):
    """(red, green, blue, how solid: 0-255) of glass that faces this way: clear and a little blue; its rim and its
    highlight stand out."""
    rim = max(0, (0.72 - abs(normal[2])) / 0.72)                        # the flat sides count as facing the viewer
    shine = max(0, ms._dot(normal, HALFWAY)) ** (2 * SHINE)
    white = min(1, 0.15 + 0.3 * rim + 0.6 * shine)
    return (*(255 * (white + (1 - white) * v) for v in GLASS), 255 * (1 / 7 + 0.4 * rim))      # 7 steps of solid


def _crystal(colour, normal, inside, line):
    """(red, green, blue, how solid: 0-255) of a crystal's spot: clearest where it faces the viewer, its rim, its shine and
    its edges (line: 0-1) more solid and lighter. inside: the far wall, seen through the front; a little darker."""
    rim = max(0, (0.8 - abs(normal[2])) / 0.8)
    shine = 0 if inside else max(0, ms._dot(normal, HALFWAY)) ** (2 * SHINE)
    white = 0.4 * shine + (0.2 if inside else 0.45) * line
    dark = 0.9 if inside else 1.3
    return (*(min(255, dark * v + (255 - v) * white) for v in colour), 255 * min(1, 0.5 + 0.3 * rim + 0.25 * shine + 0.35 * line))


def _edges(triangles):
    """Per triangle, for the side across from each corner: does the crystal bend there (or end)?"""
    spot = lambda c: tuple(round(v, 3) for v in c[0])
    flat = [ms._unit(ms._cross(*([q - p for p, q in zip(t[0][0], t[i][0])] for i in (1, 2)))) for t in triangles]
    at = {}
    for t, normal in zip(triangles, flat):
        for i in range(3):
            at.setdefault(frozenset((spot(t[i - 2]), spot(t[i - 1]))), []).append(normal)
    return [[(ways := at[frozenset((spot(t[i - 2]), spot(t[i - 1])))]) and (len(ways) < 2 or min(ms._dot(normal, w) for w in ways) < 0.97)
             for i in range(3)] for t, normal in zip(triangles, flat)]


def _painted(model, small):
    """(mesh, texture) of a model with its colours worked out: every triangle gets half a square of the texture.
    A mineral is see-through: the inside of its far walls first, then its front."""
    if any(part.bone[0].startswith(BALLS) for part in model.shapes):
        return _glass(model)
    turn = ms._matrix((1, 1, 1), TURN, (0, 0, 0))
    todo = [(material, t) for part in model.shapes for material in [_Material(model, part)] for t in _posed(model, part)]
    tall = SIZE - 16 if small else SIZE
    cell = next(c for c in range(SIZE, 0, -1) if (SIZE // c) * (tall // c) >= math.ceil(len(todo) / 2))
    across = SIZE // cell
    if cell < 6:
        raise ValueError("too many triangles to paint")
    rows, mesh, long = [[(0, 0, 0, 0)] * SIZE for _ in range(tall)], [], cell - 4
    metal = [material.first == BEADS for material, _ in todo]
    bends = _edges([t for _, t in todo])
    for n, (material, t) in enumerate(todo):
        left, top, flip = n // 2 % across * cell, n // 2 // across * cell, n % 2
        corner = lambda i, j: ((left + (cell - 1 - i if flip else i) + 0.5) / SIZE, (top + (cell - 1 - j if flip else j) + 0.5) / tall)
        mesh.append(tuple((p, normal, corner(*at)) for (p, normal, _, _), at in zip(t, ((1, 1), (1 + long, 1), (1, 1 + long)))))
        normals = [ms._apply(turn, c[1]) for c in t]
        inside = sum(v[2] for v in normals) < 0                             # a far wall: we see its other side
        if inside:
            normals = [tuple(-v for v in normal) for normal in normals]
        colours = [[v / 255 for v in c[2]] if c[2] else None for c in t]
        points = [c[3] or (0, 0) for c in t]
        for j in range(cell):
            for i in range(cell - j if not flip else cell - j - 1):         # a pixel over the long side belongs to one
                weights = [(i - 1) / long, (j - 1) / long]
                weights = [1 - sum(weights), *weights]
                x, y = (left + cell - 1 - i, top + cell - 1 - j) if flip else (left + i, top + j)
                normal = ms._unit(_mix(weights, normals))
                colour = material.colour(normal, colours[0] and [max(0, v) for v in _mix(weights, colours)], _mix(weights, points))
                line = max([0] + [1 - w * long for w, bend in zip(weights, bends[n]) if bend]) if long >= 10 else 0
                rows[y][x] = (*colour, 255) if metal[n] else _crystal(colour, normal, inside, min(1, line))
    glass, solid = ([t for t, m in zip(mesh, metal) if m == which] for which in (False, True))
    walls = [tuple((p, tuple(-v for v in n), uv) for p, n, uv in reversed(t)) for t in glass]
    depth = lambda t: sum(ms._apply(turn, c[0])[2] for c in t)
    middle = sum(map(depth, glass)) / len(glass)
    layers = [part for part in (walls, [t for t in solid if depth(t) < middle], glass, [t for t in solid if depth(t) >= middle]) if part]
    return ms.SeeThrough(ms._posed(sum(layers, []), TURN, ms.HALF), [len(part) for part in layers]), ms._rgba8(rows)


# ---- Kyptos ----

def _drum(model, small):
    """(mesh, texture) of a Kyptos. The texture: eight copies of its picture, each used once per spot, so that a spot
    can have the shine of the way it faces. small: four copies, shared by the sides away from the viewer, and without
    the faces turned more than 45 degrees away: the item tilts 32 at most, so they are never seen."""
    (part,), turn = model.shapes, ms._matrix((1, 1, 1), DRUM_TURN, (0, 0, 0))
    material = _Material(model, part)
    material.lights = [(painted, own, [max(v, DRUM_LIGHT) for v in around]) for painted, own, around in material.lights]
    side, wide, tall = 128, 2 if small else 4, 2
    copies = [{} for _ in range(wide * tall)]                           # per copy: {(x, y): colour}
    todo = []
    for t in part.triangles(model.world()):
        normals = [ms._unit(ms._apply(turn, c[1], False)) for c in t]
        a, b, c = (ms._apply(turn, c[0]) for c in t)
        face = ms._cross([x - y for x, y in zip(c, a)], [x - y for x, y in zip(b, a)])
        if small and any(face) and ms._unit(face)[2] < -math.sqrt(0.5):
            continue
        todo.append((sum(n[2] for n in normals), t, normals))
    mesh = []
    for _, t, normals in sorted(todo, key=lambda x: -x[0]):             # what faces the viewer first
        spots = _spots([[v * side for v in c[3]] for c in t], side)
        copy = min(range(len(copies)), key=lambda i: sum(s in copies[i] for s in spots))
        for s, weights in spots.items():
            if s not in copies[copy]:
                vertex = [v / 255 for v in _mix(weights, [c[2] for c in t])] if t[0][2] else None
                copies[copy][s] = tuple(map(round, material.colour(ms._unit(_mix(weights, normals)), vertex, [(v + 0.5) / side for v in s])))
        left, top = copy % wide, copy // wide
        inside = lambda v: min(max(v, 0.5 / side), 1 - 0.5 / side)
        mesh.append(tuple((p, n, ((left + inside(u)) / wide, (top + inside(v)) / tall)) for p, n, _, (u, v) in t))
    pictures = [_filled(c, side) for c in copies]
    rows = [[p for picture in pictures[wide * j:wide * (j + 1)] for p in picture[y]] for j in range(tall) for y in range(side)]
    return ms._posed(mesh, DRUM_TURN, ms.HALF), _cmpr(rows)


def _spots(corners, side):
    """{(x, y): the three corners' weights} of the pixels whose middle is in a triangle."""
    (ax, ay), (bx, by), (cx, cy) = corners
    area, out = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay), {}
    if abs(area) < 1e-9:
        return out
    for y in range(max(0, math.floor(min(ay, by, cy))), min(side - 1, math.floor(max(ay, by, cy))) + 1):
        for x in range(max(0, math.floor(min(ax, bx, cx))), min(side - 1, math.floor(max(ax, bx, cx))) + 1):
            px, py = x + 0.5 - ax, y + 0.5 - ay
            v, w = (px * (cy - ay) - (cx - ax) * py) / area, ((bx - ax) * py - (by - ay) * px) / area
            if v >= 0 and w >= 0 and v + w <= 1:
                out[x, y] = 1 - v - w, v, w
    return out


def _filled(pixels, side):
    """Rows of a picture; an empty pixel takes the mean of its painted neighbours, ring by ring, so edges don't darken."""
    pixels, edge = dict(pixels), list(pixels)
    around = lambda s: [(s[0] + i, s[1] + j) for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    while edge:
        empty = {n for s in edge for n in around(s) if n not in pixels and 0 <= n[0] < side and 0 <= n[1] < side}
        new = {}
        for s in empty:
            near = [pixels[n] for n in around(s) if n in pixels]
            red, green, blue = zip(*near)
            new[s] = round(sum(red) / len(near)), round(sum(green) / len(near)), round(sum(blue) / len(near))
        pixels |= new
        edge = list(new)
    return [[pixels.get((x, y), (0, 0, 0)) for x in range(side)] for y in range(side)]


# ---- fossils ----

@functools.lru_cache(maxsize=16)
def _half(model, name, times):
    """A CMPR texture made smaller, `times` times by half: rows of (red, green, blue)."""
    if not times:
        form, width, height, data = ms._texture(model, name)
        if form != ms.CMPR:
            raise ValueError(f"texture {name}: format {form}")
        return ms.cmpr_rows(width, height, data)
    rows = (_half if times > 1 else _half.__wrapped__)(model, name, times - 1)      # the full size is too big to keep
    return [[((p[0] + q[0] + r[0] + s[0]) // 4, (p[1] + q[1] + r[1] + s[1]) // 4, (p[2] + q[2] + r[2] + s[2]) // 4)
             for p, q, r, s in zip(a[::2], a[1::2], b[::2], b[1::2])] for a, b in zip(rows[::2], rows[1::2])]


def _cmpr(rows):
    """Rows of (red, green, blue) as a CMPR texture: per 4x4 pixels the two ends of their colours and two between."""
    height, width, out = len(rows), len(rows[0]), bytearray()
    pack = lambda c: c[0] >> 3 << 11 | c[1] >> 2 << 5 | c[2] >> 3
    for by in range(0, height, 8):
        for bx in range(0, width, 8):
            for sy, sx in ((0, 0), (0, 4), (4, 0), (4, 4)):
                block = [p for y in range(4) for p in rows[by + sy + y][bx + sx:bx + sx + 4]]
                values = [2 * r + 4 * g + b for r, g, b in block]           # how light each is
                low, high = min(values), max(values)
                a, b = pack(block[values.index(high)]), pack(block[values.index(low)])
                if a <= b:                                              # one colour (a > b means "four colours")
                    out += struct.pack(">2HI", a, a, 0)
                    continue
                bits = 0
                for v in values:
                    bits = bits << 2 | (1, 3, 2, 0)[round(3 * (v - low) / (high - low))]
                out += struct.pack(">2HI", a, b, bits)
    return ms.CMPR, width, height, bytes(out)


def _stone(model, small_one):
    """(mesh, texture) of a fossil's stone. One texture becomes 256x256, more share one of 512x256 (small_one: 256x256)."""
    names = list(dict.fromkeys(part.texture for part in model.shapes))
    sizes = {n: tuple(ms._u16(model.d, model.textures[n] + o) for o in (0x1C, 0x1E)) for n in names}
    halves = dict.fromkeys(names, 1)
    small = lambda n: tuple(v >> halves[n] for v in sizes[n])
    wide = 256 if len(names) == 1 or small_one else 512
    faces = {n: sum(p.faces for p in model.shapes if p.texture == n) for n in names}
    while (places := _pack({n: small(n) for n in names}, wide, 256)) is None:
        halves[min(names, key=lambda n: (-small(n)[0] * small(n)[1], faces[n]))] += 1    # the biggest with fewest faces
    rows = [[(0, 0, 0)] * wide for _ in range(256)]
    for n, (x, y) in places.items():
        for i, row in enumerate(_half(model, n, halves[n])):
            rows[y + i][x:x + len(row)] = row
    mesh = []
    for part in model.shapes:
        (x, y), (w, h) = places[part.texture], small(part.texture)
        for t in _posed(model, part):
            shift = [math.floor(sum(c[3][k] for c in t) / 3) for k in (0, 1)]
            put = lambda uv: tuple((at + min(max((v - s) * size, 0.5), size - 0.5)) / full
                                   for at, v, s, size, full in zip((x, y), uv, shift, (w, h), (wide, 256)))
            mesh.append(tuple((p, normal, put(uv)) for p, normal, _, uv in t))
    around = ms._matrix((1, 1, 1), (0, FOSSIL_TURN[1], 0), (0, 0, 0))
    mesh = [tuple((ms._apply(around, p), ms._apply(around, n, False), uv) for p, n, uv in t) for t in mesh]
    return ms._posed(mesh, (FOSSIL_TURN[0], 0, 0), ms.HALF), _cmpr(rows)


def _pack(sizes, wide, tall):
    """{name: (x, y)} for pictures of these sizes in one of wide x tall, or None if they don't fit."""
    taken, places = [], {}
    for name, (w, h) in sorted(sizes.items(), key=lambda s: -s[1][0] * s[1][1]):
        spot = next(((x, y) for x in range(0, wide - w + 1, 64) for y in range(0, tall - h + 1, 64)
                     if all(x >= a + c or a >= x + w or y >= b + e or b >= y + h for a, b, c, e in taken)), None)
        if spot is None:
            return None
        taken.append((*spot, w, h))
        places[name] = spot
    return places
