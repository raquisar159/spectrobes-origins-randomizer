"""Layout editing: change the game's menu screens (LAYOUT/*.arc) by copying panes and animations.

What it does:
  Library for features that change a menu screen. Small editors, standard library only:
    u8_replace(arc, {path: bytes})          rebuild a U8 .arc with some files replaced
    u8_build([(path, bytes), ...])          build a U8 .arc from a file list (files can be added)
    brlyt_clone(brlyt, source, renames, moves) copy a pane and its children under new names
    pane_pos(brlyt, name)                   a pane's position; pane_set_pos moves it
    brlyt_add_after(brlyt, name, pane)      a new pane right after another one, with the same parent
    brlyt_group_add(brlyt, group, names)    add panes to a group (grp1)
    brlan_clone(brlan, source, new_name, shift) copy one pane's animation to another pane
    brlyt_add_textures(brlyt, names)        add texture names (txl1); returns their first index
    brlyt_add_materials(brlyt, materials)   add materials (mat1); returns their first index
    material_copy(brlyt, name, new, tex)    an existing material's bytes, renamed, on another texture
    pane_copy(brlyt, name, new, ...)        an existing pane's bytes, renamed, moved, resized
    pane_set_material(brlyt, name, index)   point a picture pane at another material
    brlyt_add_child_panes(brlyt, parent_pane, child_panes)   a new pane (and children) as the
                                            last child of the root pane, drawn on top of the rest
  Reading archives and listing panes: tools/research/layouts.py. Used by menu_option.py, tracker.py,
  randomizer_text.py.

How to run (from the project folder):
  python tools/randomizer/layout_edit.py    self-check: rebuilds the pause menu archive unchanged
                                            and checks it comes out byte-identical

Notes:
  Pane names are 16 bytes at most (15 letters); animation entry names 20.
  Formats: docs/game/formats.md (U8) and docs/game/menus.md (what the pause menu's panes are).

Details (formats; not printed by --help):
  U8: header (magic 0x55AA382D, node table offset, node+name size, data offset), then 12-byte
  nodes (type<<24 | name offset, data offset or parent, size or end index) and the name pool.
  u8_replace keeps the nodes and names and only lays the file data out again (32-byte aligned).
  u8_build writes nodes depth first (a folder, then its entries), names in node order, data
  32-byte aligned from the first 32-byte boundary after the names: the game's own layout.
  txl1/fnl1: u16 count, 2 pad, then (u32 name offset from the table start, u32 0) per name, then
  the names (section padded to 4). mat1: u16 count, 2 pad, u32 offsets from the section start,
  then the materials: a 20-byte name, colors, u32 flags at +0x3C, texture maps from +0x40
  (u16 texture index, u8 wrap S, u8 wrap T). pan1 is 0x4C bytes: flags at +8 (bit 0 visible),
  alpha at +0xA, size (2 floats) at +0x44; pic1 adds 4 vertex colors, u16 material at +0x5C.
  BRLYT/BRLAN: "RLYT"/"RLAN" header (file size at +8, section count at +0xE), then sections that
  each start with a 4-letter kind and their size. Panes (pan1 pic1 txt1 wnd1 bnd1) keep their name
  at +0xC (16 bytes) and position (3 floats) at +0x24; pas1/pae1 open and close a pane's children.
  A brlan's pai1 section has a table of entry offsets (from the section start) at +0x10; each entry
  is a 20-byte pane name, a tag count and offsets to its tags (from the entry start), so an entry
  can be copied as it is. A grp1 section is a 16-byte group name, a u16 count and 16-byte pane
  names. A brlan's pat1 section names the groups it is for: an "AS_" (animation share) group gets
  the one pane's animation copied to each pane listed. Hermite keys (data type 2) are 12 bytes: frame, value, slope.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import struct

U8_MAGIC = 0x55AA382D
PANE_KINDS = (b"pan1", b"pic1", b"txt1", b"wnd1", b"bnd1")


def u8_replace(arc, new_files):
    """A copy of U8 archive `arc` with files replaced: new_files {path inside: bytes}, paths as
    layouts.u8_files lists them (e.g. "US/blyt/top_menu.brlyt"). Every path must exist."""
    magic, root, head_size, data_off = struct.unpack(">IIII", arc[:16])
    if magic != U8_MAGIC:
        raise ValueError("not a U8 archive")
    count = struct.unpack(">I", arc[root + 8:root + 12])[0]
    names = root + count * 12
    nodes = [list(struct.unpack(">III", arc[root + i * 12:root + i * 12 + 12])) for i in range(count)]
    out_data, folders, left = bytearray(), [], dict(new_files)
    for i, node in enumerate(nodes):
        word, a, b = node
        name_at = names + (word & 0xFFFFFF)
        name = arc[name_at:arc.index(b"\0", name_at)].decode("latin1")
        while folders and folders[-1][1] <= i:
            folders.pop()
        if word >> 24:
            if i:
                folders.append((name, b))
            continue
        path = "/".join([f[0] for f in folders] + [name])
        data = left.pop(path) if path in left else arc[a:a + b]
        out_data += b"\0" * (-len(out_data) % 32)
        node[1], node[2] = data_off + len(out_data), len(data)
        out_data += data
    if left:
        raise KeyError(f"not in the archive: {sorted(left)}")
    head = bytearray(arc[:data_off])
    for i, node in enumerate(nodes):
        head[root + i * 12:root + i * 12 + 12] = struct.pack(">III", *node)
    return bytes(head + out_data + b"\0" * (-len(out_data) % 32))


def u8_build(files):
    """A U8 archive (bytes) from [(path, bytes), ...] in the order given; each folder's files must
    be next to each other (as layouts.u8_files lists them). Lays out the archive the way the
    game's own are (checked by the self-check: an unchanged list rebuilds byte-identical)."""
    tree = {}                                    # folder name -> nested dict; files -> bytes
    for path, data in files:
        *dirs, name = path.split("/")
        node = tree
        for d in dirs:
            node = node.setdefault(d, {})
        node[name] = data
    nodes, pool, blobs = [], bytearray(b"\0"), []   # the root's name is the empty string

    def walk(folder, parent):
        for name, item in folder.items():
            name_off = len(pool)
            pool.extend(name.encode("latin1") + b"\0")
            if isinstance(item, dict):
                me = len(nodes)
                nodes.append([(1 << 24) | name_off, parent, 0])
                walk(item, me)
                nodes[me][2] = len(nodes)
            else:
                nodes.append([name_off, len(blobs), len(item)])   # data offset filled in below
                blobs.append(item)
    nodes.append([1 << 24, 0, 0])
    walk(tree, 0)
    nodes[0][2] = len(nodes)
    head_size = len(nodes) * 12 + len(pool)
    data_off = (0x20 + head_size + 31) // 32 * 32
    out_data = bytearray()
    for node in nodes:
        if node[0] >> 24 == 0:
            out_data += b"\0" * (-len(out_data) % 32)
            data = blobs[node[1]]
            node[1] = data_off + len(out_data)
            out_data += data
    head = bytearray(struct.pack(">IIII", U8_MAGIC, 0x20, head_size, data_off) + b"\0" * 16)
    for node in nodes:
        head += struct.pack(">III", *node)
    head += pool
    head += b"\0" * (data_off - len(head))
    return bytes(head + out_data + b"\0" * (-len(out_data) % 32))


