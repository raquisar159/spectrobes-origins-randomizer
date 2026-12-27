"""The Riding Spectrobe as an item: its name in the game's texts, and its 3D model for the item box picture.

What it does:
  A library for fossil_pictures.py. In the original game a story scene gives the Riding Spectrobe without an item box, so
  its name is empty and it has no picture. A seed can put it anywhere, so it needs both.
    set_name(table)  names it in the text file of the build
    parts()          Pegatinum's model, for fossil_pictures.drawing()

How to run (from the project folder):
  a library: not run on its own. To look at the picture: python tools/randomizer/fossil_pictures.py OUT.png (the last one)

Notes:
  Doc: docs/randomizer/fossils.md, *Item box picture*. Never commit what it makes: it holds parts of the game's own files.

Details
  Pegatinum's model bends at its joints, unlike the stones and crystals item_models.py reads. So each corner also says
  which of ten matrix slots moves it, and the drawing commands fill those slots along the way (command 0x20: matrix
  number, slot x 12). A matrix number is either one bone's (its points are stored around that bone) or a mix of several
  (listed under "NodeMix"; its points are stored where they stand). The pose is the one the model is stored in.
"""
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer import marker_scenes as ms
from randomizer.gamedata import GAME, OUT_FILES

ROW, RAW_NAME, NAME = 159, "TOOL_RIDE_SPECTROBES", "Riding Spectrobe"
MODEL = "CHARA/MDL/S034C/S034C.brres"           # Pegatinum
TURN, BRIGHT = (18, -50), 1.0                   # degrees: tilt, then around; how light the drawing is
STRINGS = "DB/StringEngTable.bin", "DB/StringEngTableIndex.bin"


def set_name(table):
    """Write NAME over the item's empty name in the build's text file. table: ItemTable."""
    from randomizer.testing import set_string
    text, index = (OUT_FILES.get(n) or (GAME / n).read_bytes() for n in STRINGS)
    string_id = struct.unpack_from(">I", table, 0x20 + ROW * 72)[0]
    OUT_FILES[STRINGS[0]], OUT_FILES[STRINGS[1]] = set_string(text, index, string_id, NAME)


def parts():
    """(model, [(texture name, triangles)]), corners as (point, normal, None, texture point)."""
    model = ms.Model((GAME / MODEL).read_bytes())
    world = model.world()
    bones = {ms._u32(model.d, at + 0x10): world[number] for _, at, number, _ in model.bones}
    mixes = _mixes(model)
    return model, [(s.texture, _triangles(model, s, bones, mixes)) for s in model.shapes]


def _mixes(model):
    """The matrix numbers that mix several bones."""
    d, root = model.d, model.at + ms._u32(model.d, model.at + 0x10)
    at, out = ms._group(d, root)["NodeMix"], set()
    while d[at] != 1:
        if d[at] == 3:                          # matrix number, how many bones, then 6 bytes for each
            out.add(ms._u16(d, at + 1))
            at += 4 + 6 * d[at + 3]
        elif d[at] == 5:                        # a single bone's
            at += 5
        else:
            raise ValueError(f"NodeMix command {d[at]:#x}")
    return out


def _triangles(model, shape, bones, mixes):
    d = model.d
    wide = [*(shape.low >> i & 3 for i in (9, 11, 13, 15)), *(shape.high >> 2 * i & 3 for i in range(8))]   # as ms.Shape
    matrix_bytes = (shape.low & 0x1FF).bit_count()                      # one for the points, more for the textures
    if not shape.low & 1 or 1 in wide:
        raise ValueError("a shape without matrix numbers or numbered corners")
    at = shape.at + 0x24 + ms._u32(d, shape.at + 0x2C)
    end, slots, out = at + ms._u32(d, shape.at + 0x24), {}, []

    def corner():
        nonlocal at
        matrix, numbers = slots[d[at] // 3], []
        at += matrix_bytes
        for w in wide:
            numbers.append(None if not w else d[at] if w == 2 else ms._u16(d, at))
            at += max(0, w - 1)
        point, normal = shape._read(0, 0, numbers[0], 3), shape._read(1, 1, numbers[1], 3)
        if matrix not in mixes:
            point, normal = ms._apply(bones[matrix], point), ms._apply(bones[matrix], normal, False)
        return point, ms._unit(normal), None, shape._read(3, 4, numbers[4], 2)

    while at < end:
        kind = d[at]
        if not kind:
            at += 1
        elif kind in (0x20, 0x28, 0x30, 0x38):                          # fill a slot: points, normals, textures, lights
            if kind == 0x20:
                slots[(ms._u16(d, at + 3) & 0xFFF) // 12] = ms._u16(d, at + 1)
            at += 5
        else:
            count = ms._u16(d, at + 1)
            at += 3
            v = [corner() for _ in range(count)]
            if kind == 0x90:
                out += [tuple(v[i:i + 3]) for i in range(0, count, 3)]
            elif kind == 0x98:
                out += [(v[i], v[i + 1], v[i + 2]) if i % 2 == 0 else (v[i + 1], v[i], v[i + 2]) for i in range(count - 2)]
            else:
                raise ValueError(f"drawing command {kind:#x}")
    return out
