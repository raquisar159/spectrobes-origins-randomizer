"""The game's own minimap of an area, and its walkable ground, as flat shapes in the same coordinates as the checks.

What it does:
  outline(STAGE) reads the area's minimap model (the MINI_MAP line of its STAGE/List file) from your
  unpacked game: the triangles of its floor and its outer edge, as (x, z) points. The Tracker tab
  draws the checks on it. ground(STAGE) gives everything the player can stand on, from the area's
  collision file: the game leaves side rooms and hidden corners off its own minimap, and many checks
  are there. On its own this lists every area's map, or one area's size.
  An area whose floors lie on top of each other (LEVELS) can be read level by level: levels(STAGE).

How to run (from the project folder):
  python tools/randomizer/area_maps.py              every area: triangles and size, or "no map"
  python tools/randomizer/area_maps.py WII_SOUGEN   only that area

Notes:
  The maps are game data: they are read on the player's computer each time and never saved, committed
  or packed. x grows to the right and z downwards (seen from above); the height is dropped.
  File formats: docs/game/formats.md, *Minimap models* and *Ground and wall meshes*.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import functools
import struct
from collections import Counter

from randomizer.gamedata import GAME, stage_hit_path, stage_list

NUMBERS = "BbHhf"                   # how a point's numbers are stored, by format number
# Areas with floors on top of each other, highest first: (name, lowest height in the game, lowest height in the map file).
# The two heights differ: the map file has its levels closer together. Desert Ruins 5 has its entrance at 0, most of
# the upper level at -80 and the lower one at -157. It is the only area where checks lie over or under another floor.
LEVELS = {"MEN_ISEKI_E": (("Upper level", -118, -50), ("Lower level", float("-inf"), float("-inf")))}
ONE_LEVEL = (("", float("-inf"), float("-inf")),)
STEEP = 0.2                         # ground leaning more than this (the height of its normal) is a cliff side
QUADS, TRIANGLES, STRIP, FAN = 0x80, 0x90, 0x98, 0xA0
FACE = struct.Struct(">16x16f64x")   # a ground or wall polygon: three corners and the normal, one per row, a fourth corner down the last column


def map_files():
    """{stage: path of its minimap model} for every area that has one."""
    out = {}
    for stg, txt in stage_list():
        path = GAME / txt
        if not path.is_file():
            continue
        for line in path.read_bytes().decode("shift_jis", "replace").splitlines():
            parts = line.split()
            if parts[:1] == ["MINI_MAP"] and len(parts) > 1:
                found = GAME / "STAGE" / "Fld" / parts[1].strip('"')
                if found.is_file():
                    out.setdefault(Path(stg).stem.removeprefix("STAGE_"), found)
    return out


def triangles(b):
    """Every triangle of a .brres model file, as three (x, y, z) points in the area's coordinates."""
    return [t for _, found in _models(b) for t in found]


def boxes(b):
    """The size each model of a .brres file states itself, (min x, y, z, max x, y, z): a check on triangles()."""
    return [struct.unpack_from(">6f", b, model + 0x74) for model, _ in _models(b)]


def _models(b):
    """[(where the model starts, its triangles)] of a .brres file."""
    u32 = lambda o: struct.unpack_from(">I", b, o)[0]
    u16 = lambda o: struct.unpack_from(">H", b, o)[0]

    def entries(o):         # a name index: [(name, offset)]
        return [(b[(s := o + u32(e + 8)):s + u32(s - 4)].decode("latin1"), o + u32(e + 12))
                for e in range(o + 24, o + 24 + 16 * u32(o + 4), 16)]
    out = []
    for kind, group in entries(u16(12) + 8):
        if not kind.startswith("3DModels"):
            continue
        for _, model in entries(group):
            def section(i):
                at = u32(model + 0x10 + 4 * i)
                return [q for _, q in entries(model + at)] if at else []
            # A piece's points are its own; the bone it hangs on (by number) moves, turns and sizes them into the area
            bones = {u32(q + 0x10): struct.unpack_from(">12f", b, q + 0x70) for q in section(1)}
            points = [_points(b, q) for q in section(2)]
            found = []
            for shape in section(10):
                m = bones[u32(shape + 8)]
                found += [tuple(tuple(m[i] * x + m[i + 1] * y + m[i + 2] * z + m[i + 3] for i in (0, 4, 8))
                                for x, y, z in t) for t in _shape(b, shape, points)]
            out.append((model, found))
    return out


def _points(b, q):
    data, xyz, fmt = (struct.unpack_from(">I", b, q + o)[0] for o in (8, 0x14, 0x18))
    fraction, stride, count = struct.unpack_from(">BBH", b, q + 0x1C)
    if not xyz:
        raise ValueError("points with only two numbers (not known here)")
    whole = 1 if NUMBERS[fmt] == "f" else 1 << fraction         # whole-number formats: that many fraction bits
    return [tuple(v / whole for v in struct.unpack_from(f">3{NUMBERS[fmt]}", b, q + data + stride * i))
            for i in range(count)]