def _sections(blob):
    """[(offset, kind, size), ...] of a brlyt/brlan's sections."""
    off, out = struct.unpack(">H", blob[0xC:0xE])[0], []
    for _ in range(struct.unpack(">H", blob[0xE:0x10])[0]):
        kind, size = blob[off:off + 4], struct.unpack(">I", blob[off + 4:off + 8])[0]
        out.append((off, kind, size))
        off += size
    return out


def _pane_name(blob, off):
    return blob[off + 0xC:off + 0x1C].split(b"\0")[0].decode("latin1")


def _replace_section(blob, off, size, section):
    out = bytearray(blob[:off] + section + blob[off + size:])
    struct.pack_into(">I", out, 8, len(out))
    return bytes(out)


def _section(blob, kind):
    return next((o, s) for o, k, s in _sections(blob) if k == kind)


def brlyt_add_textures(brlyt, names):
    """(new brlyt, index of the first added texture): texture file names added to txl1. The
    files themselves must be put in the archive's timg/ folder (u8_build)."""
    off, size = _section(brlyt, b"txl1")
    count = struct.unpack(">H", brlyt[off + 8:off + 10])[0]
    table = off + 0xC
    old = [brlyt[table + struct.unpack(">I", brlyt[table + 8 * i:table + 8 * i + 4])[0]:].split(b"\0")[0]
           for i in range(count)]
    allnames = old + [n.encode("latin1") for n in names]
    pool, entries = bytearray(), bytearray()
    for n in allnames:
        entries += struct.pack(">II", 8 * len(allnames) + len(pool), 0)
        pool += n + b"\0"
    body = entries + pool
    body += b"\0" * (-(0xC + len(body)) % 4)
    section = b"txl1" + struct.pack(">IHH", 0xC + len(body), len(allnames), 0) + body
    return _replace_section(brlyt, off, size, section), count


