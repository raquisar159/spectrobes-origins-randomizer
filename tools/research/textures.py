"""Textures: count every picture in the game's files, and export some with the file names Dolphin gives them.

What it does:
  Reads the textures inside game/ (.brres models, .tpl menu pictures, effects, the letters in .brfnt; also inside .arc
  and .LXMF archives). Dolphin names a texture by a hash of its contents, so the names for an HD texture pack can be
  worked out here, without playing up to the place where the game shows it.

How to run (from the project folder; unpack first: python tools/sr.py unpack CHARA FONT LAYOUT STAGE ...):
  python tools/sr.py textures count              the table: how many of each kind, size and format (about a minute);
                                                 also writes the list, one line per texture, to output/textures.tsv
  python tools/sr.py textures find WORD          lines of that list with WORD in the file or texture name
  python tools/sr.py textures export WORD DIR    those textures as DIR/<Dolphin's name>.png (at most --limit, 50)

Notes:
  What it exports is game data: keep it under output/ (gitignored), never commit or share it.
  Leftovers (.bak, .old and so on) are not counted. Names: docs/randomizer/hd-textures.md.

Details
  Name: tex1_<width>x<height>[_m]_<hash of the pixels>[_<hash of the palette>]_<format>, both XXH64 with seed 0
  (Dolphin's TextureInfo.cpp). Pixels: the biggest level only, whole blocks. Palette: only from the lowest to the highest
  colour number used. _m: the texture has smaller levels (Dolphin goes by the material's filter; here: more than one level).
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import hashlib
import struct
import zlib
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial

from randomizer.gamedata import GAME
from research.decode_all import lxmf_members
from research.layouts import u8_files

LIST = Path(__file__).resolve().parents[2] / "output" / "textures.tsv"
ENDINGS = (".brres", ".tpl", ".arc", ".lxmf", ".breft", ".breff", ".brfnt")
# format number: (name, bits per pixel, block width, block height)
FORMATS = {0: ("I4", 4, 8, 8), 1: ("I8", 8, 8, 4), 2: ("IA4", 8, 8, 4), 3: ("IA8", 16, 4, 4), 4: ("RGB565", 16, 4, 4),
           5: ("RGB5A3", 16, 4, 4), 6: ("RGBA8", 32, 4, 4), 8: ("C4", 4, 8, 8), 9: ("C8", 8, 8, 4),
           10: ("C14X2", 16, 4, 4), 14: ("CMPR", 4, 8, 8)}
WORKERS = 3                 # leave cores free for the game


def level_size(w, h, fmt):
    _, bits, bw, bh = FORMATS[fmt]
    return -(-w // bw) * -(-h // bh) * bw * bh * bits // 8


# ---- finding the textures: each is (name, width, height, format, levels, pixels, palette format, palette) ----

def group(d, at):
    """[(name, offset)] of a .brres index group."""
    out = []
    for i in range(1, struct.unpack_from(">I", d, at + 4)[0] + 1):
        name, data = struct.unpack_from(">II", d, at + 8 + 16 * i + 8)
        out.append((d[at + name:d.index(b"\0", at + name)].decode("latin1"), at + data))
    return out


def brres(d):
    folders = dict(group(d, struct.unpack_from(">H", d, 0xC)[0] + 8))
    palettes = {}
    for name, at in group(d, folders["Palettes(NW4R)"]) if "Palettes(NW4R)" in folders else ():
        data, _, fmt, count = struct.unpack_from(">IIIH", d, at + 0x10)
        palettes[name] = fmt, d[at + data:at + data + 2 * count]
    for name, at in group(d, folders["Textures(NW4R)"]) if "Textures(NW4R)" in folders else ():
        data = struct.unpack_from(">I", d, at + 0x10)[0]
        w, h, fmt, levels = struct.unpack_from(">HHII", d, at + 0x1C)
        yield (name, w, h, fmt, levels, d[at + data:at + data + level_size(w, h, fmt)], *palettes.get(name, (0, b"")))


def layers(d):
    """(the place of the material's graphics commands, the layer's place, the texture's name) for each layer of the materials of
    a .brres file's models. Five leftover models in KASEKI are of version 9, whose tables are 8 and 4 bytes earlier than in 11."""
    folders = dict(group(d, struct.unpack_from(">H", d, 0xC)[0] + 8)) if d[:4] == b"bres" else {}
    for _, model in group(d, folders["3DModels(NW4R)"]) if "3DModels(NW4R)" in folders else ():
        old = struct.unpack_from(">I", d, model + 8)[0] < 10
        materials = struct.unpack_from(">I", d, model + (0x28 if old else 0x30))[0]
        for _, m in group(d, model + materials) if materials else ():
            count, first = struct.unpack_from(">II", d, m + 0x2C)
            setup = m + struct.unpack_from(">I", d, m + (0x38 if old else 0x3C))[0]
            for at in range(m + first, m + first + 0x34 * count, 0x34):           # one block for each layer
                name = at + struct.unpack_from(">I", d, at)[0]
                yield setup, at, d[name:d.index(b"\0", name)].decode("latin1")


def repeats(d):
    """{texture name: (repeats sideways, repeats up and down)} from the materials of a .brres file's models."""
    out = {}
    for _, at, name in layers(d):
        now = [w == 1 for w in struct.unpack_from(">II", d, at + 0x18)]      # 0 stop at the edge, 1 repeat, 2 mirror
        out[name] = tuple(a or b for a, b in zip(now, out.get(name, (False, False))))
    return out


def drawn_solid(d):
    """Names of the textures that a .brres file's models use in a solid material: one that draws every pixel and doesn't blend.
    Their colours show also where they are fully see-through; the shine of the player's ship is one."""
    out = set()
    for setup, _, name in layers(d):
        test, blend = (d.find(command, setup, setup + 0x20) for command in (b"\x61\xF3", b"\x61\x41"))
        if min(test, blend) >= 0 and d[test + 2] & 0x3F == 0x3F and not d[blend + 4] & 1:
            out.add(name)
    return out


def tpl(d, name):
    count, table = struct.unpack_from(">II", d, 4)
    for i in range(count):
        img, pal = struct.unpack_from(">II", d, table + 8 * i)
        h, w, fmt, at = struct.unpack_from(">HHII", d, img)
        low, high = d[img + 0x21], d[img + 0x22]
        pfmt, palette = 0, b""
        if pal:
            n, _, _, pfmt, pat = struct.unpack_from(">HBBII", d, pal)
            palette = d[pat:pat + 2 * n]
        yield name + (f"#{i}" if count > 1 else ""), w, h, fmt, high - low + 1, d[at:at + level_size(w, h, fmt)], pfmt, palette


def breft(d):
    """Effect textures (REFT): a name table, then a 0x20-byte head and the pixels for each."""
    start = struct.unpack_from(">H", d, 0xC)[0] + 8
    table = start + struct.unpack_from(">I", d, start)[0]
    at = table + 8
    for _ in range(struct.unpack_from(">H", d, table + 4)[0]):
        n = struct.unpack_from(">H", d, at)[0]
        name = d[at + 2:at + 2 + n].split(b"\0")[0].decode("latin1")
        off, _ = struct.unpack_from(">II", d, at + 2 + n)
        at += 10 + n
        head = table + off
        w, h, size, fmt, pfmt, colours, _, mips = struct.unpack_from(">HHIBBHIB", d, head + 4)
        pixels = head + 0x20
        yield name, w, h, fmt, mips + 1, d[pixels:pixels + level_size(w, h, fmt)], pfmt, d[pixels + size:pixels + size + 2 * colours]


def brfnt(d, name):
    """The letters of a font (RFNT): its TGLP block has sheets of them, all one size."""
    at = struct.unpack_from(">H", d, 0xC)[0]
    while at < len(d):
        block, size = d[at:at + 4], struct.unpack_from(">I", d, at + 4)[0]
        if block == b"TGLP":
            sheet, count, fmt, _, _, w, h, first = struct.unpack_from(">IHHHHHHI", d, at + 0xC)
            for i in range(count):
                start = first + i * sheet
                yield f"{name}#{i}", w, h, fmt & 0x7FFF, 1, d[start:start + level_size(w, h, fmt & 0x7FFF)], 0, b""
        at += max(size, 8)


def textures(d, name):
    """[(path inside the file, texture)] in one file's bytes, also inside archives."""
    if d[:4] == b"bres":
        return [("", t) for t in brres(d)]
    if d[:4] == b"REFT":
        return [("", t) for t in breft(d)]
    if d[:4] == b"RFNT":
        return [("", t) for t in brfnt(d, name.rsplit("/", 1)[-1])]
    if d[:4] == b"\0\x20\xaf\x30":
        return [("", t) for t in tpl(d, name.rsplit("/", 1)[-1])]
    if d[:4] == b"U\xaa8-":
        inner = u8_files(d)
    elif d[:4] == b"FMXL":
        inner = [(n, d[at:at + size]) for n, at, size in lxmf_members(d)]
    else:
        return []
    return [(f"{n}/{path}".rstrip("/"), t) for n, data in inner for path, t in textures(data, n)]


# ---- Dolphin's names ----

P1, P2, P3, P4, P5 = (0x9E3779B185EBCA87, 0xC2B2AE3D27D4EB4F, 0x165667B19E3779F9, 0x85EBCA77C2B2AE63, 0x27D4EB2F165667C5)
M = (1 << 64) - 1


def _rol(x, n):
    return ((x << n) | (x >> (64 - n))) & M


def xxh64(d):
    """XXH64 with seed 0."""
    n, at = len(d), 0
    if n >= 32:
        lanes = [(P1 + P2) & M, P2, 0, -P1 & M]
        words = struct.unpack_from(f"<{n // 32 * 4}Q", d)
        for k in range(4):
            v = lanes[k]
            for w in words[k::4]:
                v = (v + w * P2) & M
                v = ((v << 31 | v >> 33) * P1) & M
            lanes[k] = v
        h = sum(_rol(v, r) for v, r in zip(lanes, (1, 7, 12, 18))) & M
        for v in lanes:
            h = ((h ^ _rol(v * P2 & M, 31) * P1 & M) * P1 + P4) & M
        at = n // 32 * 32
    else:
        h = P5
    h = (h + n) & M
    while at + 8 <= n:
        k = _rol(struct.unpack_from("<Q", d, at)[0] * P2 & M, 31) * P1 & M
        h, at = (_rol(h ^ k, 27) * P1 + P4) & M, at + 8
    if at + 4 <= n:
        h, at = (_rol(h ^ struct.unpack_from("<I", d, at)[0] * P1 & M, 23) * P2 + P3) & M, at + 4
    for b in d[at:]:
        h = _rol(h ^ b * P5 & M, 11) * P1 & M
    h = (h ^ h >> 33) * P2 & M
    h = (h ^ h >> 29) * P3 & M
    return h ^ h >> 32


def used_colours(fmt, pixels):
    """(lowest, highest) colour number in the pixels of a palette texture."""
    if fmt == 8:
        both = {b >> 4 for b in set(pixels)} | {b & 15 for b in set(pixels)}
    elif fmt == 9:
        both = set(pixels)
    else:
        both = {v & 0x3FFF for v in set(struct.unpack(f">{len(pixels) // 2}H", pixels))}
    return min(both), max(both)


def dolphin_name(t):
    _, w, h, fmt, levels, pixels, _, palette = t
    name = f"tex1_{w}x{h}{'_m' if levels > 1 else ''}_{xxh64(pixels):016x}"
    if fmt in (8, 9, 10):
        low, high = used_colours(fmt, pixels)
        name += f"_{xxh64(palette[2 * low:2 * high + 2]):016x}"
    return f"{name}_{fmt}"


# ---- decoding to RGBA ----

def _c565(v):
    return (v >> 11) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31, 255


def _c5a3(v):
    if v & 0x8000:
        return (v >> 10 & 31) * 255 // 31, (v >> 5 & 31) * 255 // 31, (v & 31) * 255 // 31, 255
    return (v >> 8 & 15) * 17, (v >> 4 & 15) * 17, (v & 15) * 17, (v >> 12) * 255 // 7


def _ia8(v):
    return (v & 255,) * 3 + (v >> 8,)


def _cmpr(block):
    """The 64 colours of an 8x8 block: four 4x4 ones, each two colours and 2 bits a pixel."""
    out = [None] * 64
    for k in range(4):
        a, b, bits = struct.unpack_from(">HHI", block, 8 * k)
        p, q = _c565(a), _c565(b)
        if a > b:
            more = [tuple((2 * x + y) // 3 for x, y in zip(p, q)), tuple((x + 2 * y) // 3 for x, y in zip(p, q))]
        else:
            mid = tuple((x + y) // 2 for x, y in zip(p, q))
            more = [mid, mid[:3] + (0,)]
        four = [p, q, *more]
        for i in range(16):
            out[(k >> 1) * 32 + (k & 1) * 4 + (i >> 2) * 8 + (i & 3)] = four[bits >> (30 - 2 * i) & 3]
    return out


def rgba(t):
    """The picture as width * height * 4 bytes."""
    _, w, h, fmt, _, d, pfmt, palette = t
    _, bits, bw, bh = FORMATS[fmt]
    colour = (_ia8, _c565, _c5a3)[pfmt if fmt in (8, 9, 10) else {3: 0, 4: 1, 5: 2}.get(fmt, 0)]
    if fmt in (8, 9, 10):
        table = [colour(v) for v in struct.unpack(f">{len(palette) // 2}H", palette)]
    size, out, at = bw * bh * bits // 8, bytearray(w * h * 4), 0
    for by in range(0, h, bh):
        for bx in range(0, w, bw):
            b = d[at:at + size]
            at += size
            if fmt in (0, 8):
                px = [v for c in b for v in (c >> 4, c & 15)]
                px = [table[v] for v in px] if fmt == 8 else [(v * 17,) * 4 for v in px]
            elif fmt in (1, 9):
                px = [table[v] for v in b] if fmt == 9 else [(v,) * 4 for v in b]
            elif fmt == 2:
                px = [((v & 15) * 17,) * 3 + ((v >> 4) * 17,) for v in b]
            elif fmt == 6:
                px = [(b[2 * i + 1], b[2 * i + 32], b[2 * i + 33], b[2 * i]) for i in range(16)]
            elif fmt == 14:
                px = _cmpr(b)
            else:
                px = struct.unpack(">16H", b)
                px = [table[v & 0x3FFF] if fmt == 10 else colour(v) for v in px]
            for y in range(min(bh, h - by)):
                n = min(bw, w - bx)
                to = ((by + y) * w + bx) * 4
                out[to:to + 4 * n] = bytes(c for p in px[y * bw:y * bw + n] for c in p)
    return bytes(out)


def png(w, h, pixels):
    """A .png file's bytes for RGBA pixels."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = b"".join(b"\0" + pixels[y * w * 4:(y + 1) * w * 4] for y in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b""))


# ---- the list ----

def kind(path):
    """What a texture is for, from its file's path."""
    top, _, rest = path.partition("/")
    name = rest.rsplit("/", 1)[-1]
    if top == "EFFECT" or "_EFF" in name.split(".")[0].upper():
        return "effects"
    if top in ("LAYOUT", "FONT"):
        return "menus and text"
    if top == "CHARA":
        return {"S": "Spectrobes", "E": "enemies", "B": "bosses", "C": "people"}.get(name[:1].upper(), "other characters")
    if top == "STAGE":
        return "areas"
    return "items, weapons, fossils"


def read_file(path, game=GAME):
    """[(file, inside, name, w, h, fmt, levels, key)] for one game file; key = the same for the same picture."""
    rel = path.relative_to(game).as_posix()
    d = path.read_bytes()
    try:
        found = textures(d, rel)
        return [(rel, inside, t[0], t[1], t[2], t[3], t[4],
                 hashlib.blake2b(struct.pack(">3I", *t[1:4]) + t[5] + t[7], digest_size=8).hexdigest()) for inside, t in found]
    except (struct.error, ValueError, KeyError, IndexError) as e:
        return [(rel, "", f"!{type(e).__name__}: {e}", 0, 0, 0, 0, "")]


def scan(game=GAME):
    """(files, rows, bad): every file in this game folder that can hold textures, read_file()'s rows, and the files it couldn't read."""
    files = [p for p in game.rglob("*") if p.suffix.lower() in ENDINGS and p.is_file()]
    with ProcessPoolExecutor(WORKERS) as pool:
        rows = [r for part in pool.map(partial(read_file, game=game), files, chunksize=20) for r in part]
    return files, [r for r in rows if not r[2].startswith("!")], [r for r in rows if r[2].startswith("!")]


def count(_):
    files, rows, bad = scan()
    LIST.parent.mkdir(exist_ok=True)
    LIST.write_text("".join("\t".join(map(str, r)) + "\n" for r in rows), encoding="utf-8")
    seen, by = set(), {}
    for r in rows:
        c = by.setdefault(kind(r[0]), Counter())
        c["all"] += 1
        if r[7] not in seen:
            seen.add(r[7])
            side = max(r[3], r[4])
            c["different"] += 1
            c["pixels"] += r[3] * r[4]
            c["to 64" if side <= 64 else "to 128" if side <= 128 else "to 256" if side <= 256 else "over 256"] += 1
            c["palette"] += r[5] in (8, 9, 10)
            c["mipmaps"] += r[6] > 1
            c[FORMATS[r[5]][0]] += 1
    heads = ("all", "different", "to 64", "to 128", "to 256", "over 256", "palette", "mipmaps")
    print(f"{len(files)} files, {len(rows)} textures, {len(seen)} different ones; list: {LIST}")
    print(f"{'kind':26}" + "".join(f"{h:>10}" for h in heads) + "  Mpixels")
    for k, c in sorted(by.items(), key=lambda x: -x[1]["different"]):
        print(f"{k:26}" + "".join(f"{c[h]:10}" for h in heads) + f"{c['pixels'] / 1e6:9.1f}")
        print(f"{'':26}  " + ", ".join(f"{n} {c[n]}" for n in sorted((f[0] for f in FORMATS.values()), key=lambda n: -c[n]) if c[n]))
    if bad:
        print(f"{len(bad)} files could not be read:", *(f"\n  {r[0]}  {r[2][1:]}" for r in bad[:10]))


def listed(word, every=False):
    """Lines of the list with word in them; each picture once, or every place it is used."""
    if not LIST.exists():
        raise SystemExit("no list yet: python tools/sr.py textures count")
    seen, out = set(), []
    for line in LIST.read_text(encoding="utf-8").splitlines():
        r = line.split("\t")
        if word.lower() in "/".join(r[:3]).lower() and (every or r[7] not in seen):
            seen.add(r[7])
            out.append(r)
    return out


def find(a):
    for r in listed(a.word):
        print(f"{r[0]}  {r[1]}  {r[2]}  {r[3]}x{r[4]} {FORMATS[int(r[5])][0]} levels {r[6]}")


def export(a):
    rows = listed(a.word)
    print(f"{len(rows)} textures match" + (f"; the first {a.limit}:" if len(rows) > a.limit else ":"))
    a.dir.mkdir(parents=True, exist_ok=True)
    files = {}
    for r in rows[:a.limit]:
        if r[0] not in files:
            files[r[0]] = textures((GAME / r[0]).read_bytes(), r[0])
        t = next(t for inside, t in files[r[0]] if inside == r[1] and t[0] == r[2])
        name = dolphin_name(t)
        (a.dir / (name + ".png")).write_bytes(png(t[1], t[2], rgba(t)))
        print(f"{name}  {r[0]}  {r[2]}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\nDetails")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    sub.add_parser("count").set_defaults(run=count)
    for name, run in (("find", find), ("export", export)):
        p = sub.add_parser(name)
        p.add_argument("word")
        p.set_defaults(run=run)
    p.add_argument("dir", type=Path)
    p.add_argument("--limit", type=int, default=50)
    a = ap.parse_args()
    a.run(a)


if __name__ == "__main__":
    main()