def _shape(b, o, points):
    """The triangles of one polygon block, in its own coordinates: its vertex description, then drawing commands."""
    u16 = lambda at: struct.unpack_from(">H", b, at)[0]
    low, high = struct.unpack_from(">2I", b, o + 12)
    size, _, off = struct.unpack_from(">3I", b, o + 0x24)
    at, pts = o + 0x24 + off, points[u16(o + 0x48)]
    end = at + size
    fields = [("matrix", low >> i & 1) for i in range(9)] + [("point", low >> 9 & 3)]
    fields += [("other", low >> i & 3) for i in (11, 13, 15)] + [("other", high >> 2 * i & 3) for i in range(8)]
    fields = [(name, how) for name, how in fields if how]
    if any(how == 1 for name, how in fields if name != "matrix"):
        raise ValueError("values written in the drawing commands themselves (not known here)")
    out = []
    while at < end:
        op = b[at]
        if op == 0:                         # padding
            at += 1
            continue
        if op & 0xF8 in (0x20, 0x28, 0x30, 0x38):   # load a matrix: 4 bytes follow
            at += 5
            continue
        n, v = u16(at + 1), []
        at += 3
        for _ in range(n):
            for name, how in fields:
                if name == "matrix":
                    at += 1
                    continue
                if name == "point":
                    v.append(pts[b[at] if how == 2 else u16(at)])
                at += how - 1               # 2 = a one-byte index, 3 = a two-byte one
        op &= 0xF8
        if op == TRIANGLES:
            out += [tuple(v[i:i + 3]) for i in range(0, n - 2, 3)]
        elif op == STRIP:
            out += [tuple(v[i:i + 3]) for i in range(n - 2)]
        elif op == FAN:
            out += [(v[0], v[i], v[i + 1]) for i in range(1, n - 1)]
        elif op == QUADS:
            out += [t for i in range(0, n - 3, 4) for t in ((v[i], v[i + 1], v[i + 2]), (v[i], v[i + 2], v[i + 3]))]
        else:
            raise ValueError(f"drawing command {op:#x}")
    return out


def levels(stage):
    """The area's levels, highest first, as (name, lowest height in the game, lowest height in the map file)."""
    return LEVELS.get(stage, ONE_LEVEL)


def level_of(stage, y, column=1):
    """The number of the level (0 = the highest) that height y belongs to. column 2: y is a height in the map file."""
    return next(i for i, level in enumerate(levels(stage)) if y >= level[column])


def outline(path, stage=None, level=0):
    """(triangles, edges) of a minimap file as (x, z) points: edges are the lines only one triangle has.
    stage, level: only that level of the area."""
    solid = triangles(Path(path).read_bytes())
    if len(levels(stage)) > 1:
        solid = [t for t in solid if level_of(stage, sum(p[1] for p in t) / 3, 2) == level]
    flat = [tuple((round(p[0], 2), round(p[2], 2)) for p in t) for t in solid]
    flat = [t for t in dict.fromkeys(flat) if len(set(t)) == 3]
    sides = Counter(tuple(sorted(s)) for a, c, d in flat for s in ((a, c), (c, d), (d, a)))
    return flat, [s for s, n in sides.items() if n == 1]


def ground_faces(hit):
    """[(corners, normal)] of the ground in a .HIT file, mesh by mesh; each corner (x, y, z)."""
    out = {}
    for group in range(struct.unpack_from(">I", hit, 4)[0]):
        count, at = struct.unpack_from(">2I", hit, 0x10 + 0x10 * group)
        for record in range(at, at + 0x30 * count, 0x30):
            name = hit[record:record + 32].split(b"\0")[0].decode("ascii", "replace")
            if not name.startswith("GROUND"):
                continue
            faces, start = struct.unpack_from(">2I", hit, record + 32)
            for i in range(faces):
                f = FACE.unpack_from(hit, start + FACE.size * i)
                corners = [f[0:3], f[4:7], f[8:11]] + ([(f[3], f[7], f[11])] if f[15] > 3.5 else [])
                out.setdefault(name, []).append((corners, f[12:15]))
    return [face for found in out.values() for face in found]


@functools.cache
def ground(stage, level=None):
    """The area's walkable ground as polygons of (x, z) points; nothing if it isn't unpacked. Shared: don't change it.
    level: only that one of its levels."""
    for stg, txt in stage_list():
        if Path(stg).stem.removeprefix("STAGE_") == stage:
            path = GAME / "STAGE" / "Hit" / (stage_hit_path(txt) or "none")
            if not path.is_file():
                return []
            return [tuple((x, z) for x, _, z in corners)
                    for corners, normal in ground_faces(path.read_bytes()) if abs(normal[1]) >= STEEP
                    and (level is None or level_of(stage, sum(y for _, y, _ in corners) / len(corners)) == level)]
    return []


def beyond(shapes, flat):
    """The shapes that aren't wholly on the map's triangles: a few hundred to draw instead of thousands."""
    squares = {}                                        # the triangles by squares of 50: each corner looks at few
    for t in flat:
        (x0, x1), (z0, z1) = ((int(min(p[k] for p in t) // 50), int(max(p[k] for p in t) // 50)) for k in (0, 1))
        for i in range(x0, x1 + 1):
            for k in range(z0, z1 + 1):
                squares.setdefault((i, k), []).append(t)

    def covered(p):
        for a, b, c in squares.get((int(p[0] // 50), int(p[1] // 50)), ()):
            turns = [(u[0] - p[0]) * (v[1] - p[1]) - (v[0] - p[0]) * (u[1] - p[1]) for u, v in ((a, b), (b, c), (c, a))]
            if min(turns) >= 0 or max(turns) <= 0:
                return True
        return False
    known = {}
    for p in {p for s in shapes for p in s}:
        known[p] = covered(p)
    return [s for s in shapes if not all(known[p] for p in s)]


def main():
    if "-h" in sys.argv or "--help" in sys.argv:
        print(__doc__.split("\nDetails")[0])
        return
    files = map_files()
    for stage in sys.argv[1:] or files:
        if stage not in files:
            print(f"{stage}: no map")
            continue
        flat, edges = outline(files[stage])
        xs, zs = zip(*(p for t in flat for p in t))
        print(f"{stage}: {len(flat)} triangles, {len(edges)} edge lines, "
              f"x {min(xs):.0f} to {max(xs):.0f}, z {min(zs):.0f} to {max(zs):.0f}")


if __name__ == "__main__":
    main()