def brlyt_add_materials(brlyt, materials):
    """(new brlyt, index of the first added material): material byte strings added to mat1."""
    off, size = _section(brlyt, b"mat1")
    count = struct.unpack(">H", brlyt[off + 8:off + 10])[0]
    offs = [struct.unpack(">I", brlyt[off + 0xC + 4 * i:off + 0x10 + 4 * i])[0] for i in range(count)]
    body = brlyt[off + offs[0]:off + size] if count else b""
    head = 0xC + 4 * (count + len(materials))
    table, at = [], head
    for o in offs:
        table.append(o - offs[0] + head)
    at = head + len(body)
    for m in materials:
        table.append(at)
        at += len(m)
    section = (b"mat1" + struct.pack(">IHH", at, count + len(materials), 0)
               + struct.pack(f">{len(table)}I", *table) + body + b"".join(materials))
    return _replace_section(brlyt, off, size, section), count


def material_copy(brlyt, name, new_name, texture):
    """The bytes of material `name`, renamed `new_name`, its first texture map on texture index
    `texture` (a material with at least one texture map)."""
    off, size = _section(brlyt, b"mat1")
    count = struct.unpack(">H", brlyt[off + 8:off + 10])[0]
    offs = [struct.unpack(">I", brlyt[off + 0xC + 4 * i:off + 0x10 + 4 * i])[0] for i in range(count)] + [size]
    for i in range(count):
        m = bytearray(brlyt[off + offs[i]:off + offs[i + 1]])
        if m[:20].split(b"\0")[0].decode("latin1") == name:
            assert struct.unpack(">I", m[0x3C:0x40])[0] & 0xF, f"material {name} has no texture map"
            assert len(new_name) < 20, f"material name too long: {new_name}"
            m[:20] = new_name.encode("latin1").ljust(20, b"\0")
            struct.pack_into(">H", m, 0x40, texture)
            return bytes(m)
    raise KeyError(f"no material {name}")


def pane_copy(brlyt, name, new_name, pos=None, size=None, material=None, visible=True, alpha=255):
    """The bytes of pane `name` (that pane's section alone, no children), renamed, with a new
    position (x, y), size (w, h), material index (picture panes), visibility and alpha."""
    o, s = next((o, s) for o, k, s in _sections(brlyt) if k in PANE_KINDS and _pane_name(brlyt, o) == name)
    p = bytearray(brlyt[o:o + s])
    assert len(new_name) < 16, f"pane name too long: {new_name}"
    p[0xC:0x1C] = new_name.encode("latin1").ljust(16, b"\0")
    p[8] = (p[8] & ~1) | int(visible)
    p[0xA] = alpha
    if pos is not None:
        p[0x24:0x2C] = struct.pack(">2f", *pos)
    if size is not None:
        p[0x44:0x4C] = struct.pack(">2f", *size)
    if material is not None:
        assert p[:4] == b"pic1", f"{name} is not a picture pane"
        struct.pack_into(">H", p, 0x5C, material)
    return bytes(p)


