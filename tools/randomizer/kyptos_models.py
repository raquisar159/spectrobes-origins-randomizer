"""The six Kyptos items' own 3D models, made small enough for a dig spot.

What it does:
  A library for dig_models.py. The game has a full model of each Kyptos (the winged drum in the Incubator Room), but
  only uses it there. This makes a lighter copy for the dig spots, from the player's own copy of the game:
  - model(letter): the copy of CHARA/MDL/G001<letter> as .brres bytes, 100 KB instead of 190-240 KB.
  - FILES: the files of the disc the copies are put in; the game never loads those.

How to run (from the project folder):
  a library: dig_models.py uses it during a build. Not run on its own.

Notes:
  Never commit what it makes: it holds the game's own model.
  The originals stay as they are, as the Incubator Room draws them.
  The stand under the drum belongs to that room, so the copy doesn't draw it.

Details
  What changes: the pictures are smaller (PICTURES), the two animations are left out, the drawing list has only the
  drum's shape, and the root bone is moved so that the drum's middle is at the item's own place (it turns there).
  A .brres ends with its names, and everything points to them with a distance, so all those distances change when
  the pictures shrink. _name_places lists them.
"""
import struct
import sys
from functools import lru_cache
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer.gamedata import GAME

ROWS = range(61, 67)                    # ItemTable rows: Fire, Water, Plant, Sky, Earth, Clear Kyptos
LETTERS = "ABCDEF"                      # their models, in that order: CHARA/MDL/G001A/G001A.brres and on
FOLDER = "CHARA/MDL/"
FILES = dict(zip(LETTERS, (             # old copies of characters and bosses that nothing in the game names
    "C000/old/C000", "C000/old/C0000910", "C001/old/C001", "C002/C002_old", "C014/C014_old", "B000_1/B000_1_old")))
PICTURES = {"VR_OBJ": 1, "envmap": 2, "rainbow": 0}     # how its name starts: how many times to halve it
STAND_PICTURE = "stripe"                # only on the stand, which isn't drawn: an empty 8x8 picture
MIDDLE = 18.0                           # height of the drum's middle in the game's model (it goes from 2.6 to 33.4)
DRUM = "BODY"                           # the bone of the drum's shape
# where things are in our file: the list of its two parts, of its models, of its pictures, then the model
PART_LIST, MODEL_LIST, PICTURE_LIST, MODEL_AT = 0x18, 0x50, 0x78, 0xC0
PARTS = "3DModels(NW4R)", "Textures(NW4R)"
PART_TREE = (0xFFFF, 0, 1, 0), (0x006D, 0, 0, 2), (0x0033, 0, 2, 1)     # its search tree, as in a weapon's file

_u32 = lambda d, o: struct.unpack_from(">I", d, o)[0]


def _lists(d, at):
    """The index lists of a model's 14 sections: [(where the list starts, how many entries)], None for no list."""
    starts = (_u32(d, at + 0x10 + 4 * i) for i in range(14))
    return [(at + s, _u32(d, at + s + 4)) if s else None for s in starts]


def _name_places(d, at):
    """[(where a distance to a name is, where it counts from)] for the whole model at `at`."""
    out = [(at + 0x48, at)]
    in_entry = {1: 8, 2: 12, 3: 12, 4: 12, 5: 12, 8: 8, 10: 0x38}      # bones, 4 kinds of numbers, materials, shapes
    for section, found in enumerate(_lists(d, at)):
        if not found:
            continue
        start, count = found
        for i in range(1, count + 1):
            entry = start + 8 + 16 * i
            out.append((entry + 8, start))
            item = start + _u32(d, entry + 12)
            if section in in_entry:
                out.append((item + in_entry[section], item))
            if section == 8:                                            # the pictures a material uses
                layers = item + _u32(d, item + 0x30)
                out += [(layers + 0x34 * n, layers + 0x34 * n) for n in range(_u32(d, item + 0x2C))]
    return out


def _only_the_drum(d, model, names):
    """Take the other shapes out of the drawing list: 8 bytes each (4, material, shape, bone, order), then a 1."""
    bones = {number: name for name, _, number, _ in model.bones}
    start, count = _lists(d, model.at)[0]
    entries = [start + 8 + 16 * i for i in range(1, count + 1)]
    draw = next(start + _u32(d, e + 12) for e in entries if names[e + 8] == "DrawXlu")
    lines, end = [], draw
    while d[end] == 4:
        lines.append(bytes(d[end:end + 8]))
        end += 8
    kept = b"".join(x for x in lines if bones[struct.unpack_from(">H", x, 5)[0]] == DRUM)
    if d[end] != 1 or len(kept) != 8:
        raise SystemExit("a Kyptos model isn't the file kyptos_models.py knows (its drawing list)")
    d[draw:end + 1] = (kept + b"\1").ljust(end + 1 - draw, b"\0")


