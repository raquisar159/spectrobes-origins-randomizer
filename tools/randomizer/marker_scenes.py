"""Stone Marker scenes: an opened marker shows the item it really gives, not its original weapon.

What it does:
  A library for placed_items.py. Each marker's scene file holds the stone and, as part of one model, its original
  weapon. install() puts a changed copy of that file in the build, with the placed item in the weapon's place:
  - a weapon: its own 3D model, seen the way the game shows it at its own marker;
  - a Lost Memo: the floppy disk; another player's item: the Archipelago ring;
  - a mineral, Rice Ball, fossil or Kyptos: the game's own 3D model of it (item_models.py);
  - a Battle or Search Team Slot: a crystal of our own (slot_models.py);
  - anything else: the item box's picture on a card. No picture, one that is only known in play
    (Progressive Shard), or a pass (Doldogo, Village, Bridge, Cave): a rainbow cube.
  The stone, its light, the camera and the movement stay the game's own. No machine code, no script change.

How to run (from the project folder):
  a library: placed_items.py calls install during a build. Not run on its own.

Notes:
  Never commit what it makes: it holds parts of the game's own files.
  A marker that gives its own weapon keeps its file, and so do all of them with the option monuments off.
  Doc: docs/randomizer/marker-scenes.md.

Details
  The scenes' cameras stand at very different distances (a blaster's is much closer than an axe's), so an item is
  placed by what the camera sees: points are kept in "view" space (right, up, depth; the item's middle at depth 1)
  as they are at frame FRAME, when item and camera stand still, and put back through the target scene's camera and
  bones. The same picture on the screen comes out at every marker.
  A mesh here is [((point, normal, texture point) x 3)], front faces clockwise. put() writes it over the
  weapon's biggest shape and empties its other shapes: the material stays, so the fade and the flash work as before.
  New data goes where only the weapon's data was if it fits, else to the end of the file (offsets count from their
  own header). Triangles are written as strips: about half the size.
  See-through items (SeeThrough: Rice Balls, slot items) also change the material: _see_through().
"""
import functools
import math
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer import ap_item, dig_models, made_models, progress, tracker
from randomizer.gamedata import GAME, OUT_FILES

FOLDER = "STAGE/Gimmick/Fld"
SCENES = {name.rpartition("_")[2]: f"{FOLDER}/{name}.brres" for name in (       # the Spectrobe on the stone: its file
    *(f"01Wiitera/STG1_{n}" for n in "01_S027 04_S023 05_S004 06_S016 07_S007 09_S024 10_S012".split()),
    *(f"02Doldogo/STG2_{n}" for n in "02_S014 03_S003 06_S019 07_S025 08_S001 09_S018".split()),
    *(f"03Kogoeria/STG3_{n}" for n in "02_S010 05_S011 06_S008 10_S009".split()),
    *(f"04Menahut/STG4_{n}" for n in "01_S021 03_S020 05_S005 06_S013 07_S017 08_S022 09_S033".split()),
    *(f"05Slayso/STG5_{n}" for n in "01_S028 03_S026 06_S029 10_S030 14_S031 17_S032".split()),
    *(f"06Barmudo/STG6_{n}" for n in "01_S002 03_S006 05_S000".split()))}
LIKE = {"SW": "S027", "LN": "S007", "AX": "S011", "GL": "S001", "GN": "S010", "SH": "S000"}     # weapons without a
                                                # marker of their own are held like the weapon of this one
FILES = {w: f"WEAPON/WEP_{w}_R.brres" for w in dig_models.WEAPONS if w[3:] not in SCENES}       # and come from here
CUBE = "ITEM/CUBE.brres"
# The item pictures a card may need, beside the TOOL_ ones of the tracker (setup.py unpacks them)
PICTURES = (*(f"DRUG_ONIGIRY_{n}" for n in ("LOW", "MID", "HIGH", "FULL")), *(f"GEAR_{n:03}" for n in range(6, 12)),
            *(f"MINERAL_{n}" for n in ("BLUE", "EVOLUTION", "GOLD", "GREEN", "ORANGE", "PEARL", "PINK", "PURPLE",
                                       "RAINBOW", "RED", "SILVER", "YELLOW")),
            *(f"STONE_{n}" for n in ("S001", "S008", "S012", "S017", "S021", "S025", "UNKNOWN")))
FRAME = 290                                     # the item stands still from frame 270 until it goes (300-327)
MOST = 410_000                                  # bytes: a scene of 409 KB loads and plays well
RGB565, RGB5A3, RGBA8, CMPR = 4, 5, 6, 14                 # texture formats
WEAPON_BONES = "BUKI", "WEP"                    # how the names of the bones that carry the weapon start
FULL, HALF = 0.92, 0.62                         # how much of the screen's height an item may fill: weapons, the rest

_u32 = lambda d, o: struct.unpack_from(">I", d, o)[0]
_u16 = lambda d, o: struct.unpack_from(">H", d, o)[0]
_floats = lambda d, o, n: struct.unpack_from(f">{n}f", d, o)


# ---- reading a .brres ----

def _name(d, o):
    return d[o:o + _u32(d, o - 4)].decode("latin1")


def _group(d, o):
    """{name: offset} of one index group, in file order."""
    entries = (o + 8 + 16 * i for i in range(1, _u32(d, o + 4) + 1))
    return {_name(d, o + _u32(d, e + 8)): o + _u32(d, e + 12) for e in entries}


def _matrix(scale, turn, move):
    """Scale, then turn about x, y, z (degrees), then move, as three rows of four."""
    (sx, cx), (sy, cy), (sz, cz) = ((math.sin(math.radians(a)), math.cos(math.radians(a))) for a in turn)
    rows = ((cy * cz, sx * sy * cz - cx * sz, cx * sy * cz + sx * sz),
            (cy * sz, sx * sy * sz + cx * cz, cx * sy * sz - sx * cz), (-sy, sx * cy, cx * cy))
    return [[v * s for v, s in zip(row, scale)] + [t] for row, t in zip(rows, move)]