def brlyt_add_child_panes(brlyt, parent, children):
    """A copy of `brlyt` with pane bytes `parent` and its `children` (pane byte strings) added as
    the root pane's last child, so they are drawn after (on top of) everything else."""
    secs = _sections(brlyt)
    root = next(i for i, (o, k, _) in enumerate(secs) if k in PANE_KINDS)   # the root pane
    assert secs[root + 1][1] == b"pas1", "root pane has no children"
    depth = 0
    for end in range(root + 1, len(secs)):
        depth += {b"pas1": 1, b"pae1": -1}.get(secs[end][1], 0)
        if depth == 0:
            break
    at = secs[end][0]                                       # the root's closing pae1
    block = parent + (b"pas1" + struct.pack(">I", 8) + b"".join(children) + b"pae1" + struct.pack(">I", 8)
                      if children else b"")
    out = bytearray(brlyt[:at] + block + brlyt[at:])
    struct.pack_into(">I", out, 8, len(out))
    struct.pack_into(">H", out, 0xE, len(secs) + 1 + (len(children) + 2 if children else 0))
    return bytes(out)


def pane_set_material(brlyt, name, material):
    """A copy of `brlyt` where picture pane `name` uses material index `material`."""
    o = next(o for o, k, _ in _sections(brlyt) if k in PANE_KINDS and _pane_name(brlyt, o) == name)
    assert brlyt[o:o + 4] == b"pic1", f"{name} is not a picture pane"
    out = bytearray(brlyt)
    struct.pack_into(">H", out, o + 0x5C, material)
    return bytes(out)


def pane_pos(brlyt, name):
    """(x, y) of pane `name` (relative to its parent)."""
    o = next(o for o, k, _ in _sections(brlyt) if k in PANE_KINDS and _pane_name(brlyt, o) == name)
    return struct.unpack(">2f", brlyt[o + 0x24:o + 0x2C])


def pane_set_pos(brlyt, name, pos):
    """A copy of `brlyt` with pane `name` at `pos` (x, y)."""
    o = next(o for o, k, _ in _sections(brlyt) if k in PANE_KINDS and _pane_name(brlyt, o) == name)
    return brlyt[:o + 0x24] + struct.pack(">2f", *pos) + brlyt[o + 0x2C:]


def brlyt_add_after(brlyt, name, pane):
    """A copy of `brlyt` with the bytes `pane` (one pane) put right after pane `name`, which must have
    no children: same parent, drawn over it."""
    secs = _sections(brlyt)
    i = next(i for i, (o, k, _) in enumerate(secs) if k in PANE_KINDS and _pane_name(brlyt, o) == name)
    assert secs[i + 1][1] != b"pas1", f"{name} has children"
    out = bytearray(brlyt[:secs[i + 1][0]] + pane + brlyt[secs[i + 1][0]:])
    struct.pack_into(">I", out, 8, len(out))
    struct.pack_into(">H", out, 0xE, len(secs) + 1)
    return bytes(out)


def brlyt_clone(brlyt, source, renames, moves=None):
    """A copy of `brlyt` where pane `source` and its children are copied right after themselves
    (same parent). renames {old name: new name} must cover every copied pane; moves {new name:
    (x, y)} sets positions (relative to the parent)."""
    secs = _sections(brlyt)
    start = next(i for i, (o, k, _) in enumerate(secs) if k in PANE_KINDS and _pane_name(brlyt, o) == source)
    end = start + 1                                   # the source pane, then its pas1..pae1 block
    if end < len(secs) and secs[end][1] == b"pas1":
        depth = 0
        for end in range(start + 1, len(secs)):
            depth += {b"pas1": 1, b"pae1": -1}.get(secs[end][1], 0)
            if depth == 0:
                break
        end += 1
    copy = bytearray(brlyt[secs[start][0]:secs[end - 1][0] + secs[end - 1][2]])
    base = secs[start][0]
    for o, k, _ in secs[start:end]:
        if k not in PANE_KINDS:
            continue
        old = _pane_name(brlyt, o)
        new = renames[old].encode("latin1")
        assert len(new) <= 16, f"pane name too long: {renames[old]}"   # 16 is fine: hit_SPE_icn01_03
        copy[o - base + 0xC:o - base + 0x1C] = new.ljust(16, b"\0")
        if moves and renames[old] in moves:
            copy[o - base + 0x24:o - base + 0x2C] = struct.pack(">2f", *moves[renames[old]])
    at = secs[end - 1][0] + secs[end - 1][2]
    out = bytearray(brlyt[:at] + copy + brlyt[at:])
    struct.pack_into(">I", out, 8, len(out))
    struct.pack_into(">H", out, 0xE, len(secs) + (end - start))
    return bytes(out)