def _centre(d, model):
    """Move the root bone down by MIDDLE, and the model's outer box with it."""
    root = model.bones[0][1]
    if _u32(d, root + 0x14) & 7 != 7 or struct.unpack_from(">3f", d, root + 0x38) != (0, 0, 0):
        raise SystemExit("a Kyptos model isn't the file kyptos_models.py knows (its root bone)")
    struct.pack_into(">I", d, root + 0x14, _u32(d, root + 0x14) & ~3)   # no longer "nothing changed", "not moved"
    for at in (root + 0x3C, model.at + 0x74 + 4, model.at + 0x74 + 16):
        struct.pack_into(">f", d, at, struct.unpack_from(">f", d, at)[0] - MIDDLE)


def _picture(model, name):
    """One picture of the model as (width, height, CMPR bytes), smaller."""
    from randomizer import item_models, marker_scenes       # here, as those two use dig_models.py themselves
    if name.startswith(STAND_PICTURE):
        return 8, 8, bytes(32)
    times = next(n for start, n in PICTURES.items() if name.startswith(start))
    if times:
        return item_models._cmpr(item_models._half(model, name, times))[1:]
    return marker_scenes._texture(model, name)[1:]


@lru_cache(maxsize=None)
def model(letter):
    """The light copy of one Kyptos model, as .brres bytes."""
    from randomizer.marker_scenes import Model, _group, _name
    source = (GAME / f"{FOLDER}G001{letter}/G001{letter}.brres").read_bytes()
    old = Model(source)
    places = _name_places(source, old.at)
    names = {place: _name(source, base + _u32(source, place)) for place, base in places}
    whole = bytearray(source)
    _only_the_drum(whole, old, names)
    _centre(whole, old)
    body = whole[old.at:old.at + _u32(source, old.at + 4)]

    # the file: header, the three lists, the model, the pictures, the names
    lists = _group(source, 0x18)                            # {part: where its list is in the game's file}
    if len(old.textures) != 3 or not set(PARTS) <= set(lists):
        raise SystemExit("a Kyptos model isn't the file kyptos_models.py knows (its lists)")
    out = bytearray(MODEL_AT)
    out[MODEL_LIST:MODEL_LIST + 0x28] = source[lists[PARTS[0]]:][:0x28]
    out[PICTURE_LIST:PICTURE_LIST + 0x48] = source[lists[PARTS[1]]:][:0x48]
    out += body
    pictures = {}
    for name, at in old.textures.items():
        out += bytes(-len(out) % 32)
        pictures[name] = len(out)
        width, height, data = _picture(old, name)
        head = bytearray(source[at:at + 0x40])
        struct.pack_into(">I", head, 4, 0x40 + len(data))
        struct.pack_into(">i", head, 12, -len(out))
        struct.pack_into(">2H", head, 0x1C, width, height)
        out += head + data

    texts = {}
    for name in sorted({*names.values(), *pictures, *PARTS}):
        texts[name] = len(out) + 4
        raw = name.encode("latin1") + b"\0"
        out += struct.pack(">I", len(raw) - 1) + raw + bytes(-len(raw) % 4)
    out += bytes(-len(out) % 32)

    def point(place, base, name):
        struct.pack_into(">I", out, place, texts[name] - base)

    move = MODEL_AT - old.at
    for place, base in places:
        point(place + move, base + move, names[place])
    struct.pack_into(">i", out, MODEL_AT + 12, -MODEL_AT)
    struct.pack_into(">4s2HI2H", out, 0, b"bres", 0xFEFF, 0, len(out), 0x10, 2 + len(pictures))
    struct.pack_into(">4sI", out, 0x10, b"root", MODEL_AT - 0x10)
    struct.pack_into(">2I4H", out, PART_LIST, 0x38, 2, *PART_TREE[0])
    for i, (name, at) in enumerate(zip(PARTS, (MODEL_LIST, PICTURE_LIST)), 1):
        struct.pack_into(">4H", out, PART_LIST + 8 + 16 * i, *PART_TREE[i])
        point(PART_LIST + 16 + 16 * i, PART_LIST, name)
        struct.pack_into(">I", out, PART_LIST + 20 + 16 * i, at - PART_LIST)
    point(MODEL_LIST + 0x20, MODEL_LIST, f"G001{letter}")
    struct.pack_into(">I", out, MODEL_LIST + 0x24, MODEL_AT - MODEL_LIST)
    for i, (name, at) in enumerate(pictures.items(), 1):
        point(PICTURE_LIST + 16 + 16 * i, PICTURE_LIST, name)
        struct.pack_into(">I", out, PICTURE_LIST + 20 + 16 * i, at - PICTURE_LIST)
        point(at + 0x14, at, name)
    return bytes(out)
