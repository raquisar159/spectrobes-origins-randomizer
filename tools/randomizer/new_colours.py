"""New colours: a second look of our own ("shiny") for 86 Spectrobes, made from the player's own game (option shiny_colours).

What it does:
  A library for rare_colours.py. For each wanted Spectrobe it makes copies, in new colours, of the model, the pictures in the
  pause menu and the Lab and the picture on the evolving screen, for the patch. Everyone's colours are turned to the
  opposite ones (orange becomes blue); Gorz, Gorgan and Gorberus are grey, so they get a gold tint. Left out: the
  Komainu line (no free colour number) and the Riding Spectrobe.

How to run (from the project folder):
  python tools/randomizer/new_colours.py OUTDIR [NAME ...]    writes the files of these Spectrobes (S008A ...; default all)

Notes:
  New files are only in a build that uses them: they make the disc's file list longer (docs/game/code-patches.md, rule 3).
  How the game finds the files, and why these names: docs/randomizer/shiny-colours.md.

Details
  Only the stored colours change, no picture is encoded again: the two colours of each CMPR block (their order says which
  kind of block it is, so it is kept), RGB5A3 pixels and palettes. A few shine, fire and water textures (RGBA8, IA4) stay.
  The model inside a file is found by the file's name, so it is renamed too; the new name goes in the spare zeros at the end
  of the .brres, which gets 32 bytes longer if it has none.
"""
import colorsys
import functools
import re
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer.gamedata import game_file
from randomizer.layout_edit import u8_build
from research import textures
from research.layouts import u8_files

COLOUR = 2                                       # the colour number of every new look; 1 is the disc's own second look
GOLD = ("S024A", "S024B", "S024C")               # Gorz, Gorgan, Gorberus
GOLD_STEPS = ((0, (40, 18, 0)), (0.2, (120, 70, 5)), (0.4, (205, 145, 20)), (0.6, (250, 205, 70)), (0.85, (255, 245, 185)), (1, (255, 252, 225)))
NONE = ("S005A", "S005B", "S005C")               # Komainu's line: all six colour numbers are in use
SPECIES = [f"S{n:03d}{form}" for n in range(29) if n not in (5, 15) for form in "ABC"] + [f"S{n:03d}C" for n in range(29, 34)]
METALLIC = [f"S{n:03d}{form}" for n in (6, 9) for form in "ABC"]     # the disc has a "_MT" file for these, so the new one is "_CL"
ENDING_NUMBERS = {"_CL": 1, "_MT": 2}            # in the menus' tables (evolution.SKIN_ENDINGS)
PICTURES = ("LAYOUT/cosmo_menu/cosmo_data/pic/spe_L", "LAYOUT/cosmo_menu/cosmo_data/pic/spe_S", "LAYOUT/cosmo_menu/pic2")
ICONS = "LAYOUT/VR/icon_arc"
LAB = "LAYOUT/labo/pic2.arc"                     # the Lab's own copy of the last folder in PICTURES
CMPR, RGB5A3, PALETTE_RGB5A3 = 14, 5, 2


def ending(name):
    """What the new look's files have after the Spectrobe's name: an ending the game knows, which the disc doesn't use for it."""
    return "_CL" if name in METALLIC else "_MT"


def sources(name):
    """The game's files the new ones are made from."""
    return [f"CHARA/{name}.LXMF", *(f"{folder}/{name}.tpl" for folder in PICTURES), f"{ICONS}/{name}.arc"]


# ---- colours ----
@functools.cache
def turned(r, g, b):
    """The opposite hue, as light and as strong as before (0-255 each)."""
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    return tuple(255 * v for v in colorsys.hls_to_rgb((h + 0.5) % 1, l, s))


def metal(light):
    """The step between GOLD_STEPS for this lightness (0-1): dark brown shadows, pale yellow lights."""
    for (a, low), (b, high) in zip(GOLD_STEPS, GOLD_STEPS[1:]):
        if light <= b:
            return tuple(x + (y - x) * (light - a) / (b - a) for x, y in zip(low, high))
    return GOLD_STEPS[-1][1]


@functools.cache
def golden(r, g, b):
    """Gold where it is grey, fading out to the opposite hue where a part has a colour of its own."""
    light = (max(r, g, b) + min(r, g, b)) / 510
    grey = max(0, 1 - (max(r, g, b) - min(r, g, b)) / 255 / 0.25)
    return tuple(a * grey + b * (1 - grey) for a, b in zip(metal(light), turned(r, g, b)))


def painter(name):
    return golden if name in GOLD else turned


@functools.cache
def rgb565(v, paint):
    r, g, b = paint((v >> 11) * 255 / 31, (v >> 5 & 63) * 255 / 63, (v & 31) * 255 / 31)
    return round(r * 31 / 255) << 11 | round(g * 63 / 255) << 5 | round(b * 31 / 255)