def _times(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) + (a[i][3] if j == 3 else 0) for j in range(4)] for i in range(3)]


def _apply(m, p, move=True):
    # sum() on purpose, here and in _dot: it rounds better than + and +, and the files must come out the same every time
    x, y, z = p
    if move:
        return tuple([sum((a * x, b * y, c * z)) + d for a, b, c, d in m])
    return tuple([sum((row[0] * x, row[1] * y, row[2] * z)) + 0 for row in m])


def _cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def _dot(a, b):
    return sum((a[0] * b[0], a[1] * b[1], a[2] * b[2]))


def _unit(v):
    size = math.sqrt(_dot(v, v)) or 1.0
    return tuple(x / size for x in v)


def _inverse(m):
    a, b, c = ([row[k] for row in m] for k in range(3))
    size = _dot(a, _cross(b, c))
    rows = [[v / size for v in _cross(*pair)] for pair in ((b, c), (c, a), (a, b))]
    at = [row[3] for row in m]
    return [row + [-_dot(row, at)] for row in rows]


def _between(keys, frame):
    """The value at a frame of [(frame, value)]: a straight line between two keys is close enough."""
    last = keys[0]
    for key in keys:
        if key[0] > frame and key[0] > last[0]:
            return last[1] + (key[1] - last[1]) * (frame - last[0]) / (key[0] - last[0])
        last = key
    return last[1]


def _track(d, o, form, frame):
    """One number of a CHR0 animation at a frame; form = how it is stored (1-3 keys, 4-6 one value per frame)."""
    if form == 6:
        return _floats(d, o + 4 * frame, 1)[0]
    if form > 3:
        step, base = _floats(d, o, 2)
        return base + step * (d[o + 8 + frame] if form == 4 else _u16(d, o + 8 + 2 * frame))
    if form == 3:
        return _between([_floats(d, o + 8 + 12 * i, 2) for i in range(_u16(d, o))], frame)
    step, base = _floats(d, o + 8, 2)
    if form == 1:
        words = [_u32(d, o + 16 + 4 * i) for i in range(_u16(d, o))]
        return base + step * _between([(w >> 24, w >> 12 & 0xFFF) for w in words], frame)
    keys = [struct.unpack_from(">hH", d, o + 16 + 6 * i) for i in range(_u16(d, o))]
    return base + step * _between([(at / 32, v) for at, v in keys], frame)


class Model:
    """The first model of a .brres file: its bones, and its shapes as [Shape]."""

    def __init__(self, data):
        self.d = d = data
        if d[:4] != b"bres":
            raise ValueError("not a .brres file")
        self.parts = {name: _group(d, o) for name, o in _group(d, _u16(d, 12) + 8).items()}
        self.at = o = next(iter(self.parts["3DModels(NW4R)"].values()))
        if _u32(d, o + 8) != 11:
            raise ValueError("not model version 11")
        self.textures = self.parts.get("Textures(NW4R)", {})
        section = lambda i: _group(d, o + _u32(d, o + 0x10 + 4 * i)) if _u32(d, o + 0x10 + 4 * i) else {}
        commands, bones, *arrays = (section(i) for i in range(6))
        self.arrays = [list(a.values()) for a in arrays]                # points, normals, colours, texture points
        materials, shapes = list(section(8).values()), list(section(10).values())
        self.bones = [(name, at, _u32(d, at + 0xC), at + struct.unpack_from(">i", d, at + 0x5C)[0]) for name, at in bones.items()]
        self.shapes = []
        for name in ("DrawOpa", "DrawXlu"):
            at = commands.get(name)
            while at and d[at] == 4:
                material, shape, bone = struct.unpack_from(">3H", d, at + 1)
                self.shapes.append(Shape(self, materials[material], shapes[shape], self.bones[bone]))
                at += 8

    def world(self, frame=None):
        """{bone number: its matrix}, at a frame of the file's animation or (None) as the model stands."""
        d, moved, out = self.d, {}, {}
        if frame is not None:
            chr0 = next(iter(self.parts["AnmChr(NW4R)"].values()))
            moved = _group(d, chr0 + _u32(d, chr0 + 0x10))
        for name, at, number, parent in self.bones:
            still = [_floats(d, at + o, 3) for o in (0x20, 0x2C, 0x38)]
            if name in moved:
                still = self._moved(moved[name], frame, still)
            m = _matrix(*still)
            up = _u32(d, parent + 0xC) if parent != at else None
            out[number] = m if up is None else _times(out[up], m)
        return out

    def _moved(self, at, frame, still):
        """A bone's (scale, turn, move) at a frame; what the animation leaves out stays as it is."""
        d, code, value, out = self.d, _u32(self.d, at + 4), at + 8, list(still)
        for i, (has, same, fixed, form, mask) in enumerate(((22, 4, 13, 25, 3), (23, 5, 16, 27, 7), (24, 6, 19, 30, 3))):
            if not code >> has & 1:
                continue
            got = []
            for axis in range(1 if code >> same & 1 else 3):
                got.append(_floats(d, value, 1)[0] if code >> fixed + axis & 1 else
                           _track(d, at + _u32(d, value), code >> form & mask, frame))
                value += 4
            out[i] = got * 3 if len(got) == 1 else got
        return out

    def camera(self, frame):
        """(place, right, up, forward) of the scene's camera at a frame."""
        d, scn0 = self.d, next(iter(self.parts["AnmScn(NW4R)"].values()))
        cameras = next(o for name, o in _group(d, scn0 + _u32(d, scn0 + 0x10)).items() if "Cam" in name)
        at = next(iter(_group(d, cameras).values()))

        def value(offset, bit):
            o = at + offset
            if _u16(d, at + 0x18) >> bit & 1:           # fixed: the number itself, else where its keys are
                return _floats(d, o, 1)[0]
            o += _u32(d, o)
            return _between([_floats(d, o + 8 + 12 * i, 2) for i in range(_u16(d, o))], frame)

        place, aim = ([value(o + 4 * i, bit + i) for i in range(3)] for o, bit in ((0x20, 1), (0x44, 9)))
        ahead = _unit([a - p for a, p in zip(aim, place)])
        right = _unit(_cross(ahead, (0, 1, 0)))
        return place, right, _cross(right, ahead), ahead