def brlyt_group_add(brlyt, group, panes):
    """A copy of `brlyt` with pane names added to group `group` (a grp1 section). The game's
    "AS_" groups share one pane's animation with every pane listed in them."""
    for o, k, size in _sections(brlyt):
        if k == b"grp1" and brlyt[o + 8:o + 0x18].split(b"\0")[0].decode("latin1") == group:
            count = struct.unpack(">H", brlyt[o + 0x18:o + 0x1A])[0]
            names = b"".join(n.encode("latin1").ljust(16, b"\0") for n in panes)
            section = bytearray(brlyt[o:o + size] + names)
            struct.pack_into(">I", section, 4, len(section))
            struct.pack_into(">H", section, 0x18, count + len(panes))
            out = bytearray(brlyt[:o] + section + brlyt[o + size:])
            struct.pack_into(">I", out, 8, len(out))
            return bytes(out)
    raise KeyError(f"no group {group}")


def brlan_clone(brlan, source, new_name, shift=0.0):
    """A copy of `brlan` with one more pai1 entry: pane `source`'s animation for pane `new_name`,
    its keyframes `shift` frames later. Pane animations only (not material ones)."""
    out = bytearray(brlan)
    for off, kind, size in _sections(brlan):
        if kind != b"pai1":
            continue
        count, table = struct.unpack(">HI", brlan[off + 0xE:off + 0x14])
        entries = [struct.unpack(">I", brlan[off + table + 4 * i:off + table + 4 * i + 4])[0] for i in range(count)]
        ends = entries[1:] + [size]
        src = next(i for i, e in enumerate(entries)
                   if brlan[off + e:off + e + 20].split(b"\0")[0].decode("latin1") == source and not brlan[off + e + 21])
        entry = bytearray(brlan[off + entries[src]:off + ends[src]])
        entry[:20] = new_name.encode("latin1").ljust(20, b"\0")
        if shift:
            _shift_keys(entry, shift)
        body = brlan[off + table + 4 * count:off + size]     # every entry, after the offset table
        new_table = b"".join(struct.pack(">I", e + 4) for e in entries) + struct.pack(">I", size + 4)
        section = bytearray(brlan[off:off + table] + new_table + body + entry)
        struct.pack_into(">I", section, 4, len(section))
        struct.pack_into(">H", section, 0xE, count + 1)
        out = bytearray(brlan[:off] + section + brlan[off + size:])
        struct.pack_into(">I", out, 8, len(out))
        return bytes(out)
    raise ValueError("no pai1 section")


def _shift_keys(entry, shift):
    """Move every keyframe of one copied pai1 entry `shift` frames later (in place)."""
    for t in range(entry[20]):
        tag = struct.unpack(">I", entry[24 + 4 * t:28 + 4 * t])[0]
        for k in range(entry[tag + 4]):
            grp = tag + struct.unpack(">I", entry[tag + 8 + 4 * k:tag + 12 + 4 * k])[0]
            data_type, keys, key_at = entry[grp + 2], *struct.unpack(">H2xI", entry[grp + 4:grp + 12])
            step = 12 if data_type == 2 else 8
            for j in range(keys):
                p = grp + key_at + step * j
                struct.pack_into(">f", entry, p, struct.unpack(">f", entry[p:p + 4])[0] + shift)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(__doc__.split("\nDetails")[0])
        raise SystemExit(0)
    from randomizer.gamedata import GAME
    from research.layouts import u8_files
    arc = (GAME / "LAYOUT" / "cosmo_menu" / "top_menu" / "us.arc").read_bytes()
    files = dict(u8_files(arc))
    same = u8_replace(arc, {p: files[p] for p in files if p.endswith(".brlyt")})
    print("rebuilt unchanged archive is byte-identical:", same == arc)