@functools.cache
def rgb5a3(v, paint):
    if v & 0x8000:                               # solid: 5 bits each
        r, g, b = paint((v >> 10 & 31) * 255 / 31, (v >> 5 & 31) * 255 / 31, (v & 31) * 255 / 31)
        return 0x8000 | round(r * 31 / 255) << 10 | round(g * 31 / 255) << 5 | round(b * 31 / 255)
    r, g, b = paint((v >> 8 & 15) * 17, (v >> 4 & 15) * 17, (v & 15) * 17)
    return v & 0x7000 | round(r / 17) << 8 | round(g / 17) << 4 | round(b / 17)


def cmpr(data, paint):
    """CMPR blocks: two colours and sixteen 2-bit choices each. first > second: four colours; else three and see-through."""
    w = list(struct.unpack(f">{len(data) // 4}I", data))
    for i in range(0, len(w), 2):
        a, b, bits = w[i] >> 16, w[i] & 0xFFFF, w[i + 1]
        x, y = rgb565(a, paint), rgb565(b, paint)
        if a > b:
            if x < y:
                x, y, bits = y, x, bits ^ 0x55555555
            elif x == y:                         # became the same: one step apart, and every pixel takes the right one
                x, y, bits = (x, x - 1, 0) if x else (1, 0, 0x55555555)
        elif x > y:
            x, y, bits = y, x, bits ^ (~(bits >> 1) & 0x55555555)    # swaps choices 0 and 1, leaves 2 (between) and 3 (see-through)
        w[i], w[i + 1] = x << 16 | y, bits
    return struct.pack(f">{len(w)}I", *w)


def words(data, paint):
    """RGB5A3 pixels or palette entries."""
    n = len(data) // 2
    return struct.pack(f">{n}H", *(rgb5a3(v, paint) for v in struct.unpack(f">{n}H", data)))


# ---- pictures ----
def tpl(data, paint):
    """A .tpl picture file in new colours."""
    out = bytearray(data)
    count, table = struct.unpack_from(">II", data, 4)
    for i in range(count):
        image, palette = struct.unpack_from(">II", data, table + 8 * i)
        h, w, fmt, at = struct.unpack_from(">HHII", data, image)
        if palette:
            n, _, _, kind, at = struct.unpack_from(">HBBII", data, palette)
            if kind != PALETTE_RGB5A3:
                raise ValueError("a palette of another kind")
            out[at:at + 2 * n] = words(data[at:at + 2 * n], paint)
        elif fmt in (RGB5A3, CMPR):
            size = textures.level_size(w, h, fmt)
            out[at:at + size] = (words if fmt == RGB5A3 else cmpr)(data[at:at + size], paint)
        else:
            raise ValueError(f"a picture in format {fmt}")
    return bytes(out)


def icon(data, name, paint):
    """The evolving screen's archive: one picture, whose own name gets the ending too. It fits in the spare zeros, as in the
    disc's own (S000C_cl.arc)."""
    old = f"vr_ico_{name.lower()}.tpl".encode() + b"\0"
    new = f"vr_ico_{name.lower()}{ending(name).lower()}.tpl".encode() + b"\0"
    at, (nodes, size, start) = data.index(old), struct.unpack_from(">III", data, 4)
    if data[:4] != b"\x55\xAA\x38\x2D" or at + len(old) != nodes + size or at + len(new) > start:
        raise ValueError(f"{name}: an evolving picture of another shape")
    out = bytearray(data)
    out[at:at + len(new)] = new
    struct.pack_into(">I", out, 8, size + len(new) - len(old))
    picture = struct.unpack_from(">I", data, nodes + 2 * 12 + 4)[0]          # node 2: the file (0 and 1 are folders)
    out[picture:] = tpl(data[picture:], paint)
    return bytes(out)


# ---- the model ----
def _members(data):
    """[(number, path, place, size)] of the files in a .LXMF archive."""
    from research.decode_all import lxmf_members
    return [(i, *m) for i, m in enumerate(lxmf_members(data))]


def _with_room(data, name):
    """The archive with at least 36 zeros at the end of the model's .brres: it gets 32 bytes longer if they aren't there."""
    number, at, size = next((i, a, s) for i, m, a, s in _members(data) if m.endswith(f"/{name}.brres"))
    if not any(data[at + size - 36:at + size]):
        return data
    out = bytearray(data[:at + size] + bytes(32) + data[at + size:])
    struct.pack_into(">I", out, at + 8, size + 32)
    for j in range(struct.unpack_from(">I", data, 8)[0]):
        entry = 0x40 + 32 * j
        place, padded, text, flags, real = struct.unpack_from(">QQQII", data, entry)
        struct.pack_into(">QQQII", out, entry, place + 32 * (place > at), padded + 32 * (j == number), text + 32 * (text > at),
                         flags, real + 32 * (j == number))
    return bytes(out)