class Shape:
    """One shape of a model: which arrays its corners use, its drawing commands, its material."""

    def __init__(self, model, material, at, bone):
        d = model.d
        self.model, self.at, self.material, self.bone = model, at, material, bone
        self.setup = at + 0x18 + _u32(d, at + 0x20)
        self.low, self.high = _u32(d, at + 0xC), _u32(d, at + 0x10)     # how wide the numbers of a corner are
        self.array = [_u16(d, at + 0x48 + 2 * i) for i in range(12)]    # point, normal, 2 colours, 8 texture points
        self.faces = _u32(d, at + 0x44)
        self.both_sides = _u32(d, material + 0x18) == 0
        layers = material + _u32(d, material + 0x30)
        self.texture = _name(d, layers + _u32(d, layers)) if _u32(d, material + 0x2C) else None

    def triangles(self, world=None):
        """[(corner x 3)], a corner = (point, normal, colour, texture point), None for what it doesn't have.
        A shape whose corners follow several bones needs `world` (Model.world()); its corners come out in place."""
        d, m = self.model.d, self.model
        wide = [self.low >> 9 & 3, self.low >> 11 & 3, self.low >> 13 & 3, self.low >> 15 & 3,
                *(self.high >> 2 * i & 3 for i in range(8))]            # 0: not there, 2: one byte, 3: two
        several, slots = self.low & 1, {}                               # slots: the matrix numbers a corner may name
        if several and world is not None:
            info = m.at + 0x4C
            bones = info + _u32(d, info + 0x24)                         # matrix number: its bone
        elif self.low & 0x1FF:
            raise ValueError("a shape with several bones or without numbered corners")
        extra = (self.low & 0x1FF).bit_count()                          # a byte each: the bone's matrix, the textures'
        if 1 in wide:
            raise ValueError("a shape with several bones or without numbered corners")
        at = self.at + 0x24 + _u32(d, self.at + 0x2C)
        end, out = at + _u32(d, self.at + 0x24), []
        size = extra + sum(max(0, w - 1) for w in wide)

        @functools.cache                # most corners belong to several triangles
        def corner(raw, number):
            """The corner with these bytes, on the bone with this number."""
            at, d, bone, numbers = extra, raw, world[number] if several else None, []
            for w in wide:
                numbers.append(None if not w else d[at] if w == 2 else _u16(d, at))
                at += max(0, w - 1)
            colour, d = None, m.d
            if numbers[2] is not None:
                colour = d[(o := m.arrays[2][self.array[2]]) + _u32(d, o + 8) + d[o + 0x1C] * numbers[2]:][:3]
            point, normal = self._read(0, 0, numbers[0], 3), self._read(1, 1, numbers[1], 3)
            if several:
                point, normal = _apply(bone, point), normal and _apply(bone, normal, False)
            return point, normal, colour, self._read(3, 4, numbers[4], 2)

        while at < end:
            kind = d[at]
            if not kind:
                at += 1
                continue
            if several and kind in (0x20, 0x28, 0x30):                  # load a bone's matrix for points, normals, textures
                if kind == 0x20:
                    number = _u16(d, at + 1)
                    bone = struct.unpack_from(">i", d, bones + 4 + 4 * number)[0]
                    if number >= _u32(d, bones) or bone < 0:
                        raise ValueError("a corner between several bones")
                    slots[(_u16(d, at + 3) & 0xFFF) // 4] = bone
                at += 5
                continue
            count = _u16(d, at + 1)
            at += 3
            v = [corner(bytes(d[i:i + size]), slots[d[i]] if several else None) for i in range(at, at + count * size, size)]
            at += count * size
            if kind == 0x90:
                out += [tuple(v[i:i + 3]) for i in range(0, count, 3)]
            elif kind == 0x98:
                out += [(v[i], v[i + 1], v[i + 2]) if i % 2 == 0 else (v[i + 1], v[i], v[i + 2]) for i in range(count - 2)]
            elif kind == 0xA0:
                out += [(v[0], v[i], v[i + 1]) for i in range(1, count - 1)]
            else:
                raise ValueError(f"drawing command {kind:#x}")
        return out

    def _read(self, group, slot, number, count):
        if number is None:
            return None
        d, o = self.model.d, self.model.arrays[group][self.array[slot]]
        form, bits, step = _u32(d, o + 0x18), d[o + 0x1C], d[o + 0x1D]
        if number >= _u16(d, o + 0x1E):
            raise ValueError("a corner beyond the end of its list")
        o += _u32(d, o + 8) + step * number
        if form == 4:
            return _floats(d, o, count)
        return tuple(v / (1 << bits) for v in struct.unpack_from(f">{count}{'BbHh'[form]}", d, o))


class Scene(Model):
    """A marker's scene file: its weapon, and the way between it and what the camera sees."""

    def __init__(self, data):
        super().__init__(data)
        self.weapon = [s for s in self.shapes if s.bone[0].startswith(WEAPON_BONES)]
        self.main = max(self.weapon, key=lambda s: s.faces)             # the shape that will hold the new item
        self.bone = self.world(FRAME)
        place, *axes = self.camera(FRAME)
        self.camera_at = [list(axis) + [-_dot(axis, place)] for axis in axes]
        depths = [_apply(view, p)[2] for s in self.weapon for view in [self.view(s)] for p in {c[0] for t in s.triangles() for c in t}]
        self.depth = (min(depths) + max(depths)) / 2                    # how far away the item's middle is

    def view(self, shape):
        """The matrix from a shape's points to (right, up, depth) from the camera."""
        return _times(self.camera_at, self.bone[shape.bone[2]])


# ---- the items, as (mesh in view space, texture) ----
# A texture is (format, width, height, bytes).

def _both(mesh):
    """A mesh with the back of each face too."""
    turn = lambda c: (c[0], tuple(-v for v in c[1]), c[2])
    return mesh + [(turn(c), turn(b), turn(a)) for a, b, c in mesh]


def _with_normals(triangle):
    """(point, normal, texture point) corners; a normal that is missing is the face's own."""
    (a, *_), (b, *_), (c, *_) = triangle
    face = _unit(_cross([x - y for x, y in zip(c, a)], [x - y for x, y in zip(b, a)]))
    return tuple((p, n or face, uv) for p, n, _, uv in triangle)


def _texture(model, name):
    d, o = model.d, model.textures[name]
    width, height, form = _u16(d, o + 0x1C), _u16(d, o + 0x1E), _u32(d, o + 0x20)
    size = width * height * {CMPR: 1, RGBA8: 8}.get(form, 4) // 2
    if form not in (RGB565, RGB5A3, RGBA8, CMPR):
        raise ValueError(f"texture {name}: format {form}")
    at = o + _u32(d, o + 0x10)
    return form, width, height, d[at:at + size]


def fit(mesh, size):
    """Move and scale a mesh in view space so that its middle is straight ahead at depth 1 and it fills `size` of
    the screen's height (or width, if that comes first)."""
    points = [c[0] for t in mesh for c in t]
    low, high = ([f(p[k] for p in points) for k in range(3)] for f in (min, max))
    middle, scale = [(a + b) / 2 for a, b in zip(low, high)], 1e-3
    tall = math.tan(math.radians(31.4 / 2)) * size                      # every marker's camera sees 31.4 degrees
    away = [[v - m for v, m in zip(p, middle)] for p in dict.fromkeys(points)]       # most belong to several triangles
    fits = lambda s: all(1 + s * z > 0.2 and abs(s * x) <= tall * 16 / 9 * (1 + s * z) and abs(s * y) <= tall * (1 + s * z)
                         for x, y, z in away)
    step = 1.0
    while step > 1e-4:                                                  # the biggest scale that still fits
        if fits(scale + step):
            scale += step
        else:
            step /= 2
    place = lambda p: tuple((v - m) * scale + (k == 2) for k, (v, m) in enumerate(zip(p, middle)))
    return [tuple((place(p), n, uv) for p, n, uv in t) for t in mesh]


@functools.cache
def _scene(name):
    return Scene((GAME / SCENES[name]).read_bytes())


def _tiles(texture):
    """A CMPR texture repeated to fill 128x128, as rows of its 8x8 blocks."""
    form, width, height, data = texture
    if form != CMPR or 128 % width or 128 % height:
        raise ValueError("only small CMPR textures can be joined")
    across = width // 8
    return [[data[32 * (y % (height // 8) * across + x % across):][:32] for x in range(16)] for y in range(16)]


def _join(textures):
    """Up to four textures as one of 256x256 (it is written without packing them again), a quarter each."""
    if len(textures) > 4:
        raise ValueError("more than four textures")
    quarters = [_tiles(t) for t in textures]
    quarters += [quarters[0]] * (4 - len(quarters))
    rows = [a + b for left, right in (quarters[:2], quarters[2:]) for a, b in zip(left, right)]
    return CMPR, 256, 256, b"".join(b"".join(row) for row in rows)


def _to_quarter(triangle, number, texture):
    """A triangle's texture points, moved into its texture's quarter of the joined one."""
    _, width, height, _ = texture
    shift = [math.floor(min(c[2][k] for c in triangle) + 1e-4) for k in (0, 1)]
    at = lambda uv: tuple((min(max((v - s) * size / 128, 0), 1) + q) / 2
                          for v, s, size, q in zip(uv, shift, (width, height), (number % 2, number // 2)))
    return tuple((p, n, at(uv)) for p, n, uv in triangle)


def _painted(shape):
    """(triangles, texture) of a shape without a texture: its colours, lit from above, as small patches of one."""
    patches, mesh = {}, []
    for t in shape.triangles():
        corners = _with_normals(tuple((p, n, c, (0, 0)) for p, n, c, _ in t))
        light = 0.65 + 0.35 * max(0, _dot(_unit([sum(c[1][k] for c in corners) for k in range(3)]), (0.3, 0.8, 0.5)))
        colour = tuple(round(min(255, light * sum(c[2][k] for c in t) / 3)) // 8 for k in range(3))
        n = patches.setdefault(colour, len(patches))
        mesh.append(tuple((p, nn, ((n % 32 + 0.5) / 32, (n // 32 + 0.5) / 32)) for p, nn, _ in corners))
    if len(patches) > 1024:
        raise ValueError("more than 1024 colours")
    data = b"".join(struct.pack(">H", r << 11 | g << 6 | b) * 16 for r, g, b in patches)       # a patch is one block
    return mesh, (RGB565, 128, 128, data.ljust(128 * 128 * 2, b"\0"))


@functools.cache
def weapon(name):
    """A weapon (its name in dig_models.WEAPONS), as the camera sees it at its own marker; one without a marker is held like
    another of its kind."""
    own = name[3:] in SCENES
    held = _scene(name[3:] if own else LIKE[name[:2]])
    shapes = held.weapon if own else Model((GAME / FILES[name]).read_bytes()).shapes
    textures = list(dict.fromkeys(s.texture for s in shapes if s.texture))
    pictures, mesh = [_texture(shapes[0].model, t) for t in textures], []
    stand = None if own else shapes[0].model.world()
    if not textures:
        painted = [_painted(s) for s in shapes]
        if len(painted) != 1:
            raise ValueError(f"{name}: {len(painted)} shapes without a texture")
        pictures = [painted[0][1]]
    for s in shapes:
        to_view = held.view(s) if own else _times(held.view(held.main), stand[s.bone[2]])
        part = [_with_normals(t) for t in s.triangles()] if textures else painted[0][0]
        if len(textures) > 1:
            n = textures.index(s.texture)
            part = [_to_quarter(t, n, pictures[n]) for t in part]
        if s.both_sides:
            part = _both(part)
        mesh += [tuple((_apply(to_view, p), _apply(to_view, n, False), uv) for p, n, uv in t) for t in part]
    if own:                             # exactly as in its own scene, at depth 1
        mesh = [tuple((tuple(v / held.depth for v in p), n, uv) for p, n, uv in t) for t in mesh]
    else:
        mesh = fit(mesh, FULL)
    return mesh, _join(pictures) if len(pictures) > 1 else pictures[0]


def _posed(mesh, turn, size):
    """A mesh of our own (x right, y up, z towards the viewer), turned and fitted into view space."""
    m = _matrix((1, 1, 1), turn, (0, 0, 0))
    see = lambda v: (lambda x, y, z: (x, y, -z))(*_apply(m, v))
    return fit([tuple((see(p), see(n), uv) for p, n, uv in t) for t in mesh], size)


def _box(x, y, z, face_uv):
    """A box around (0, 0, 0). face_uv(number of the face, across 0-1, down 0-1) = the texture point."""
    mesh = []
    for number, (normal, right, up) in enumerate((((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((1, 0, 0), (0, 0, -1), (0, 1, 0)),
                                                  ((0, 1, 0), (1, 0, 0), (0, 0, -1)), ((0, 0, -1), (-1, 0, 0), (0, 1, 0)),
                                                  ((-1, 0, 0), (0, 0, 1), (0, 1, 0)), ((0, -1, 0), (1, 0, 0), (0, 0, 1)))):
        def corner(across, down):
            at = [n + r * (2 * across - 1) + u * (1 - 2 * down) for n, r, u in zip(normal, right, up)]
            return tuple(a * s / 2 for a, s in zip(at, (x, y, z))), normal, face_uv(number, across, down)
        a, b, c, d = corner(0, 0), corner(1, 0), corner(1, 1), corner(0, 1)
        mesh += [(a, b, c), (a, c, d)]
    return mesh


def _rgb565(rows):
    """Rows of (red, green, blue) 0-255 as an RGB565 texture (blocks of 4x4)."""
    height, width = len(rows), len(rows[0])
    pack = lambda c: min(255, round(c[0])) >> 3 << 11 | min(255, round(c[1])) >> 2 << 5 | min(255, round(c[2])) >> 3
    return RGB565, width, height, b"".join(
        struct.pack(">4H", *(pack(c) for c in rows[y][x:x + 4]))
        for by in range(0, height, 4) for x in range(0, width, 4) for y in range(by, by + 4))


def _rgb5a3(rows):
    """Rows of (red, green, blue, how solid) 0-255 as an RGB5A3 texture (blocks of 4x4): 15 bits of colour if solid, else
    12 and 3 for how solid."""
    def pack(c):
        r, g, b, a = (min(255, max(0, v)) for v in c)
        if a > 237:
            return 0x8000 | round(r * 31 / 255) << 10 | round(g * 31 / 255) << 5 | round(b * 31 / 255)
        return round(a * 7 / 255) << 12 | round(r * 15 / 255) << 8 | round(g * 15 / 255) << 4 | round(b * 15 / 255)
    height, width = len(rows), len(rows[0])
    return RGB5A3, width, height, b"".join(
        struct.pack(">4H", *(pack(c) for c in rows[y][x:x + 4]))
        for by in range(0, height, 4) for x in range(0, width, 4) for y in range(by, by + 4))


def _rgba8(rows):
    """Rows of (red, green, blue, how solid) as an RGBA8 texture: per 4x4 pixels first how solid and red, then green and blue."""
    out = bytearray()
    for by in range(0, len(rows), 4):
        for bx in range(0, len(rows[0]), 4):
            block = [tuple(map(round, c)) for row in rows[by:by + 4] for c in row[bx:bx + 4]]
            out += bytes(v for r, _, _, a in block for v in (a, r)) + bytes(v for _, g, b, _ in block for v in (g, b))
    return RGBA8, len(rows[0]), len(rows), bytes(out)


def _pixels(tpl):
    """An item picture (.tpl, 128x128, C8) as rows of (red, green, blue)."""
    palette = tpl[_u32(tpl, 0x10) + 7]
    _, _, rows = made_models.tpl_read(tpl, palette)
    if palette == 1:                    # RGB565, the game's item pictures; else RGB5A3, ours
        return [[((v >> 11) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31) for v in r] for r in rows]
    return [[tuple((v >> k & 31) * 255 // 31 for k in (10, 5, 0)) for v in r] for r in rows]


@functools.cache
def card(tpl):
    """An item picture on both sides of a card; its edge shows the picture's border."""
    def at(face, across, down):
        return (across, down) if face in (0, 3) else (0.004, down) if face in (1, 4) else (across, 0.004)
    return _posed(_box(1, 1, 0.06, at), (10, -22, 0), HALF), _rgb565(_pixels(tpl))


@functools.cache
def cube():
    """The rainbow cube of the game's key items: its colours and green edges, a little darker on each side."""
    model = Model((GAME / CUBE).read_bytes())
    form, width, height, data = _texture(model, "EXTRA_09_env")
    if (form, width, height) != (CMPR, 128, 128):
        raise SystemExit(f"{CUBE} isn't the file marker_scenes.py knows")
    colours, rows = cmpr_rows(width, height, data), [[None] * 128 for _ in range(128)]
    for n, light in enumerate((0.95, 0.8, 1.1, 0.8)):
        for y in range(64):
            for x in range(64):
                edge = min(x, y, 63 - x, 63 - y) < 4
                c = (140, 255, 60) if edge else [0.6 * v + 90 for v in colours[2 * y][2 * x]]
                rows[n // 2 * 64 + y][n % 2 * 64 + x] = tuple(min(255, light * v) for v in c)
    inside = lambda v: 0.01 + 0.98 * v
    face = lambda n, across, down: ((n % 3 % 2 + inside(across)) / 2, (n % 3 // 2 + inside(down)) / 2)
    return _posed(_box(1, 1, 1, face), (24, 38, 0), HALF), _rgb565(rows)


def cmpr_rows(width, height, data):
    """A CMPR texture as rows of (red, green, blue, 0 where it is see-through else 255)."""
    rows, at = [[None] * width for _ in range(height)], 0
    for by in range(0, height, 8):
        for bx in range(0, width, 8):
            for sy, sx in ((0, 0), (0, 4), (4, 0), (4, 4)):
                four = _four_colours(data[at] << 8 | data[at + 1], data[at + 2] << 8 | data[at + 3])
                for y in range(4):
                    v, x = data[at + 4 + y], bx + sx
                    rows[by + sy + y][x:x + 4] = four[v >> 6], four[v >> 4 & 3], four[v >> 2 & 3], four[v & 3]
                at += 8
    return rows


@functools.lru_cache(maxsize=1 << 16)
def _four_colours(a, b):
    """The colours a CMPR block with the end colours a and b can have, by number."""
    p, q = (((v >> 11) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31) for v in (a, b))
    mix = lambda i, j: tuple((i * x + j * y) // (i + j) for x, y in zip(p, q))
    return (p + (255,), q + (255,), *((mix(2, 1) + (255,), mix(1, 2) + (255,)) if a > b else (mix(1, 1) + (255,), mix(1, 1) + (0,))))


@functools.cache
def memo_disk():
    """The Lost Memos' floppy disk (made_models.py)."""
    shape = Model(made_models.memo_disk()).shapes[0]
    return _posed([_with_normals(t) for t in shape.triangles()], (10, -22, 0), HALF), _texture(shape.model, shape.texture)


@functools.cache
def ring():
    """The Archipelago ring (ap_item.py). Its light is painted here: across the texture the six colours, down it the light."""
    model = ap_item.triangles(ap_item.model((GAME / ap_item.BASE).read_bytes()))
    turn = 10, -22, 0
    m = _matrix((1, 1, 1), turn, (0, 0, 0))

    def corner(point, normal, colour):
        x, y, _ = _apply(m, normal)
        return point, normal, ((ap_item.COLOURS.index(colour) + 0.5) / 8, 0.02 + 0.96 * min(1, ap_item.shade(x, y)))
    rows = [[tuple(min(255, 2 * v * y / 63) for v in (ap_item.COLOURS + [(0, 0, 0)] * 2)[x // 8]) for x in range(64)]
            for y in range(64)]
    return _posed([tuple(corner(*c) for c in t) for t in model], turn, HALF), _rgb565(rows)


# ---- writing ----

class SeeThrough(list):
    """A mesh whose texture says how solid it is. It is drawn in its own order, layer by layer: what is behind first.
    hides: it hides what is drawn after it and is further away, as solid things do (a slot item's metal)."""

    def __init__(self, mesh, layers, hides=False):
        super().__init__(mesh)
        self.hides = hides
        self.layers = layers                    # how many triangles each layer has
        if sum(layers) != len(mesh):
            raise ValueError("layers that don't add up")


def _see_through(scene, d, hides):
    """Make the weapon's material see-through: blended by its texture, drawn after everything solid."""
    model, main = scene.at, scene.main.material

    def change(at, size, old, new):
        spot = d.find(old, at, at + size)
        if spot < 0 or d.find(old, spot + 1, at + size) >= 0:
            raise ValueError("the material's setup commands aren't the known ones")
        d[spot:spot + len(new)] = new
    struct.pack_into(">I", d, main + 0x10, 1 << 31)                     # it belongs to the see-through ones
    struct.pack_into(">I", d, main + 0x18, 2)                           # backs aren't drawn: the mesh has its own
    setup = main + _u32(d, main + 0x3C)
    for register, value in ((0xF3, 0x3F0000), (0x40, 0x17 if hides else 0x07), (0x41, 0x34A1)):    # draw every pixel, hide what is behind it or not, blend
        at = d.find(bytes((0x61, register)), setup, setup + 0x20)
        if at < 0:
            raise ValueError("the material's setup commands aren't the known ones")
        d[at + 2:at + 5] = value.to_bytes(3, "big")
    shader = main + struct.unpack_from(">i", d, main + 0x28)[0]
    if d[shader + 0xC] == 4:
        # Its second stage reads the texture: how solid = the texture's x the scene's fade; the third stage passes it on.
        # The stone's lid has the same shader, but it isn't blended, so nothing changes there.
        change(shader + 0x20, 0x1E0, bytes.fromhex("61C308FFF0"), bytes.fromhex("61C308F2F0"))
        change(shader + 0x20, 0x1E0, bytes.fromhex("61C508FFF0"), bytes.fromhex("61C508FF80"))
    root = model + _u32(d, model + 0x10)
    commands = _group(d, root)
    solid, clear = commands["DrawOpa"], commands["DrawXlu"]
    lists = []
    for at in (solid, clear):
        entries = []
        while d[at] == 4:
            entries.append(bytes(d[at:at + 8]))
            at += 8
        lists.append(entries)
        end = at + 1
    if clear != solid + 8 * len(lists[0]) + 1:
        raise ValueError("the scene's drawing lists aren't the known ones")
    materials = {n: at for n, at in enumerate(_group(d, model + _u32(d, model + 0x10 + 4 * 8)).values())}
    own = [e for e in lists[0] if materials[_u16(e, 1)] == main]
    shadow = [e for e in lists[1] if scene.bones[_u16(e, 5)][0].startswith("shadow")]
    # the shadow on the ground, our item, then the rest: it starts with the fade to black right before the camera
    lists = [e for e in lists[0] if e not in own], shadow + own + [e for e in lists[1] if e not in shadow]
    d[solid:end] = b"".join(lists[0]) + b"\1" + b"".join(lists[1]) + b"\1"
    for n in range(_u32(d, root + 4) + 1):                              # the second list starts earlier now
        at = root + 8 + 16 * n + 12
        if root + _u32(d, at) == clear:
            struct.pack_into(">I", d, at, clear - 8 * len(own) - root)



class _Room:
    """The places in a scene's file that only its weapon used, for the new item's data."""

    def __init__(self, scene, d):
        self.d, self.free = d, []
        rest = [s for s in scene.shapes if s not in scene.weapon]
        slots = (0, 0), (1, 1), (3, 4)                                  # points, normals, texture points
        lists = lambda shapes: {scene.arrays[g][s.array[k]] for s in shapes for g, k in slots if s.array[k] != 0xFFFF}
        for at in lists(scene.weapon) - lists(rest):
            self._add(at + _u32(d, at + 8), at + _u32(d, at))
        for name in {s.texture for s in scene.weapon} - {s.texture for s in rest} - {None}:
            at = scene.textures[name]
            self._add(at + _u32(d, at + 0x10), at + _u32(d, at + 4))
        for s in scene.weapon:                                          # an emptied shape keeps 32 zeros to draw
            commands = s.at + 0x24
            size, _, at = struct.unpack_from(">3I", d, commands)
            d[commands + at:commands + at + size] = bytes(size)
            keep = 0 if s is scene.main else 32
            struct.pack_into(">2I", d, commands, keep, keep)
            self._add(commands + at + keep, commands + at + size)

    def _add(self, start, end):
        start += -start % 32
        if end - start >= 32:
            self.free.append((start, end))

    def put(self, header, data):
        """Write data in the smallest free place it fits in, else at the end of the file; returns how far that is from
        the header that will point to it (never before it: the game counts forwards)."""
        data = data + bytes(-len(data) % 32)
        fits = [(end - start, start, end) for start, end in self.free if start > header and end - start >= len(data)]
        if not fits:
            self.d.extend(bytes(-len(self.d) % 32) + data)
            return len(self.d) - len(data) - header
        _, start, end = min(fits)
        self.free.remove((start, end))
        self._add(start + len(data), end)
        self.d[start:start + len(data)] = data
        return start - header


def strips(triangles):
    """Triangles of corner numbers as [[number, ...]]: strips, in which every corner after the second makes a triangle
    with the two before it (every other one turned around, as the graphics chip reads them)."""
    beside, left, out = {}, [True] * len(triangles), []
    for n, (a, b, c) in enumerate(triangles):
        for edge, third in (((a, b), c), ((b, c), a), ((c, a), b)):
            beside.setdefault(edge, []).append((n, third))
    for n, first in enumerate(triangles):
        if not left[n]:
            continue
        best = []
        for turn in range(3):
            strip, used = [*first[turn:], *first[:turn]], [n]
            while True:
                edge = (strip[-1], strip[-2]) if len(strip) % 2 else (strip[-2], strip[-1])
                step = next(((m, third) for m, third in beside.get(edge, ()) if left[m] and m not in used), None)
                if step is None:
                    break
                used.append(step[0])
                strip.append(step[1])
            if len(used) > len(best):
                best, longest = used, strip
        for m in best:
            left[m] = False
        out.append(longest)
    return out


def put(scene, mesh, texture):
    """The scene's file with this item (mesh in view space, texture) in the weapon's place."""
    d, main = bytearray(scene.d), scene.main
    room = _Room(scene, d)
    back = _inverse(scene.view(main))
    numbers = {}, {}, {}                    # points, normals, texture points: value -> its number
    number = lambda k, v: numbers[k].setdefault(struct.pack(f">{len(v)}f", *v), len(numbers[k]))
    has_normal, has_colour, texture_points = main.low >> 11 & 3, main.low >> 13 & 3, sum(main.high >> 2 * i & 3 > 0 for i in range(8))
    corners, triangles = {}, []             # corner: its number
    points, normals = {}, {}                # most of them belong to several triangles: (the item's, moved) only once
    for t in mesh:
        triangles.append([])
        for p, n, uv in t:
            if (at := points.get(p)) is None:
                at = points[p] = number(0, _apply(back, [v * scene.depth for v in p]))
            one = [at]
            if has_normal:
                if (at := normals.get(n)) is None:
                    at = normals[n] = number(1, [round(v, 3) for v in _unit(_apply(back, n, False))])
                one.append(at)
            one = struct.pack(f">{len(one)}H", *one) + (b"\0" if has_colour == 2 else b"\0\0" if has_colour else b"")
            one += struct.pack(">H", number(2, uv)) * texture_points
            triangles[-1].append(corners.setdefault(one, len(corners)))
    if max(map(len, numbers)) > 0xFFFF:
        raise ValueError("too many corners")

    # the lists of points, normals and texture points
    for k, (group, slot, size) in enumerate(((0, 0, 3), (1, 1, 3), (3, 4, 2))):
        if not numbers[k]:
            continue
        at = scene.arrays[group][main.array[slot]]
        if (_u32(d, at + 0x18), d[at + 0x1D]) != (4, 4 * size):
            raise ValueError("the scene's lists aren't plain numbers")
        struct.pack_into(">I", d, at + 8, room.put(at, b"".join(numbers[k])))
        struct.pack_into(">H", d, at + 0x1E, len(numbers[k]))
        if group != 1:                                                  # its smallest and biggest values
            values = [struct.unpack(f">{size}f", v) for v in numbers[k]]
            box = [f(v[i] for v in values) for f in (min, max) for i in range(size)]
            struct.pack_into(f">{2 * size}f", d, at + 0x20, *box)
            if group == 0:
                struct.pack_into(">6f", d, main.bone[1] + 0x44, *box)

    # the drawing commands: every number is two bytes wide now, except the colour's
    low = main.low | 3 << 9 | (3 << 11 if has_normal else 0)
    high = sum(3 << 2 * i for i in range(8) if main.high >> 2 * i & 3)
    for old, new, code in ((main.low, low, "0850"), (main.high, high, "0860")):
        old, new = (bytes.fromhex(code) + struct.pack(">I", v) for v in (old, new))
        at = d.find(old, main.setup, main.setup + 0xE0)
        if at < 0:
            raise ValueError("the shape's setup commands aren't the known ones")
        d[at:at + 6] = new
    struct.pack_into(">2I", d, main.at + 0xC, low, high)
    packed, lines, start = list(corners), [], 0
    for size in getattr(mesh, "layers", [len(mesh)]):
        lines += strips(triangles[start:start + size])
        start += size
    if isinstance(mesh, SeeThrough):
        _see_through(scene, d, mesh.hides)
    draw = b"".join(struct.pack(">BH", 0x98, len(line)) + b"".join(packed[n] for n in line) for line in lines)
    draw += bytes(-len(draw) % 32)
    commands, count = main.at + 0x24, sum(map(len, lines))
    struct.pack_into(">3I", d, commands, len(draw), len(draw), room.put(commands, draw))
    for s in scene.weapon:                                              # the weapon's other shapes: nothing to draw
        struct.pack_into(">2I", d, s.at + 0x40, *((count, len(mesh)) if s is main else (0, 0)))
    info = scene.at + 0x4C + 0x10                                       # the whole model's corners and faces
    for i, new in enumerate((count, len(mesh))):
        old = sum(_u32(scene.d, s.at + 0x40 + 4 * i) for s in scene.weapon)
        struct.pack_into(">I", d, info + 4 * i, _u32(d, info + 4 * i) - old + new)

    form, width, height, data = texture
    at = scene.textures[main.texture]
    struct.pack_into(">I", d, at + 0x10, room.put(at, data))
    struct.pack_into(">HHI", d, at + 0x1C, width, height, form)
    if width & width - 1 or height & height - 1:                        # the graphics chip can't repeat such a texture
        layer = main.material + _u32(d, main.material + 0x30)
        struct.pack_into(">2I", d, layer + 0x18, 0, 0)                  # so stop at its edge
    d.extend(bytes(-len(d) % 32))
    struct.pack_into(">I", d, 8, len(d))
    return bytes(d)


# ---- which item ----

def _picture(db, row):
    """The picture an item box shows for a row (.tpl bytes), or None if there is none."""
    from randomizer import fossil_pictures, riding_item         # here: they use this file's functions
    if row == riding_item.ROW:
        return fossil_pictures.riding_picture()
    t = db.table("ItemTable")
    at = 0x20 + row * 72 + 8
    path = GAME / f"{tracker.PICTURES}/{bytes(t[at:at + 32]).split(bytes(1))[0].decode('latin1')}.tpl"
    return path.read_bytes() if path.exists() else None


def look(db, gives, dialog, small=False):
    """(what it is in words, mesh, texture) for what a marker gives: a recipe of placed_items.Recipes. small: with a
    smaller texture, if it is a fossil or Kyptos."""
    from randomizer import item_models, slot_models             # here: they use this file's functions
    command, args = gives[0]
    rows = args if command == "progressive" else [args[0] if command == "addItem" else dialog]
    row = rows[0]
    if len(rows) == 1 and row in range(1, len(dig_models.WEAPONS) + 1):
        name = dig_models.WEAPONS[row - 1]
        return f"weapon {name}", *weapon(name)
    if row == ap_item.ROW:
        return "the Archipelago ring", *ring()
    if row in dig_models.MADE[0][0]:
        return "the floppy disk", *memo_disk()
    if len(rows) == 1 and (file := item_models.file_for(row)):
        return f"model {Path(file).stem}", *item_models.shape(file, small)
    if row in slot_models.LOOKS:
        return f"the {next(p[4] for p in tracker.PASSES if p[1] == row)}", *slot_models.shape(row)
    if row in {p[1] for p in tracker.PASSES}:       # no letter cards here
        return "the rainbow cube", *cube()
    pictures = {_picture(db, r) for r in rows}
    if len(pictures) == 1 and None not in pictures:
        return "its picture", *card(*pictures)
    return "the rainbow cube", *cube()


def install(db, markers, log):
    """Put the changed scenes in the build. markers: [(the marker's original weapon row, gives, dialog)]."""
    for own, gives, dialog in progress.part(0, 0.6, markers):
        if gives == [("addItem", [own])]:
            continue
        name = dig_models.WEAPONS[own - 1][3:]
        for small in (False, True):
            what, mesh, texture = look(db, gives, dialog, small)
            data = put(_scene(name), mesh, texture)
            if len(data) <= MOST:
                break
        OUT_FILES[SCENES[name]] = data
        log.append(f"{SCENES[name]}: the marker shows {what}")