def _textures(d, paint):
    """A .brres in new colours."""
    out = bytearray(d)
    folders = dict(textures.group(d, struct.unpack_from(">H", d, 0xC)[0] + 8))
    for _, at in textures.group(d, folders["Textures(NW4R)"]):
        data = at + struct.unpack_from(">I", d, at + 0x10)[0]
        w, h, fmt, levels = struct.unpack_from(">HHII", d, at + 0x1C)
        size = sum(textures.level_size(max(w >> k, 1), max(h >> k, 1), fmt) for k in range(levels))
        if fmt in (CMPR, RGB5A3):
            out[data:data + size] = (cmpr if fmt == CMPR else words)(d[data:data + size], paint)
    if "Palettes(NW4R)" in folders:
        for _, at in textures.group(d, folders["Palettes(NW4R)"]):
            data, _, fmt, n = struct.unpack_from(">IIIH", d, at + 0x10)
            if fmt == PALETTE_RGB5A3:
                out[at + data:at + data + 2 * n] = words(d[at + data:at + data + 2 * n], paint)
    return out


def _rename(brres, new):
    """The model's own name inside the .brres, in place: the list entry, its number, and the model's header."""
    models = dict(textures.group(bytes(brres), struct.unpack_from(">H", brres, 0xC)[0] + 8))["3DModels(NW4R)"]
    count, model = struct.unpack_from(">I", brres, models + 4)[0], models + struct.unpack_from(">I", brres, models + 36)[0]
    if count != 1 or brres[model:model + 4] != b"MDL0":
        raise ValueError(f"{new}: not one model in its file")
    at = len(brres) - 32
    brres[at:] = struct.pack(">I", len(new)) + new.encode().ljust(28, b"\0")
    struct.pack_into(">H", brres, models + 24, (len(new) - 1) << 3 | ord(new[-1]).bit_length() - 1)
    struct.pack_into(">I", brres, models + 32, at + 4 - models)
    struct.pack_into(">I", brres, model + 0x48, at + 4 - model)


def model(data, name, paint):
    """A Spectrobe's CHARA file as the one of its new look."""
    data, new = _with_room(data, name), name + ending(name)
    out = bytearray(data)
    for number, path, at, size in _members(data):
        if path.endswith(f"/{name}.brres"):
            brres = _textures(data[at:at + size], paint)
            _rename(brres, new)
            out[at:at + size] = brres
        if f"/MDL/{name}/" in path and "_BLM" not in path:       # as in the makers' own: _BLM and the sound keep their paths
            slot, text = struct.unpack_from(">Q", data, 0x50 + number * 32)[0], path.replace(name, new).encode()
            if len(text) >= 0x40:
                raise ValueError(f"{path}: too long a name")
            out[slot:slot + 0x40] = text.ljust(0x40, b"\0")
    struct.pack_into(">I", out, 0x10, struct.unpack_from(">I", data, 0x10)[0] + 2 * len(ending(name)))
    return bytes(out)


@functools.lru_cache(maxsize=None)
def files(name):
    """{path under DATA/: bytes}: everything the new look of this Spectrobe (S008A) needs. Kept for the next build."""
    paint, end, out = painter(name), ending(name), {}
    for source in sources(name):
        data, folder = game_file(source), source.rsplit("/", 1)[0]
        if source.endswith(".LXMF"):
            out[f"{folder}/{name}{end}.LXMF"] = model(data, name, paint)
        elif source.endswith(".arc"):
            out[f"{folder}/{name}{end.lower()}.arc"] = icon(data, name, paint)
        else:
            out[f"{folder}/{name}{end}.tpl"] = tpl(data, paint)
    return out


def lab_archive(names):
    """{path: bytes}: the Lab's archive of pictures with those of these Spectrobes' new looks at its end. A picture that a menu
    asks for and doesn't find shows as noise, like a television without a programme."""
    pictures = [(path.replace(".tpl", ending(n) + ".tpl"), files(n)[f"{PICTURES[2]}/{n}{ending(n)}.tpl"])
                for n in sorted(names) for path in [f"pic2/{n}.tpl"]]
    return {LAB: u8_build([*u8_files(game_file(LAB)), *pictures])}


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        sys.exit(__doc__.split("\nDetails")[0])
    wanted = sys.argv[2:] or SPECIES
    if wrong := [n for n in wanted if not re.fullmatch("|".join(SPECIES), n)]:
        sys.exit(f"no new colours for: {', '.join(wrong)}")
    total = 0
    for spectrobe in wanted:
        for rel, made in files(spectrobe).items():
            (Path(sys.argv[1]) / rel).parent.mkdir(parents=True, exist_ok=True)
            (Path(sys.argv[1]) / rel).write_bytes(made)
            total += len(made)
    print(f"{len(wanted)} Spectrobes, {total // 1024} KB")
